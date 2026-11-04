import os
import smtplib
import subprocess
import sys
from pathlib import Path
from unittest import mock

from knox.models import AuthToken
from rest_framework.test import APIClient

from tests.conftest import PASSWORD

SERVICE_DOWN = smtplib.SMTPException("service down")


def test_reset_looks_the_same_for_a_known_address_when_email_is_down(api, member):
    with mock.patch("accounts.emails.send_mail", side_effect=SERVICE_DOWN):
        known = api.post("/api/auth/password/reset/", {"email": member.email})
    unknown = api.post("/api/auth/password/reset/", {"email": "nobody@example.test"})
    assert known.status_code == unknown.status_code == 200
    assert known.data == unknown.data


def test_email_change_looks_the_same_when_email_is_down(login, member):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {login(member.email).data['token']}")
    data = {"password": PASSWORD, "new_email": "free@example.test"}
    with mock.patch("accounts.emails.send_mail", side_effect=SERVICE_DOWN):
        down = client.post("/api/auth/email/change/", data)
    assert down.status_code == 200
    assert down.data == client.post("/api/auth/email/change/", data).data


def test_code_failure_gives_a_clear_error_and_no_access(login, priest):
    with mock.patch("accounts.emails.send_mail", side_effect=OSError("unreachable")):
        response = login(priest.email)
    assert response.status_code == 503
    assert "token" not in response.data
    assert not AuthToken.objects.filter(user=priest).exists()


def test_manage_py_prints_arabic_on_a_console_that_cannot_encode_it():
    """Windows consoles default to an encoding like this, which crashed development emails."""
    backend = Path(__file__).resolve().parent.parent
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    result = subprocess.run(
        [sys.executable, "manage.py", "shell", "-c", "print('\\u0631\\u0645\\u0632')"],
        cwd=backend,
        env=env,
        capture_output=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "رمز".encode() in result.stdout
