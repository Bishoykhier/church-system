import logging
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from knox.models import AuthToken
from rest_framework.test import APIClient

from accounts.models import LoginChallenge
from tests.conftest import PASSWORD

User = get_user_model()


def verify(api, challenge, code):
    return api.post("/api/auth/login/verify/", {"challenge": challenge, "code": code})


def wrong_code(code):
    return "000000" if code != "000000" else "111111"


# Signing in


def test_member_signs_in_with_email_and_gets_a_token(api, login, member):
    response = login("MEMBER@example.test")
    assert response.status_code == 200
    assert response.data["user"]["email"] == member.email
    api.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
    assert api.get("/api/auth/me/").data["id"] == str(member.pk)


def test_account_signs_in_with_username(login, make_user, church):
    make_user(email=None, username="fake.child")
    assert login("FAKE.child").status_code == 200


def test_email_lookalike_cannot_use_a_username_login(login, make_user):
    make_user(email=None, username="someone")
    assert login("someone@example.test").status_code == 400


@pytest.mark.parametrize(
    "status", [User.Status.PENDING, User.Status.SUSPENDED, User.Status.CLOSED]
)
def test_every_sign_in_failure_gives_an_identical_response(login, make_user, status):
    make_user(email="blocked@example.test", status=status)
    make_user(email="active@example.test")
    blocked = login("blocked@example.test")
    wrong_password = login("active@example.test", password="wrong-password-value")
    unknown = login("nobody@example.test")
    assert blocked.status_code == wrong_password.status_code == unknown.status_code == 400
    assert blocked.data == wrong_password.data == unknown.data


def test_password_is_hashed_with_argon2(member):
    assert member.password.startswith("argon2")


# Email codes


@pytest.mark.parametrize("role", [User.Role.SERVANT, User.Role.OFFICE, User.Role.PRIEST])
def test_privileged_role_gets_no_access_until_the_code_is_verified(
    api, login, make_user, code_from_email, role
):
    user = make_user(email="staff@example.test", role=role)
    response = login(user.email)
    assert response.status_code == 200
    assert response.data["code_required"] is True
    assert "token" not in response.data
    assert not AuthToken.objects.filter(user=user).exists()

    verified = verify(api, response.data["challenge"], code_from_email())
    assert verified.status_code == 200
    assert "token" in verified.data


def test_member_needs_no_code(login, member, mailoutbox):
    assert "token" in login(member.email).data
    assert mailoutbox == []


def test_wrong_password_sends_no_code(login, priest, mailoutbox):
    login(priest.email, password="wrong-password-value")
    assert mailoutbox == []


def test_plain_code_is_never_stored(login, priest, code_from_email):
    login(priest.email)
    code = code_from_email()
    challenge = LoginChallenge.objects.get(user=priest)
    assert code not in challenge.code_hash


def test_code_works_only_once(api, login, priest, code_from_email):
    challenge = login(priest.email).data["challenge"]
    code = code_from_email()
    assert verify(api, challenge, code).status_code == 200
    assert verify(api, challenge, code).status_code == 400


def test_expired_code_fails(api, login, priest, code_from_email):
    challenge = login(priest.email).data["challenge"]
    LoginChallenge.objects.filter(pk=challenge).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    assert verify(api, challenge, code_from_email()).status_code == 400


def test_sixth_attempt_fails_even_with_the_right_code(api, login, priest, code_from_email):
    challenge = login(priest.email).data["challenge"]
    code = code_from_email()
    for _ in range(5):
        assert verify(api, challenge, wrong_code(code)).status_code == 400
    assert verify(api, challenge, code).status_code == 400
    assert not AuthToken.objects.filter(user=priest).exists()


def test_new_code_replaces_the_old_one(api, login, priest, code_from_email):
    first = login(priest.email).data["challenge"]
    first_code = code_from_email()
    login(priest.email)
    assert verify(api, first, first_code).status_code == 400
    assert LoginChallenge.objects.filter(user=priest).count() == 1


