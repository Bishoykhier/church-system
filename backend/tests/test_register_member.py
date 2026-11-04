from datetime import date, timedelta

import pytest
from django.utils import timezone

from register.models import ChangeRequest, Family, SacramentRecord
from tests.conftest import PASSWORD, link_param

CONTACT_FIELDS = {"id", "name_ar", "name_en", "phone", "email", "address"}


@pytest.fixture
def me(member, make_person):
    return make_person(user=member, phone="+20 100 111 2222", address="FAKE street")


def sacrament(person, kind="baptism", **fields):
    return SacramentRecord.objects.create(
        church=person.church,
        person=person,
        kind=kind,
        date=date(2000, 1, 1),
        place="FAKE church",
        **fields,
    )


# Own record


def test_member_sees_their_own_record(as_user, member, me):
    response = as_user(member).get("/api/register/me/")
    assert response.status_code == 200
    assert response.data["id"] == str(me.pk)


def test_signed_out_visitor_gets_nothing(api, me):
    assert api.get("/api/register/me/").status_code == 401


def test_account_with_no_record_gets_not_found(as_user, member):
    assert as_user(member).get("/api/register/me/").status_code == 404


def test_member_can_edit_phone_and_address(as_user, member, me):
    data = {"phone": "+20 100 333 4444", "address": "FAKE new street"}
    assert as_user(member).patch("/api/register/me/", data).status_code == 200
    me.refresh_from_db()
    assert me.phone == data["phone"]
    assert me.address == data["address"]


def test_member_cannot_set_other_fields(as_user, member, me):
    family = Family.objects.create(church=me.church, name="FAKE")
    data = {
        "name_en": "Changed",
        "date_of_birth": "1950-01-01",
        "family": str(family.pk),
        "status": "left",
        "email": "changed@example.test",
    }
    as_user(member).patch("/api/register/me/", data)
    original_dob = me.date_of_birth
    me.refresh_from_db()
    assert me.name_en == "FAKE Person"
    assert me.date_of_birth == original_dob
    assert me.family is None
    assert me.status == "active"
    assert me.email is None


def test_bad_phone_is_refused(as_user, member, me):
    assert as_user(member).patch("/api/register/me/", {"phone": "call me"}).status_code == 400


def test_member_cannot_reach_someone_elses_record(as_user, member, me, make_person):
    other = make_person()
    client = as_user(member)
    assert client.get(f"/api/register/persons/{other.pk}/").status_code == 403
    response = client.patch(f"/api/register/persons/{other.pk}/", {"phone": "123456"})
    assert response.status_code == 403


# Family


def test_family_view_shows_only_names_and_contact_details(as_user, member, me, make_person):
    family = Family.objects.create(church=me.church)
    me.family = family
    me.save()
    relative = make_person(name_en="FAKE Relative", family=family, phone="+20 100 555 6666")
    sacrament(relative)

    response = as_user(member).get("/api/register/me/family/")
    assert response.status_code == 200
    assert [row["id"] for row in response.data] == [str(relative.pk)]
    assert set(response.data[0]) == CONTACT_FIELDS


def test_person_with_no_family_sees_nobody(as_user, member, me, make_person):
    make_person()
    assert as_user(member).get("/api/register/me/family/").data == []


def test_family_view_leaves_out_other_families_and_people_who_left(
    as_user, member, me, make_person
):
    family = Family.objects.create(church=me.church)
    me.family = family
    me.save()
    make_person(family=Family.objects.create(church=me.church))
    make_person(family=family, status="left")
    assert as_user(member).get("/api/register/me/family/").data == []


# Sacraments


def test_member_sees_only_their_own_sacraments(as_user, member, me, make_person):
    mine = sacrament(me)
    sacrament(make_person())
    response = as_user(member).get("/api/register/me/sacraments/")
    assert [row["id"] for row in response.data] == [str(mine.pk)]


def test_both_spouses_see_a_shared_marriage_and_other_relatives_do_not(
    as_user, make_user, me, member, make_person
):
    family = Family.objects.create(church=me.church)
    me.family = family
    me.save()
    spouse_user = make_user(email="spouse@example.test")
    spouse = make_person(name_en="FAKE Spouse", user=spouse_user, family=family)
    relative_user = make_user(email="relative@example.test")
    make_person(user=relative_user, family=family)
    marriage = sacrament(me, kind="marriage", spouse=spouse)

    for user, other_name in ((member, "FAKE Spouse"), (spouse_user, None)):
        rows = as_user(user).get("/api/register/me/sacraments/").data
        assert [row["id"] for row in rows] == [str(marriage.pk)]
        if other_name:
            assert rows[0]["spouse_name"] == other_name
    assert as_user(relative_user).get("/api/register/me/sacraments/").data == []


# Change requests


def proposal(**overrides):
    return {"kind": "baptism", "date": "2001-02-03", "place": "FAKE other church", **overrides}


def test_change_request_changes_nothing_until_approved(as_user, member, me):
    record = sacrament(me)
    response = as_user(member).post(
        "/api/register/me/change-requests/", proposal(sacrament=str(record.pk))
    )
    assert response.status_code == 201
    assert response.data["status"] == "pending"
    record.refresh_from_db()
    assert record.date == date(2000, 1, 1)


def test_member_can_propose_a_new_record(as_user, member, me):
    response = as_user(member).post("/api/register/me/change-requests/", proposal())
    assert response.status_code == 201
    assert not SacramentRecord.objects.filter(person=me).exists()


def test_member_cannot_request_a_change_to_someone_elses_record(
    as_user, member, me, make_person
):
    other = sacrament(make_person())
    response = as_user(member).post(
        "/api/register/me/change-requests/", proposal(sacrament=str(other.pk))
    )
    assert response.status_code == 400
    assert not ChangeRequest.objects.exists()


@pytest.mark.parametrize(
    "bad",
    [
        {"kind": "promotion"},
        {"date": "not-a-date"},
        {"place": ""},
        {"kind": "baptism", "spouse_name": "FAKE Name"},
    ],
)
def test_invalid_proposals_are_refused(as_user, member, me, bad):
    response = as_user(member).post("/api/register/me/change-requests/", proposal(**bad))
    assert response.status_code == 400


def test_future_date_is_refused(as_user, member, me):
    tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
    response = as_user(member).post("/api/register/me/change-requests/", proposal(date=tomorrow))
    assert response.status_code == 400


def test_request_cannot_change_a_records_kind(as_user, member, me):
    record = sacrament(me)
    response = as_user(member).post(
        "/api/register/me/change-requests/",
        proposal(kind="chrismation", sacrament=str(record.pk)),
    )
    assert response.status_code == 400


def test_members_see_only_their_own_requests(as_user, member, make_user, me, make_person):
    other_user = make_user(email="other@example.test")
    make_person(user=other_user)
    as_user(other_user).post("/api/register/me/change-requests/", proposal())
    assert as_user(member).get("/api/register/me/change-requests/").data == []


# The email stays in step with the login


def test_confirming_an_email_change_updates_the_persons_email(
    api, login, member, me, mailoutbox
):
    token = login(member.email).data["token"]
    api.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    data = {"password": PASSWORD, "new_email": "new@example.test"}
    api.post("/api/auth/email/change/", data)
    link_token = link_param(mailoutbox[-1].body, "token")
    me.email = member.email
    me.save()

    api.post("/api/auth/email/change/confirm/", {"token": link_token})
    me.refresh_from_db()
    assert me.email == "new@example.test"
