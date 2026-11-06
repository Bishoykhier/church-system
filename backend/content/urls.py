from django.urls import path

from content import views

urlpatterns = [
    path("posts/", views.PostListView.as_view()),
    path("posts/<uuid:pk>/", views.PostDetailView.as_view()),
    path("posts/<uuid:pk>/withdraw/", views.PostWithdrawView.as_view()),
    path("posts/<uuid:pk>/photo/", views.PostPhotoView.as_view()),
    path("schedule/upcoming/", views.UpcomingView.as_view()),
    path("schedule/items/", views.ScheduleItemListView.as_view()),
    path("schedule/items/<uuid:pk>/", views.ScheduleItemDetailView.as_view()),
    path("schedule/items/<uuid:pk>/cancel/", views.ScheduleCancelView.as_view()),
]
