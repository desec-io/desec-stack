import time
from datetime import datetime, timedelta
from types import SimpleNamespace
from urllib.parse import quote

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from pyotp import TOTP
from rest_framework import status

from desecapi.models import TOTPFactor
from desecapi.tests.base import DomainOwnerTestCase
from desecapi.views import TOTPViewSet


class TOTPFactorTestCase(DomainOwnerTestCase):
    def setUp(self):
        super().setUp()
        # Make the token a log-in token
        self.token.perm_manage_tokens = True
        self.token.mfa = False
        self.token.save()

    def _assertTOTP(self, totp, name):
        self.assertEqual(
            totp.keys(), {"id", "created", "last_used", "name", "secret", "uri"}
        )
        self.assertEqual(totp["name"], name)
        self.assertIsNone(totp["last_used"])
        self.assertRegex(totp["secret"], r"^[A-Z0-9]{52}$")  # 32 bytes make 52 chars
        self.assertEqual(
            totp["uri"],
            f"otpauth://totp/desec.{settings.DESECSTACK_DOMAIN}:{quote(self.owner.email)}?secret={totp['secret']}&issuer=desec.{settings.DESECSTACK_DOMAIN}",
        )

    def _decrement_timestep(self, offset):
        factor = self.owner.basefactor_set.get().totpfactor
        factor.last_verified_timestep -= offset
        factor.save()

    def _test_MFA_permission_status(self, assertion):
        def assert_status(response):
            assertion(response.status_code, status.HTTP_403_FORBIDDEN)
            if response.status_code == status.HTTP_403_FORBIDDEN:
                # Clients need to tell this apart from other denials
                self.assertEqual(response.data["code"], "mfa_required")

        for method, view_names in {
            self.client.get: [
                "v1:account",
                "v1:domain-list",
                "v1:token-list",
            ],
            self.client.post: [
                "v1:domain-list",
                "v1:token-list",
                "v1:totp-list",
            ],
        }.items():
            for view_name in view_names:
                response = method(self.reverse(view_name))
                assert_status(response)
        for view_name in [
            "v1:domain-detail",
            "v1:rrsets",
        ]:
            for method in [self.client.get, self.client.post]:
                response = method(self.reverse(view_name, name=self.my_domain))
                assert_status(response)
        for method in [self.client.get, self.client.post]:
            response = method(
                self.reverse("v1:rrset@", name=self.my_domain, subname="", type="NS")
            )
            assert_status(response)

    def _create_factor(self, user, activated=True):
        factor = TOTPFactor.objects.create(user=user)
        if activated:
            self.assertTrue(factor.verify(TOTP(factor.base32_secret, digits=6).now()))
            factor.last_verified_timestep -= 2  # allow using a code again
            factor.save()
        url = self.reverse("v1:totp-detail", pk=factor.pk) + "verify/"
        return factor, url, TOTP(factor.base32_secret, digits=6).now()

    def test_verify_factor_of_other_user(self):
        other_user = self.create_user()
        other_token = self.create_token(owner=other_user, mfa=False)
        factor, url, code = self._create_factor(other_user)
        last_verified_timestep = factor.last_verified_timestep

        # The factor of another user neither checks codes nor steps up the token
        for data in ({"code": code}, {"code": "000000"}, {}):
            response = self.client.post(url, data)
            self.assertResponse(response, status.HTTP_404_NOT_FOUND)
        self.token.refresh_from_db()
        self.assertIs(self.token.mfa, False)
        factor.refresh_from_db()
        self.assertEqual(factor.last_verified_timestep, last_verified_timestep)

        # The factor's user steps up their token with the same code
        self.client.credentials(HTTP_AUTHORIZATION="Token " + other_token.plain)
        response = self.client.post(url, {"code": code})
        self.assertResponse(
            response, status.HTTP_200_OK, {"detail": "The code was correct."}
        )
        other_token.refresh_from_db()
        self.assertIs(other_token.mfa, True)
        self.token.refresh_from_db()
        self.assertIs(self.token.mfa, False)

    def test_verify_with_api_token(self):
        factor, url, code = self._create_factor(self.owner)
        last_verified_timestep = factor.last_verified_timestep
        api_token = self.create_token(owner=self.owner, perm_manage_tokens=True)
        self.assertIsNone(api_token.mfa)

        # API tokens are not stepped up
        self.client.credentials(HTTP_AUTHORIZATION="Token " + api_token.plain)
        response = self.client.post(url, {"code": code})
        self.assertResponse(response, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data["code"], "login_token_required")
        api_token.refresh_from_db()
        self.assertIsNone(api_token.mfa)
        factor.refresh_from_db()
        self.assertEqual(factor.last_verified_timestep, last_verified_timestep)

    def test_activation_regardless_of_authentication(self):
        other_user = self.create_user()
        api_token = self.create_token(owner=self.owner)
        credentials = [
            {},
            {"HTTP_AUTHORIZATION": "Token " + self.token.plain},
            {"HTTP_AUTHORIZATION": "Token " + api_token.plain},
        ]
        for user in (self.owner, other_user):
            for kwargs in credentials:
                factor, url, code = self._create_factor(user, activated=False)
                self.client.credentials(**kwargs)
                response = self.client.post(url, {"code": code})
                self.assertResponse(
                    response,
                    status.HTTP_200_OK,
                    {"detail": "Your TOTP token has been activated!"},
                )
                factor.refresh_from_db()
                self.assertIsNotNone(factor.last_used)
                factor.delete()

        # Activation does not step up the token
        self.token.refresh_from_db()
        self.assertIs(self.token.mfa, False)
        api_token.refresh_from_db()
        self.assertIsNone(api_token.mfa)

    def test_queryset_without_authentication(self):
        self._create_factor(self.owner)
        new_factor, _, _ = self._create_factor(self.create_user(), activated=False)

        # Without authentication, only factors that are not activated yet can be verified
        for action, method, factors in [
            ("list", "GET", []),
            ("retrieve", "GET", []),
            ("destroy", "DELETE", []),
            ("verify", "POST", [new_factor]),
        ]:
            request = SimpleNamespace(user=AnonymousUser(), method=method)
            view = TOTPViewSet(action=action, request=request)
            self.assertCountEqual(view.get_queryset(), factors)

    def test_workflow(self):
        # Request setting up TOTP factor
        self.client.post(self.reverse("v1:totp-list"))

        # Factor is not yet created
        self.assertFalse(self.owner.basefactor_set.exists())

        # Retrieve confirmation link
        confirmation_link = self.assertEmailSent(
            subject_contains="deSEC",
            body_contains="request to create a TOTP token",
            recipient=[self.owner.email],
            pattern=r"following link[^:]*:\s+([^\s]*)",
        )
        self.assertConfirmationLinkRedirect(confirmation_link)

        # Redeem confirmation link
        credentials_changed = self.owner.credentials_changed
        response = self.client.post(confirmation_link)
        self.assertResponse(response, status.HTTP_200_OK)
        totp = response.data
        self._assertTOTP(totp, "")
        self.assertEqual(
            self.owner.basefactor_set.get().totpfactor.last_verified_timestep, 0
        )
        self.owner.refresh_from_db()
        self.assertGreater(self.owner.credentials_changed, credentials_changed)

        # Can't redeem twice
        credentials_changed = self.owner.credentials_changed
        response = self.client.post(confirmation_link)
        self.assertResponse(response, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data[0].code, "invalid")  # state changed
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.credentials_changed, credentials_changed)

        # Can't fetch the secret
        response = self.client.get(self.reverse("v1:totp-detail", pk=totp["id"]))
        self.assertEqual(
            response.data, {k: v for k, v in totp.items() if k not in ("secret", "uri")}
        )

        # Ensure that MFA is not active yet
        response = self.client.get(self.reverse("v1:domain-list"))
        self.assertEqual(len(response.data), 2)
        self.assertFalse(self.owner.mfa_enabled)

        # Verify requires a code
        url = self.reverse("v1:totp-detail", pk=totp["id"]) + "verify/"
        response = self.client.post(url)
        self.assertResponse(
            response, status.HTTP_400_BAD_REQUEST, {"code": ["This field is required."]}
        )

        # Verify is for POST only
        for method in (self.client.get, self.client.put, self.client.delete):
            self.assertStatus(method(url), status.HTTP_405_METHOD_NOT_ALLOWED)

        # Wrong code won't work
        step = timedelta(seconds=30)
        # The codes below are relative to the current time step, which must not end
        # during the test
        if (remaining := step.seconds - time.time() % step.seconds) < 5:
            time.sleep(remaining)
        now = datetime.now()
        authenticator = TOTP(totp["secret"], digits=6)
        url = self.reverse("v1:totp-detail", pk=totp["id"]) + "verify/"
        for message, codes in {
            "This field may not be blank.": [""],
            "Invalid code.": [
                "000000",
                authenticator.at(now - 2 * step),
                authenticator.at(now + 2 * step),
            ],
        }.items():
            for code in codes:
                response = self.client.post(url, {"code": code})
                self.assertResponse(
                    response, status.HTTP_400_BAD_REQUEST, {"code": [message]}
                )

        # Correct code allows activation
        credentials_changed = self.owner.credentials_changed
        self.client.credentials()
        response = self.client.post(url, {"code": authenticator.at(now)})
        self.assertResponse(
            response,
            status.HTTP_200_OK,
            {"detail": "Your TOTP token has been activated!"},
        )
        self.assertTrue(self.owner.mfa_enabled)
        self.owner.refresh_from_db()

        # Successful verification activates MFA and registers credential change
        self.assertTrue(self.owner.mfa_enabled)
        self.assertGreater(self.owner.credentials_changed, credentials_changed)

        # Anonymous verification only allowed for activation
        response = self.client.post(url, {"code": authenticator.at(now)})
        self.assertResponse(response, status.HTTP_404_NOT_FOUND)

        # Token has not yet passed MFA, but GET'ing TOTP list is allowed
        self.assertIs(self.token.mfa, False)  # assertFalse would allow None
        self.client.credentials(HTTP_AUTHORIZATION="Token " + self.token.plain)
        response = self.client.get(self.reverse("v1:totp-list"))
        self.assertResponse(response, status.HTTP_200_OK)

        # MFA required
        self._test_MFA_permission_status(self.assertEqual)

        # Verification sets token step-up
        self._decrement_timestep(1)
        response = self.client.post(url, {"code": authenticator.at(now)})
        self.assertResponse(response, status.HTTP_200_OK)
        self.token.refresh_from_db()
        self.assertTrue(self.token.mfa)

        # MFA passed
        self._test_MFA_permission_status(self.assertNotEqual)

        # Graceful validation window
        self._decrement_timestep(2)
        window_codes = [authenticator.at(now + i * step) for i in (-1, 0, 1)]
        for code in window_codes:
            response = self.client.post(url, {"code": code})
            self.assertResponse(
                response, status.HTTP_200_OK, {"detail": "The code was correct."}
            )

        # Replay won't work
        for code in window_codes:
            response = self.client.post(url, {"code": code})
            self.assertResponse(
                response, status.HTTP_400_BAD_REQUEST, {"code": ["Invalid code."]}
            )

        # Additional token needs unique name
        response = self.client.post(self.reverse("v1:totp-list"))
        self.assertResponse(
            response,
            status.HTTP_400_BAD_REQUEST,
            {
                "non_field_errors": [
                    "An authentication factor with this name already exists."
                ]
            },
        )

        # When MFA is enabled, new TOTP factors are returned directly
        response = self.client.post(self.reverse("v1:totp-list"), data={"name": "test"})
        self.assertResponse(response, status.HTTP_201_CREATED)
        totp2 = response.data
        self._assertTOTP(totp2, "test")

        # Activation of additional factor doesn't change user state
        credentials_changed = self.owner.credentials_changed
        authenticator = TOTP(totp2["secret"], digits=6)
        url = self.reverse("v1:totp-detail", pk=totp2["id"]) + "verify/"
        response = self.client.post(url, {"code": authenticator.at(now)})
        self.assertResponse(
            response,
            status.HTTP_200_OK,
            {"detail": "Your TOTP token has been activated!"},
        )
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.credentials_changed, credentials_changed)

        # Removal disables MFA
        self.assertTrue(self.owner.mfa_enabled)
        for pk in (totp["id"], totp2["id"]):
            url = self.reverse("v1:totp-detail", pk=pk)
            self.client.delete(url)
        self.owner.refresh_from_db()
        self.assertFalse(self.owner.mfa_enabled)
        self.assertGreater(self.owner.credentials_changed, credentials_changed)
