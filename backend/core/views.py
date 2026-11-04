from django.db import DatabaseError, connection
from django.utils.translation import gettext as _
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    """Report whether the app can reach its database, with no private details."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return Response({"status": "unavailable", "message": _("The service is unavailable.")}, 503)
    return Response({"status": "ok", "message": _("The service is running.")})
