from unittest import mock

import pytest
from django.db import DatabaseError


@pytest.mark.django_db
def test_health_reports_ok_and_only_status_and_message(client):
    response = client.get("/api/health/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert set(response.json()) == {"status", "message"}


def test_health_hides_database_error_details(client):
    with mock.patch("core.views.connection.cursor", side_effect=DatabaseError("secret detail")):
        response = client.get("/api/health/")
    assert response.status_code == 503
    assert "secret detail" not in response.content.decode()


@pytest.mark.django_db
def test_arabic_is_the_default_language(client):
    assert client.get("/api/health/").json()["message"] == "الخدمة تعمل."


@pytest.mark.django_db
def test_english_is_available_on_request(client):
    response = client.get("/api/health/", headers={"accept-language": "en"})
    assert response.json()["message"] == "The service is running."
