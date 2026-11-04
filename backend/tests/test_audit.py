import json
from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command
from django.db import DatabaseError, connection, transaction

from audit.models import AuditEvent
from register.models import ChangeRequest, SacramentRecord


def events(action=None):
    found = AuditEvent.objects.all()
    return found.filter(action=action) if action else found


@pytest.fixture
def me(member, make_person):
    return make_person(user=member)


# Each change and staff view creates one event


def test_staff_viewing_someone_else_is_logged(as_user, office, make_person):
    person = make_person()
    as_user(office).get(f"/api/register/persons/{person.pk}/")
    event = events("person.viewed").get()
    assert event.actor_id == office.pk
    assert event.target_id == person.pk
    assert event.church == office.church


def test_staff_viewing_themselves_is_not_logged(as_user, office, make_person):
    person = make_person(user=office)
    as_user(office).get(f"/api/register/persons/{person.pk}/")
    assert not events("person.viewed").exists()


def test_people_viewing_their_own_data_is_not_logged(as_user, member, me):
    client = as_user(member)
    client.get("/api/register/me/")
    client.get("/api/register/me/family/")
    client.get("/api/register/me/sacraments/")
    client.get("/api/register/me/change-requests/")
    assert not events().exists()


def test_search_is_logged_with_its_term_and_result_count(as_user, office, make_person):
    make_person(name_en="Mina Fake")
    as_user(office).get("/api/register/persons/", {"q": "mina"})
    event = events("person.searched").get()
    assert event.detail == {"term": "mina", "results": 1}


def test_viewing_sacraments_is_logged(as_user, office, make_person):
    person = make_person()
    as_user(office).get(f"/api/register/sacraments/?person={person.pk}")
    assert events("sacrament.listed").get().target_id == person.pk


def test_own_contact_change_is_logged_with_field_names(as_user, member, me):
    as_user(member).patch("/api/register/me/", {"phone": "+20 100 999 9999"})
    assert events("person.contact_changed").get().changed_fields == ["phone"]


def test_saving_identical_values_logs_nothing(as_user, member, me):
    as_user(member).patch("/api/register/me/", {"phone": me.phone})
    assert not events().exists()


def test_staff_changes_are_logged(as_user, office, make_person):
    client = as_user(office)
    person = make_person()
    client.patch(f"/api/register/persons/{person.pk}/", {"address": "FAKE"})
    assert events("person.changed").get().changed_fields == ["address"]
    client.post("/api/register/persons/", {"name_en": "FAKE", "date_of_birth": "1980-01-01"})
    assert events("person.created").count() == 1


def test_review_is_logged(as_user, office, member, me):
    response = as_user(member).post(
        "/api/register/me/change-requests/",
        {"kind": "baptism", "date": "2000-01-01", "place": "FAKE"},
    )
    assert events("change_request.created").count() == 1
    as_user(office).post(f"/api/register/change-requests/{response.data['id']}/approve/")
    assert events("change_request.approved").get().actor_id == office.pk
    assert events("sacrament.changed").count() == 1


def test_sign_in_and_sign_out_are_logged(api, login, member):
    token = login(member.email).data["token"]
    assert events("login.success").get().actor_id == member.pk
    api.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    api.post("/api/auth/logout/")
    assert events("logout").get().actor_id == member.pk


def test_role_changes_are_logged(member):
    call_command("set_role", member.email, "priest", stdout=StringIO())
    event = events("role.changed").get()
    assert event.target_id == member.pk
    assert event.actor_id is None
    assert event.church == member.church


# Events hold no personal values


def test_events_hold_no_personal_values(as_user, office, make_person):
    person = make_person(name_en="FAKE Secret", phone="+20 100 123 4567")
    client = as_user(office)
    client.get(f"/api/register/persons/{person.pk}/")
    client.patch(
        f"/api/register/persons/{person.pk}/",
        {"phone": "+20 100 765 4321", "address": "FAKE private street"},
    )
    client.post(f"/api/register/persons/{person.pk}/leave/")

    stored = json.dumps(
        [[e.action, e.changed_fields, e.detail] for e in events()], ensure_ascii=False
    )
    for value in ("FAKE Secret", "+20 100 123 4567", "+20 100 765 4321", "FAKE private street"):
        assert value not in stored


