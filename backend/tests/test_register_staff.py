from datetime import date, timedelta
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from register.models import ChangeRequest, Family, Person, SacramentRecord
from register.search import normalize_search

User = get_user_model()
M, S, O, P = "member", "servant", "office", "priest"  # noqa: E741


def sacrament(person, **fields):
    fields.setdefault("kind", "baptism")
    return SacramentRecord.objects.create(
        church=person.church, person=person, date=date(2000, 1, 1), place="FAKE church", **fields
    )


def change_request(person, requester, record=None, **proposed):
    values = {"kind": "baptism", "date": "2001-02-03", "place": "FAKE new place", **proposed}
    return ChangeRequest.objects.create(
        church=person.church,
        person=person,
        sacrament=record,
        sacrament_updated_at=record.updated_at if record else None,
        proposed=values,
        requested_by=requester,
    )


def new_person_data(**overrides):
    return {"name_en": "FAKE New", "date_of_birth": "1980-05-05", **overrides}


# Every role against every staff endpoint


def endpoints(person, family, record, change):
    return [
        ("get", "/api/register/persons/", None),
        ("post", "/api/register/persons/", new_person_data()),
        ("get", f"/api/register/persons/{person.pk}/", None),
        ("patch", f"/api/register/persons/{person.pk}/", {"address": "FAKE changed"}),
        ("get", "/api/register/families/", None),
        ("post", "/api/register/families/", {"name": "FAKE Family"}),
        ("get", f"/api/register/families/{family.pk}/", None),
        ("patch", f"/api/register/families/{family.pk}/", {"name": "FAKE Renamed"}),
        ("get", f"/api/register/sacraments/?person={person.pk}", None),
        (
            "post",
            "/api/register/sacraments/",
            {"person": str(person.pk), "kind": "baptism", "date": "2000-01-01", "place": "FAKE"},
        ),
        ("get", f"/api/register/sacraments/{record.pk}/", None),
        ("patch", f"/api/register/sacraments/{record.pk}/", {"place": "FAKE changed"}),
        ("get", "/api/register/change-requests/", None),
        ("post", f"/api/register/change-requests/{change.pk}/decline/", None),
    ]


@pytest.fixture
def records(make_person, make_user):
    person = make_person()
    family = Family.objects.create(church=person.church)
    record = sacrament(person)
    change = change_request(person, make_user(email="requester@example.test"))
    return person, family, record, change


@pytest.mark.parametrize("role", [M, S])
def test_members_and_servants_are_refused_every_staff_endpoint(
    as_user, make_user, records, role
):
    client = as_user(make_user(email="caller@example.test", role=role))
    for method, url, data in endpoints(*records):
        assert getattr(client, method)(url, data).status_code == 403, (method, url)


@pytest.mark.parametrize("role", [O, P])
def test_office_staff_and_priests_can_use_every_staff_endpoint(
    as_user, make_user, records, role
):
    client = as_user(make_user(email="caller@example.test", role=role))
    for method, url, data in endpoints(*records):
        assert getattr(client, method)(url, data).status_code in (200, 201), (method, url)


@pytest.mark.parametrize("role", [O, P])
def test_person_endpoints_for_leaving_and_deaths_allow_staff(
    as_user, make_user, make_person, role
):
    client = as_user(make_user(email="caller@example.test", role=role))
    assert client.post(f"/api/register/persons/{make_person().pk}/leave/").status_code == 200
    assert client.post(f"/api/register/persons/{make_person().pk}/deceased/").status_code == 200


@pytest.mark.parametrize("role", [M, S])
def test_person_endpoints_for_leaving_and_deaths_refuse_others(
    as_user, make_user, make_person, role
):
    client = as_user(make_user(email="caller@example.test", role=role))
    person = make_person()
    assert client.post(f"/api/register/persons/{person.pk}/leave/").status_code == 403
    assert client.post(f"/api/register/persons/{person.pk}/deceased/").status_code == 403
    person.refresh_from_db()
    assert person.status == "active"


