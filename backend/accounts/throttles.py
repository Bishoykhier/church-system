import hashlib

from rest_framework.throttling import SimpleRateThrottle

from accounts.models import normalize_identifier


class AuthIPThrottle(SimpleRateThrottle):
    """Limit by IP address. Generous, because a whole church can share one Wi-Fi network."""

    scope = "auth_ip"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class _SubmittedAccountThrottle(SimpleRateThrottle):
    """Limit by the account named in the request, whether or not that account exists."""

    field = None

    def get_cache_key(self, request, view):
        data = request.data if isinstance(request.data, dict) else {}
        value = data.get(self.field)
        identifier = normalize_identifier(value) if isinstance(value, str) else None
        if identifier is None:
            return None
        ident = hashlib.sha256(identifier.encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": ident}


class LoginAccountThrottle(_SubmittedAccountThrottle):
    scope = "login_account"
    field = "identifier"


class ResetAccountThrottle(_SubmittedAccountThrottle):
    scope = "reset_account"
    field = "email"


class JoinEmailThrottle(_SubmittedAccountThrottle):
    scope = "join_email"
    field = "email"


class SensitiveUserThrottle(SimpleRateThrottle):
    """Limit password guesses from inside a signed-in session."""

    scope = "sensitive"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": request.user.pk}
