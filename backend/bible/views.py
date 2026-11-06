"""Reading the Bible. Nothing here writes to the audit log: what someone reads stays private."""

from django.utils.translation import gettext as _
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import requires
from accounts.policy import Action
from bible.models import Book, Bookmark, ChurchBibleApproval, Verse
from register.search import normalize_search
from register.views import SEARCH_MAX_LENGTH, SEARCH_MIN_LENGTH, Pagination


class BibleView(APIView):
    def get_permissions(self):
        return [requires(Action.BIBLE_READ)()]

    def approval(self, code):
        """A translation that isn't approved for this church reads as though it doesn't exist."""
        found = (
            ChurchBibleApproval.objects.select_related("translation")
            .filter(church_id=self.request.user.church_id, translation__code=code)
            .first()
        )
        if found is None:
            raise NotFound
        return found

    def books(self, approval):
        return Book.objects.filter(translation=approval.translation).exclude(
            code__in=approval.excluded_books
        )

    def book(self, approval, code):
        found = self.books(approval).filter(code=code).first()
        if found is None:
            raise NotFound
        return found


class TranslationsView(BibleView):
    def get(self, request):
        approvals = ChurchBibleApproval.objects.select_related("translation").filter(
            church_id=request.user.church_id
        )
        return Response(
            [
                {
                    "code": approval.translation.code,
                    "name_ar": approval.translation.name_ar,
                    "name_en": approval.translation.name_en,
                    "language": approval.translation.language,
                }
                for approval in approvals
            ]
        )


class BooksView(BibleView):
    def get(self, request, code):
        return Response(
            [
                {
                    "code": book.code,
                    "name": book.name,
                    "chapters": book.chapter_count,
                    "is_deuterocanonical": book.is_deuterocanonical,
                }
                for book in self.books(self.approval(code))
            ]
        )


class ChapterView(BibleView):
    def get(self, request, code, book, chapter):
        approval = self.approval(code)
        found = self.book(approval, book)
        verses = Verse.objects.filter(book=found, chapter=chapter).order_by("number")
        if not verses:
            raise NotFound
        books = list(self.books(approval))
        index = next(i for i, candidate in enumerate(books) if candidate.pk == found.pk)
        return Response(
            {
                "translation": approval.translation.code,
                "language": approval.translation.language,
                "book": found.code,
                "name": found.name,
                "chapter": chapter,
                "chapters": found.chapter_count,
                "verses": [{"number": v.number, "text": v.text} for v in verses],
                "previous": self._previous(books, index, chapter),
                "next": self._next(books, index, chapter),
            }
        )

    def _previous(self, books, index, chapter):
        if chapter > 1:
            return {"book": books[index].code, "chapter": chapter - 1}
        if index > 0:
            return {"book": books[index - 1].code, "chapter": books[index - 1].chapter_count}
        return None

    def _next(self, books, index, chapter):
        if chapter < books[index].chapter_count:
            return {"book": books[index].code, "chapter": chapter + 1}
        if index + 1 < len(books):
            return {"book": books[index + 1].code, "chapter": 1}
        return None


class SearchView(BibleView):
    def get(self, request, code):
        approval = self.approval(code)
        term = request.query_params.get("q", "").strip()
        if len(term) > SEARCH_MAX_LENGTH or "\x00" in term:
            raise ValidationError({"q": _("This search can't be used.")})
        key = normalize_search(term)
        if len(key) < SEARCH_MIN_LENGTH:
            raise ValidationError({"q": _("Search for at least 2 characters.")})
        verses = (
            Verse.objects.filter(book__in=self.books(approval), search_text__contains=key)
            .exclude(number=0)
            .select_related("book")
            .order_by("book__position", "chapter", "number")
        )
        paginator = Pagination()
        page = paginator.paginate_queryset(verses, request, view=self)
        return paginator.get_paginated_response(
            [
                {
                    "book": verse.book.code,
                    "name": verse.book.name,
                    "chapter": verse.chapter,
                    "number": verse.number,
                    "text": verse.text,
                }
                for verse in page
            ]
        )


class BookmarkSerializer(serializers.Serializer):
    translation = serializers.CharField(max_length=20)
    book = serializers.CharField(max_length=3)
    chapter = serializers.IntegerField(min_value=1)
    number = serializers.IntegerField(min_value=1)


class BookmarksView(BibleView):
    def _row(self, bookmark):
        found = (
            Book.objects.filter(
                translation__code=bookmark.translation_code, code=bookmark.book_code
            )
            .values_list("name", flat=True)
            .first()
        )
        return {
            "id": bookmark.pk,
            "translation": bookmark.translation_code,
            "book": bookmark.book_code,
            "name": found or bookmark.book_code,
            "chapter": bookmark.chapter,
            "number": bookmark.number,
        }

    def get(self, request):
        bookmarks = Bookmark.objects.filter(user=request.user)
        return Response([self._row(bookmark) for bookmark in bookmarks])

    def post(self, request):
        serializer = BookmarkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        book = self.book(self.approval(data["translation"]), data["book"])
        if not Verse.objects.filter(book=book, chapter=data["chapter"], number=data["number"]):
            raise NotFound
        bookmark, _created = Bookmark.objects.get_or_create(
            user=request.user,
            translation_code=data["translation"],
            book_code=data["book"],
            chapter=data["chapter"],
            number=data["number"],
            defaults={"church_id": request.user.church_id},
        )
        return Response(self._row(bookmark), status=status.HTTP_201_CREATED)


class BookmarkDetailView(BibleView):
    def delete(self, request, pk):
        deleted, _details = Bookmark.objects.filter(user=request.user, pk=pk).delete()
        if not deleted:
            raise NotFound
        return Response(status=status.HTTP_204_NO_CONTENT)
