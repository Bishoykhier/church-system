from django.conf import settings
from django.db import models

from churches.models import Church, ChurchOwnedModel
from core.models import BaseModel


class Translation(BaseModel):
    """Shared by every church, and invisible to a church until its priest approves it."""

    code = models.CharField(max_length=20, unique=True)
    name_ar = models.CharField(max_length=200)
    name_en = models.CharField(max_length=200)
    language = models.CharField(max_length=2)
    source_url = models.URLField()
    licence = models.TextField()


class Book(BaseModel):
    translation = models.ForeignKey(Translation, on_delete=models.CASCADE, related_name="books")
    code = models.CharField(max_length=3)
    position = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=100)
    is_deuterocanonical = models.BooleanField(default=False)
    chapter_count = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["translation", "code"], name="one_book_per_code"),
        ]


class Verse(models.Model):
    """Number 0 holds a psalm's title, which comes before its first verse."""

    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="verses")
    chapter = models.PositiveSmallIntegerField()
    number = models.PositiveSmallIntegerField()
    text = models.TextField()
    search_text = models.TextField()

    class Meta:
        ordering = ["book__position", "chapter", "number"]
        constraints = [
            models.UniqueConstraint(
                fields=["book", "chapter", "number"], name="one_verse_per_place"
            ),
        ]


class ChurchBibleApproval(BaseModel):
    """A priest's approval of one translation for one church, and any books left out of it."""

    church = models.ForeignKey(Church, on_delete=models.PROTECT, related_name="+")
    translation = models.ForeignKey(Translation, on_delete=models.CASCADE, related_name="+")
    approved_by = models.CharField(max_length=200)
    excluded_books = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["church", "translation"], name="one_approval_each"),
        ]


class Bookmark(ChurchOwnedModel):
    """Private to one person. It names a place, so it survives a translation being reloaded."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bible_bookmarks"
    )
    translation_code = models.CharField(max_length=20)
    book_code = models.CharField(max_length=3)
    chapter = models.PositiveSmallIntegerField()
    number = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "translation_code", "book_code", "chapter", "number"],
                name="one_bookmark_per_verse",
            ),
        ]
