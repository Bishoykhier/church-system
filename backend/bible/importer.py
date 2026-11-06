"""Reads Bible text from USFM files, treating them only as text.

The importer is deliberately strict. An unknown line marker, or counts that don't match the
translation's manifest, stops the import instead of silently losing or adding scripture.
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from django.db import transaction

from bible.models import Book, Translation, Verse
from register.search import normalize_search

DEUTEROCANONICAL = {
    "TOB", "JDT", "ESG", "WIS", "SIR", "BAR", "LJE", "S3Y", "SUS", "BEL",
    "1MA", "2MA", "3MA", "4MA", "1ES", "2ES", "MAN", "PS2", "ADE", "DAG",
}  # fmt: skip
PROTOCANONICAL = {
    "GEN", "EXO", "LEV", "NUM", "DEU", "JOS", "JDG", "RUT", "1SA", "2SA", "1KI", "2KI", "1CH",
    "2CH", "EZR", "NEH", "EST", "JOB", "PSA", "PRO", "ECC", "SNG", "ISA", "JER", "LAM", "EZK",
    "DAN", "HOS", "JOL", "AMO", "OBA", "JON", "MIC", "NAM", "HAB", "ZEP", "HAG", "ZEC", "MAL",
    "MAT", "MRK", "LUK", "JHN", "ACT", "ROM", "1CO", "2CO", "GAL", "EPH", "PHP", "COL", "1TH",
    "2TH", "1TI", "2TI", "TIT", "PHM", "HEB", "JAS", "1PE", "2PE", "1JN", "2JN", "3JN", "JUD",
    "REV",
}  # fmt: skip

# Lines that continue the current verse's text.
_CONTINUE = {"p", "m", "nb", "b", "q", "q1", "q2", "q3", "qc", "pi", "pi1", "pi2", "li", "li1"}
# Lines left out. Section headings aren't scripture, and their origin in the sources is unstated.
_IGNORE = {"id", "ide", "h", "toc1", "toc2", "toc3", "mt", "mt1", "mt2", "mt3", "s", "s1", "s2",
           "ms", "ms1", "cl", "qa", "is", "is1", "ip", "r", "rem"}  # fmt: skip

_NOTE = re.compile(r"\\(f|x|fe)\s.*?\\\1\*", re.DOTALL)
_WORD = re.compile(r"\\\+?w\s+([^|\\]*?)(?:\|[^\\]*?)?\\\+?w\*")
_MARKER = re.compile(r"\\\+?[a-z]+[0-9]*\*?")
_LINE = re.compile(r"^\\([a-z]+[0-9]*)\s*(.*)$")


class BibleImportError(Exception):
    pass


@dataclass
class ParsedBook:
    code: str
    name: str
    verses: list = field(default_factory=list)

    @property
    def verse_count(self):
        return sum(1 for _, number, _ in self.verses if number > 0)

    @property
    def chapter_count(self):
        return len({chapter for chapter, _, _ in self.verses})


def _clean(text):
    text = _NOTE.sub("", text)
    text = _WORD.sub(r"\1", text)
    text = _MARKER.sub("", text)
    return " ".join(text.replace("\u200f", "").replace("\u200e", "").split())


def parse_usfm(text, source="file"):
    code = name = None
    chapter = None
    verses = []
    places = set()
    current = None

    def finish():
        nonlocal current
        if current is not None:
            cleaned = _clean(" ".join(current[2]))
            if not cleaned:
                raise BibleImportError(f"{source}: {code} {current[0]}:{current[1]} has no text.")
            place = (current[0], current[1])
            if place in places:
                # A psalm title can run over two lines, which still makes one title.
                if current[1] == 0 and verses[-1][:2] == place:
                    verses[-1] = (*place, f"{verses[-1][2]} {cleaned}")
                    current = None
                    return
                raise BibleImportError(f"{source}: {code} {place[0]}:{place[1]} appears twice.")
            places.add(place)
            verses.append((*place, cleaned))
            current = None

    for raw in text.lstrip("\ufeff").splitlines():
        line = raw.strip()
        if not line:
            continue
        match = _LINE.match(line)
        if match is None:
            if current is None:
                raise BibleImportError(f"{source}: text outside a verse: {line[:40]}")
            current[2].append(line)
            continue
        marker, rest = match.groups()
        if marker == "id":
            code = rest.split()[0] if rest.split() else None
        elif marker == "h":
            name = _clean(rest)
        elif marker == "c":
            finish()
            chapter = int(rest.split()[0])
        elif marker == "v":
            finish()
            if chapter is None:
                raise BibleImportError(f"{source}: a verse comes before any chapter.")
            parts = rest.split(maxsplit=1)
            current = [chapter, int(parts[0]), [parts[1] if len(parts) > 1 else ""]]
        elif marker == "d":
            finish()
            current = [chapter, 0, [rest]]
        elif marker in _CONTINUE:
            if current is not None and current[1] > 0:
                current[2].append(rest)
            elif current is not None:
                finish()
        elif marker in _IGNORE:
            finish()
        else:
            raise BibleImportError(f"{source}: unknown marker \\{marker}.")
    finish()

    if not code or not name:
        raise BibleImportError(f"{source}: missing a book code or name.")
    if code not in PROTOCANONICAL | DEUTEROCANONICAL:
        raise BibleImportError(f"{source}: {code} isn't a known book.")
    return ParsedBook(code=code, name=name, verses=verses)


def read_directory(directory):
    """Read a translation's manifest and books, in the order their file names give."""
    directory = Path(directory)
    manifest_path = directory / "manifest.json"
    if not manifest_path.exists():
        raise BibleImportError(f"{directory} has no manifest.json.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    books = [
        parse_usfm(path.read_text(encoding="utf-8"), path.name)
        for path in sorted(directory.glob("*.usfm"))
    ]
    _check_against_manifest(books, manifest)
    return manifest, books


def _check_against_manifest(books, manifest):
    expected = manifest["books"]
    found = {book.code: book for book in books}
    if len(found) != len(books):
        raise BibleImportError("Two files hold the same book.")
    if set(found) != set(expected):
        difference = sorted(set(found) ^ set(expected))
        raise BibleImportError(f"The books don't match the manifest: {difference}")
    for code, counts in expected.items():
        book = found[code]
        if (book.chapter_count, book.verse_count) != (counts["chapters"], counts["verses"]):
            raise BibleImportError(
                f"{code} has {book.chapter_count} chapters and {book.verse_count} verses, "
                f"but the manifest expects {counts['chapters']} and {counts['verses']}."
            )


@transaction.atomic
def load(manifest, books):
    if Translation.objects.filter(code=manifest["code"]).exists():
        raise BibleImportError(f"{manifest['code']} is already loaded.")
    translation = Translation.objects.create(
        code=manifest["code"],
        name_ar=manifest["name_ar"],
        name_en=manifest["name_en"],
        language=manifest["language"],
        source_url=manifest["source_url"],
        licence=manifest["licence"],
    )
    for position, parsed in enumerate(books):
        book = Book.objects.create(
            translation=translation,
            code=parsed.code,
            position=position,
            name=parsed.name,
            is_deuterocanonical=parsed.code in DEUTEROCANONICAL,
            chapter_count=parsed.chapter_count,
        )
        Verse.objects.bulk_create(
            [
                Verse(
                    book=book,
                    chapter=chapter,
                    number=number,
                    text=text,
                    search_text=normalize_search(text),
                )
                for chapter, number, text in parsed.verses
            ],
            batch_size=1000,
        )
    return translation
