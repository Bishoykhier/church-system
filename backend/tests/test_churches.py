import pytest
from django.db import IntegrityError, connection, models

from churches.models import Church, ChurchOwnedModel


class FakeRecord(ChurchOwnedModel):
    """Test-only model standing in for later church-owned records."""

    label = models.CharField(max_length=50)

    class Meta:
        app_label = "testonly"


@pytest.fixture
def fake_record_table(db):
    with connection.schema_editor() as editor:
        editor.create_model(FakeRecord)


def test_record_cannot_be_saved_without_a_church(fake_record_table):
    with pytest.raises(IntegrityError):
        FakeRecord.objects.create(label="no church")


def test_for_church_never_returns_another_churchs_records(fake_record_table):
    first = Church.objects.create(name="FAKE One")
    second = Church.objects.create(name="FAKE Two")
    mine = FakeRecord.objects.create(church=first, label="mine")
    FakeRecord.objects.create(church=second, label="theirs")

    assert list(FakeRecord.objects.for_church(first)) == [mine]
