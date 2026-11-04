from django.urls import path

from register import views

urlpatterns = [
    path("me/", views.MyRecordView.as_view(), name="register-me"),
    path("me/family/", views.MyFamilyView.as_view(), name="register-me-family"),
    path("me/sacraments/", views.MySacramentsView.as_view(), name="register-me-sacraments"),
    path(
        "me/change-requests/",
        views.MyChangeRequestsView.as_view(),
        name="register-me-change-requests",
    ),
    path("persons/", views.PersonListView.as_view(), name="register-persons"),
    path("persons/<uuid:pk>/", views.PersonDetailView.as_view(), name="register-person"),
    path("persons/<uuid:pk>/leave/", views.PersonLeaveView.as_view(), name="register-person-leave"),
    path(
        "persons/<uuid:pk>/deceased/",
        views.PersonDeceasedView.as_view(),
        name="register-person-deceased",
    ),
    path("families/", views.FamilyListView.as_view(), name="register-families"),
    path("families/<uuid:pk>/", views.FamilyDetailView.as_view(), name="register-family"),
    path("sacraments/", views.SacramentListView.as_view(), name="register-sacraments"),
    path("sacraments/<uuid:pk>/", views.SacramentDetailView.as_view(), name="register-sacrament"),
    path(
        "change-requests/",
        views.ChangeRequestListView.as_view(),
        name="register-change-requests",
    ),
    path(
        "change-requests/<uuid:pk>/approve/",
        views.ChangeRequestApproveView.as_view(),
        name="register-change-request-approve",
    ),
    path(
        "change-requests/<uuid:pk>/decline/",
        views.ChangeRequestDeclineView.as_view(),
        name="register-change-request-decline",
    ),
]
