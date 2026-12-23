from contextlib import nullcontext

from django.conf import settings
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import override_settings
from rest_framework import mixins, status
from rest_framework.test import APIRequestFactory

from desecapi.models import Domain
from desecapi.pdns_change_tracker import PDNSChangeTracker
from desecapi.serializers import DomainSerializer
from desecapi.tests.base import (
    DesecTestCase,
    DomainOwnerTestCase,
    PublicSuffixMockMixin,
)
from desecapi.views import DomainViewSet


class IsRegistrableTestCase(DesecTestCase, PublicSuffixMockMixin):
    """Tests which domains can be registered by whom, depending on domain ownership and public suffix
    configuration. Note that we use "global public suffix" to refer to public suffixes which appear on the
    Internet-wide Public Suffix List (accessible, e.g., via psl_dns), and "local public suffix" to public
    suffixes which are configured in the local Django settings.LOCAL_PUBLIC_SUFFIXES. Consequently, a
    public suffix can be just local, just global, or both."""

    def mock(self, global_public_suffixes, local_public_suffixes):
        self.setUpMockPatch()
        test_case = self

        class _MockSuffixLists:
            settings_mocker = None
            psl_mocker = None

            def __enter__(self):
                self.settings_mocker = test_case.settings(
                    LOCAL_PUBLIC_SUFFIXES=local_public_suffixes
                )
                self.settings_mocker.__enter__()
                self.psl_mocker = test_case.get_psl_context_manager(
                    global_public_suffixes
                )
                self.psl_mocker.__enter__()

            def __exit__(self, exc_type, exc_val, exc_tb):
                if exc_type or exc_val or exc_tb:
                    raise exc_val
                self.settings_mocker.__exit__(None, None, None)
                self.psl_mocker.__exit__(None, None, None)

        return _MockSuffixLists()

    def assertRegistrable(self, domain_name, user=None):
        """Raises if the given user (fresh if None) cannot register the given domain name."""
        self.assertTrue(
            Domain(name=domain_name, owner=user or self.create_user()).is_registrable(),
            f"{domain_name} was expected to be registrable for {user or 'a new user'}, but wasn't.",
        )

    def assertNotRegistrable(self, domain_name, user=None):
        """Raises if the given user (fresh if None) can register the given domain name."""
        self.assertFalse(
            Domain(name=domain_name, owner=user or self.create_user()).is_registrable(),
            f"{domain_name} was expected to be not registrable for {user or 'a new user'}, but was.",
        )

    def test_cant_register_global_non_local_public_suffix(self):
        with self.mock(
            global_public_suffixes=["com", "de", "xxx", "com.uk"],
            local_public_suffixes=["something.else"],
        ):
            self.assertNotRegistrable("tld")
            self.assertNotRegistrable("xxx")
            self.assertNotRegistrable("com.uk")
            self.assertRegistrable("something.else")

    def test_can_register_local_public_suffix(self):
        # Avoid side effects from existing domains (such as dedyn.io.example.com being covered by the .com test below)
        # Existing domains depend on environment variables. We may want to make the tests "stand-alone" at some point.
        Domain.objects.filter(name__in=self.AUTO_DELEGATION_DOMAINS).delete()

        local_public_suffixes = ["something.else", "our.public.suffix", "com", "com.uk"]
        with self.mock(
            global_public_suffixes=["com", "de", "xxx", "com.uk"],
            local_public_suffixes=local_public_suffixes,
        ):
            for local_public_suffix in local_public_suffixes:
                self.assertRegistrable(local_public_suffix)
            self.assertRegistrable("foo.bar.com")

    def test_cant_register_reserved_children_of_public_suffix(self):
        global_public_suffixes = ["global.public.suffix"]
        local_public_suffixes = ["local.public.suffix"]
        reserved_labels = [
            "_acme-challenge",
            "_tcp",
            "_foobar",
            "autodiscover",
            "autoconfig",
        ]
        with self.mock(
            global_public_suffixes=global_public_suffixes,
            local_public_suffixes=local_public_suffixes,
        ):
            for suffix in local_public_suffixes + global_public_suffixes:
                for label in reserved_labels:
                    self.assertNotRegistrable(f"{label}.{suffix}")
                    self.assertRegistrable(f"{label}.sub.{suffix}")

    def test_cant_register_descendants_of_children_of_public_suffixes(self):
        with self.mock(
            global_public_suffixes={"public.suffix"},
            local_public_suffixes={"public.suffix"},
        ):
            # let A own a.public.suffix
            user_a = self.create_user()
            self.assertRegistrable("a.public.suffix", user_a)
            self.create_domain(owner=user_a, name="a.public.suffix")
            # user B shall not register b.a.public.suffix, but A may
            user_b = self.create_user()
            self.assertNotRegistrable("b.a.public.suffix", user_b)
            self.assertRegistrable("b.a.public.suffix", user_a)

    def test_cant_register_ancestors_of_registered_domains(self):
        user_a = self.create_user()
        user_b = self.create_user()

        with self.mock(
            global_public_suffixes={"public.suffix"},
            local_public_suffixes={"public.suffix"},
        ):
            # let A own c.b.a.public.suffix
            self.assertRegistrable("c.b.a.public.suffix", user_a)
            self.create_domain(owner=user_a, name="c.b.a.public.suffix")

            # user B shall not register b.a.public.suffix or a.public.suffix, but A may
            self.assertNotRegistrable("b.a.public.suffix", user_b)
            self.assertNotRegistrable("a.public.suffix", user_b)
            self.assertRegistrable("b.a.public.suffix", user_a)
            self.assertRegistrable("a.public.suffix", user_a)

            # let A own _acme-challenge.foobar.public.suffix
            self.assertRegistrable("_acme-challenge.foobar.public.suffix", user_a)
            self.create_domain(
                owner=user_a, name="_acme-challenge.foobar.public.suffix"
            )

            # user B shall not register foobar.public.suffix, but A may
            user_b = self.create_user()
            self.assertNotRegistrable("foobar.public.suffix", user_b)
            self.assertRegistrable("foobar.public.suffix", user_a)

    def test_can_register_public_suffixes_under_private_domains(self):
        with self.mock(
            global_public_suffixes={"public.suffix"},
            local_public_suffixes={
                "another.public.suffix.private.public.suffix",
                "public.suffix",
            },
        ):
            # let A own public.suffix
            user_a = self.create_user()
            self.assertRegistrable("public.suffix", user_a)
            self.create_domain(owner=user_a, name="public.suffix")
            # user B may register private.public.suffix
            user_b = self.create_user()
            self.assertRegistrable("private.public.suffix", user_b)
            self.create_domain(owner=user_b, name="private.public.suffix")
            # user C may register b.another.public.suffix.private.public.suffix,
            # or long.silly.prefix.another.public.suffix.private.public.suffix,
            # but not b.private.public.suffix.
            user_c = self.create_user()
            self.assertRegistrable(
                "b.another.public.suffix.private.public.suffix", user_c
            )
            self.assertRegistrable(
                "long.silly.prefix.another.public.suffix.private.public.suffix", user_c
            )
            self.assertNotRegistrable("b.private.public.suffix", user_c)
            self.assertRegistrable("b.private.public.suffix", user_b)

    def test_cant_register_internal(self):
        self.assertNotRegistrable("internal")
        self.assertNotRegistrable("catalog.internal")
        self.assertNotRegistrable("some.other.internal")