def test_signed_out_visitor_is_refused(api, db):
    assert api.get("/api/register/persons/").status_code == 401


# Keeping churches apart


@pytest.fixture
def other_records(other_church, make_person, make_user):
    person = make_person(name_en="FAKE Stranger", church=other_church)
    family = Family.objects.create(church=other_church)
    record = sacrament(person)
    requester = make_user(email="stranger@example.test", church=other_church)
    change = change_request(person, requester)
    return person, family, record, change


def test_another_churchs_records_read_as_not_found(as_user, office, other_records):
    person, family, record, change = other_records
    client = as_user(office)
    for method, url, data in [
        ("get", f"/api/register/persons/{person.pk}/", None),
        ("patch", f"/api/register/persons/{person.pk}/", {"phone": "123456"}),
        ("post", f"/api/register/persons/{person.pk}/leave/", None),
        ("post", f"/api/register/persons/{person.pk}/deceased/", None),
        ("get", f"/api/register/families/{family.pk}/", None),
        ("patch", f"/api/register/families/{family.pk}/", {"name": "x"}),
        ("get", f"/api/register/sacraments/?person={person.pk}", None),
        ("get", f"/api/register/sacraments/{record.pk}/", None),
        ("patch", f"/api/register/sacraments/{record.pk}/", {"place": "x"}),
        ("post", f"/api/register/change-requests/{change.pk}/approve/", None),
        ("post", f"/api/register/change-requests/{change.pk}/decline/", None),
    ]:
        assert getattr(client, method)(url, data).status_code == 404, (method, url)
    person.refresh_from_db()
    assert person.status == "active"


def test_unknown_id_also_reads_as_not_found(as_user, office):
    assert as_user(office).get(f"/api/register/persons/{uuid4()}/").status_code == 404


def test_lists_and_search_stay_inside_your_church(as_user, office, other_records):
    client = as_user(office)
    assert client.get("/api/register/persons/?q=stranger").data["count"] == 0
    assert client.get("/api/register/persons/").data["count"] == 0
    assert client.get("/api/register/families/").data["count"] == 0
    assert client.get("/api/register/change-requests/").data["count"] == 0


def test_records_cannot_point_at_another_churchs_records(
    as_user, office, make_person, other_records
):
    other_person, other_family, _, _ = other_records
    mine = make_person()
    client = as_user(office)
    response = client.patch(f"/api/register/persons/{mine.pk}/", {"family": str(other_family.pk)})
    assert response.status_code == 400
    data = {"kind": "baptism", "date": "2000-01-01", "place": "FAKE"}
    response = client.post("/api/register/sacraments/", {"person": str(other_person.pk), **data})
    assert response.status_code == 400
    marriage = {**data, "kind": "marriage", "person": str(mine.pk), "spouse": str(other_person.pk)}
    assert client.post("/api/register/sacraments/", marriage).status_code == 400


def test_new_records_join_your_church_whatever_is_submitted(as_user, office, other_church):
    data = new_person_data(church=str(other_church.pk))
    response = as_user(office).post("/api/register/persons/", data)
    assert Person.objects.get(pk=response.data["id"]).church == office.church


# Adding and editing people


def test_a_name_is_required(as_user, office):
    data = {"name_ar": "", "name_en": "", "date_of_birth": "1980-01-01"}
    assert as_user(office).post("/api/register/persons/", data).status_code == 400


def test_arabic_name_alone_is_enough(as_user, office):
    data = {"name_ar": "اسم تجريبي", "date_of_birth": "1980-01-01"}
    assert as_user(office).post("/api/register/persons/", data).status_code == 201


def test_date_of_birth_is_required(as_user, office):
    assert as_user(office).post("/api/register/persons/", {"name_en": "FAKE"}).status_code == 400


