from rest_framework.permissions import BasePermission

from accounts.policy import is_allowed, same_church


def requires(action):
    """Build a DRF permission that checks the rule table, and the church of any record."""

    class RequiresAction(BasePermission):
        def has_permission(self, request, view):
            return is_allowed(request.user, action)

        def has_object_permission(self, request, view, obj):
            return is_allowed(request.user, action) and same_church(request.user, obj)

    return RequiresAction
