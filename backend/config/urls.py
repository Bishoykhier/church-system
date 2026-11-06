from django.urls import include, path

from core.views import health

urlpatterns = [
    path("api/health/", health, name="health"),
    path("api/auth/", include("accounts.urls")),
    path("api/register/", include("register.urls")),
    path("api/joining/", include("joining.urls")),
    path("api/content/", include("content.urls")),
    path("api/bible/", include("bible.urls")),
]
