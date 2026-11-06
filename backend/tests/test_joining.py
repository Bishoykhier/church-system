import json
from datetime import date, timedelta
from io import StringIO
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.urls import get_resolver
from django.utils import timezone
from rest_framework.test import APIClient

from audit.models import AuditEvent
from churches.models import Church
from joining.models import ConsentRecord, ConsentWording, Invitation, JoinRequest, JoinSettings
from joining.services import hash_token
from register.models import Person
from tests.conftest import fake_wording, link_param

User = get_user_model()
NEW_PASSWORD = "a-different-Fake-Password-2"
APPLICANT_EMAIL = "applicant@example.test"


@pytest.fixture
def wording(church):
    return fake_wording(church)


@pytest.fixture
def join_settings(church, wording):
    return JoinSettings.objects.create(church=church)


@pytest.fixture
def form(join_settings):
    return f"/api/joining/public/{join_settings.link_token}/"


@pytest.fixture
def voucher(priest, make_person):
    make_person(name_en="FAKE Priest", user=priest, phone="+20 100 000 0009")
    return priest


@pytest.fixture
def other_voucher(make_user, make_person):
    user = make_user(email="servant@example.test", role=User.Role.SERVANT)
    make_person(name_en="FAKE Servant", user=user)
    return user


def details(named, /, **overrides):
    return {
        "name_en": "FAKE Applicant",
        "name_ar": "متقدم تجريبي",
        "date_of_birth": "1990-05-05",
        "phone": "+20 100 111 2222",
        "address": "FAKE street",
        "email": APPLICANT_EMAIL,
        "voucher": str(named.pk),
        "consent_version": 1,
        **overrides,
    }


@pytest.fixture
def submit(form, voucher, mailoutbox):
    """Submit the public form, returning the private token from the email it sends."""

    def _submit(**overrides):
        response = APIClient().post(f"{form}requests/", details(voucher, **overrides))
        assert response.status_code == 202, response.data
        return link_param(mailoutbox[-1].body, "token")

    return _submit


@pytest.fixture
def waiting(api, submit):
    """A request whose email is confirmed, waiting for the priest."""
    token = submit()
    assert api.post("/api/joining/requests/confirm/", {"token": token}).status_code == 204
    return JoinRequest.objects.get(token_hash=hash_token(token))


@pytest.fixture
def vouched(as_user, voucher, waiting):
    response = as_user(voucher).post(f"/api/joining/vouching/{waiting.pk}/vouch/")
    assert response.status_code == 204
    waiting.refresh_from_db()
    return waiting


# The whole request flow


def test_full_request_flow(api, as_user, office, voucher, form, mailoutbox, login):
    assert api.get(form).data["open"] is True
    response = api.post(f"{form}requests/", details(voucher))
    assert response.status_code == 202
    assert not Person.objects.filter(email=APPLICANT_EMAIL).exists()
    assert not User.objects.filter(email=APPLICANT_EMAIL).exists()

    token = link_param(mailoutbox[-1].body, "token")
    api.post("/api/joining/requests/confirm/", {"token": token})
    assert mailoutbox[-1].to == [voucher.email]
    assert "FAKE Applicant" not in mailoutbox[-1].body

    queue = as_user(voucher).get("/api/joining/vouching/").data
    assert [row["name_en"] for row in queue] == ["FAKE Applicant"]
    request_id = queue[0]["id"]
    as_user(voucher).post(f"/api/joining/vouching/{request_id}/vouch/")
    assert not User.objects.filter(email=APPLICANT_EMAIL).exists()

    response = as_user(office).post(f"/api/joining/requests/{request_id}/approve/")
    assert response.status_code == 200
    assert response.data["email_sent"] is True
    person = Person.objects.get(email=APPLICANT_EMAIL)
    assert person.user.status == "active"
    assert not person.user.has_usable_password()
    consent = ConsentRecord.objects.get(person=person)
    assert consent.user == person.user
    assert consent.source == "online"

    body = mailoutbox[-1].body
    data = {
        "uid": link_param(body, "uid"),
        "token": link_param(body, "token"),
        "new_password": NEW_PASSWORD,
    }
    assert mailoutbox[-1].to == [APPLICANT_EMAIL]
    assert api.post("/api/auth/password/reset/confirm/", data).status_code == 204
    token = login(APPLICANT_EMAIL, password=NEW_PASSWORD).data["token"]
    api.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    assert api.get("/api/register/me/").data["name_en"] == "FAKE Applicant"