def test_code_fails_if_the_account_is_suspended_meanwhile(api, login, priest, code_from_email):
    challenge = login(priest.email).data["challenge"]
    priest.status = User.Status.SUSPENDED
    priest.save()
    assert verify(api, challenge, code_from_email()).status_code == 400


def test_privileged_account_without_email_cannot_sign_in(login, make_user):
    make_user(email=None, username="fake.servant", role=User.Role.SERVANT)
    assert login("fake.servant").status_code == 400


def test_superuser_needs_a_code_too(login, church, code_from_email):
    user = User.objects.create_superuser(church, "root@example.test", PASSWORD)
    assert login(user.email).data["code_required"] is True


# Sessions and tokens


def test_logout_ends_the_token(api, login, member):
    token = login(member.email).data["token"]
    api.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    assert api.post("/api/auth/logout/").status_code == 204
    assert api.get("/api/auth/me/").status_code == 401


def test_only_token_hashes_are_stored(login, member):
    token = login(member.email).data["token"]
    stored = AuthToken.objects.get(user=member)
    assert stored.digest != token
    assert token not in stored.digest


def test_token_expiry_depends_on_the_role(api, login, member, priest, code_from_email):
    login(member.email)
    verify(api, login(priest.email).data["challenge"], code_from_email())
    member_left = AuthToken.objects.get(user=member).expiry - timezone.now()
    priest_left = AuthToken.objects.get(user=priest).expiry - timezone.now()
    assert timedelta(days=29) < member_left <= timedelta(days=30)
    assert timedelta(hours=23) < priest_left <= timedelta(hours=24)


def test_expired_token_stops_working(api, login, member):
    token = login(member.email).data["token"]
    AuthToken.objects.filter(user=member).update(expiry=timezone.now() - timedelta(seconds=1))
    api.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    assert api.get("/api/auth/me/").status_code == 401


@pytest.mark.parametrize("status", [User.Status.SUSPENDED, User.Status.CLOSED])
def test_blocking_an_account_cuts_a_token_on_the_next_request(api, login, member, status):
    token = login(member.email).data["token"]
    api.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    assert api.get("/api/auth/me/").status_code == 200
    member.status = status
    member.save()
    assert api.get("/api/auth/me/").status_code == 401


def test_suspending_an_account_cuts_a_website_session_on_the_next_request(api, login, member):
    assert login(member.email, client="web").status_code == 200
    assert api.get("/api/auth/me/").status_code == 200
    member.status = User.Status.SUSPENDED
    member.save()
    assert api.get("/api/auth/me/").status_code in (401, 403)


def test_closing_an_account_deletes_its_tokens_and_codes(login, member, priest):
    login(member.email)
    login(priest.email)
    member.close()
    priest.close()
    assert not AuthToken.objects.filter(user=member).exists()
    assert not LoginChallenge.objects.filter(user=priest).exists()


def test_website_session_expiry_depends_on_the_role(api, login, member):
    login(member.email, client="web")
    assert api.session.get_expiry_age() == int(timedelta(days=30).total_seconds())


def test_website_gets_a_session_and_no_token(api, login, member):
    response = login(member.email, client="web")
    assert "token" not in response.data
    assert not AuthToken.objects.filter(user=member).exists()
    assert api.get("/api/auth/me/").status_code == 200


# Website CSRF protection


def csrf_client():
    return APIClient(enforce_csrf_checks=True)


def csrf_header(http):
    http.get("/api/auth/csrf/")
    return {"HTTP_X_CSRFTOKEN": http.cookies["csrftoken"].value}


def test_website_sign_in_fails_without_csrf(member):
    http = csrf_client()
    data = {"identifier": member.email, "password": PASSWORD, "client": "web"}
    assert http.post("/api/auth/login/", data).status_code == 403


def test_website_sign_in_works_with_csrf(member):
    http = csrf_client()
    data = {"identifier": member.email, "password": PASSWORD, "client": "web"}
    assert http.post("/api/auth/login/", data, **csrf_header(http)).status_code == 200