def years_ago(years, days=0):
    today = timezone.localdate()
    return (today.replace(year=today.year - years) + timedelta(days=days)).isoformat()


def test_anyone_under_18_is_refused_on_create_and_edit(as_user, office, make_person):
    client = as_user(office)
    minor = new_person_data(date_of_birth=years_ago(18, days=1))
    assert client.post("/api/register/persons/", minor).status_code == 400
    person = make_person()
    data = {"date_of_birth": years_ago(10)}
    assert client.patch(f"/api/register/persons/{person.pk}/", data).status_code == 400


def test_someone_turning_18_today_is_accepted(as_user, office):
    adult = new_person_data(date_of_birth=years_ago(18))
    assert as_user(office).post("/api/register/persons/", adult).status_code == 201


def test_future_birth_date_is_refused(as_user, office):
    data = new_person_data(date_of_birth=years_ago(-1))
    assert as_user(office).post("/api/register/persons/", data).status_code == 400


def test_staff_cannot_change_the_email_of_someone_with_a_login(
    as_user, office, make_user, make_person
):
    user = make_user(email="login@example.test")
    person = make_person(user=user, email="login@example.test")
    response = as_user(office).patch(
        f"/api/register/persons/{person.pk}/", {"email": "other@example.test"}
    )
    assert response.status_code == 400


def test_lists_show_minimal_fields(as_user, office, make_person):
    make_person(phone="+20 100 000 0000", address="FAKE street")
    row = as_user(office).get("/api/register/persons/").data["results"][0]
    assert set(row) == {"id", "name_ar", "name_en", "status", "family"}


def test_lists_are_paged_at_50(as_user, office, make_person):
    for number in range(51):
        make_person(name_en=f"FAKE {number}")
    response = as_user(office).get("/api/register/persons/")
    assert response.data["count"] == 51
    assert len(response.data["results"]) == 50


# Search


@pytest.mark.parametrize(
    ("stored", "typed"),
    [
        ("أحمد", "احمد"),
        ("إبراهيم", "ابراهيم"),
        ("آدم", "ادم"),
        ("فاطمة", "فاطمه"),
        ("مرقس يوحنى", "يوحني"),
        ("مَرْيَم", "مريم"),
        ("Mina", "MIN"),
    ],
)
def test_spelling_variants_match(as_user, office, make_person, stored, typed):
    make_person(name_ar=stored, name_en="")
    results = as_user(office).get("/api/register/persons/", {"q": typed}).data["results"]
    assert len(results) == 1


def test_english_name_is_searchable_when_arabic_is_stored_too(as_user, office, make_person):
    make_person(name_ar="مينا", name_en="Mina Fake")
    assert as_user(office).get("/api/register/persons/", {"q": "fake"}).data["count"] == 1


def test_search_text_updates_when_a_name_changes(as_user, office, make_person):
    person = make_person(name_en="Before")
    as_user(office).patch(f"/api/register/persons/{person.pk}/", {"name_en": "After"})
    person.refresh_from_db()
    assert person.search_text == normalize_search("After")


@pytest.mark.parametrize("term", ["a", "x" * 101, "bad\x00term"])
def test_unusable_searches_are_refused(as_user, office, term):
    assert as_user(office).get("/api/register/persons/", {"q": term}).status_code == 400


# Sacraments


def test_sacrament_list_needs_a_person(as_user, office):
    client = as_user(office)
    assert client.get("/api/register/sacraments/").status_code == 400
    assert client.get("/api/register/sacraments/?person=abc").status_code == 400


def test_only_a_marriage_can_name_a_spouse(as_user, office, make_person):
    data = {
        "person": str(make_person().pk),
        "kind": "baptism",
        "date": "2000-01-01",
        "place": "FAKE",
        "spouse_name": "FAKE",
    }
    assert as_user(office).post("/api/register/sacraments/", data).status_code == 400