def test_approval_removes_details_from_the_request(as_user, office, vouched):
    as_user(office).post(f"/api/joining/requests/{vouched.pk}/approve/")
    vouched.refresh_from_db()
    assert vouched.status == "approved"
    assert (vouched.name_en, vouched.email, vouched.date_of_birth) == ("", None, None)


def test_no_step_can_be_skipped(as_user, api, office, voucher, submit):
    token = submit()
    request = JoinRequest.objects.get(token_hash=hash_token(token))
    assert as_user(voucher).post(f"/api/joining/vouching/{request.pk}/vouch/").status_code == 404
    client = as_user(office)
    assert client.post(f"/api/joining/requests/{request.pk}/approve/").status_code == 404
    api.post("/api/joining/requests/confirm/", {"token": token})
    assert client.post(f"/api/joining/requests/{request.pk}/approve/").status_code == 409
    assert not Person.objects.filter(email=APPLICANT_EMAIL).exists()


def test_each_step_happens_only_once(as_user, api, office, voucher, submit):
    token = submit()
    assert api.post("/api/joining/requests/confirm/", {"token": token}).status_code == 204
    assert api.post("/api/joining/requests/confirm/", {"token": token}).status_code == 409
    request = JoinRequest.objects.get(token_hash=hash_token(token))
    client = as_user(voucher)
    assert client.post(f"/api/joining/vouching/{request.pk}/vouch/").status_code == 204
    assert client.post(f"/api/joining/vouching/{request.pk}/vouch/").status_code == 409
    client = as_user(office)
    assert client.post(f"/api/joining/requests/{request.pk}/approve/").status_code == 200
    assert client.post(f"/api/joining/requests/{request.pk}/approve/").status_code == 409
    assert Person.objects.filter(pk=JoinRequest.objects.get(pk=request.pk).person_id).count() == 1


def test_approval_fails_cleanly_if_the_email_was_taken_meanwhile(
    as_user, office, make_user, vouched
):
    make_user(email=APPLICANT_EMAIL)
    response = as_user(office).post(f"/api/joining/requests/{vouched.pk}/approve/")
    assert response.status_code == 409
    vouched.refresh_from_db()
    assert vouched.status == "vouched"
    assert vouched.name_en == "FAKE Applicant"


def test_failed_email_does_not_undo_an_approval(as_user, office, vouched):
    with mock.patch("accounts.emails.send_mail", side_effect=OSError("down")):
        response = as_user(office).post(f"/api/joining/requests/{vouched.pk}/approve/")
    assert response.status_code == 200
    assert response.data["email_sent"] is False
    assert User.objects.filter(email=APPLICANT_EMAIL).exists()


# Vouching


def test_only_the_named_person_sees_or_can_vouch(as_user, other_voucher, waiting):
    client = as_user(other_voucher)
    assert client.get("/api/joining/vouching/").data == []
    assert client.post(f"/api/joining/vouching/{waiting.pk}/vouch/").status_code == 404
    assert client.post(f"/api/joining/vouching/{waiting.pk}/decline/").status_code == 404
    waiting.refresh_from_db()
    assert waiting.status == "awaiting_vouch"


@pytest.mark.parametrize("role", ["member", "office"])
def test_other_roles_cannot_vouch(as_user, make_user, waiting, role):
    client = as_user(make_user(email="other@example.test", role=role))
    assert client.get("/api/joining/vouching/").status_code == 403
    assert client.post(f"/api/joining/vouching/{waiting.pk}/vouch/").status_code == 403


def test_someone_whose_role_changed_can_no_longer_vouch(as_user, voucher, waiting):
    voucher.role = User.Role.MEMBER
    voucher.save()
    assert as_user(voucher).post(f"/api/joining/vouching/{waiting.pk}/vouch/").status_code == 403


def test_vouching_view_shows_limited_details(as_user, voucher, waiting):
    row = as_user(voucher).get("/api/joining/vouching/").data[0]
    assert "email" not in row
    assert "address" not in row


def test_voucher_can_decline_and_details_are_removed(as_user, voucher, waiting, mailoutbox):
    response = as_user(voucher).post(f"/api/joining/vouching/{waiting.pk}/decline/")
    assert response.status_code == 204
    waiting.refresh_from_db()
    assert waiting.status == "declined"
    assert waiting.decided_by == voucher
    assert (waiting.name_en, waiting.phone, waiting.email) == ("", "", None)
    assert mailoutbox[-1].to == [APPLICANT_EMAIL]