def test_app_sign_in_needs_no_csrf(member):
    http = csrf_client()
    data = {"identifier": member.email, "password": PASSWORD, "client": "mobile"}
    assert http.post("/api/auth/login/", data).status_code == 200


def test_website_code_check_fails_without_csrf(priest, code_from_email):
    http = csrf_client()
    data = {"identifier": priest.email, "password": PASSWORD, "client": "web"}
    challenge = http.post("/api/auth/login/", data, **csrf_header(http)).data["challenge"]
    response = csrf_client().post(
        "/api/auth/login/verify/", {"challenge": challenge, "code": code_from_email()}
    )
    assert response.status_code == 403


def test_website_logout_fails_without_csrf(member):
    http = csrf_client()
    data = {"identifier": member.email, "password": PASSWORD, "client": "web"}
    http.post("/api/auth/login/", data, **csrf_header(http))
    assert http.post("/api/auth/logout/").status_code == 403
    assert http.get("/api/auth/me/").status_code == 200


# Own details only


def test_me_requires_sign_in(api, db):
    assert api.get("/api/auth/me/").status_code == 401


def test_me_shows_only_your_own_account_and_no_secrets(api, login, member, priest):
    token = login(member.email).data["token"]
    api.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    response = api.get(f"/api/auth/me/?user={priest.pk}&id={priest.pk}")
    assert response.data["id"] == str(member.pk)
    assert "password" not in response.data


# Rate limits


def test_repeated_failures_block_the_account_from_any_address(login, member):
    for number in range(10):
        http = APIClient(REMOTE_ADDR=f"10.0.0.{number}")
        assert login(member.email, password="wrong-password-value", http=http).status_code == 400
    assert login(member.email, http=APIClient(REMOTE_ADDR="10.0.1.1")).status_code == 429


def test_unknown_accounts_are_limited_the_same_way(login, db):
    for number in range(10):
        http = APIClient(REMOTE_ADDR=f"10.0.0.{number}")
        assert login("nobody@example.test", http=http).status_code == 400
    assert login("nobody@example.test", http=APIClient(REMOTE_ADDR="10.0.1.1")).status_code == 429


def test_repeated_requests_block_the_address_across_accounts(login, db):
    http = APIClient(REMOTE_ADDR="10.0.0.9")
    for number in range(60):
        assert login(f"person{number}@example.test", http=http).status_code == 400
    assert login("another@example.test", http=http).status_code == 429


def test_code_guesses_are_limited_by_address(api, login, priest):
    challenge = login(priest.email).data["challenge"]
    statuses = [verify(api, challenge, "123456").status_code for _ in range(61)]
    assert statuses[-1] == 429


# Logs


def test_logs_never_contain_passwords_codes_or_tokens(
    api, login, member, priest, code_from_email, caplog
):
    with caplog.at_level(logging.INFO, logger="church.security"):
        token = login(member.email).data["token"]
        login(member.email, password="wrong-password-value")
        challenge = login(priest.email).data["challenge"]
        code = code_from_email()
        verify(api, challenge, wrong_code(code))
        verify(api, challenge, code)

    assert caplog.records
    for secret in (PASSWORD, "wrong-password-value", code, token, member.email, priest.email):
        assert secret not in caplog.text


# Language


def test_sign_in_errors_come_in_both_languages(api, church, db):
    data = {"identifier": "nobody@example.test", "password": "wrong", "client": "mobile"}
    arabic = api.post("/api/auth/login/", data, HTTP_ACCEPT_LANGUAGE="ar").data["detail"]
    english = api.post("/api/auth/login/", data, HTTP_ACCEPT_LANGUAGE="en").data["detail"]
    assert english == "The sign-in details are not correct."
    assert arabic == "بيانات تسجيل الدخول غير صحيحة."


def test_email_uses_the_churchs_language(login, make_user, church, mailoutbox):
    church.default_language = "ar"
    church.save()
    login(make_user(email="p@example.test", role=User.Role.PRIEST).email)
    assert "رمز" in mailoutbox[-1].body