def test_nobody_can_be_their_own_spouse(as_user, office, make_person):
    person = make_person()
    data = {
        "person": str(person.pk),
        "spouse": str(person.pk),
        "kind": "marriage",
        "date": "2000-01-01",
        "place": "FAKE",
    }
    assert as_user(office).post("/api/register/sacraments/", data).status_code == 400


# Reviewing change requests


@pytest.fixture
def requester(make_user, make_person):
    user = make_user(email="requester@example.test")
    make_person(user=user)
    return user


def test_approving_updates_the_record(as_user, office, requester):
    record = sacrament(requester.person)
    change = change_request(requester.person, requester, record)
    response = as_user(office).post(f"/api/register/change-requests/{change.pk}/approve/")
    assert response.status_code == 200
    assert response.data["status"] == "approved"
    record.refresh_from_db()
    assert record.date == date(2001, 2, 3)
    assert record.place == "FAKE new place"


def test_approving_a_new_record_creates_it(as_user, office, requester):
    change = change_request(requester.person, requester)
    as_user(office).post(f"/api/register/change-requests/{change.pk}/approve/")
    assert SacramentRecord.objects.get(person=requester.person).place == "FAKE new place"


def test_declining_changes_nothing(as_user, office, requester):
    record = sacrament(requester.person)
    change = change_request(requester.person, requester, record)
    response = as_user(office).post(f"/api/register/change-requests/{change.pk}/decline/")
    assert response.data["status"] == "declined"
    record.refresh_from_db()
    assert record.place == "FAKE church"


@pytest.mark.parametrize("role", [O, P])
def test_nobody_approves_their_own_request(as_user, make_user, make_person, role):
    user = make_user(email="reviewer@example.test", role=role)
    person = make_person(user=user)
    record = sacrament(person)
    change = change_request(person, user, record)
    response = as_user(user).post(f"/api/register/change-requests/{change.pk}/approve/")
    assert response.status_code == 403
    record.refresh_from_db()
    assert record.place == "FAKE church"


def test_nobody_approves_a_change_to_their_own_marriage(
    as_user, office, make_person, requester
):
    office_person = make_person(user=office)
    record = sacrament(requester.person, kind="marriage", spouse=office_person)
    change = change_request(requester.person, requester, record, kind="marriage")
    response = as_user(office).post(f"/api/register/change-requests/{change.pk}/approve/")
    assert response.status_code == 403


def test_out_of_date_request_is_refused(as_user, office, requester):
    record = sacrament(requester.person)
    change = change_request(requester.person, requester, record)
    record.place = "FAKE newer correction"
    record.save()
    response = as_user(office).post(f"/api/register/change-requests/{change.pk}/approve/")
    assert response.status_code == 409
    record.refresh_from_db()
    assert record.place == "FAKE newer correction"


@pytest.mark.parametrize("action", ["approve", "decline"])
def test_a_request_is_reviewed_only_once(as_user, office, requester, action):
    change = change_request(requester.person, requester)
    client = as_user(office)
    assert client.post(f"/api/register/change-requests/{change.pk}/decline/").status_code == 200
    response = client.post(f"/api/register/change-requests/{change.pk}/{action}/")
    assert response.status_code == 409


def test_stored_values_are_validated_again_on_approval(as_user, office, requester):
    change = change_request(requester.person, requester, date="not-a-date")
    response = as_user(office).post(f"/api/register/change-requests/{change.pk}/approve/")
    assert response.status_code == 400
    assert not SacramentRecord.objects.exists()


def test_approval_keeps_a_spouse_linked_by_staff(as_user, office, make_person, requester):
    spouse = make_person(name_en="FAKE Spouse")
    record = sacrament(requester.person, kind="marriage", spouse=spouse)
    change = change_request(
        requester.person, requester, record, kind="marriage", spouse_name="Someone Else"
    )
    as_user(office).post(f"/api/register/change-requests/{change.pk}/approve/")
    record.refresh_from_db()
    assert record.spouse == spouse
    assert record.spouse_name == ""