# The public form


def test_replies_are_identical_for_new_and_used_emails(api, form, voucher, make_user, mailoutbox):
    make_user(email="taken@example.test")
    new = api.post(f"{form}requests/", details(voucher))
    used = api.post(f"{form}requests/", details(voucher, email="TAKEN@example.test"))
    assert new.status_code == used.status_code == 202
    assert new.data == used.data
    assert JoinRequest.objects.count() == 1
    assert mailoutbox[-1].to == ["taken@example.test"]
    assert "token=" not in mailoutbox[-1].body


def test_an_address_with_an_open_request_makes_no_second_one(api, form, voucher):
    api.post(f"{form}requests/", details(voucher))
    assert api.post(f"{form}requests/", details(voucher)).status_code == 202
    assert JoinRequest.objects.count() == 1


def test_replies_stay_identical_when_email_fails(api, form, voucher):
    with mock.patch("accounts.emails.send_mail", side_effect=OSError("down")):
        assert api.post(f"{form}requests/", details(voucher)).status_code == 202


def test_clergy_and_office_never_see_unconfirmed_requests(as_user, office, voucher, submit):
    submit()
    assert as_user(voucher).get("/api/joining/vouching/").data == []
    assert as_user(office).get("/api/joining/requests/").data["count"] == 0
    assert voucher.requests_to_vouch.count() == 1


def test_bad_link_reads_as_not_found(api, voucher, db):
    assert api.get("/api/joining/public/nope/").status_code == 404
    assert api.get("/api/joining/public/nope/vouchers/").status_code == 404
    response = api.post("/api/joining/public/nope/requests/", details(voucher))
    assert response.status_code == 404


def test_form_is_closed_while_paused(api, form, voucher, join_settings):
    join_settings.registrations_paused = True
    join_settings.save()
    assert api.get(form).data == {"church": "FAKE Church", "open": False, "consent": None}
    assert api.get(f"{form}vouchers/").status_code == 409
    assert api.post(f"{form}requests/", details(voucher)).status_code == 409
    assert not JoinRequest.objects.exists()


def test_form_is_closed_with_no_consent_wording(api, form, voucher, wording):
    ConsentWording.objects.filter(pk=wording.pk).update(is_current=False)
    assert api.get(form).data["open"] is False
    assert api.post(f"{form}requests/", details(voucher)).status_code == 409


@pytest.mark.parametrize(
    "bad",
    [
        {"name_ar": "", "name_en": ""},
        {"date_of_birth": "not-a-date"},
        {"email": "not-an-email"},
        {"phone": "call me"},
        {"voucher": "00000000-0000-0000-0000-000000000000"},
        {"consent_version": 99},
        {"consent_version": None},
    ],
)
def test_invalid_submissions_are_refused(api, form, voucher, bad):
    assert api.post(f"{form}requests/", details(voucher, **bad)).status_code == 400
    assert not JoinRequest.objects.exists()


def test_anyone_under_18_is_refused(api, form, voucher):
    today = timezone.localdate()
    minor = today.replace(year=today.year - 17).isoformat()
    response = api.post(f"{form}requests/", details(voucher, date_of_birth=minor))
    assert response.status_code == 400


@pytest.mark.parametrize("role", ["member", "office"])
def test_only_priests_and_servants_can_be_named(api, form, make_user, make_person, role):
    user = make_user(email="other@example.test", role=role)
    make_person(user=user)
    assert api.post(f"{form}requests/", details(user)).status_code == 400


def test_inactive_or_unconsented_vouchers_cannot_be_named(api, form, make_user, make_person):
    suspended = make_user(email="a@example.test", role="priest", status="suspended")
    make_person(user=suspended)
    no_consent = make_user(email="b@example.test", role="priest", consent=False)
    make_person(user=no_consent)
    no_record = make_user(email="c@example.test", role="priest")
    for user in (suspended, no_consent, no_record):
        assert api.post(f"{form}requests/", details(user)).status_code == 400


def test_voucher_list_holds_names_only(api, form, voucher, other_voucher, make_user, make_person):
    make_person(user=make_user(email="member2@example.test"))
    rows = api.get(f"{form}vouchers/").data
    assert sorted(row["name_en"] for row in rows) == ["FAKE Priest", "FAKE Servant"]
    assert all(set(row) == {"id", "name_ar", "name_en"} for row in rows)


