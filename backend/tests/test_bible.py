import json
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from audit.models import AuditEvent
from bible.importer import BibleImportError, parse_usfm, read_directory
from bible.management.commands.import_bible import DATA
from bible.models import Book, Bookmark, ChurchBibleApproval, Translation, Verse
from churches.models import Church
from register.search import normalize_search

GENESIS = """\\id GEN
\\h Genesis
\\toc1 Genesis
\\mt1 Genesis
\\c 1
\\s1 A modern heading
\\p
\\v 1 \\w In|strong="H1"\\w* the beginning\\f + \\fr 1:1 \\ft A note\\f*.
\\v 2 And \\add the\\add* earth,
\\q1 was without form.
\\c 2
\\d A title
\\v 1 Thus the heavens.
"""
EXPECTED = {"GEN": {"chapters": 2, "verses": 3}}


def write_translation(folder, usfm=GENESIS, books=None, code="fake-en"):
    folder.mkdir(exist_ok=True)
    (folder / "01-GEN.usfm").write_text(usfm, encoding="utf-8")
    manifest = {
        "code": code,
        "name_ar": "ترجمة تجريبية",
        "name_en": "FAKE translation",
        "language": "en",
        "source_url": "https://example.test/",
        "licence": "FAKE",
        "books": books or EXPECTED,
    }
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return folder


@pytest.fixture
def translation(db):
    found = Translation.objects.create(
        code="fake-ar",
        name_ar="ترجمة",
        name_en="FAKE",
        language="ar",
        source_url="https://example.test/",
        licence="FAKE",
    )
    genesis = Book.objects.create(
        translation=found, code="GEN", position=0, name="التكوين", chapter_count=2
    )
    tobit = Book.objects.create(
        translation=found,
        code="TOB",
        position=1,
        name="طوبيا",
        chapter_count=1,
        is_deuterocanonical=True,
    )
    rows = [
        (genesis, 1, 1, "فِي ٱلْبَدْءِ خَلَقَ ٱللهُ"),
        (genesis, 1, 2, "وَكَانَتِ ٱلْأَرْضُ خَرِبَةً"),
        (genesis, 2, 1, "فَأُكْمِلَتِ ٱلسَّمَاوَاتُ"),
        (tobit, 1, 1, "سفر طوبيا الأرض"),
    ]
    for book, chapter, number, text in rows:
        Verse.objects.create(
            book=book,
            chapter=chapter,
            number=number,
            text=text,
            search_text=normalize_search(text),
        )
    return found


@pytest.fixture
def approved(translation, church):
    return ChurchBibleApproval.objects.create(
        church=church, translation=translation, approved_by="FAKE Priest"
    )


# Reading the source files


def test_parser_keeps_scripture_and_drops_everything_else():
    book = parse_usfm(GENESIS)
    assert book.code == "GEN"
    assert book.name == "Genesis"
    assert book.verses == [
        (1, 1, "In the beginning."),
        (1, 2, "And the earth, was without form."),
        (2, 0, "A title"),
        (2, 1, "Thus the heavens."),
    ]
    assert book.verse_count == 3
    assert book.chapter_count == 2


@pytest.mark.parametrize(
    ("usfm", "reason"),
    [
        ("\\id GEN\n\\h G\n\\c 1\n\\zz new\n\\v 1 x\n", "unknown marker"),
        ("\\id GEN\n\\h G\n\\v 1 x\n", "before any chapter"),
        ("\\id GEN\n\\c 1\n\\v 1 x\n", "missing a book"),
        ("\\id XXX\n\\h G\n\\c 1\n\\v 1 x\n", "known book"),
        ("\\id GEN\n\\h G\n\\c 1\n\\v 1 \n", "no text"),
        ("\\id GEN\n\\h G\nloose words\n", "outside a verse"),
        ("\\id GEN\n\\h G\n\\c 1\n\\v 1 x\n\\v 1 y\n", "appears twice"),
        ("\\id PSA\n\\h P\n\\c 1\n\\d a\n\\v 1 x\n\\d b\n\\v 2 y\n", "appears twice"),
    ],
)
def test_parser_refuses_files_it_cannot_trust(usfm, reason):
    with pytest.raises(BibleImportError, match=reason):
        parse_usfm(usfm)


