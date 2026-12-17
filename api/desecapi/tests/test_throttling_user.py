import time
from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from desecapi.models import Token, User


class MockView(APIView):
    @property
    def throttle_classes(self):
        # Need to import here so that the module is only loaded once the settings override is in effect
        from desecapi.throttling import UserRateThrottle

        return (UserRateThrottle,)

    def get(self, request):
        return Response("foo")


class AccountManagementMockView(MockView):
    # Login, token management, and account management views have this scope
    throttle_scope = "account_management_passive"


class ThrottlingTestCase(TestCase):
    """
    Based on DRF's test_throttling.py.
    """

    def setUp(self):
        super().setUp()
        self.factory = APIRequestFactory()

    def _test_requests_are_throttled(self, counts, user=None):
        cache.clear()
        request = self.factory.get("/")
        if user is not None:
            force_authenticate(request, user=user)
        with override_settings(
            REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"user": "10/d"}}
        ):
            view = MockView.as_view()
            sum_delay = 0
            for delay, count, max_wait in counts:
                sum_delay += delay
                with mock.patch(
                    "desecapi.throttling.UserRateThrottle.timer",
                    return_value=time.time() + sum_delay,
                ):
                    for _ in range(count):
                        response = view(request)
                        self.assertEqual(response.status_code, status.HTTP_200_OK)

                    response = view(request)
                    self.assertEqual(
                        response.status_code, status.HTTP_429_TOO_MANY_REQUESTS
                    )
                    self.assertTrue(
                        max_wait - 1 <= float(response["Retry-After"]) <= max_wait
                    )

    def test_requests_are_throttled_unauthenticated(self):
        self._test_requests_are_throttled(
            [(0, 10, 86400), (86399, 0, 1), (1, 10, 86400)]
        )

    def test_requests_are_throttled_user(self):
        for email, throttle_daily_rate in [
            ("foo@bar.com", None),
            ("foo@bar.net", 3),
            ("foo@bar.org", 30),
        ]:
            user = User.objects.create_user(
                email=email, password="", throttle_daily_rate=throttle_daily_rate
            )
            self._test_requests_are_throttled(
                [(0, throttle_daily_rate or 10, 86400)], user=user
            )

    def test_account_management_views_exempt_from_user_throttle(self):
        # Login, token management, and account management (throttle_scope
        # account_management*) remain available when the account-wide budget
        # is exhausted, so that accounts remain recoverable (in particular,
        # tokens can always be listed and revoked). These views have their
        # own, abuse-safe scoped rate limits.
        cache.clear()
        user = User.objects.create_user(email="foo@bar.com", password="")
        request = self.factory.get("/")
        force_authenticate(request, user=user)
        with override_settings(
            REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"user": "10/d"}}
        ):
            throttled_view = MockView.as_view()
            recovery_view = AccountManagementMockView.as_view()
            with mock.patch(
                "desecapi.throttling.UserRateThrottle.timer",
                return_value=time.time(),
            ):
                for _ in range(10):
                    self.assertEqual(
                        throttled_view(request).status_code, status.HTTP_200_OK
                    )
                self.assertEqual(
                    throttled_view(request).status_code,
                    status.HTTP_429_TOO_MANY_REQUESTS,
                )
                for _ in range(20):  # user limit does not apply here
                    self.assertEqual(
                        recovery_view(request).status_code, status.HTTP_200_OK
                    )

    def test_management_token_separate_budget(self):
        # Management tokens (perm_manage_tokens, e.g. web interface sessions)
        # draw from a budget separate from regular API tokens, so that the web
        # interface keeps working when a regular token exhausts the
        # account-wide budget (and vice versa).
        cache.clear()
        user = User.objects.create_user(email="foo@bar.com", password="")
        api_token = Token.objects.create(owner=user)
        management_token = Token.objects.create(owner=user, perm_manage_tokens=True)
        with override_settings(
            REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"user": "10/d"}}
        ):
            view = MockView.as_view()
            with mock.patch(
                "desecapi.throttling.UserRateThrottle.timer",
                return_value=time.time(),
            ):
                # exhaust the regular budget via the API token
                request = self.factory.get("/")
                force_authenticate(request, user=user, token=api_token)
                for _ in range(10):
                    self.assertEqual(view(request).status_code, status.HTTP_200_OK)
                self.assertEqual(
                    view(request).status_code, status.HTTP_429_TOO_MANY_REQUESTS
                )

                # the management token has its own budget: the account stays manageable
                request = self.factory.get("/")
                force_authenticate(request, user=user, token=management_token)
                for _ in range(10):
                    self.assertEqual(view(request).status_code, status.HTTP_200_OK)
                self.assertEqual(
                    view(request).status_code, status.HTTP_429_TOO_MANY_REQUESTS
                )

                # the regular budget is still exhausted (separate counters)
                request = self.factory.get("/")
                force_authenticate(request, user=user, token=api_token)
                self.assertEqual(
                    view(request).status_code, status.HTTP_429_TOO_MANY_REQUESTS
                )

    def test_quota_notification_emails(self):
        # The account owner is notified once per threshold (70%, 90%) and
        # rate-limit window, based on the regular account-wide budget.
        cache.clear()
        user = User.objects.create_user(email="foo@bar.com", password="")
        token = Token.objects.create(owner=user, name="runaway-candidate")
        Token.objects.filter(pk=token.pk).update(last_used=timezone.now())
        request = self.factory.get("/")
        force_authenticate(request, user=user, token=token)
        with override_settings(
            REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"user": "10/d"}}
        ):
            view = MockView.as_view()
            with mock.patch(
                "desecapi.throttling.UserRateThrottle.timer",
                return_value=time.time(),
            ):
                mail.outbox = []
                for _ in range(6):
                    self.assertEqual(view(request).status_code, status.HTTP_200_OK)
                self.assertEqual(len(mail.outbox), 0)

                # 7th request reaches 70% -> first notification
                self.assertEqual(view(request).status_code, status.HTTP_200_OK)
                self.assertEqual(len(mail.outbox), 1)
                self.assertIn("70%", mail.outbox[0].subject)
                self.assertIn("runaway-candidate", mail.outbox[0].body)

                # no duplicate notification for this threshold
                self.assertEqual(view(request).status_code, status.HTTP_200_OK)
                self.assertEqual(len(mail.outbox), 1)

                # 9th request reaches 90% -> second notification
                self.assertEqual(view(request).status_code, status.HTTP_200_OK)
                self.assertEqual(len(mail.outbox), 2)
                self.assertIn("90%", mail.outbox[1].subject)

                # 10th request exhausts the budget; no further notification
                self.assertEqual(view(request).status_code, status.HTTP_200_OK)
                self.assertEqual(len(mail.outbox), 2)
                self.assertEqual(
                    view(request).status_code, status.HTTP_429_TOO_MANY_REQUESTS
                )
                self.assertEqual(len(mail.outbox), 2)

    def test_anonymous_account_management_views_count_towards_user_throttle(self):
        # Unauthenticated requests to account management views are NOT exempt
        # from the per-IP user throttle, so that anonymous abuse remains
        # bounded by the account-wide rate (the exemption only exists to keep
        # exhausted accounts recoverable, which only concerns authenticated
        # users).
        cache.clear()
        request = self.factory.get("/")
        with override_settings(
            REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"user": "10/d"}}
        ):
            recovery_view = AccountManagementMockView.as_view()
            with mock.patch(
                "desecapi.throttling.UserRateThrottle.timer",
                return_value=time.time(),
            ):
                for _ in range(10):
                    self.assertEqual(
                        recovery_view(request).status_code, status.HTTP_200_OK
                    )
                self.assertEqual(
                    recovery_view(request).status_code,
                    status.HTTP_429_TOO_MANY_REQUESTS,
                )

    def test_no_quota_notification_for_management_token(self):
        # Requests drawing from the management budget pass the notification
        # thresholds, but do not trigger quota notifications: the management
        # budget does not constitute the account-wide quota.
        cache.clear()
        user = User.objects.create_user(email="foo@bar.com", password="")
        token = Token.objects.create(owner=user, perm_manage_tokens=True)
        request = self.factory.get("/")
        force_authenticate(request, user=user, token=token)
        with override_settings(
            REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"user": "10/d"}}
        ):
            view = MockView.as_view()
            with mock.patch(
                "desecapi.throttling.UserRateThrottle.timer",
                return_value=time.time(),
            ):
                mail.outbox = []
                for _ in range(10):
                    self.assertEqual(view(request).status_code, status.HTTP_200_OK)
                # thresholds (70%, 90%) passed, but no notifications sent
                self.assertEqual(len(mail.outbox), 0)
                self.assertEqual(
                    view(request).status_code, status.HTTP_429_TOO_MANY_REQUESTS
                )
                self.assertEqual(len(mail.outbox), 0)

    def test_no_quota_notification_for_anonymous_requests(self):
        cache.clear()
        request = self.factory.get("/")
        with override_settings(
            REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"user": "10/d"}}
        ):
            view = MockView.as_view()
            with mock.patch(
                "desecapi.throttling.UserRateThrottle.timer",
                return_value=time.time(),
            ):
                mail.outbox = []
                for _ in range(10):
                    self.assertEqual(view(request).status_code, status.HTTP_200_OK)
                self.assertEqual(len(mail.outbox), 0)
