from hashlib import sha1

from django.conf import settings
from rest_framework import throttling
from rest_framework.settings import api_settings

from desecapi import logger, metrics
from desecapi.models import Token


class ScopedRatesThrottle(throttling.ScopedRateThrottle):
    """
    Like DRF's ScopedRateThrottle, but supports several rates per scope, e.g. for burst vs. sustained limit.
    """

    durations = {"s": 1, "m": 60, "2m": 120, "h": 3600, "d": 86400}

    def _parse_rate(self, rate):
        if rate is None:
            return (None, None)
        num, period = rate.split("/")
        num_requests = int(num)
        duration = self.durations[
            "".join(filter(str.isdigit, period)) + next(filter(str.isalpha, period))
        ]
        return (num_requests, duration)

    def parse_rate(self, rates):
        return [self._parse_rate(rate) for rate in rates]

    def allow_request(self, request, view):
        # We can only determine the scope once we're called by the view.  Always allow request if scope not set.
        scope = getattr(view, self.scope_attr, None)
        if not scope:
            return True

        # Determine the allowed request rate as we normally would during
        # the `__init__` call.
        self.scope = scope
        self.rate = self.get_rate()
        if self.rate is None:
            return True

        # Amend scope with optional bucket
        bucket = getattr(view, self.scope_attr + "_bucket", None)
        if bucket is not None:
            self.scope += ":" + sha1(bucket.encode()).hexdigest()

        self.now = self.timer()
        self.num_requests, self.duration = zip(*self.parse_rate(self.rate), strict=True)
        self.key = self.get_cache_key(request, view)
        self.history = {key: [] for key in self.key}
        self.history.update(self.cache.get_many(self.key))

        for num_requests, duration, key in zip(
            self.num_requests, self.duration, self.key, strict=True
        ):
            history = self.history[key]
            # Drop any requests from the history which have now passed the
            # throttle duration
            while history and history[-1] <= self.now - duration:
                history.pop()
            if len(history) >= num_requests:
                # Prepare variables used by the Throttle's wait() method that gets called by APIView.check_throttles()
                self.num_requests, self.duration, self.key, self.history = (
                    num_requests,
                    duration,
                    key,
                    history,
                )
                response = self.throttle_failure()
                metrics.get("desecapi_throttle_failure").labels(
                    request.method, scope, request.user.pk, bucket
                ).inc()
                return response
            self.history[key] = history
        return self.throttle_success()

    def throttle_success(self):
        for key in self.history:
            self.history[key].insert(0, self.now)
        self.cache.set_many(self.history, max(self.duration))
        return True

    # Override the static attribute of the parent class so that we can dynamically apply override settings for testing
    @property
    def THROTTLE_RATES(self):
        return api_settings.DEFAULT_THROTTLE_RATES

    def get_cache_key(self, request, view):
        key = super().get_cache_key(request, view)
        return [f"{key}_{duration}" for duration in self.duration]


class AccountScopedRatesThrottle(ScopedRatesThrottle):
    """
    A second ScopedRatesThrottle, for views that need an account-wide rate on
    top of a bucketed one: it reads its scope from `throttle_scope_account`
    (and a bucket, if any, from `throttle_scope_account_bucket`).
    """

    scope_attr = "throttle_scope_account"


class TokenRateThrottle(throttling.UserRateThrottle):
    """
    Like UserRateThrottle, but limits the number of requests made through a
    single API token, no matter which view is accessed. This contains a
    malfunctioning client (e.g. one that ignores 429 responses) at token level,
    before it can exhaust the account-wide budget (UserRateThrottle) and block
    management of the entire account, including through other tokens or the
    web interface.

    Requests that are not authenticated with an API token are not affected by
    this throttle (they only count towards UserRateThrottle). The rate can be
    configured individually per token (Token.throttle_daily_rate); it can not
    exceed the account-wide limit (enforced on writes by TokenSerializer, and
    additionally capped at request time in get_rate(), e.g. in case the
    account-wide limit was lowered after the token had been configured).
    """

    scope = "token"

    def __init__(self):
        pass  # defer to allow_request() where request object is available

    def allow_request(self, request, view):
        if not isinstance(getattr(request, "auth", None), Token):
            return True  # no token given; UserRateThrottle covers these requests
        self.request = request
        super().__init__()  # gets and parses rate
        return super().allow_request(request, view)

    def get_rate(self):
        token_rate = self.request.auth.throttle_daily_rate
        if token_rate is None:  # .throttle_daily_rate is None; default applies
            return super().get_rate()
        # The per-token rate is validated not to exceed the account-wide limit
        # when it is set (see TokenSerializer). Cap it here as well, in case
        # the account-wide limit was lowered after the token was configured.
        account_rate = (
            getattr(self.request.user, "throttle_daily_rate", None)
            or settings.THROTTLE_DAILY_RATE_ACCOUNT_DEFAULT
        )
        return f"{min(token_rate, account_rate):d}/d"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": request.auth.pk}

    def throttle_failure(self):
        metrics.get("desecapi_throttle_failure").labels(
            self.request.method, self.scope, self.request.user.pk, None
        ).inc()
        return super().throttle_failure()

    # Override the static attribute of the parent class so that we can dynamically apply override settings for testing
    @property
    def THROTTLE_RATES(self):
        return api_settings.DEFAULT_THROTTLE_RATES