def test_requests_are_limited_per_email(form, voucher):
    statuses = [
        APIClient(REMOTE_ADDR=f"10.0.0.{n}")
        .post(f"{form}requests/", details(voucher))
        .status_code
        for n in range(4)
    ]
    assert statuses == [202, 202, 202, 429]


def test_requests_are_limited_per_address(form, voucher):
    client = APIClient(REMOTE_ADDR="10.0.0.1")
    statuses = [
        client.post(f"{form}requests/", details(voucher, email=f"p{n}@example.test")).status_code
        for n in range(61)
    ]
    assert statuses[-1] == 429


# The private link


def test_only_a_hash_of_the_private_token_is_stored(submit):
    token = submit()
    request = JoinRequest.objects.get()
    assert request.token_hash == hash_token(token)
    assert token not in request.token_hash


def test_private_link_shows_only_that_request(api, submit):
    first = submit()
    submit(email="second@example.test", name_en="FAKE Second")
    response = api.get("/api/joining/requests/mine/", HTTP_X_JOIN_TOKEN=first)
    assert response.data["email"] == APPLICANT_EMAIL
    assert "voucher" not in response.data


@pytest.mark.parametrize("headers", [{}, {"HTTP_X_JOIN_TOKEN": "wrong"}])
def test_wrong_private_token_fails(api, submit, headers):
    submit()
    assert api.get("/api/joining/requests/mine/", **headers).status_code == 404


def test_wrong_confirmation_token_fails(api, submit):
    submit()
    assert api.post("/api/joining/requests/confirm/", {"token": "wrong"}).status_code == 404


def test_applicant_can_cancel_and_details_are_removed(api, submit):
    token = submit()
    assert api.post("/api/joining/requests/cancel/", {"token": token}).status_code == 204
    request = JoinRequest.objects.get()
    assert request.status == "cancelled"
    assert request.email is None
    response = api.get("/api/joining/requests/mine/", HTTP_X_JOIN_TOKEN=token)
    assert response.data["status"] == "cancelled"
    assert response.data["name_en"] == ""


def test_expired_confirmation_link_fails(api, submit):
    token = submit()
    JoinRequest.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert api.post("/api/joining/requests/confirm/", {"token": token}).status_code == 409


# The office


def test_office_sees_possible_duplicates(as_user, office, make_person, waiting):
    same_birth = make_person(name_en="FAKE Different", date_of_birth=date(1990, 5, 5))
    same_name = make_person(name_ar="متقدم تجريبي", name_en="FAKE Applicant")
    make_person(name_en="FAKE Unrelated", date_of_birth=date(1970, 1, 1))
    response = as_user(office).get(f"/api/joining/requests/{waiting.pk}/")
    found = {row["id"] for row in response.data["possible_duplicates"]}
    assert found == {str(same_birth.pk), str(same_name.pk)}


def test_office_can_decline(as_user, office, vouched):
    assert as_user(office).post(f"/api/joining/requests/{vouched.pk}/decline/").status_code == 204
    vouched.refresh_from_db()
    assert vouched.status == "declined"
    assert vouched.decided_by == office
    assert vouched.name_en == ""


def test_reassigning_moves_the_request(
    as_user, office, voucher, other_voucher, waiting, mailoutbox
):
    data = {"voucher": str(other_voucher.pk)}
    url = f"/api/joining/requests/{waiting.pk}/reassign/"
    assert as_user(office).post(url, data).status_code == 204
    assert mailoutbox[-1].to == [other_voucher.email]
    assert as_user(voucher).get("/api/joining/vouching/").data == []
    assert len(as_user(other_voucher).get("/api/joining/vouching/").data) == 1
    assert as_user(voucher).post(f"/api/joining/vouching/{waiting.pk}/vouch/").status_code == 404


def test_vouched_requests_cannot_be_reassigned(as_user, office, other_voucher, vouched):
    response = as_user(office).post(
        f"/api/joining/requests/{vouched.pk}/reassign/", {"voucher": str(other_voucher.pk)}
    )
    assert response.status_code == 409


