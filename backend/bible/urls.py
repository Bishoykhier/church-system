from django.urls import path

from bible import views

urlpatterns = [
    path("translations/", views.TranslationsView.as_view()),
    path("bookmarks/", views.BookmarksView.as_view()),
    path("bookmarks/<uuid:pk>/", views.BookmarkDetailView.as_view()),
    path("<str:code>/books/", views.BooksView.as_view()),
    path("<str:code>/search/", views.SearchView.as_view()),
    path("<str:code>/<str:book>/<int:chapter>/", views.ChapterView.as_view()),
]
