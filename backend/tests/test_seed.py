from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command

from churches.management.commands.seed_test_data import Command
from churches.models import Church


@pytest.fixture(autouse=True)
def skip_loading_the_whole_bible(monkeypatch):
    monkeypatch.setattr(Command, "_bible", lambda self, church: None)


@pytest.mark.django_db
def test_seed_refuses_to_run_when_debug_is_off(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("seed_test_data")
    assert not Church.objects.exists()


@pytest.mark.django_db
def test_seed_creates_only_fake_churches_and_can_rerun(settings):
    settings.DEBUG = True
    call_command("seed_test_data")
    call_command("seed_test_data")
    names = list(Church.objects.values_list("name", flat=True))
    assert len(names) == 2
    assert all(name.startswith("FAKE") for name in names)


@pytest.mark.django_db
def test_seed_creates_one_fake_active_user_per_role(settings):
    settings.DEBUG = True
    call_command("seed_test_data", stdout=StringIO())
    call_command("seed_test_data", stdout=StringIO())
    users = get_user_model().objects.all()
    assert sorted(user.role for user in users) == ["member", "office", "priest", "servant"]
    assert all(user.email.endswith("@example.test") for user in users)
    assert all(user.is_active for user in users)