@pytest.mark.parametrize("role", ["member", "servant", "priest"])
def test_only_office_staff_use_office_endpoints(as_user, make_user, vouched, role):
    client = as_user(make_user(email="caller@example.test", role=role))
    base = f"/api/joining/requests/{vouched.pk}"
    for method, url in [
        ("get", "/api/joining/requests/"),
        ("get", f"{base}/"),
        ("post", f"{base}/approve/"),
        ("post", f"{base}/decline/"),
        ("post", f"{base}/reassign/"),
        ("post", "/api/joining/assisted/"),
        ("post", "/api/joining/invitations/"),
        ("get", "/api/joining/settings/"),
        ("post", "/api/joining/settings/replace-link/"),
    ]:
        assert getattr(client, method)(url).status_code == 403, url


def test_signed_out_visitor_is_refused_staff_endpoints(api, vouched):
    assert api.get("/api/joining/requests/").status_code == 401
    assert api.post(f"/api/joining/requests/{vouched.pk}/approve/").status_code == 401
    assert api.post("/api/joining/settings/pause/").status_code == 401


# Assisted registration


def assisted(named, /, **overrides):
    data = details(named, **{"paper_consent_recorded": True, **overrides})
    if "email" not in overrides:
        data.pop("email")
    return data


def test_assisted_flow_creates_a_person_with_no_login(as_user, office, voucher):
    response = as_user(office).post("/api/joining/assisted/", assisted(voucher))
    assert response.status_code == 201
    request_id = response.data["id"]
    consent = ConsentRecord.objects.get(join_request_id=request_id)
    assert (consent.source, consent.recorded_by) == ("paper", office)

    assert as_user(office).post(f"/api/joining/requests/{request_id}/approve/").status_code == 409
    as_user(voucher).post(f"/api/joining/vouching/{request_id}/vouch/")
    response = as_user(office).post(f"/api/joining/requests/{request_id}/approve/")
    assert response.status_code == 200
    assert response.data["email_sent"] is None
    person = Person.objects.get(pk=response.data["person"])
    assert person.user is None
    assert ConsentRecord.objects.get(person=person).source == "paper"


def test_assisted_person_with_an_email_still_gets_no_login(as_user, office, voucher):
    data = assisted(voucher, email="relative@example.test")
    request_id = as_user(office).post("/api/joining/assisted/", data).data["id"]
    as_user(voucher).post(f"/api/joining/vouching/{request_id}/vouch/")
    as_user(office).post(f"/api/joining/requests/{request_id}/approve/")
    assert not User.objects.filter(email="relative@example.test").exists()


@pytest.mark.parametrize("value", [False, None])
def test_assisted_needs_recorded_paper_consent(as_user, office, voucher, value):
    data = assisted(voucher, paper_consent_recorded=value)
    assert as_user(office).post("/api/joining/assisted/", data).status_code == 400
    assert not JoinRequest.objects.exists()


# Invitations


@pytest.fixture
def invite(as_user, office, wording, mailoutbox):
    def _invite(email="invited@example.test"):
        response = as_user(office).post("/api/joining/invitations/", {"email": email})
        assert response.status_code == 201, response.data
        return link_param(mailoutbox[-1].body, "token")

    return _invite


def accept_data(**overrides):
    return {
        "name_en": "FAKE Invited",
        "date_of_birth": "1985-01-01",
        "consent_version": 1,
        "password": NEW_PASSWORD,
        **overrides,
    }


def test_invitation_creates_an_active_account_without_vouching(api, invite, login):
    token = invite()
    response = api.get("/api/joining/invitations/accept/", HTTP_X_JOIN_TOKEN=token)
    assert response.data["email"] == "invited@example.test"
    response = api.post(
        "/api/joining/invitations/accept/", accept_data(), HTTP_X_JOIN_TOKEN=token
    )
    assert response.status_code == 201
    person = Person.objects.get(email="invited@example.test")
    assert person.user.is_active
    assert person.user.role == "member"
    assert ConsentRecord.objects.get(user=person.user).person == person
    assert "token" in login("invited@example.test", password=NEW_PASSWORD).data


def test_invitation_accepts_blank_optional_fields_from_the_website(api, invite):
    token = invite()
    data = accept_data(
        name_ar="",
        gender="",
        phone="+20 100 123 4567",
        address="FAKE test street",
        password="e2e-Fake-Password-for-tests-9",
    )
    response = api.post("/api/joining/invitations/accept/", data, HTTP_X_JOIN_TOKEN=token)
    assert response.status_code == 201, response.data


def test_invitation_works_only_once(api, invite):
    token = invite()
    url = "/api/joining/invitations/accept/"
    assert api.post(url, accept_data(), HTTP_X_JOIN_TOKEN=token).status_code == 201
    assert api.post(url, accept_data(), HTTP_X_JOIN_TOKEN=token).status_code == 404
    assert api.get(url, HTTP_X_JOIN_TOKEN=token).status_code == 404


