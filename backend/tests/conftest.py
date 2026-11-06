import re
from datetime import date
from urllib.parse import unquote

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from churches.models import Church
from joining.models import ConsentRecord, ConsentWording
from register.models import Person

User = get_user_model()
PASSWORD = "fake-Password-for-tests-1"


def fake_wording(church):
    return ConsentWording.objects.get_or_create(
        church=church,
        version=1,
        defaults={"text_ar": "نص موافقة تجريبي", "text_en": "FAKE consent wording"},
    )[0]


@pytest.fixture
def church(db):
    return Church.objects.create(name="FAKE Church", default_language="en")


@pytest.fixture
def make_user(church):
    def _make_user(email="member@example.test", role=User.Role.MEMBER, consent=True, **fields):
        fields.setdefault("status", User.Status.ACTIVE)
        fields.setdefault("church", church)
        user = User.objects.create_user(email=email, password=PASSWORD, role=role, **fields)
        if consent:
            ConsentRecord.objects.create(
                church=user.church,
                wording=fake_wording(user.church),
                source=ConsentRecord.Source.ONLINE,
                user=user,
            )
        return user

    return _make_user


@pytest.fixture
def member(make_user):
    return make_user()


@pytest.fixture
def priest(make_user):
    return make_user(email="priest@example.test", role=User.Role.PRIEST)


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def login(api):
    def _login(identifier, password=PASSWORD, client="mobile", http=None):
        data = {"identifier": identifier, "password": password, "client": client}
        return (http or api).post("/api/auth/login/", data)

    return _login


@pytest.fixture
def code_from_email(mailoutbox):
    def _code_from_email():
        return re.search(r"\b\d{6}\b", mailoutbox[-1].body).group()

    return _code_from_email


@pytest.fixture
def other_church(db):
    return Church.objects.create(name="FAKE Other Church", default_language="en")


@pytest.fixture
def as_user():
    """A client acting as this user, skipping sign-in to keep the register tests quick."""

    def _as_user(user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    return _as_user


@pytest.fixture
def make_person(church):
    def _make_person(name_en="FAKE Person", **fields):
        fields.setdefault("church", church)
        fields.setdefault("date_of_birth", date(1980, 1, 1))
        return Person.objects.create(name_en=name_en, **fields)

    return _make_person


@pytest.fixture
def office(make_user):
    return make_user(email="office@example.test", role=User.Role.OFFICE)


def link_param(body, name):
    """Read a value from an emailed link, decoded as a website would."""
    return unquote(re.search(rf"[?&]{name}=([^&\s]+)", body).group(1))