def test_only_pending_requests_are_listed(as_user, office, requester):
    pending = change_request(requester.person, requester)
    done = change_request(requester.person, requester)
    client = as_user(office)
    client.post(f"/api/register/change-requests/{done.pk}/decline/")
    results = client.get("/api/register/change-requests/").data["results"]
    assert [row["id"] for row in results] == [str(pending.pk)]


# Someone leaves, or dies


@pytest.fixture
def leaver(make_user, make_person):
    user = make_user(email="leaver@example.test")
    family = Family.objects.create(church=user.church)
    return make_person(
        name_ar="اسم",
        name_en="FAKE Leaver",
        user=user,
        phone="+20 100 777 8888",
        email=user.email,
        address="FAKE street",
        gender="male",
        family=family,
    )


def test_leaving_keeps_only_names_and_sacrament_entries(as_user, office, leaver):
    record = sacrament(leaver)
    response = as_user(office).post(f"/api/register/persons/{leaver.pk}/leave/")
    assert response.status_code == 200
    leaver.refresh_from_db()
    assert leaver.status == "left"
    assert (leaver.name_ar, leaver.name_en) == ("اسم", "FAKE Leaver")
    assert leaver.date_of_birth is None
    assert leaver.gender == ""
    assert leaver.phone == ""
    assert leaver.email is None
    assert leaver.address == ""
    assert leaver.family is None
    assert SacramentRecord.objects.filter(pk=record.pk).exists()


def test_leaving_removes_the_login_and_blocks_sign_in(login, as_user, office, leaver):
    email = leaver.user.email
    as_user(office).post(f"/api/register/persons/{leaver.pk}/leave/")
    user = User.objects.get(pk=leaver.user_id)
    assert user.status == "closed"
    assert user.email is None
    assert not user.has_usable_password()
    assert login(email).status_code == 400


def test_leaving_cancels_open_requests(as_user, office, leaver):
    change = change_request(leaver, leaver.user)
    as_user(office).post(f"/api/register/persons/{leaver.pk}/leave/")
    change.refresh_from_db()
    assert change.status == "cancelled"


def test_after_leaving_only_staff_see_the_sacrament_entries(as_user, office, make_user, leaver):
    record = sacrament(leaver)
    as_user(office).post(f"/api/register/persons/{leaver.pk}/leave/")
    assert as_user(office).get(f"/api/register/sacraments/{record.pk}/").status_code == 200
    servant = make_user(email="servant@example.test", role=S)
    assert as_user(servant).get(f"/api/register/sacraments/{record.pk}/").status_code == 403


def test_after_a_death_records_stay_and_the_account_closes(as_user, office, leaver):
    response = as_user(office).post(f"/api/register/persons/{leaver.pk}/deceased/")
    assert response.status_code == 200
    leaver.refresh_from_db()
    assert leaver.status == "deceased"
    assert leaver.phone == "+20 100 777 8888"
    assert leaver.date_of_birth == date(1980, 1, 1)
    assert leaver.family is not None
    assert leaver.user.status == "closed"


@pytest.mark.parametrize("status", ["left", "deceased"])
def test_inactive_records_cannot_be_edited_or_removed_again(
    as_user, office, make_person, status
):
    person = make_person(status=status)
    client = as_user(office)
    response = client.patch(f"/api/register/persons/{person.pk}/", {"phone": "123456"})
    assert response.status_code == 409
    assert client.post(f"/api/register/persons/{person.pk}/leave/").status_code == 409
    assert client.post(f"/api/register/persons/{person.pk}/deceased/").status_code == 409


def test_requests_for_someone_who_left_cannot_be_approved(as_user, office, requester):
    change = change_request(requester.person, requester)
    Person.objects.filter(pk=requester.person.pk).update(status="left")
    response = as_user(office).post(f"/api/register/change-requests/{change.pk}/approve/")
    assert response.status_code == 409
