import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError

from churches.models import Church

User = get_user_model()


@pytest.fixture
def church(db):
    return Church.objects.create(name="FAKE Church")


def test_email_is_stored_lowercase(church):
    user = User.objects.create_user(church, email="Someone@Example.COM", password="unused-pass-1")
    user.refresh_from_db()
    assert user.email == "someone@example.com"


def test_duplicate_email_is_rejected_whatever_its_case(church):
    User.objects.create_user(church, email="someone@example.com", password="unused-pass-1")
    with pytest.raises(IntegrityError):
        User.objects.create_user(church, email="SOMEONE@example.com", password="unused-pass-1")


def test_account_can_use_a_username_instead_of_email(church):
    user = User.objects.create_user(church, username="Fake.Child", password="unused-pass-1")
    user.refresh_from_db()
    assert user.username == "fake.child"
    assert user.email is None


def test_account_needs_an_email_or_username(church):
    with pytest.raises(IntegrityError):
        User.objects.create_user(church, password="unused-pass-1")


def test_only_active_status_counts_as_active(church):
    user = User.objects.create_user(church, email="someone@example.com", password="unused-pass-1")
    assert user.status == User.Status.PENDING
    assert user.is_active is False
    user.status = User.Status.ACTIVE
    assert user.is_active is True
