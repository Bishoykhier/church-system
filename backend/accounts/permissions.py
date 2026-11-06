from rest_framework.permissions import BasePermission

from accounts.policy import is_allowed, same_church
from joining.models import ConsentRecord


def has_consent(user):
    return ConsentRecord.objects.filter(user=user).exists()


def requires(action):
    """Build a DRF permission that checks the rule table, consent, and any record's church."""

    class RequiresAction(BasePermission):
        def has_permission(self, request, view):
            return is_allowed(request.user, action) and has_consent(request.user)

        def has_object_permission(self, request, view, obj):
            return is_allowed(request.user, action) and same_church(request.user, obj)

    return RequiresAction
