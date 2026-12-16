import json

from rest_framework import status

from desecapi.tests.base import DesecTestCase


class ReplicationTest(DesecTestCase):
    def test_serials(self):
        url = self.reverse("v1:serial")
        zones = [
            {"name": "test.example.", "serial": 12345},
            {"name": "example.org.", "serial": 54321},
        ]
        serials = {zone["name"]: zone["serial"] for zone in zones}
        pdns_requests = [
            {
                "method": "GET",
                "url": self.get_full_pdns_url(r"/zones\?dnssec=false", ns="MASTER"),
                "status": 200,
                "body": json.dumps(zones),
            }
        ]

        # Run twice to make sure cache output varies on remote address
        for _ in range(2):
            for remote_addr in ("123.8.0.2", "2001:db8::2"):
                response = self.client.get(path=url, REMOTE_ADDR=remote_addr)
                self.assertStatus(response, status.HTTP_401_UNAUTHORIZED)

            with self.assertRequests(pdns_requests):
                response = self.client.get(path=url, REMOTE_ADDR="10.8.0.2")
            self.assertStatus(response, status.HTTP_200_OK)
            self.assertEqual(response.data, serials)

            # Do not expect pdns request in next iteration (result will be cached)
            pdns_requests = []