def test_a_psalm_title_over_two_lines_stays_one_title():
    book = parse_usfm("\\id PSA\n\\h P\n\\c 56\n\\d first part\n\\d second part\n\\v 1 x\n")
    assert book.verses == [(56, 0, "first part second part"), (56, 1, "x")]


def test_wrong_verse_counts_are_refused(tmp_path):
    folder = write_translation(tmp_path / "t", books={"GEN": {"chapters": 2, "verses": 99}})
    with pytest.raises(BibleImportError, match="manifest expects"):
        read_directory(folder)


def test_a_missing_or_extra_book_is_refused(tmp_path):
    books = {**EXPECTED, "EXO": {"chapters": 1, "verses": 1}}
    with pytest.raises(BibleImportError, match="don't match"):
        read_directory(write_translation(tmp_path / "t", books=books))


def test_a_folder_without_a_manifest_is_refused(tmp_path):
    with pytest.raises(BibleImportError, match="no manifest"):
        read_directory(tmp_path)


@pytest.mark.parametrize(("code", "books"), [("arb-vd", 66), ("eng-kjv", 80)])
def test_the_supplied_bible_files_match_their_manifests(code, books):
    manifest, parsed = read_directory(DATA / code)
    assert len(parsed) == books
    assert manifest["licence"]
    assert manifest["source_url"].startswith("https://ebible.org/")


def test_the_arabic_text_has_no_deuterocanon_and_books_stay_in_order():
    _, parsed = read_directory(DATA / "arb-vd")
    assert parsed[0].code == "GEN"
    assert parsed[-1].code == "REV"
    assert not {"TOB", "JDT", "SIR", "WIS"} & {book.code for book in parsed}


def test_import_command_loads_a_translation_once(db, tmp_path):
    folder = write_translation(tmp_path / "t")
    call_command("import_bible", str(folder), stdout=StringIO())
    assert Verse.objects.filter(book__translation__code="fake-en").count() == 4
    assert not ChurchBibleApproval.objects.exists()
    with pytest.raises(CommandError, match="already loaded"):
        call_command("import_bible", str(folder), stdout=StringIO())


# Approval


def test_unapproved_translations_stay_invisible(as_user, member, translation):
    client = as_user(member)
    assert client.get("/api/bible/translations/").data == []
    assert client.get("/api/bible/fake-ar/books/").status_code == 404
    assert client.get("/api/bible/fake-ar/GEN/1/").status_code == 404
    assert client.get("/api/bible/fake-ar/search/", {"q": "البدء"}).status_code == 404


def test_approval_applies_to_one_church_only(as_user, make_user, approved, other_church):
    stranger = make_user(email="stranger@example.test", church=other_church)
    client = as_user(stranger)
    assert client.get("/api/bible/translations/").data == []
    assert client.get("/api/bible/fake-ar/GEN/1/").status_code == 404


def test_approve_command_records_who_and_is_logged(church, translation):
    call_command(
        "approve_bible",
        church.name,
        "fake-ar",
        "--approved-by",
        "FAKE Priest",
        stdout=StringIO(),
    )
    assert ChurchBibleApproval.objects.get(church=church).approved_by == "FAKE Priest"
    assert AuditEvent.objects.filter(action="bible.approved").count() == 1


def test_approve_command_needs_a_name_and_known_books(church, translation):
    with pytest.raises(CommandError):
        call_command("approve_bible", church.name, "fake-ar", stdout=StringIO())
    with pytest.raises(CommandError, match="doesn't have"):
        call_command(
            "approve_bible",
            church.name,
            "fake-ar",
            "--approved-by",
            "FAKE",
            "--exclude",
            "ZZZ",
            stdout=StringIO(),
        )


def test_excluded_books_disappear_everywhere(as_user, member, approved):
    approved.excluded_books = ["TOB"]
    approved.save()
    client = as_user(member)
    codes = [book["code"] for book in client.get("/api/bible/fake-ar/books/").data]
    assert codes == ["GEN"]
    assert client.get("/api/bible/fake-ar/TOB/1/").status_code == 404
    assert client.get("/api/bible/fake-ar/GEN/2/").data["next"] is None
    assert client.get("/api/bible/fake-ar/search/", {"q": "الارض"}).data["count"] == 1


# Reading


def test_signed_out_visitors_get_nothing(api, approved):
    assert api.get("/api/bible/translations/").status_code == 401
    assert api.get("/api/bible/fake-ar/GEN/1/").status_code == 401