class UnauthenticatedDomainTests(DesecTestCase):
    def test_unauthorized_access(self):
        for url in [
            self.reverse("v1:domain-list"),
            self.reverse("v1:domain-detail", name="example.com."),
        ]:
            for method in [self.client.put, self.client.delete]:
                self.assertStatus(method(url), status.HTTP_401_UNAUTHORIZED)


class DomainOwnerTestCase1(DomainOwnerTestCase):
    def test_bound_unsafe_method_via_as_view(self):
        class UpdatableDomainViewSet(mixins.UpdateModelMixin, DomainViewSet):
            pass

        view = UpdatableDomainViewSet.as_view({"put": "update"})
        request = APIRequestFactory().put("/", {}, format="json")
        with self.assertRaises(RuntimeError):
            view(request, name=self.my_domain.name)

    def test_options_list(self):
        response = self.client.options(self.reverse("v1:domain-list"))
        self.assertStatus(response, status.HTTP_200_OK)
        # POST is bound on the list route and the test token may create domains,
        # so check_permissions() inspection of internal POST request clone works
        self.assertIn("POST", response.data["actions"])
        self.assertIn("name", response.data["actions"]["POST"])

    def test_options_list_no_create_permission(self):
        self.token.perm_create_domain = False
        self.token.save()
        response = self.client.options(self.reverse("v1:domain-list"))
        self.assertStatus(response, status.HTTP_200_OK)
        # HasCreateDomainPermission denies on the POST clone --> no actions, 200
        self.assertNotIn("actions", response.data)

    def test_options_detail(self):
        url = self.reverse("v1:domain-detail", name=self.my_domain.name)
        response = self.client.options(url)
        self.assertStatus(response, status.HTTP_200_OK)
        # Neither PUT nor POST is bound here, so no determine_actions() actions
        self.assertNotIn("actions", response.data)

    def test_name_validity(self):
        for name in [
            "FOO.BAR.com",
            "tEst.dedyn.io",
            "ORG",
            "--BLAH.example.com",
            "_ASDF.jp",
            "too.long.x012345678901234567890123456789012345678901234567890123456789012.com",
        ]:
            with self.assertRaises(ValidationError):
                Domain(owner=self.owner, name=name).save()

        for name in [
            "org",
            "foobar.io",
            "hyphens--------------------hyphens-hyphens.com",
            "_example.com",
            "_.example.com",
            "exam_ple.com",
            "-dedyn.io",
            "--dedyn.io",
            "-.dedyn123.io",
            "_foobar.example.com",
            "-foobar.example.com",
            "hyphen-.example.com",
            "max.length.x01234567890123456789012345678901234567890123456789012345678901.com",
        ]:
            with (
                self.assertRequests(
                    self.requests_desec_domain_creation(
                        name=name, keys=False
                    )  # no serializer, no cryptokeys API call
                ),
                PDNSChangeTracker(),
            ):
                Domain(owner=self.owner, name=name).save()

    def test_list_domains(self):
        response = self.client.get(self.reverse("v1:domain-list"))
        self.assertStatus(response, status.HTTP_200_OK)
        self.assertEqual(len(response.data), self.NUM_OWNED_DOMAINS)

        response_set = {data["name"] for data in response.data}
        expected_set = {domain.name for domain in self.my_domains}
        self.assertEqual(response_set, expected_set)
        self.assertFalse(any("keys" in data for data in response.data))

    def test_list_domains_owns_qname(self):
        # Domains outside this account or non-existent
        for domain in ["non-existent.net", self.other_domain.name, "domain.invalid/"]:
            for name in [domain, f"foo.bar.{domain}"]:
                response = self.client.get(
                    self.reverse("v1:domain-list"), data={"owns_qname": name}
                )
                self.assertStatus(response, status.HTTP_200_OK)
                self.assertEqual(len(response.data), 0)

        # Domains within this account
        domains = [
            Domain(owner=self.owner, name=name)
            # Weird order so that name ownership does not follow domain creation chronologically
            for name in ["a.foobar.net", "foobar.net", "b.a.foobar.net"]
        ]
        for domain in domains:
            domain.save()

        for domain in domains:
            for name in [
                domain.name,
                f"foo.bar.{domain.name}",
                f"foo.BAR.{domain.name}",
            ]:
                response = self.client.get(
                    self.reverse("v1:domain-list"), data={"owns_qname": name}
                )
                self.assertStatus(response, status.HTTP_200_OK)
                self.assertEqual(len(response.data), 1)
                self.assertEqual(response.data[0]["name"], domain.name)

    def test_delete_my_domain(self):
        url = self.reverse("v1:domain-detail", name=self.my_domain.name)

        with self.assertRequests(self.requests_desec_domain_deletion(self.my_domain)):
            response = self.client.delete(url)
            self.assertStatus(response, status.HTTP_204_NO_CONTENT)
            self.assertFalse(Domain.objects.filter(pk=self.my_domain.pk).exists())

        response = self.client.get(url)
        self.assertStatus(response, status.HTTP_404_NOT_FOUND)

    def test_delete_my_domain_policy_constraints(self):
        policy_sets = [
            ([dict(domain=None, subname=None, type=None, perm_write=True)], True),
            ([dict(domain=None, subname=None, type=None, perm_write=False)], False),
            (
                [
                    dict(domain=None, subname=None, type=None, perm_write=False),
                    dict(
                        domain=self.my_domain, subname=None, type=None, perm_write=True
                    ),
                ],
                True,
            ),
            (
                [
                    dict(domain=None, subname=None, type=None, perm_write=False),
                    dict(
                        domain=self.my_domain, subname=None, type=None, perm_write=True
                    ),
                    dict(
                        domain=self.my_domain,
                        subname="_acme-challenge",
                        type=None,
                        perm_write=False,
                    ),
                ],
                False,
            ),
            # Domain deletion requires permission to delete (only)
            ([dict(domain=None, subname=None, type=None, perm_delete=True)], True),
            (
                [
                    dict(
                        domain=None,
                        subname=None,
                        type=None,
                        perm_create=True,
                        perm_update=True,
                    )
                ],
                False,
            ),
        ]
        for policies, permitted in policy_sets:
            for policy in policies:
                self.token.tokendomainpolicy_set.create(**policy)

            url = self.reverse("v1:domain-detail", name=self.my_domain.name)
            with (
                self.assertRequests(
                    self.requests_desec_domain_deletion(domain=self.my_domain)
                )
                if permitted
                else nullcontext()
            ):
                response = self.client.delete(url)
                self.assertStatus(
                    response,
                    (
                        status.HTTP_204_NO_CONTENT
                        if permitted
                        else status.HTTP_403_FORBIDDEN
                    ),
                )

            # Clean-up
            self.token.tokendomainpolicy_set.all().delete()
            self.my_domain.save()

    def test_delete_other_domain(self):
        url = self.reverse("v1:domain-detail", name=self.other_domain.name)
        response = self.client.delete(url)
        self.assertStatus(response, status.HTTP_204_NO_CONTENT)
        self.assertTrue(Domain.objects.filter(pk=self.other_domain.pk).exists())

    def test_retrieve_my_domain(self):
        url = self.reverse("v1:domain-detail", name=self.my_domain.name)
        with self.assertRequests(
            self.request_pdns_zone_retrieve_crypto_keys(name=self.my_domain.name)
        ):
            response = self.client.get(url)
            self.assertStatus(response, status.HTTP_200_OK)
            self.assertEqual(
                response.data.keys(),
                {
                    "created",
                    "keys",
                    "minimum_ttl",
                    "name",
                    "published",
                    "status",
                    "touched",
                },
            )
            self.assertEqual(response.data["name"], self.my_domain.name)
            self.assertTrue(isinstance(response.data["keys"], list))

    def test_zonefile_my_domain(self):
        url = self.reverse("v1:domain-detail", name=self.my_domain.name) + "zonefile/"
        with self.assertRequests(
            self.request_pdns_zone_retrieve_zone_export(name=self.my_domain.name)
        ):
            response = self.client.get(url)
            self.assertStatus(response, status.HTTP_200_OK)
            prefix, data = response.data.split(b"\n", 1)
            self.assertTrue(
                prefix.startswith(b"; Zonefile for " + self.my_domain.name.encode())
            )
            self.assertEqual(data, b"Zone export dummy!")

    def test_retrieve_other_domains(self):
        for domain in self.other_domains:
            response = self.client.get(
                self.reverse("v1:domain-detail", name=domain.name)
            )
            self.assertStatus(response, status.HTTP_404_NOT_FOUND)

    def test_update_domain(self):
        url = self.reverse("v1:domain-detail", name=self.my_domain.name)
        with self.assertRequests(
            self.request_pdns_zone_retrieve_crypto_keys(name=self.my_domain.name)
        ):
            response = self.client.get(url)
            self.assertStatus(response, status.HTTP_200_OK)

        for method in [self.client.patch, self.client.put]:
            response = method(url, response.data, format="json")
            self.assertStatus(response, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_create_domains(self):
        self.owner.limit_domains = 100
        self.owner.save()
        for name in [
            "0.8.0.0.0.1.c.a.2.4.6.0.c.e.e.d.4.4.0.1.a.0.1.0.8.f.4.0.1.0.a.2.ip6.arpa",
            "very.long.domain.name." + self.random_domain_name(),
            self.random_domain_name(),
            "xn--90aeeb7afyklt.xn--p1ai",
        ]:
            with self.assertRequests(self.requests_desec_domain_creation(name)):
                response = self.client.post(
                    self.reverse("v1:domain-list"), {"name": name}
                )
                self.assertStatus(response, status.HTTP_201_CREATED)
                self.assertTrue(
                    all(
                        field in response.data
                        for field in [
                            "created",
                            "published",
                            "name",
                            "keys",
                            "minimum_ttl",
                            "status",
                            "touched",
                        ]
                    )
                )
                self.assertEqual(len(mail.outbox), 0)
                self.assertTrue(isinstance(response.data["keys"], list))

            with self.assertRequests(self.request_pdns_zone_retrieve_crypto_keys(name)):
                self.assertStatus(
                    self.client.get(
                        self.reverse("v1:domain-detail", name=name), {"name": name}
                    ),
                    status.HTTP_200_OK,
                )
                response = self.client.get_rr_sets(name, type="NS", subname="")
                self.assertStatus(response, status.HTTP_200_OK)
                self.assertContainsRRSets(
                    response.data,
                    [dict(subname="", records=settings.DEFAULT_NS, type="NS")],
                )

            domain = Domain.objects.get(name=name)
            self.assertFalse(domain.is_locally_registrable)
            self.assertEqual(domain.renewal_state, Domain.RenewalState.IMMORTAL)

    def test_create_domain_no_permission(self):
        self.token.perm_create_domain = False
        self.token.save()

        response = self.client.post(
            self.reverse("v1:domain-list"), {"name": "foobar.example"}
        )
        self.assertStatus(response, status.HTTP_403_FORBIDDEN)

    def test_create_domain_zonefile_import(self):
        zonefile = """$ORIGIN .
$TTL 43200 ; 12 hours
import-me.example IN SOA ns1.example.com. hostmaster.example.com. (
2022021300 ; serial
10800 ; refresh (3 hours)
3600 ; retry (1 hour)
2419000 ; expire (3 weeks 6 days 23 hours 56 minutes 40 seconds)
43200 ; minimum (12 hours)
)
import-me.example NS ns1.example.com.
import-me.example NS ns2.example.com.
import-me.example NS ns3.example.com.
import-me.example NS ns4.example.com.
import-me.example NS ns5.example.com.
$TTL 300 ; 5 mins
import-me.example A 10.1.1.1
*.import-me.example A 10.1.1.1
import-me.example TXT "v=spf1 -all"
_dmarc.import-me.example TXT "v=DMARC1; p=reject;"
xxx.import-me.example NS ns4.example.
xxx.import-me.example NS ns5.example.

$TTL 43200 ; 12 hours
localhost.import-me.example A 127.0.0.1

# show zone import-me.example
"""
        name = "import-me.example"
        with self.assertRequests(
            self.requests_desec_domain_creation(name, axfr=False, keys=False)
            + self.requests_desec_rr_sets_update(name)
            + [self.request_pdns_zone_retrieve_crypto_keys(name)]
        ):
            response = self.client.post(
                self.reverse("v1:domain-list"), {"name": name, "zonefile": zonefile}
            )
        self.assertStatus(response, status.HTTP_201_CREATED)
        domain = Domain.objects.get(name=name)
        self.assertRRsetDB(domain, subname="", type_="SOA", rr_contents=set())
        self.assertRRsetDB(
            domain,
            subname="",
            type_="NS",
            ttl=settings.DEFAULT_NS_TTL,
            rr_contents=set(settings.DEFAULT_NS),
        )
        ttl = max(300, settings.MINIMUM_TTL_DEFAULT)
        self.assertRRsetDB(
            domain, subname="", type_="A", ttl=ttl, rr_contents={"10.1.1.1"}
        )
        self.assertRRsetDB(
            domain, subname="*", type_="A", ttl=ttl, rr_contents={"10.1.1.1"}
        )
        self.assertRRsetDB(
            domain, subname="", type_="TXT", ttl=ttl, rr_contents={'"v=spf1 -all"'}
        )
        self.assertRRsetDB(
            domain,
            subname="_dmarc",
            type_="TXT",
            ttl=ttl,
            rr_contents={'"v=DMARC1; p=reject;"'},
        )
        self.assertRRsetDB(
            domain,
            subname="xxx",
            type_="NS",
            ttl=ttl,
            rr_contents={"ns4.example.", "ns5.example."},
        )
        self.assertRRsetDB(
            domain, subname="localhost", type_="A", ttl=43200, rr_contents={"127.0.0.1"}
        )

    def test_create_domain_zonefile_import_ttl_inheritance(self):
        """records without TTL inherit the last stated TTL, not the SOA minimum (RFC 2308 Section 4)"""
        zonefile = """$ORIGIN import-me.example.
@ 7777 IN SOA ns1.example.com. hostmaster.example.com. 1 10800 3600 2419000 9999
@ IN A 10.1.1.1
www 7800 IN A 10.1.1.2
www IN AAAA 2001:db8::1
"""
        name = "import-me.example"
        with self.assertRequests(
            self.requests_desec_domain_creation(name, axfr=False, keys=False)
            + self.requests_desec_rr_sets_update(name)
            + [self.request_pdns_zone_retrieve_crypto_keys(name)]
        ):
            response = self.client.post(
                self.reverse("v1:domain-list"), {"name": name, "zonefile": zonefile}
            )
        self.assertStatus(response, status.HTTP_201_CREATED)
        domain = Domain.objects.get(name=name)
        self.assertRRsetDB(
            domain, subname="", type_="A", ttl=7777, rr_contents={"10.1.1.1"}
        )
        self.assertRRsetDB(
            domain, subname="www", type_="A", ttl=7800, rr_contents={"10.1.1.2"}
        )
        self.assertRRsetDB(
            domain, subname="www", type_="AAAA", ttl=7800, rr_contents={"2001:db8::1"}
        )

    def test_create_domain_zonefile_import_cname_exclusivity(self):
        zonefile = """$ORIGIN .
$TTL 43200 ; 12 hours
import-me.example IN SOA ns1.example.com. hostmaster.example.com. 2022021300 10800 3600 2419000 43200
import-me.example NS ns1.example.com.
www.import-me.example CNAME a.example.
www.import-me.example A 127.0.0.1
"""
        name = "import-me.example"
        response = self.client.post(
            self.reverse("v1:domain-list"), {"name": name, "zonefile": zonefile}
        )
        self.assertResponse(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.json(),
            {
                "zonefile": [
                    "No other records with the same name are allowed alongside a CNAME record."
                ]
            },
        )

    def test_create_domain_zonefile_import_name_non_apex_soa(self):
        zonefile = """$ORIGIN .
$TTL 43200 ; 12 hours
asdf.import-me.example IN SOA ns1.example.com. hostmaster.example.com. 2022021300 10800 3600 2419000 43200
import-me.example NS ns1.example.com.
www.import-me.example CNAME a.example.
www.import-me.example A 127.0.0.1
"""
        name = "import-me.example"
        response = self.client.post(
            self.reverse("v1:domain-list"), {"name": name, "zonefile": zonefile}
        )
        self.assertResponse(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.json(),
            {
                "zonefile": [
                    f"Zonefile includes an SOA record for a name different from {name}."
                ]
            },
        )

    def test_create_domain_zonefile_import_syntax_error_line(self):
        zonefile = """$ORIGIN .
$TTL 43200 ; 12 hours
import-me.example IN SOA ns1.example.com. hostmaster.example.com. 2022021300 10800 3600 2419000 43200
import-me.example NS ns1.example.com.
www.import-me.example CNAME a.example.
www.import-me.example A asdf
"""
        name = "import-me.example"
        response = self.client.post(
            self.reverse("v1:domain-list"), {"name": name, "zonefile": zonefile}
        )
        self.assertResponse(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.json(),
            {"zonefile": ["Zonefile contains syntax error in line 6."]},
        )

    def test_create_domain_zonefile_import_foreign_rrset(self):
        zonefile = f"""$ORIGIN .
$TTL 43200 ; 12 hours
import-me.example IN SOA ns1.example.com. hostmaster.example.com. 2022021300 10800 3600 2419000 43200
import-me.example NS ns1.example.com.
import-me.example A 127.0.0.1
inject.{self.other_domain.name}. CNAME a.example.
"""
        name = "import-me.example"
        with self.assertRequests(
            self.requests_desec_domain_creation(name, axfr=False, keys=False)
            + self.requests_desec_rr_sets_update(name)
            + [self.request_pdns_zone_retrieve_crypto_keys(name)]
        ):
            response = self.client.post(
                self.reverse("v1:domain-list"), {"name": name, "zonefile": zonefile}
            )
        self.assertResponse(response, status.HTTP_201_CREATED)
        self.assertRRsetDB(
            self.other_domain, subname="inject", type_="CNAME", rr_contents=set()
        )

    def test_create_domain_zonefile_import_no_soa(self):
        zonefile = """$ORIGIN .
$TTL 43200 ; 12 hours
import-me.example A 127.0.0.1
import-me.example A 127.0.0.2
import-me.example MX 10 example.com.
"""
        name = "import-me.example"
        with self.assertRequests(
            self.requests_desec_domain_creation(name, axfr=False, keys=False)
            + self.requests_desec_rr_sets_update(name)
            + [self.request_pdns_zone_retrieve_crypto_keys(name)]
        ):
            response = self.client.post(
                self.reverse("v1:domain-list"), {"name": name, "zonefile": zonefile}
            )
        self.assertResponse(response, status.HTTP_201_CREATED)
        self.assertRRsetDB(
            Domain.objects.get(name=name),
            subname="",
            type_="MX",
            rr_contents={"10 example.com."},
        )

    def test_create_domain_zonefile_import_names(self):
        """ensures that names on the right-hand-side which are below the zone's name are handled correctly"""
        zonefile = """example.net. 3600 MX 10 mail.example.net.
example.net. 3600 MX 10 mail.example.org.
example.net. 3600 PTR mail.example.net.
example.net. 3600 PTR mail.example.org."""
        name = "example.net"
        with self.assertRequests(
            self.requests_desec_domain_creation(name, axfr=False, keys=False)
            + self.requests_desec_rr_sets_update(name)
            + [self.request_pdns_zone_retrieve_crypto_keys(name)]
        ):
            response = self.client.post(
                self.reverse("v1:domain-list"), {"name": name, "zonefile": zonefile}
            )
        self.assertResponse(response, status.HTTP_201_CREATED)
        self.assertRRsetDB(
            Domain.objects.get(name=name),
            subname="",
            type_="MX",
            rr_contents={"10 mail.example.net.", "10 mail.example.org."},
        )
        self.assertRRsetDB(
            Domain.objects.get(name=name),
            subname="",
            type_="PTR",
            rr_contents={"mail.example.net.", "mail.example.org."},
        )

    def test_create_domain_zonefile_import_non_canonical(self):
        zonefile = """$ORIGIN .
$TTL 43200 ; 12 hours
import-me.example AAAA 0000::1
"""
        name = "import-me.example"
        with self.assertRequests(
            self.requests_desec_domain_creation(name, axfr=False, keys=False)
            + self.requests_desec_rr_sets_update(name)
            + [self.request_pdns_zone_retrieve_crypto_keys(name)]
        ):
            response = self.client.post(
                self.reverse("v1:domain-list"), {"name": name, "zonefile": zonefile}
            )
        self.assertResponse(response, status.HTTP_201_CREATED)
        self.assertRRsetDB(
            Domain.objects.get(name=name),
            subname="",
            type_="AAAA",
            ttl=43200,
            rr_contents={"::1"},
        )

    def test_create_domain_zonefile_import_validation(self):
        zonefile = """$ORIGIN .
$TTL 43200 ; 12 hours
import-me.example MX 10 $url.
"""
        name = "import-me.example"
        response = self.client.post(
            self.reverse("v1:domain-list"), {"name": name, "zonefile": zonefile}
        )
        self.assertResponse(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.json(),
            {
                "zonefile": [
                    "import-me.example/MX: Cannot parse record contents: invalid exchange: \\$url."
                ]
            },
        )
        self.assertFalse(Domain.objects.filter(name=name).exists())

    def test_create_domain_zonefile_import_unsupported_type(self):
        zonefile = """$ORIGIN .
$TTL 43200 ; 12 hours
import-me.example WKS 10.0.0.1 6 0 1 2 21 23
"""
        name = "import-me.example"
        response = self.client.post(
            self.reverse("v1:domain-list"), {"name": name, "zonefile": zonefile}
        )
        self.assertResponse(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.json(),
            {
                "zonefile": [
                    "import-me.example/WKS: The WKS RR set type is currently unsupported.",
                ]
            },
        )
        self.assertFalse(Domain.objects.filter(name=name).exists())

    def test_create_domain_zonefile_ignore_automatically_managed_rrsets(self):
        zonefile = """$ORIGIN .
$TTL 43200 ; 12 hours
import-me.example A 127.0.0.1
import-me.example RRSIG A 13 2 3600 20220324000000 20220303000000 40316 @ 4wj6ZrLLLm6ZpvCh/vyqWCEkf2Krwkt8 Fi1/VJgfLMoXZSj6koOzJBMYYCiMm0JP WgQwG54fcw6YJQaOfWX1BA==
"""
        name = "import-me.example"
        with self.assertRequests(
            self.requests_desec_domain_creation(name, axfr=False, keys=False)
            + self.requests_desec_rr_sets_update(name)
            + [self.request_pdns_zone_retrieve_crypto_keys(name)]
        ):
            response = self.client.post(
                self.reverse("v1:domain-list"), {"name": name, "zonefile": zonefile}
            )
        self.assertResponse(response, status.HTTP_201_CREATED)
        domain = Domain.objects.get(name=name)
        self.assertRRsetDB(
            domain, subname="", type_="A", ttl=43200, rr_contents={"127.0.0.1"}
        )
        self.assertRRsetDB(domain, subname="", type_="RRSIG", rr_contents=set())

    def test_create_domain_zonefile_empty(self):
        name = "import-me.example"
        with self.assertRequests(self.requests_desec_domain_creation(name)):
            response = self.client.post(
                self.reverse("v1:domain-list"), {"name": name, "zonefile": ""}
            )
        self.assertResponse(response, status.HTTP_201_CREATED)

    def test_create_api_known_domain(self):
        url = self.reverse("v1:domain-list")

        for name in [
            self.random_domain_name(),
            "www." + self.my_domain.name,
        ]:
            with self.assertRequests(self.requests_desec_domain_creation(name)):
                response = self.client.post(url, {"name": name})
                self.assertStatus(response, status.HTTP_201_CREATED)
            response = self.client.post(url, {"name": name})
            self.assertStatus(response, status.HTTP_400_BAD_REQUEST)

    def test_create_domain_with_whitespace(self):
        for name in [
            " " + self.random_domain_name(),
            self.random_domain_name() + "  ",
        ]:
            response = self.client.post(self.reverse("v1:domain-list"), {"name": name})
            self.assertStatus(response, status.HTTP_400_BAD_REQUEST)
            self.assertTrue(
                "Domain names must be labels separated by dots. Labels"
                in response.data["name"][0]
            )

    def test_create_public_suffixes(self):
        for name in self.PUBLIC_SUFFIXES:
            response = self.client.post(self.reverse("v1:domain-list"), {"name": name})
            self.assertStatus(response, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(response.data["name"][0].code, "name_unavailable")

    @override_settings(REGISTER_LPS=False)
    def test_create_local_public_suffixes_lps_disabled(self):
        domain = "foo." + next(iter(self.AUTO_DELEGATION_DOMAINS))
        response = self.client.post(self.reverse("v1:domain-list"), {"name": domain})
        self.assertStatus(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["name"][0].code, "registration_suspended")

    def test_create_below_local_public_suffix(self):
        suffix = next(iter(self.AUTO_DELEGATION_DOMAINS))
        for name in (f"sub.foo.{suffix}", f"a.b.c.{suffix}"):
            response = self.client.post(self.reverse("v1:domain-list"), {"name": name})
            self.assertStatus(response, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(response.data["name"][0].code, "name_too_deep")
            # ... and says what to register instead.
            self.assertIn(f"example.{suffix}", response.data["name"][0])
            self.assertFalse(Domain.objects.filter(name=name).exists())

    def test_create_domain_under_public_suffix_with_private_parent(self):
        name = "amazonaws.com"
        with (
            self.assertRequests(self.requests_desec_domain_creation(name, keys=False)),
            PDNSChangeTracker(),
        ):
            Domain(owner=self.create_user(), name=name).save()
            self.assertTrue(Domain.objects.filter(name=name).exists())

        # If amazonaws.com is owned by another user, we cannot register test.s4.amazonaws.com
        name = "test.s4.amazonaws.com"
        response = self.client.post(self.reverse("v1:domain-list"), {"name": name})
        self.assertStatus(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["name"][0].code, "name_unavailable")

        # s3.amazonaws.com is a public suffix. Therefore, test.s3.amazonaws.com can be
        # registered even if the parent zone amazonaws.com is owned by another user
        name = "test.s3.amazonaws.com"
        psl_cm = self.get_psl_context_manager("s3.amazonaws.com")
        with psl_cm, self.assertRequests(self.requests_desec_domain_creation(name)):
            response = self.client.post(self.reverse("v1:domain-list"), {"name": name})
            self.assertStatus(response, status.HTTP_201_CREATED)

    def test_create_domain_policy(self):
        for name in [
            "1.2.3..4.test.dedyn.io",
            "test..de",
            "*." + self.random_domain_name(),
            "a" * 64 + ".bla.test",
        ]:
            response = self.client.post(self.reverse("v1:domain-list"), {"name": name})
            self.assertStatus(response, status.HTTP_400_BAD_REQUEST)
            self.assertTrue(
                "Domain names must be labels separated by dots. Labels"
                in response.data["name"][0]
            )

    def test_create_domain_other_parent(self):
        name = "something." + self.other_domain.name
        response = self.client.post(self.reverse("v1:domain-list"), {"name": name})
        self.assertStatus(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["name"][0].code, "name_unavailable")

    def test_create_domain_atomicity(self):
        name = self.random_domain_name()
        with self.assertRequests(self.request_pdns_zone_create_422()):
            with self.assertRaises(ValueError):
                self.client.post(self.reverse("v1:domain-list"), {"name": name})
            self.assertFalse(Domain.objects.filter(name=name).exists())

    def test_create_domain_punycode(self):
        names = ["公司.cn", "aéroport.ci"]
        for name in names:
            self.assertStatus(
                self.client.post(self.reverse("v1:domain-list"), {"name": name}),
                status.HTTP_400_BAD_REQUEST,
            )

        for name in [n.encode("idna").decode("ascii") for n in names]:
            with self.assertRequests(self.requests_desec_domain_creation(name=name)):
                self.assertStatus(
                    self.client.post(self.reverse("v1:domain-list"), {"name": name}),
                    status.HTTP_201_CREATED,
                )

    def test_create_domain_name_validation(self):
        for name in [
            "with space.dedyn.io",
            "another space.de",
            " spaceatthebeginning.com",
            "percentage%sign.com",
            "%percentagesign.dedyn.io",
            "slash/desec.io",
            "/slashatthebeginning.dedyn.io",
            "\\backslashatthebeginning.dedyn.io",
            "backslash\\inthemiddle.at",
            "@atsign.com",
            "at@sign.com",
            "UPPER.case",
            "case.UPPER",
        ]:
            response = self.client.post(self.reverse("v1:domain-list"), {"name": name})
            self.assertStatus(response, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(len(mail.outbox), 0)

    def test_domain_minimum_ttl(self):
        url = self.reverse("v1:domain-list")
        name = self.random_domain_name()
        with self.assertRequests(self.requests_desec_domain_creation(name=name)):
            response = self.client.post(url, {"name": name})
        self.assertStatus(response, status.HTTP_201_CREATED)
        self.assertEqual(response.data["minimum_ttl"], settings.MINIMUM_TTL_DEFAULT)
        self.assertIsNone(Domain.objects.get(name=name).minimum_ttl)

    def test_domain_minimum_ttl_unset_follows_default(self):
        self.my_domain.minimum_ttl = None
        self.my_domain.save()
        self.assertEqual(
            DomainSerializer(self.my_domain).data["minimum_ttl"],
            settings.MINIMUM_TTL_DEFAULT,
        )
        with override_settings(MINIMUM_TTL_DEFAULT=settings.MINIMUM_TTL_DEFAULT + 1):
            self.assertEqual(
                DomainSerializer(self.my_domain).data["minimum_ttl"],
                settings.MINIMUM_TTL_DEFAULT,
            )

    def test_domain_minimum_ttl_set(self):
        self.my_domain.minimum_ttl = 123
        self.my_domain.save()
        self.assertEqual(DomainSerializer(self.my_domain).data["minimum_ttl"], 123)


class AutoDelegationDomainOwnerTests(DomainOwnerTestCase):
    DYN = True

    def test_delete_my_domain(self):
        url = self.reverse("v1:domain-detail", name=self.my_domain.name)
        with self.assertRequests(
            self.requests_desec_domain_deletion(domain=self.my_domain)
        ):
            response = self.client.delete(url)
            self.assertStatus(response, status.HTTP_204_NO_CONTENT)

        response = self.client.get(url)
        self.assertStatus(response, status.HTTP_404_NOT_FOUND)

    def test_delete_my_domain_no_permission(self):
        self.token.perm_delete_domain = False
        self.token.save()

        url = self.reverse("v1:domain-detail", name=self.my_domain.name)
        response = self.client.delete(url)
        self.assertStatus(response, status.HTTP_403_FORBIDDEN)

    def test_delete_other_domains(self):
        url = self.reverse("v1:domain-detail", name=self.other_domain.name)
        with self.assertRequests():
            response = self.client.delete(url)
            self.assertStatus(response, status.HTTP_204_NO_CONTENT)
            self.assertTrue(Domain.objects.filter(pk=self.other_domain.pk).exists())

    def drop_local_domains(self):
        # The fixture hands the owner NUM_OWNED_DOMAINS locally registrable
        # domains, of which only one may be *created* per account. Dropping them
        # via the ORM leaves the API free to register one.
        self.owner.domains.under_local_public_suffix().delete()

    def test_create_auto_delegated_domains(self):
        for suffix in self.AUTO_DELEGATION_DOMAINS:
            self.drop_local_domains()  # one at a time, whatever the suffix
            name = self.random_domain_name(suffix)
            with self.assertRequests(
                self.requests_desec_domain_creation_auto_delegation(name=name)
            ):
                response = self.client.post(
                    self.reverse("v1:domain-list"), {"name": name}
                )
                self.assertStatus(response, status.HTTP_201_CREATED)
                self.assertFalse(mail.outbox)  # do not send email

            domain = Domain.objects.get(name=name)
            self.assertTrue(domain.is_locally_registrable)
            self.assertEqual(domain.renewal_state, Domain.RenewalState.FRESH)

    def test_domain_limit_local(self):
        """
        At most one per account. They are free and, being secured by us, count
        towards the domain limit's base -- so without this the limit could be
        raised indefinitely at no cost.
        """
        url = self.reverse("v1:domain-list")
        name = self.random_domain_name(self.AUTO_DELEGATION_DOMAINS)

        response = self.client.post(url, {"name": name})
        self.assertStatus(response, status.HTTP_400_BAD_REQUEST)
        detail = response.data["name"][0]
        self.assertIn("Only one domain under", detail)
        # ... and says which one is in the way.
        self.assertIn(self.my_domain.name, detail)
        self.assertFalse(Domain.objects.filter(name=name).exists())
        self.assertFalse(mail.outbox)  # do not send email

        # Once the account has none, it may register one again.
        self.drop_local_domains()
        with self.assertRequests(
            self.requests_desec_domain_creation_auto_delegation(name)
        ):
            response = self.client.post(url, {"name": name})
        self.assertStatus(response, status.HTTP_201_CREATED)

    def test_domain_limit_local_pinned(self):
        """A pinned domain limit takes over from the per-account cap."""
        self.owner.limit_domains = self.owner.domains.count() + 1
        self.owner.save()
        name = self.random_domain_name(self.AUTO_DELEGATION_DOMAINS)
        with self.assertRequests(
            self.requests_desec_domain_creation_auto_delegation(name)
        ):
            response = self.client.post(self.reverse("v1:domain-list"), {"name": name})
        self.assertStatus(response, status.HTTP_201_CREATED)

    def test_domain_limit_general(self):
        """The per-account cap on local domains is not the domain limit."""
        self.owner.limit_domains = self.owner.domains.count()
        self.owner.save()
        response = self.client.post(
            self.reverse("v1:domain-list"), {"name": self.random_domain_name()}
        )
        self.assertContains(
            response, "Domain limit", status_code=status.HTTP_403_FORBIDDEN
        )

    def test_domain_minimum_ttl(self):
        url = self.reverse("v1:domain-list")
        self.drop_local_domains()
        name = self.random_domain_name(self.AUTO_DELEGATION_DOMAINS)
        with self.assertRequests(
            self.requests_desec_domain_creation_auto_delegation(name)
        ):
            response = self.client.post(url, {"name": name})
        self.assertStatus(response, status.HTTP_201_CREATED)
        self.assertEqual(response.data["minimum_ttl"], settings.MINIMUM_TTL_DEFAULT)


class DomainManagerTestCase(DesecTestCase):
    def test_filter_qname(self):
        user1, user2 = self.create_user(), self.create_user()
        # Domain names must not collide with the local public suffixes created in setUp()
        domains = {
            user1: ["domain.parent.example", "foobar.example"],
            user2: ["parent.example", "desec.example"],
        }
        for user, names in domains.items():
            for name in names:
                Domain(name=name, owner=user).save()

        config = {
            "domain.parent.example": {
                None: ["domain.parent.example", "parent.example"],
                user1: ["domain.parent.example"],
                user2: ["parent.example"],
            },
            "foo.bar.baz.foobar.example": {
                None: ["foobar.example"],
                user1: ["foobar.example"],
                user2: [],
            },
            "parent.example": {
                None: ["parent.example"],
                user1: [],
                user2: ["parent.example"],
            },
            "foobar.desec.example": {
                None: ["desec.example"],
                user1: [],
                user2: ["desec.example"],
            },
        }
        config["sub.domain.parent.example"] = config["domain.parent.example"]

        for qname, cases in config.items():
            for name in [qname, f"*.{qname}"]:
                for owner, expected in cases.items():
                    filter_kwargs = dict(owner=owner) if owner is not None else {}
                    qs = Domain.objects.filter_qname(name, **filter_kwargs).values_list(
                        "name", flat=True
                    )
                    self.assertListEqual(list(qs), expected)

    def test_filter_qname_invalid(self):
        for qname in [
            "foo@bar.com",
            "*.*.a.example",
            "*foo.b.example",
            "foo.*.example",
            "example.com/",
            "a_B_example",
        ]:
            self.assertFalse(Domain.objects.filter_qname(qname))