def test_expired_invitation_fails(api, invite):
    token = invite()
    Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    url = "/api/joining/invitations/accept/"
    assert api.post(url, accept_data(), HTTP_X_JOIN_TOKEN=token).status_code == 404


def test_invitation_token_is_stored_only_as_a_hash(invite):
    token = invite()
    assert Invitation.objects.get().token_hash == hash_token(token)


def test_invited_person_cannot_change_their_role(api, invite):
    token = invite()
    data = accept_data(role="priest", is_publisher=True, status="suspended", email="x@example.test")
    api.post("/api/joining/invitations/accept/", data, HTTP_X_JOIN_TOKEN=token)
    user = User.objects.get(email="invited@example.test")
    assert user.role == "member"
    assert user.is_publisher is False
    assert user.is_active


@pytest.mark.parametrize(
    "bad",
    [
        {"password": "short"},
        {"consent_version": 99},
        {"date_of_birth": "2020-01-01"},
        {"name_en": ""},
    ],
)
def test_invalid_acceptances_are_refused(api, invite, bad):
    token = invite()
    response = api.post(
        "/api/joining/invitations/accept/", accept_data(**bad), HTTP_X_JOIN_TOKEN=token
    )
    assert response.status_code == 400
    assert not User.objects.filter(email="invited@example.test").exists()


def test_inviting_an_email_with_an_account_is_refused(as_user, office, member, wording):
    response = as_user(office).post("/api/joining/invitations/", {"email": member.email})
    assert response.status_code == 400


def test_a_new_invitation_replaces_the_old_one(api, invite):
    first = invite()
    invite()
    assert Invitation.objects.count() == 1
    response = api.get("/api/joining/invitations/accept/", HTTP_X_JOIN_TOKEN=first)
    assert response.status_code == 404


# Consent


def test_an_account_without_consent_cannot_retrieve_church_data(
    as_user, make_user, make_person
):
    user = make_user(email="noconsent@example.test", role=User.Role.OFFICE, consent=False)
    make_person(user=user)
    client = as_user(user)
    assert client.get("/api/register/me/").status_code == 403
    assert client.get("/api/register/persons/").status_code == 403
    assert client.get("/api/joining/requests/").status_code == 403


def test_an_account_without_consent_can_still_reach_its_own_account(as_user, make_user):
    user = make_user(email="noconsent@example.test", consent=False)
    assert as_user(user).get("/api/auth/me/").status_code == 200


def test_consent_records_the_wording_version_and_source(submit, wording):
    submit()
    consent = ConsentRecord.objects.get(join_request__isnull=False)
    assert consent.wording == wording
    assert consent.source == "online"
    assert consent.join_request == JoinRequest.objects.get()


def test_an_old_wording_version_is_refused(api, form, voucher, church, wording):
    ConsentWording.objects.filter(pk=wording.pk).update(is_current=False)
    ConsentWording.objects.create(church=church, version=2, text_ar="ن", text_en="t")
    response = api.post(f"{form}requests/", details(voucher, consent_version=1))
    assert response.status_code == 400
    assert api.post(f"{form}requests/", details(voucher, consent_version=2)).status_code == 202


# Expiry


def expire():
    call_command("expire_join_requests", stdout=StringIO())


def test_unconfirmed_requests_are_deleted_after_2_days(submit):
    submit()
    expire()
    assert JoinRequest.objects.count() == 1
    JoinRequest.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    expire()
    assert not JoinRequest.objects.exists()
    assert not ConsentRecord.objects.filter(join_request__isnull=False).exists()


def test_waiting_requests_get_30_days(waiting):
    left = waiting.expires_at - timezone.now()
    assert timedelta(days=29) < left <= timedelta(days=30)


