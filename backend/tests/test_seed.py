import pytest
from django.core.management import CommandError, call_command

from churches.models import Church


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
