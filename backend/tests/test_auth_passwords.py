import pytest
from django.contrib.auth import get_user_model
from django.core import signing
from rest_framework.test import APIClient

from accounts import services
from tests.conftest import PASSWORD, link_param

User = get_user_model()
NEW_PASSWORD = "a-different-Fake-Password-2"


def signed_in(login, user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {login(user.email).data['token']}")
    return client


# Changing a password


def test_password_change_needs_the_current_password(login, member):
    client = signed_in(login, member)
    data = {"current_password": "wrong-password-value", "new_password": NEW_PASSWORD}
    assert client.post("/api/auth/password/change/", data).status_code == 400
    member.refresh_from_db()
    assert member.check_password(PASSWORD)


def test_short_password_is_refused(login, member):
    client = signed_in(login, member)
    data = {"current_password": PASSWORD, "new_password": "Short-1"}
    assert client.post("/api/auth/password/change/", data).status_code == 400


def test_password_change_ends_other_tokens_but_keeps_this_one(login, member):
    this_device = signed_in(login, member)
    other_device = signed_in(login, member)
    data = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert this_device.post("/api/auth/password/change/", data).status_code == 204
    assert this_device.get("/api/auth/me/").status_code == 200
    assert other_device.get("/api/auth/me/").status_code == 401


def test_password_change_ends_other_website_sessions_but_keeps_this_one(login, member):
    this_browser, other_browser = APIClient(), APIClient()
    login(member.email, client="web", http=this_browser)
    login(member.email, client="web", http=other_browser)
    data = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert this_browser.post("/api/auth/password/change/", data).status_code == 204
    assert this_browser.get("/api/auth/me/").status_code == 200
    assert other_browser.get("/api/auth/me/").status_code in (401, 403)


def test_password_guesses_inside_a_session_are_limited(login, member):
    client = signed_in(login, member)
    data = {"current_password": "wrong-password-value", "new_password": NEW_PASSWORD}
    statuses = [client.post("/api/auth/password/change/", data).status_code for _ in range(11)]
    assert statuses[-1] == 429


# Resetting a password


def request_reset(api, email):
    return api.post("/api/auth/password/reset/", {"email": email})


def reset_params(mailoutbox):
    body = mailoutbox[-1].body
    return link_param(body, "uid"), link_param(body, "token")


def test_reset_response_matches_for_known_and_unknown_emails(api, member, mailoutbox):
    known = request_reset(api, member.email)
    unknown = request_reset(api, "nobody@example.test")
    assert known.status_code == unknown.status_code == 200
    assert known.data == unknown.data
    assert len(mailoutbox) == 1


def test_blocked_account_gets_no_reset_email(api, make_user, mailoutbox):
    make_user(email="blocked@example.test", status=User.Status.SUSPENDED)
    assert request_reset(api, "blocked@example.test").status_code == 200
    assert mailoutbox == []


def test_reset_link_changes_the_password_and_works_once(api, member, login, mailoutbox):
    request_reset(api, member.email)
    uid, token = reset_params(mailoutbox)
    data = {"uid": uid, "token": token, "new_password": NEW_PASSWORD}
    assert api.post("/api/auth/password/reset/confirm/", data).status_code == 204
    assert login(member.email, password=NEW_PASSWORD).status_code == 200

    data["new_password"] = "yet-another-Fake-Password-3"
    assert api.post("/api/auth/password/reset/confirm/", data).status_code == 400


def test_reset_ends_existing_tokens(api, member, login, mailoutbox):
    device = signed_in(login, member)
    request_reset(api, member.email)
    uid, token = reset_params(mailoutbox)
    data = {"uid": uid, "token": token, "new_password": NEW_PASSWORD}
    api.post("/api/auth/password/reset/confirm/", data)
    assert device.get("/api/auth/me/").status_code == 401


def test_expired_reset_link_fails(api, member, mailoutbox, settings):
    request_reset(api, member.email)
    uid, token = reset_params(mailoutbox)
    settings.PASSWORD_RESET_TIMEOUT = -1
    data = {"uid": uid, "token": token, "new_password": NEW_PASSWORD}
    assert api.post("/api/auth/password/reset/confirm/", data).status_code == 400


@pytest.mark.parametrize("uid", ["not-base64!", "bm90LWEtdXVpZA"])
def test_broken_reset_link_fails_cleanly(api, db, uid):
    data = {"uid": uid, "token": "x-y", "new_password": NEW_PASSWORD}
    assert api.post("/api/auth/password/reset/confirm/", data).status_code == 400


def test_reset_requests_are_limited_per_account(member):
    statuses = [
        request_reset(APIClient(REMOTE_ADDR=f"10.0.0.{n}"), member.email).status_code
        for n in range(6)
    ]
    assert statuses[-1] == 429


# Changing an email address


def request_change(client, password=PASSWORD, new_email="new@example.test"):
    return client.post("/api/auth/email/change/", {"password": password, "new_email": new_email})


def test_email_change_needs_the_password(login, member, mailoutbox):
    client = signed_in(login, member)
    assert request_change(client, password="wrong-password-value").status_code == 400
    assert mailoutbox == []


def test_unconfirmed_email_change_does_not_alter_the_login(login, member, mailoutbox):
    old_email = member.email
    assert request_change(signed_in(login, member)).status_code == 200
    assert mailoutbox[-1].to == ["new@example.test"]
    member.refresh_from_db()
    assert member.email == old_email
    assert login(old_email).status_code == 200


def test_confirmed_change_moves_the_login_and_notifies_the_old_address(
    api, login, member, mailoutbox
):
    old_email = member.email
    request_change(signed_in(login, member))
    token = link_param(mailoutbox[-1].body, "token")

    assert api.post("/api/auth/email/change/confirm/", {"token": token}).status_code == 204
    member.refresh_from_db()
    assert member.email == "new@example.test"
    assert mailoutbox[-1].to == [old_email]
    assert login("new@example.test").status_code == 200
    assert login(old_email).status_code == 400


def test_confirmation_link_works_only_once(api, login, member, mailoutbox):
    request_change(signed_in(login, member))
    token = link_param(mailoutbox[-1].body, "token")
    assert api.post("/api/auth/email/change/confirm/", {"token": token}).status_code == 204
    assert api.post("/api/auth/email/change/confirm/", {"token": token}).status_code == 400


def test_expired_confirmation_link_fails(api, member, monkeypatch):
    token = services.make_email_change_token(member, "new@example.test")
    monkeypatch.setattr(services, "EMAIL_CHANGE_MAX_AGE", -1)
    assert api.post("/api/auth/email/change/confirm/", {"token": token}).status_code == 400


def test_tampered_confirmation_link_fails(api, member):
    token = services.make_email_change_token(member, "new@example.test")
    tampered = signing.dumps({"user": str(member.pk), "old": member.email, "new": "x@example.test"})
    assert api.post("/api/auth/email/change/confirm/", {"token": tampered}).status_code == 400
    assert api.post("/api/auth/email/change/confirm/", {"token": token + "x"}).status_code == 400


def test_taken_email_gets_the_same_response_and_no_link(login, member, make_user, mailoutbox):
    make_user(email="taken@example.test")
    client = signed_in(login, member)
    taken = request_change(client, new_email="TAKEN@example.test")
    free = request_change(client, new_email="free@example.test")
    assert taken.status_code == free.status_code == 200
    assert taken.data == free.data
    assert [message.to for message in mailoutbox] == [["free@example.test"]]


def test_link_fails_if_the_new_email_was_taken_meanwhile(api, login, member, make_user, mailoutbox):
    request_change(signed_in(login, member))
    token = link_param(mailoutbox[-1].body, "token")
    make_user(email="new@example.test")
    assert api.post("/api/auth/email/change/confirm/", {"token": token}).status_code == 400