# A change and its event succeed or fail together


def test_a_failed_change_leaves_no_event(as_user, office, make_person):
    person = make_person()
    with mock.patch("register.models.Person.save", side_effect=DatabaseError("broken")):
        with pytest.raises(DatabaseError):
            as_user(office).patch(f"/api/register/persons/{person.pk}/", {"address": "FAKE"})
    assert not events("person.changed").exists()


def test_a_failed_event_undoes_the_change(as_user, office, make_person):
    person = make_person(address="FAKE original")
    with mock.patch("audit.services.AuditEvent.objects.create", side_effect=DatabaseError("x")):
        with pytest.raises(DatabaseError):
            as_user(office).patch(f"/api/register/persons/{person.pk}/", {"address": "FAKE new"})
    person.refresh_from_db()
    assert person.address == "FAKE original"


def test_a_failed_event_undoes_an_approval(as_user, office, member, me):
    change = ChangeRequest.objects.create(
        church=me.church,
        person=me,
        proposed={"kind": "baptism", "date": "2000-01-01", "place": "FAKE"},
        requested_by=member,
    )
    with mock.patch("audit.services.AuditEvent.objects.create", side_effect=DatabaseError("x")):
        with pytest.raises(DatabaseError):
            as_user(office).post(f"/api/register/change-requests/{change.pk}/approve/")
    change.refresh_from_db()
    assert change.status == "pending"
    assert not SacramentRecord.objects.exists()


# Events can't be altered


@pytest.fixture
def event(db, church):
    return AuditEvent.objects.create(church=church, action="fake.event")


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE audit_auditevent SET action = 'changed'",
        "DELETE FROM audit_auditevent",
        "TRUNCATE audit_auditevent",
    ],
)
def test_raw_sql_cannot_alter_events(event, sql):
    with pytest.raises(DatabaseError, match="can't be changed or deleted"):
        with transaction.atomic(), connection.cursor() as cursor:
            # Run waiting foreign-key checks first, so only the audit trigger can refuse this.
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cursor.execute(sql)
    event.refresh_from_db()
    assert event.action == "fake.event"


def test_the_model_refuses_changes_and_deletes(event):
    event.action = "changed"
    with pytest.raises(TypeError):
        event.save()
    with pytest.raises(TypeError):
        event.delete()


def test_querysets_cannot_alter_events(event):
    with pytest.raises(DatabaseError), transaction.atomic():
        AuditEvent.objects.all().update(action="changed")
    with pytest.raises(DatabaseError), transaction.atomic():
        AuditEvent.objects.all().delete()


# Reading the log


def read_log(*args):
    out = StringIO()
    call_command("read_audit_log", *args, stdout=out)
    return [json.loads(line) for line in out.getvalue().splitlines()]


def test_reading_the_log_is_itself_logged(event):
    read_log()
    assert events("audit.read").count() == 1
    assert "audit.read" in [row["action"] for row in read_log()]


def test_log_filters_by_target_and_actor(as_user, office, make_person):
    person, other = make_person(), make_person()
    client = as_user(office)
    client.get(f"/api/register/persons/{person.pk}/")
    client.get(f"/api/register/persons/{other.pk}/")

    rows = read_log("--target", str(person.pk))
    assert [row["target"] for row in rows] == [str(person.pk)]
    assert len(read_log("--actor", str(office.pk))) == 2


def test_log_filters_by_date(event):
    assert read_log("--until", "2000-01-01") == []
    assert any(row["action"] == "fake.event" for row in read_log("--since", "2000-01-01"))


def test_the_register_has_no_api_for_the_audit_log(as_user, office):
    assert as_user(office).get("/api/register/audit/").status_code == 404