class UserRateThrottle(throttling.UserRateThrottle):
    """
    Like DRF's UserRateThrottle, but supports individual rates per user.

    To keep the account manageable when the account-wide daily quota is
    exhausted, two containment mechanisms apply:

    1. For authenticated users, views with an ``account_management*``
       throttle scope (login, token and account management, MFA, ...) are
       exempt from this throttle. They have their own abuse-safe scoped rate
       limits, so accounts remain recoverable: in particular, tokens can
       always be listed and revoked. (Unauthenticated requests to these views
       still count towards the per-IP limit, so anonymous abuse remains
       bounded by the account-wide rate.)
    2. Requests made through management tokens (``perm_manage_tokens``, e.g.
       web interface sessions) draw from a separate budget. Emergency DNS
       management through the web interface therefore remains possible even
       when the regular budget has been exhausted by other tokens (and vice
       versa). Both budgets are individually subject to the same rate;
       accounts that use management tokens can therefore issue up to twice
       the account-wide rate in total. This is a deliberate trade-off in
       favor of account recoverability (see also rate-limits.rst).

    In addition, the account owner is notified by email when the regular
    budget reaches certain thresholds (see NOTIFICATION_THRESHOLDS), so that
    runaway clients can be identified and stopped before the account
    becomes unmanageable.
    """

    # Fractions of the budget at which to send a notification, in percent.
    # Each threshold triggers at most one email per rate-limit window.
    NOTIFICATION_THRESHOLDS = (70, 90)

    def __init__(self):
        pass  # defer to allow_request() where request object is available

    def allow_request(self, request, view):
        if request.user.is_authenticated and self._is_account_management_view(view):
            # Authenticated requests to account management views (login,
            # token management, ...) have their own scoped rate limits.
            # Exempting them from the account-wide quota keeps the account
            # recoverable when the quota is exhausted. Unauthenticated
            # requests continue to count towards the per-IP limit, so that
            # anonymous abuse remains bounded by the account-wide rate.
            return True
        self.request = request
        super().__init__()  # gets and parses rate
        return super().allow_request(request, view)

    @staticmethod
    def _is_account_management_view(view):
        scope = getattr(view, "throttle_scope", None)
        return isinstance(scope, str) and scope.startswith("account_management")

    def get_rate(self):
        try:
            return f"{self.request.user.throttle_daily_rate:d}/d"
        except (
            AttributeError,  # request.user is AnonymousUser
            TypeError,  # .throttle_daily_rate is None
        ):
            return super().get_rate()

    def get_cache_key(self, request, view):
        if request.user.is_authenticated:
            # Management tokens draw from a separate budget so that the
            # account remains manageable through the web interface even when
            # other tokens have exhausted the account-wide quota (and vice
            # versa; see class docstring).
            token = getattr(request, "auth", None)
            scope = (
                "user_management"
                if isinstance(token, Token) and token.perm_manage_tokens
                else self.scope
            )
            return self.cache_format % {"scope": scope, "ident": request.user.pk}
        return super().get_cache_key(request, view)

    def throttle_success(self):
        super().throttle_success()
        try:
            self.notify_quota_threshold()
        except Exception:  # sending a notification must never break the request
            logger.exception("Failed to process quota notification")
        return True

    def notify_quota_threshold(self):
        """
        Queue a notification email when a threshold of the regular
        account-wide budget has just been reached, at most once per threshold
        and rate-limit window. The management budget does not constitute the
        account-wide quota and does not trigger notifications.
        """
        user = self.request.user
        if not user.is_authenticated or "user_management" in self.key:
            return
        for percent in self.NOTIFICATION_THRESHOLDS:
            # Floor (instead of ceil) so that for small budgets, the
            # notification is sent before the budget is exhausted; at least 1,
            # so that a notification is always sent for tiny budgets.
            threshold = max(1, self.num_requests * percent // 100)
            if len(self.history) < threshold:
                continue
            # Mark the threshold as notified; expires with the rate-limit window
            if not self.cache.add(
                f"quota_notification_{user.pk}_{percent}", self.now, self.duration
            ):
                continue  # already notified for this threshold and window
            logger.warning(
                f"Notifying user account {user.pk}: {percent}% of the daily request quota used"
            )
            user.send_email(
                "quota-warning",
                context={
                    "percent": percent,
                    "num_requests": len(self.history),
                    "max_requests": self.num_requests,
                    "tokens": list(
                        user.token_set.filter(last_used__isnull=False)
                        .order_by("-last_used")
                        .values("id", "name", "last_used")[:3]
                    ),
                },
            )

    def throttle_failure(self):
        metrics.get("desecapi_throttle_failure").labels(
            self.request.method,
            # distinguish the management budget from the regular one
            "user_management" if "user_management" in self.key else self.scope,
            self.request.user.pk,
            None,
        ).inc()
        return super().throttle_failure()

    # Override the static attribute of the parent class so that we can dynamically apply override settings for testing
    @property
    def THROTTLE_RATES(self):
        return api_settings.DEFAULT_THROTTLE_RATES