@pytest.mark.parametrize("fixture", ["waiting", "vouched"])
def test_unanswered_requests_expire_and_details_are_removed(db, request, fixture, mailoutbox):
    found = request.getfixturevalue(fixture)
    JoinRequest.objects.filter(pk=found.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
    expire()
    found.refresh_from_db()
    assert found.status == "expired"
    assert (found.name_en, found.phone, found.email, found.date_of_birth) == ("", "", None, None)
    assert mailoutbox[-1].to == [APPLICANT_EMAIL]


def test_only_due_requests_expire(as_user, office, vouched):
    expire()
    vouched.refresh_from_db()
    assert vouched.status == "vouched"


def test_decided_requests_are_left_alone(as_user, office, vouched):
    as_user(office).post(f"/api/joining/requests/{vouched.pk}/approve/")
    JoinRequest.objects.filter(pk=vouched.pk).update(expires_at=timezone.now() - timedelta(days=1))
    expire()
    vouched.refresh_from_db()
    assert vouched.status == "approved"


def test_an_expired_request_cannot_be_vouched_or_approved_before_cleanup(
    as_user, office, voucher, waiting
):
    JoinRequest.objects.filter(pk=waiting.pk).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    assert as_user(voucher).get("/api/joining/vouching/").data == []
    assert as_user(voucher).post(f"/api/joining/vouching/{waiting.pk}/vouch/").status_code == 409


def test_old_invitations_are_removed(invite):
    invite()
    Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    expire()
    assert not Invitation.objects.exists()


# The link and the pause switch


def test_old_link_stops_working_once_replaced(api, as_user, office, form, join_settings, voucher):
    response = as_user(office).post("/api/joining/settings/replace-link/")
    assert response.status_code == 200
    new_link = response.data["link_token"]
    assert new_link != join_settings.link_token
    assert api.get(form).status_code == 404
    assert api.get(f"/api/joining/public/{new_link}/").status_code == 200


def test_settings_show_the_link_to_office_staff(as_user, office, join_settings):
    response = as_user(office).get("/api/joining/settings/")
    assert response.data["link_token"] == join_settings.link_token


@pytest.mark.parametrize("role", ["office", "priest"])
def test_office_and_priests_can_pause_and_resume(as_user, make_user, join_settings, role):
    client = as_user(make_user(email="caller@example.test", role=role))
    assert client.post("/api/joining/settings/pause/").data["registrations_paused"] is True
    join_settings.refresh_from_db()
    assert join_settings.registrations_paused is True
    assert client.post("/api/joining/settings/resume/").data["registrations_paused"] is False


@pytest.mark.parametrize("role", ["member", "servant"])
def test_others_cannot_pause(as_user, make_user, join_settings, role):
    client = as_user(make_user(email="caller@example.test", role=role))
    assert client.post("/api/joining/settings/pause/").status_code == 403
    join_settings.refresh_from_db()
    assert join_settings.registrations_paused is False


def test_pausing_blocks_new_requests_but_not_reviews_in_progress(
    as_user, api, office, voucher, submit, join_settings
):
    token = submit()
    join_settings.registrations_paused = True
    join_settings.save()
    assert api.post("/api/joining/requests/confirm/", {"token": token}).status_code == 204
    request = JoinRequest.objects.get()
    assert as_user(voucher).post(f"/api/joining/vouching/{request.pk}/vouch/").status_code == 204
    assert as_user(office).post(f"/api/joining/requests/{request.pk}/approve/").status_code == 200


# Keeping churches apart


@pytest.fixture
def stranger_office(make_user, other_church):
    fake_wording(other_church)
    return make_user(email="stranger@example.test", role=User.Role.OFFICE, church=other_church)


def test_another_churchs_requests_read_as_not_found(as_user, stranger_office, vouched):
    client = as_user(stranger_office)
    assert client.get("/api/joining/requests/").data["count"] == 0
    base = f"/api/joining/requests/{vouched.pk}"
    assert client.get(f"{base}/").status_code == 404
    assert client.post(f"{base}/approve/").status_code == 404
    assert client.post(f"{base}/decline/").status_code == 404


def test_settings_stay_inside_your_church(as_user, stranger_office, join_settings):
    client = as_user(stranger_office)
    assert client.get("/api/joining/settings/").data["link_token"] != join_settings.link_token
    client.post("/api/joining/settings/pause/")
    join_settings.refresh_from_db()
    assert join_settings.registrations_paused is False


def test_a_churchs_link_lists_and_accepts_only_its_own_vouchers(
    api, form, voucher, make_user, make_person, other_church
):
    fake_wording(other_church)
    stranger = make_user(email="sp@example.test", role="priest", church=other_church)
    make_person(name_en="FAKE Stranger", user=stranger, church=other_church)
    names = [row["name_en"] for row in api.get(f"{form}vouchers/").data]
    assert names == ["FAKE Priest"]
    assert api.post(f"{form}requests/", details(stranger)).status_code == 400


def test_office_cannot_reassign_to_another_churchs_priest(
    as_user, office, make_user, make_person, other_church, waiting
):
    fake_wording(other_church)
    stranger = make_user(email="sp@example.test", role="priest", church=other_church)
    make_person(user=stranger, church=other_church)
    response = as_user(office).post(
        f"/api/joining/requests/{waiting.pk}/reassign/", {"voucher": str(stranger.pk)}
    )
    assert response.status_code == 400


# Audit and privacy


def test_each_step_is_logged_with_no_applicant_details_or_tokens(
    api, as_user, office, voucher, form, mailoutbox, join_settings
):
    api.post(f"{form}requests/", details(voucher))
    token = link_param(mailoutbox[-1].body, "token")
    api.post("/api/joining/requests/confirm/", {"token": token})
    request = JoinRequest.objects.get()
    client = as_user(voucher)
    client.get("/api/joining/vouching/")
    client.post(f"/api/joining/vouching/{request.pk}/vouch/")
    client = as_user(office)
    client.get("/api/joining/requests/")
    client.get(f"/api/joining/requests/{request.pk}/")
    client.post(f"/api/joining/requests/{request.pk}/approve/")
    client.post("/api/joining/settings/pause/")
    client.post("/api/joining/settings/resume/")
    client.post("/api/joining/settings/replace-link/")

    actions = set(AuditEvent.objects.values_list("action", flat=True))
    assert actions >= {
        "join.requested",
        "join.email_confirmed",
        "join.vouching_listed",
        "join.vouched",
        "join.listed",
        "join.viewed",
        "join.approved",
        "join.paused",
        "join.resumed",
        "join.link_replaced",
    }
    stored = json.dumps(
        [[e.action, e.changed_fields, e.detail] for e in AuditEvent.objects.all()],
        ensure_ascii=False,
    )
    for secret in (
        APPLICANT_EMAIL,
        "FAKE Applicant",
        "متقدم تجريبي",
        "+20 100 111 2222",
        "FAKE street",
        token,
        join_settings.link_token,
    ):
        assert secret not in stored


def test_private_tokens_are_not_put_in_urls():
    """They travel in the body or a header, so they stay out of web server logs."""
    routes = str(get_resolver("joining.urls").url_patterns)
    assert "token" not in routes


# Commands


def write_wording(tmp_path, arabic="نص", english="Text"):
    ar_file, en_file = tmp_path / "ar.txt", tmp_path / "en.txt"
    ar_file.write_text(arabic, encoding="utf-8")
    en_file.write_text(english, encoding="utf-8")
    return str(ar_file), str(en_file)


def test_set_consent_wording_adds_a_new_current_version(church, wording, tmp_path):
    files = write_wording(tmp_path)
    call_command("set_consent_wording", church.name, *files, stdout=StringIO())
    current = ConsentWording.objects.get(church=church, is_current=True)
    assert current.version == 2
    assert current.text_en == "Text"
    assert AuditEvent.objects.filter(action="consent.wording_set").count() == 1


def test_set_consent_wording_refuses_empty_files(church, tmp_path):
    files = write_wording(tmp_path, arabic="  ")
    with pytest.raises(CommandError):
        call_command("set_consent_wording", church.name, *files, stdout=StringIO())
    assert not ConsentWording.objects.exists()


def test_bootstrap_invites_the_first_office_user(db, api, mailoutbox, tmp_path):
    call_command("bootstrap_church", "FAKE New Church", "First@example.test", stdout=StringIO())
    church = Church.objects.get(name="FAKE New Church")
    invitation = Invitation.objects.get(church=church)
    assert invitation.email == "first@example.test"
    assert invitation.role == "office"
    token = link_param(mailoutbox[-1].body, "token")

    files = write_wording(tmp_path)
    call_command("set_consent_wording", church.name, *files, stdout=StringIO())
    response = api.post(
        "/api/joining/invitations/accept/", accept_data(), HTTP_X_JOIN_TOKEN=token
    )
    assert response.status_code == 201
    user = User.objects.get(email="first@example.test")
    assert user.role == "office"
    assert user.church == church


def test_bootstrap_refuses_an_existing_church_or_email(church, member):
    with pytest.raises(CommandError):
        call_command("bootstrap_church", church.name, "new@example.test", stdout=StringIO())
    with pytest.raises(CommandError):
        call_command("bootstrap_church", "FAKE Another", member.email, stdout=StringIO())
    assert not Church.objects.filter(name="FAKE Another").exists()
