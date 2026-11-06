from datetime import date, datetime, time, timedelta
from io import BytesIO
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError
from django.utils import timezone
from PIL import Image

from audit.models import AuditEvent
from content.models import Post, ScheduleCancellation, ScheduleItem
from content.schedule import upcoming
from tests.conftest import fake_wording

CAIRO = ZoneInfo("Africa/Cairo")
POST = {"title_ar": "خبر", "body_ar": "نص الخبر"}


@pytest.fixture(autouse=True)
def private_media(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "private"
    return settings.PRIVATE_MEDIA_ROOT


@pytest.fixture
def publisher(make_user):
    return make_user(email="publisher@example.test", role="office", is_publisher=True)


def image_bytes(fmt="JPEG", size=(40, 30), **save):
    output = BytesIO()
    Image.new("RGB", size, (20, 60, 120)).save(output, format=fmt, **save)
    return output.getvalue()


def upload(content=None, name="photo.jpg", kind="image/jpeg"):
    return SimpleUploadedFile(name, content or image_bytes(), content_type=kind)


def with_photo(**overrides):
    return {
        **POST,
        "photo": upload(),
        "photo_description": "صورة تجريبية",
        "photo_consent_confirmed": "true",
        **overrides,
    }


def publish(client, data):
    return client.post("/api/content/posts/", data, format="multipart")


def stored_files(root):
    return [path for path in Path(root).rglob("*") if path.is_file()] if Path(root).exists() else []


# Publishing


def test_a_named_publisher_can_publish_and_members_see_it(as_user, publisher, member):
    assert as_user(publisher).post("/api/content/posts/", POST).status_code == 201
    rows = as_user(member).get("/api/content/posts/").data["results"]
    assert [row["title_ar"] for row in rows] == ["خبر"]


@pytest.mark.parametrize(
    ("role", "named"),
    [("member", True), ("servant", True), ("office", False), ("priest", False)],
)
def test_others_cannot_publish(as_user, make_user, role, named):
    user = make_user(email="caller@example.test", role=role, is_publisher=named)
    assert as_user(user).post("/api/content/posts/", POST).status_code == 403
    assert not Post.objects.exists()


@pytest.mark.parametrize("missing", ["title_ar", "body_ar"])
def test_arabic_is_required(as_user, publisher, missing):
    data = {key: value for key, value in POST.items() if key != missing}
    assert as_user(publisher).post("/api/content/posts/", data).status_code == 400


def test_english_is_optional_and_stored(as_user, publisher):
    data = {**POST, "title_en": "News", "body_en": "Body"}
    response = as_user(publisher).post("/api/content/posts/", data)
    assert response.data["title_en"] == "News"


def test_publishing_is_logged_without_the_words(as_user, publisher):
    as_user(publisher).post("/api/content/posts/", POST)
    event = AuditEvent.objects.get(action="post.published")
    assert event.actor_id == publisher.pk
    assert "نص الخبر" not in str(event.detail) + str(event.changed_fields)


def test_a_failed_log_entry_undoes_the_post(as_user, publisher):
    with mock.patch("audit.services.AuditEvent.objects.create", side_effect=DatabaseError("x")):
        with pytest.raises(DatabaseError):
            as_user(publisher).post("/api/content/posts/", POST)
    assert not Post.objects.exists()


def test_signed_out_visitors_and_no_consent_get_nothing(api, as_user, make_user, publisher):
    as_user(publisher).post("/api/content/posts/", POST)
    assert api.get("/api/content/posts/").status_code == 401
    assert api.get("/api/content/schedule/upcoming/").status_code == 401
    user = make_user(email="noconsent@example.test", consent=False)
    assert as_user(user).get("/api/content/posts/").status_code == 403
    assert as_user(user).get("/api/content/schedule/upcoming/").status_code == 403


def test_posts_stay_inside_their_church(as_user, publisher, make_user, other_church):
    post = as_user(publisher).post("/api/content/posts/", POST).data
    fake_wording(other_church)
    stranger = as_user(
        make_user(
            email="stranger@example.test",
            role="office",
            is_publisher=True,
            church=other_church,
        )
    )
    assert stranger.get("/api/content/posts/").data["count"] == 0
    assert stranger.get(f"/api/content/posts/{post['id']}/").status_code == 404
    assert stranger.patch(f"/api/content/posts/{post['id']}/", {"title_ar": "x"}).status_code == 404
    assert stranger.post(f"/api/content/posts/{post['id']}/withdraw/").status_code == 404


def test_editing_a_post_works_and_is_logged(as_user, publisher):
    client = as_user(publisher)
    post = client.post("/api/content/posts/", POST).data
    response = client.patch(f"/api/content/posts/{post['id']}/", {"title_ar": "جديد"})
    assert response.data["title_ar"] == "جديد"
    assert AuditEvent.objects.get(action="post.changed").changed_fields == ["title_ar"]


def test_a_withdrawn_post_is_hidden_from_everyone(as_user, publisher, member):
    client = as_user(publisher)
    post = client.post("/api/content/posts/", POST).data
    assert client.post(f"/api/content/posts/{post['id']}/withdraw/").status_code == 204
    assert as_user(member).get("/api/content/posts/").data["count"] == 0
    assert as_user(member).get(f"/api/content/posts/{post['id']}/").status_code == 404
    assert client.post(f"/api/content/posts/{post['id']}/withdraw/").status_code == 404
    assert AuditEvent.objects.filter(action="post.withdrawn").count() == 1


# Photos


def test_a_photo_needs_consent_and_a_description(as_user, publisher, private_media):
    client = as_user(publisher)
    no_consent = with_photo()
    del no_consent["photo_consent_confirmed"]
    assert publish(client, no_consent).status_code == 400
    assert publish(client, with_photo(photo_consent_confirmed="false")).status_code == 400
    assert publish(client, with_photo(photo_description="")).status_code == 400
    assert not Post.objects.exists()
    assert stored_files(private_media) == []


@pytest.mark.parametrize(
    ("content", "name", "kind"),
    [
        (b"not an image at all", "photo.jpg", "image/jpeg"),
        (b"<script>alert(1)</script>", "photo.jpg", "image/jpeg"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "a.svg", "image/svg+xml"),
        (b"#!/bin/sh\necho hi\n", "photo.png", "image/png"),
        (image_bytes("GIF"), "photo.gif", "image/gif"),
        (image_bytes("BMP"), "photo.jpg", "image/jpeg"),
        (image_bytes()[:40], "photo.jpg", "image/jpeg"),
    ],
)
def test_files_that_are_not_allowed_images_are_refused(
    as_user, publisher, private_media, content, name, kind
):
    response = publish(as_user(publisher), with_photo(photo=upload(content, name, kind)))
    assert response.status_code == 400
    assert "photo" in response.data
    assert stored_files(private_media) == []


def test_an_oversized_file_is_refused(as_user, publisher):
    big = image_bytes() + b"\0" * (5 * 1024 * 1024 + 1)
    response = publish(as_user(publisher), with_photo(photo=upload(big)))
    assert response.status_code == 400


def test_huge_dimensions_are_refused_before_decoding(as_user, publisher):
    huge = image_bytes("PNG", size=(7000, 7000), compress_level=9)
    response = publish(as_user(publisher), with_photo(photo=upload(huge, "h.png", "image/png")))
    assert response.status_code == 400


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_allowed_formats_become_a_clean_jpeg(as_user, publisher, private_media, fmt):
    data = image_bytes(fmt)
    assert publish(as_user(publisher), with_photo(photo=upload(data))).status_code == 201
    [stored] = stored_files(private_media)
    assert stored.suffix == ".jpg"
    with Image.open(stored) as image:
        assert image.format == "JPEG"


def test_location_and_camera_data_are_removed(as_user, publisher, private_media):
    exif = Image.Exif()
    exif[0x010F] = "FAKE Camera Maker"
    gps = exif.get_ifd(0x8825)
    gps[1] = "N"
    gps[2] = (30.0, 2.0, 40.0)
    original = image_bytes(exif=exif)
    with Image.open(BytesIO(original)) as image:
        assert image.getexif().get_ifd(0x8825)
    assert b"FAKE Camera Maker" in original

    assert publish(as_user(publisher), with_photo(photo=upload(original))).status_code == 201
    [stored] = stored_files(private_media)
    assert b"FAKE Camera Maker" not in stored.read_bytes()
    assert b"Exif" not in stored.read_bytes()
    with Image.open(stored) as image:
        assert not dict(image.getexif())


def test_sideways_photos_are_turned_upright_before_the_data_goes(
    as_user, publisher, private_media
):
    exif = Image.Exif()
    exif[0x0112] = 6
    original = image_bytes(size=(40, 30), exif=exif)
    publish(as_user(publisher), with_photo(photo=upload(original)))
    [stored] = stored_files(private_media)
    with Image.open(stored) as image:
        assert image.size == (30, 40)


def test_large_photos_are_shrunk(as_user, publisher, private_media):
    publish(as_user(publisher), with_photo(photo=upload(image_bytes(size=(3000, 2000)))))
    [stored] = stored_files(private_media)
    with Image.open(stored) as image:
        assert max(image.size) == 1600


def test_the_file_gets_a_random_name_and_no_public_address(as_user, publisher, private_media):
    response = publish(as_user(publisher), with_photo(photo=upload(name="my family.jpg")))
    [stored] = stored_files(private_media)
    assert "family" not in stored.name
    assert stored.name not in str(response.data)
    assert "photo" not in response.data
    photo = Post.objects.get().photo
    with pytest.raises(ValueError, match="no public"):
        photo.storage.url(photo.name)


def test_members_get_the_photo_but_outsiders_never_do(
    api, as_user, publisher, member, make_user, other_church
):
    post = publish(as_user(publisher), with_photo()).data
    url = f"/api/content/posts/{post['id']}/photo/"
    response = as_user(member).get(url)
    assert response.status_code == 200
    assert response["Content-Type"] == "image/jpeg"

    assert api.get(url).status_code == 401
    fake_wording(other_church)
    stranger = make_user(email="stranger@example.test", church=other_church)
    assert as_user(stranger).get(url).status_code == 404
    no_consent = make_user(email="noconsent@example.test", consent=False)
    assert as_user(no_consent).get(url).status_code == 403
    blocked = make_user(email="blocked@example.test", status="suspended")
    assert as_user(blocked).get(url).status_code == 403


def test_a_guessed_photo_address_fails(as_user, member):
    url = "/api/content/posts/00000000-0000-0000-0000-000000000000/photo/"
    assert as_user(member).get(url).status_code == 404


def test_withdrawing_deletes_the_photo_for_good(as_user, publisher, member, private_media):
    client = as_user(publisher)
    post = publish(client, with_photo()).data
    assert len(stored_files(private_media)) == 1
    client.post(f"/api/content/posts/{post['id']}/withdraw/")
    assert stored_files(private_media) == []
    assert as_user(member).get(f"/api/content/posts/{post['id']}/photo/").status_code == 404


def test_replacing_or_removing_a_photo_deletes_the_old_file(as_user, publisher, private_media):
    client = as_user(publisher)
    post = publish(client, with_photo()).data
    url = f"/api/content/posts/{post['id']}/"
    first = stored_files(private_media)[0].name

    response = client.patch(
        url,
        {"photo": upload(), "photo_consent_confirmed": "true"},
        format="multipart",
    )
    assert response.status_code == 200
    [second] = stored_files(private_media)
    assert second.name != first

    response = client.patch(url, {"remove_photo": True})
    assert response.data["has_photo"] is False
    assert response.data["photo_description"] == ""
    assert stored_files(private_media) == []


def test_a_new_photo_on_edit_needs_consent_again(as_user, publisher):
    client = as_user(publisher)
    post = publish(client, with_photo()).data
    response = client.patch(
        f"/api/content/posts/{post['id']}/", {"photo": upload()}, format="multipart"
    )
    assert response.status_code == 400


# Schedule


def item(church, **overrides):
    fields = {
        "kind": "liturgy",
        "title_ar": "قداس",
        "date": date(2027, 1, 3),
        "start_time": time(8, 0),
        "repeats_weekly": True,
    }
    return ScheduleItem.objects.create(church=church, **{**fields, **overrides})


def at(year, month, day, hour=6):
    return datetime(year, month, day, hour, tzinfo=CAIRO)


def days_of(church, now):
    return [day for day, _ in upcoming(church.pk, now=now)]


def test_repeats_fall_on_the_same_weekday(church):
    item(church)
    days = days_of(church, at(2027, 1, 1))
    assert days[:3] == [date(2027, 1, 3), date(2027, 1, 10), date(2027, 1, 17)]
    assert all(day.weekday() == 6 for day in days)
    assert days[-1] <= date(2027, 1, 1) + timedelta(days=60)


def test_a_weekly_service_keeps_its_hour_across_a_clock_change(church):
    # Egypt moves its clocks in late April, inside this window.
    item(church, date=date(2027, 4, 4))
    rows = upcoming(church.pk, now=at(2027, 4, 1))
    assert len(rows) > 6
    assert all(found.start_time == time(8, 0) for _, found in rows)
    assert all(day.weekday() == 6 for day, _ in rows)


def test_repeats_started_long_ago_still_land_on_the_right_day(church):
    item(church, date=date(2020, 1, 5))
    assert days_of(church, at(2027, 1, 4))[0] == date(2027, 1, 10)


def test_one_off_entries_appear_once_and_past_ones_go(church):
    item(church, repeats_weekly=False, date=date(2027, 2, 1))
    assert days_of(church, at(2027, 1, 20)) == [date(2027, 2, 1)]
    assert days_of(church, at(2027, 2, 2)) == []


def test_todays_service_disappears_once_it_is_over(church):
    item(church, repeats_weekly=False, end_time=time(10, 0))
    assert days_of(church, at(2027, 1, 3, hour=9)) == [date(2027, 1, 3)]
    assert days_of(church, at(2027, 1, 3, hour=11)) == []


def test_the_last_date_is_respected(church):
    item(church, last_date=date(2027, 1, 17))
    assert days_of(church, at(2027, 1, 1)) == [
        date(2027, 1, 3),
        date(2027, 1, 10),
        date(2027, 1, 17),
    ]


def test_cancelling_removes_one_date_only(as_user, publisher, church):
    found = item(church, date=timezone.localdate() + timedelta(days=1))
    client = as_user(publisher)
    target = found.date + timedelta(days=7)
    url = f"/api/content/schedule/items/{found.pk}/cancel/"
    assert client.post(url, {"date": target.isoformat()}).status_code == 204
    days = [row["date"] for row in client.get("/api/content/schedule/upcoming/").data]
    assert target not in days
    assert found.date in days
    assert found.date + timedelta(days=14) in days
    assert ScheduleCancellation.objects.count() == 1


def test_only_real_dates_can_be_cancelled(as_user, publisher, church):
    found = item(church)
    url = f"/api/content/schedule/items/{found.pk}/cancel/"
    response = as_user(publisher).post(url, {"date": "2027-01-04"})
    assert response.status_code == 400


def schedule_data(**overrides):
    return {
        "kind": "class",
        "title_ar": "درس",
        "date": "2027-03-01",
        "start_time": "18:00",
        "end_time": "19:00",
        **overrides,
    }


def test_a_named_publisher_can_add_edit_and_remove(as_user, publisher):
    client = as_user(publisher)
    created = client.post("/api/content/schedule/items/", schedule_data())
    assert created.status_code == 201
    url = f"/api/content/schedule/items/{created.data['id']}/"
    assert client.patch(url, {"place": "FAKE hall"}).data["place"] == "FAKE hall"
    assert client.delete(url).status_code == 204
    assert not ScheduleItem.objects.exists()
    actions = set(AuditEvent.objects.values_list("action", flat=True))
    assert actions >= {"schedule.created", "schedule.changed", "schedule.removed"}


@pytest.mark.parametrize(
    "bad",
    [
        {"end_time": "17:00"},
        {"last_date": "2027-02-01"},
        {"kind": "party"},
        {"title_ar": ""},
        {"date": "soon"},
    ],
)
def test_bad_schedule_entries_are_refused(as_user, publisher, bad):
    response = as_user(publisher).post("/api/content/schedule/items/", schedule_data(**bad))
    assert response.status_code == 400


@pytest.mark.parametrize(
    ("role", "named"),
    [("member", True), ("servant", True), ("office", False), ("priest", False)],
)
def test_others_cannot_change_the_schedule(as_user, make_user, church, role, named):
    found = item(church)
    client = as_user(make_user(email="caller@example.test", role=role, is_publisher=named))
    assert client.post("/api/content/schedule/items/", schedule_data()).status_code == 403
    url = f"/api/content/schedule/items/{found.pk}/"
    assert client.patch(url, {"place": "x"}).status_code == 403
    assert client.delete(url).status_code == 403
    assert client.post(f"{url}cancel/", {"date": "2027-01-03"}).status_code == 403


def test_everyone_signed_in_can_read_the_schedule(as_user, make_user, church):
    item(church, date=timezone.localdate() + timedelta(days=1))
    for role in ("member", "servant", "office", "priest"):
        client = as_user(make_user(email=f"{role}@example.test", role=role))
        rows = client.get("/api/content/schedule/upcoming/").data
        assert rows
        assert rows[0]["title_ar"] == "قداس"


def test_another_churchs_schedule_is_unreachable(as_user, publisher, church, other_church):
    theirs = item(other_church, date=timezone.localdate() + timedelta(days=1))
    client = as_user(publisher)
    assert client.get("/api/content/schedule/upcoming/").data == []
    assert client.get("/api/content/schedule/items/").data["count"] == 0
    url = f"/api/content/schedule/items/{theirs.pk}/"
    assert client.patch(url, {"place": "x"}).status_code == 404
    assert client.delete(url).status_code == 404
    assert client.post(f"{url}cancel/", {"date": "2027-01-03"}).status_code == 404
    assert ScheduleItem.objects.filter(pk=theirs.pk).exists()
