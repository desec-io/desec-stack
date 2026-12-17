import time
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from desecapi.models import Token, User


class MockView(APIView):
    @property
    def throttle_classes(self):
        # Need to import here so that the module is only loaded once the settings override is in effect
        from desecapi.throttling import TokenRateThrottle

        return (TokenRateThrottle,)

    def get(self, request):
        return Response("foo")


class TokenThrottlingTestCase(TestCase):
    """
    Based on DRF's test_throttling.py.
    """

    def setUp(self):
        super().setUp()
        self.factory = APIRequestFactory()
        self.user = User.objects.create_user(email="foo@bar.com", password="")

    def _get_token_request(self, token=None):
        request = self.factory.get("/")
        force_authenticate(request, user=self.user, token=token)
        return request

    def _test_requests_are_throttled(self, counts, throttle_daily_rate=None):
        cache.clear()
        token = Token.objects.create(
            owner=self.user, throttle_daily_rate=throttle_daily_rate
        )
        request = self._get_token_request(token)
        with override_settings(
            REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"token": "10/d"}}
        ):
            view = MockView.as_view()
            sum_delay = 0
            for delay, count, max_wait in counts:
                sum_delay += delay
                with mock.patch(
                    "desecapi.throttling.TokenRateThrottle.timer",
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

    def test_requests_are_throttled_token(self):
        self._test_requests_are_throttled(
            [(0, 10, 86400), (86399, 0, 1), (1, 10, 86400)]
        )

    def test_requests_are_throttled_token_individual_rate(self):
        self._test_requests_are_throttled([(0, 3, 86400)], throttle_daily_rate=3)

    def test_token_rate_capped_at_account_rate(self):
        # If the account-wide limit is lowered below a token's configured rate
        # (possible when the account limit changed after the token was
        # configured), the per-token rate is effectively capped.
        cache.clear()
        User.objects.filter(pk=self.user.pk).update(throttle_daily_rate=2)
        self.user.refresh_from_db()
        token = Token.objects.create(owner=self.user, throttle_daily_rate=10)
        request = self._get_token_request(token)
        with override_settings(
            REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"token": "100/d"}}
        ):
            view = MockView.as_view()
            with mock.patch(
                "desecapi.throttling.TokenRateThrottle.timer",
                return_value=time.time(),
            ):
                for _ in range(2):
                    self.assertEqual(view(request).status_code, status.HTTP_200_OK)
                self.assertEqual(
                    view(request).status_code, status.HTTP_429_TOO_MANY_REQUESTS
                )

    def test_token_budgets_independent(self):
        # A runaway client can only exhaust the budget of the token it uses;
        # other tokens (and, hence, other clients) are unaffected.
        cache.clear()
        exhausted_token = Token.objects.create(owner=self.user)
        other_token = Token.objects.create(owner=self.user)
        with override_settings(
            REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"token": "2/d"}}
        ):
            view = MockView.as_view()
            with mock.patch(
                "desecapi.throttling.TokenRateThrottle.timer",
                return_value=time.time(),
            ):
                # exhaust the first token's budget
                request = self._get_token_request(exhausted_token)
                for _ in range(2):
                    self.assertEqual(view(request).status_code, status.HTTP_200_OK)
                self.assertEqual(
                    view(request).status_code, status.HTTP_429_TOO_MANY_REQUESTS
                )
                # the other token has its own budget and remains usable
                request = self._get_token_request(other_token)
                for _ in range(2):
                    self.assertEqual(view(request).status_code, status.HTTP_200_OK)
                self.assertEqual(
                    view(request).status_code, status.HTTP_429_TOO_MANY_REQUESTS
                )

    def test_requests_without_token_not_throttled(self):
        # Requests that are not authenticated with a token do not draw from
        # any token budget (UserRateThrottle covers them).
        cache.clear()
        request = self._get_token_request()
        with override_settings(
            REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"token": "2/d"}}
        ):
            view = MockView.as_view()
            with mock.patch(
                "desecapi.throttling.TokenRateThrottle.timer",
                return_value=time.time(),
            ):
                for _ in range(10):
                    self.assertEqual(view(request).status_code, status.HTTP_200_OK)
