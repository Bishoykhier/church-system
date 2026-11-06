"""Small API additions that the website's screens rely on."""

from datetime import date

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model

from joining.models import JoinRequest, JoinSettings
from register.models import ChangeRequest, Family, SacramentRecord
from tests.conftest import fake_wording

User = get_user_model()


def test_website_address_is_a_trusted_csrf_origin():
    assert settings.FRONTEND_URL in settings.CSRF_TRUSTED_ORIGINS


def test_change_request_list_shows_the_name_and_current_values(
    as_user, office, member, make_person
):
    person = make_person(name_en="FAKE Asker", user=member)
    record = SacramentRecord.objects.create(
        church=person.church, person=person, kind="baptism", date=date(2000, 1, 1), place="FAKE old"
    )
    ChangeRequest.objects.create(
        church=person.church,
        person=person,
        sacrament=record,
        sacrament_updated_at=record.updated_at,
        proposed={"kind": "baptism", "date": "2001-01-01", "place": "FAKE new"},
        requested_by=member,
    )
    row = as_user(office).get("/api/register/change-requests/").data["results"][0]
    assert row["person_name"] == "FAKE Asker"
    assert row["current"]["place"] == "FAKE old"


def test_new_record_requests_have_no_current_values(as_user, office, member, make_person):
    person = make_person(user=member)
    ChangeRequest.objects.create(
        church=person.church,
        person=person,
        proposed={"kind": "baptism", "date": "2001-01-01", "place": "FAKE"},
        requested_by=member,
    )
    row = as_user(office).get("/api/register/change-requests/").data["results"][0]
    assert row["current"] is None


def test_sacrament_list_shows_names(as_user, office, make_person):
    person = make_person(name_en="FAKE Person")
    spouse = make_person(name_en="FAKE Spouse")
    SacramentRecord.objects.create(
        church=person.church,
        person=person,
        kind="marriage",
        date=date(2000, 1, 1),
        place="FAKE",
        spouse=spouse,
    )
    row = as_user(office).get(f"/api/register/sacraments/?person={person.pk}").data[0]
    assert row["person_name"] == "FAKE Person"
    assert row["spouse_display_name"] == "FAKE Spouse"


def test_families_can_be_searched_inside_your_church(as_user, office, church, other_church):
    Family.objects.create(church=church, name="FAKE Boulos")
    Family.objects.create(church=church, name="FAKE Hanna")
    Family.objects.create(church=other_church, name="FAKE Boulos Elsewhere")
    response = as_user(office).get("/api/register/families/", {"q": "boulos"})
    assert [row["name"] for row in response.data["results"]] == ["FAKE Boulos"]


def test_unusable_family_search_is_refused(as_user, office):
    response = as_user(office).get("/api/register/families/", {"q": "bad\x00term"})
    assert response.status_code == 400


@pytest.fixture
def join_settings(church):
    fake_wording(church)
    return JoinSettings.objects.create(church=church, registrations_paused=True)


@pytest.mark.parametrize(("role", "allowed"), [("office", 200), ("priest", 200), ("servant", 403)])
def test_registration_state_is_readable_by_those_who_can_pause(
    as_user, make_user, join_settings, role, allowed
):
    client = as_user(make_user(email="caller@example.test", role=role))
    response = client.get("/api/joining/settings/registrations/")
    assert response.status_code == allowed
    if allowed == 200:
        assert response.data == {"registrations_paused": True}


def test_priests_can_see_the_state_but_never_the_link(as_user, priest, join_settings):
    assert as_user(priest).get("/api/joining/settings/").status_code == 403
    response = as_user(priest).get("/api/joining/settings/registrations/")
    assert join_settings.link_token not in str(response.data)


def test_assisted_options_stay_available_during_a_pause(
    as_user, office, priest, make_person, join_settings
):
    make_person(name_en="FAKE Priest", user=priest)
    response = as_user(office).get("/api/joining/assisted/options/")
    assert response.status_code == 200
    assert [row["name_en"] for row in response.data["vouchers"]] == ["FAKE Priest"]
    assert response.data["consent"]["version"] == 1


@pytest.mark.parametrize("role", ["member", "servant", "priest"])
def test_assisted_options_are_office_only(as_user, make_user, join_settings, role):
    client = as_user(make_user(email="caller@example.test", role=role))
    assert client.get("/api/joining/assisted/options/").status_code == 403


def test_join_request_views_show_the_vouchers_name(as_user, office, priest, make_person, church):
    make_person(name_en="FAKE Priest", user=priest)
    request = JoinRequest.objects.create(
        church=church,
        status="awaiting_vouch",
        name_en="FAKE Applicant",
        voucher=priest,
        expires_at="2099-01-01T00:00:00Z",
    )
    client = as_user(office)
    assert client.get("/api/joining/requests/").data["results"][0]["voucher_name"] == "FAKE Priest"
    assert client.get(f"/api/joining/requests/{request.pk}/").data["voucher_name"] == "FAKE Priest"
