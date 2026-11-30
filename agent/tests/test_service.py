import os
import unittest

os.environ["MEDICARE_GRAPH_TEST_ONLY"] = "1"
os.environ["MEDICARE_GRAPH_TEST_TOKEN"] = "a" * 64

from fastapi.testclient import TestClient
from service import app


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, client=("127.0.0.1", 12345))
        self.path = "/internal/synthetic-consultation"
        self.headers = {"Authorization": "Bearer " + "a" * 64}
        self.payload = {"text": "synthetic", "synthetic_confirmed": True, "records": [], "records_confirmed": False}

    def test_requires_internal_token(self):
        self.assertEqual(self.client.post(self.path, json=self.payload).status_code, 401)
        self.assertEqual(self.client.post(self.path, headers={"Authorization": "Bearer wrong"}, json=self.payload).status_code, 401)

    def test_rejects_unexpected_fields_and_oversized_input(self):
        self.assertEqual(self.client.post(self.path, headers=self.headers, json={**self.payload, "member_id": "forged"}).status_code, 400)
        self.assertEqual(self.client.post(self.path, headers=self.headers, json={**self.payload, "text": "x" * 21000}).status_code, 413)
        self.assertEqual(self.client.post(self.path, headers=self.headers, json={**self.payload, "synthetic_confirmed": False}).status_code, 400)
        record = {"item":"fictional", "value":"fictional value", "observedOn":None}
        self.assertEqual(self.client.post(self.path, headers=self.headers, json={**self.payload, "records":[record]}).status_code, 400)
        self.assertEqual(self.client.post(self.path, headers=self.headers, json={**self.payload, "records":[{**record,"id":"forged"}], "records_confirmed":True}).status_code, 400)
        self.assertEqual(self.client.post(self.path, headers=self.headers, json={**self.payload, "records":[{**record,"observedOn":"2026-02-30"}], "records_confirmed":True}).status_code, 400)

    def test_graph_returns_status_only(self):
        response = self.client.post(self.path, headers=self.headers, json={**self.payload, "text": "fictional text", "records":[{"item":"fictional", "value":"fictional value", "observedOn":None}], "records_confirmed":True})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "REVIEW_REQUIRED", "mode": "synthetic-graph", "record_count":1})
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertNotIn("fictional text", response.text)
        self.assertNotIn("fictional value", response.text)

    def test_non_loopback_denied(self):
        client = TestClient(app, client=("203.0.113.1", 12345))
        self.assertEqual(client.post(self.path, headers=self.headers, json={"text": "synthetic", "synthetic_confirmed": True}).status_code, 403)


if __name__ == "__main__":
    unittest.main()
