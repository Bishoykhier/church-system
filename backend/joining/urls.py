from django.urls import path

from joining import views

urlpatterns = [
    path("public/<str:link>/", views.PublicFormView.as_view()),
    path("public/<str:link>/vouchers/", views.PublicVouchersView.as_view()),
    path("public/<str:link>/requests/", views.PublicRequestView.as_view()),
    path("requests/confirm/", views.RequestConfirmView.as_view()),
    path("requests/mine/", views.MyRequestView.as_view()),
    path("requests/cancel/", views.RequestCancelView.as_view()),
    path("invitations/", views.InvitationCreateView.as_view()),
    path("invitations/accept/", views.InvitationAcceptView.as_view()),
    path("vouching/", views.VouchingListView.as_view()),
    path("vouching/<uuid:pk>/vouch/", views.VouchView.as_view()),
    path("vouching/<uuid:pk>/decline/", views.VoucherDeclineView.as_view()),
    path("requests/", views.OfficeRequestListView.as_view()),
    path("requests/<uuid:pk>/", views.OfficeRequestDetailView.as_view()),
    path("requests/<uuid:pk>/approve/", views.ApproveView.as_view()),
    path("requests/<uuid:pk>/decline/", views.OfficeDeclineView.as_view()),
    path("requests/<uuid:pk>/reassign/", views.ReassignView.as_view()),
    path("assisted/", views.AssistedView.as_view()),
    path("assisted/options/", views.AssistedOptionsView.as_view()),
    path("settings/", views.SettingsView.as_view()),
    path("settings/registrations/", views.RegistrationStateView.as_view()),
    path("settings/replace-link/", views.ReplaceLinkView.as_view()),
    path("settings/pause/", views.PauseView.as_view()),
    path("settings/resume/", views.ResumeView.as_view()),
]