def test_every_role_can_read(as_user, make_user, approved):
    for role in ("member", "servant", "office", "priest"):
        client = as_user(make_user(email=f"{role}@example.test", role=role))
        assert client.get("/api/bible/fake-ar/GEN/1/").status_code == 200


def test_an_account_without_consent_cannot_read(as_user, make_user, approved):
    user = make_user(email="noconsent@example.test", consent=False)
    assert as_user(user).get("/api/bible/translations/").status_code == 403


def test_chapter_gives_its_verses_and_neighbours(as_user, member, approved):
    client = as_user(member)
    data = client.get("/api/bible/fake-ar/GEN/1/").data
    assert [verse["number"] for verse in data["verses"]] == [1, 2]
    assert data["previous"] is None
    assert data["next"] == {"book": "GEN", "chapter": 2}
    data = client.get("/api/bible/fake-ar/GEN/2/").data
    assert data["next"] == {"book": "TOB", "chapter": 1}
    data = client.get("/api/bible/fake-ar/TOB/1/").data
    assert data["previous"] == {"book": "GEN", "chapter": 2}


def test_a_chapter_that_does_not_exist_is_not_found(as_user, member, approved):
    assert as_user(member).get("/api/bible/fake-ar/GEN/99/").status_code == 404


@pytest.mark.parametrize(
    ("typed", "count"),
    [("البدء", 1), ("ٱلْبَدْءِ", 1), ("الارض", 2), ("السماوات", 1), ("nothing", 0)],
)
def test_search_matches_arabic_variants(as_user, member, approved, typed, count):
    response = as_user(member).get("/api/bible/fake-ar/search/", {"q": typed})
    assert response.data["count"] == count


@pytest.mark.parametrize("term", ["a", "", "x" * 101, "bad\x00term"])
def test_unusable_searches_are_refused(as_user, member, approved, term):
    response = as_user(member).get("/api/bible/fake-ar/search/", {"q": term})
    assert response.status_code == 400


# Bookmarks


def bookmark(client, **overrides):
    data = {"translation": "fake-ar", "book": "GEN", "chapter": 1, "number": 2, **overrides}
    return client.post("/api/bible/bookmarks/", data)


def test_bookmarks_are_private_to_each_person(as_user, member, make_user, approved):
    other = as_user(make_user(email="other@example.test"))
    client = as_user(member)
    created = bookmark(client)
    assert created.status_code == 201
    assert len(client.get("/api/bible/bookmarks/").data) == 1
    assert other.get("/api/bible/bookmarks/").data == []
    assert other.delete(f"/api/bible/bookmarks/{created.data['id']}/").status_code == 404
    assert Bookmark.objects.count() == 1


def test_bookmarking_twice_keeps_one(as_user, member, approved):
    client = as_user(member)
    bookmark(client)
    bookmark(client)
    assert Bookmark.objects.count() == 1


def test_deleting_a_bookmark_works(as_user, member, approved):
    client = as_user(member)
    created = bookmark(client)
    assert client.delete(f"/api/bible/bookmarks/{created.data['id']}/").status_code == 204
    assert client.get("/api/bible/bookmarks/").data == []


@pytest.mark.parametrize("overrides", [{"number": 99}, {"chapter": 99}, {"book": "ZZZ"}])
def test_bookmarks_need_a_real_verse(as_user, member, approved, overrides):
    assert bookmark(as_user(member), **overrides).status_code == 404


def test_bookmarks_need_an_approved_translation(as_user, member, translation):
    assert bookmark(as_user(member)).status_code == 404


# Privacy


def test_reading_searching_and_bookmarking_leave_no_audit_trail(as_user, office, approved):
    client = as_user(office)
    client.get("/api/bible/translations/")
    client.get("/api/bible/fake-ar/books/")
    client.get("/api/bible/fake-ar/GEN/1/")
    client.get("/api/bible/fake-ar/search/", {"q": "البدء"})
    created = bookmark(client)
    client.get("/api/bible/bookmarks/")
    client.delete(f"/api/bible/bookmarks/{created.data['id']}/")
    assert not AuditEvent.objects.exists()


def test_another_churchs_person_can_be_approved_separately(as_user, make_user, translation):
    other = Church.objects.create(name="FAKE Second")
    ChurchBibleApproval.objects.create(church=other, translation=translation, approved_by="FAKE")
    user = make_user(email="second@example.test", church=other)
    assert len(as_user(user).get("/api/bible/translations/").data) == 1
