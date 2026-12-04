"""
CurricuLens Authentication & Persistence Test Suite
Verifies PBKDF2-SHA256 user registration/login/session/logout, password hashing,
input validation, document persistence endpoints, and PCRA comparison persistence.
"""

import json
import sys
import unittest
from pathlib import Path
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.main import app  # noqa: E402
from app.services.auth_service import USERS_FILE, SESSIONS_FILE  # noqa: E402
from app.services.pcra_store import get_pcra_analysis  # noqa: E402


class TestAuthAndPersistence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.test_email = "qa_verifier_temp@curriculens.local"

    def tearDown(self):
        # Remove test user and any active test sessions without touching real data
        if USERS_FILE.exists():
            try:
                users = json.loads(USERS_FILE.read_text(encoding="utf-8"))
                users.pop(self.test_email, None)
                USERS_FILE.write_text(json.dumps(users, indent=2), encoding="utf-8")
            except Exception:
                pass
        if SESSIONS_FILE.exists():
            try:
                sessions = json.loads(SESSIONS_FILE.read_text(encoding="utf-8"))
                cleaned = {
                    tok: meta
                    for tok, meta in sessions.items()
                    if meta.get("email") != self.test_email
                }
                SESSIONS_FILE.write_text(json.dumps(cleaned, indent=2), encoding="utf-8")
            except Exception:
                pass

    def test_01_register_validation_and_hashing(self):
        """1. Validates email/password/mismatch and stores hashed PBKDF2 password."""
        # Password mismatch
        bad_mismatch = self.client.post(
            "/api/auth/register",
            json={
                "name": "QA User",
                "email": self.test_email,
                "password": "StrongPassword123",
                "confirm_password": "DifferentPassword123",
            },
        )
        self.assertEqual(bad_mismatch.status_code, 400)

        # Short password
        bad_short = self.client.post(
            "/api/auth/register",
            json={
                "name": "QA User",
                "email": self.test_email,
                "password": "123",
                "confirm_password": "123",
            },
        )
        self.assertEqual(bad_short.status_code, 400)

        # Valid registration
        ok = self.client.post(
            "/api/auth/register",
            json={
                "name": "Dr. QA Reviewer",
                "email": self.test_email,
                "password": "StrongPassword123",
                "confirm_password": "StrongPassword123",
            },
        )
        self.assertEqual(ok.status_code, 201)
        data = ok.json()
        self.assertTrue(data["success"])
        self.assertIn("token", data)
        self.assertEqual(data["user"]["email"], self.test_email)

        # Confirm plaintext password is never persisted in users.json
        stored_users = json.loads(USERS_FILE.read_text(encoding="utf-8"))
        user_rec = stored_users[self.test_email]
        self.assertNotIn("StrongPassword123", json.dumps(user_rec))
        self.assertEqual(user_rec["hash_algorithm"], "pbkdf2_hmac_sha256_200000")
        self.assertEqual(len(user_rec["password_salt"]), 32)
        self.assertEqual(len(user_rec["password_hash"]), 64)

        # Duplicate email rejected cleanly with 409
        dup = self.client.post(
            "/api/auth/register",
            json={
                "name": "Dr. QA Reviewer",
                "email": self.test_email,
                "password": "StrongPassword123",
                "confirm_password": "StrongPassword123",
            },
        )
        self.assertEqual(dup.status_code, 409)

    def test_02_login_me_and_logout_lifecycle(self):
        """2. Verifies login, Bearer session lookup (/me), invalid credentials, and logout."""
        self.client.post(
            "/api/auth/register",
            json={
                "name": "Prof. Session Test",
                "email": self.test_email,
                "password": "ValidPassword99",
                "confirm_password": "ValidPassword99",
            },
        )

        # Wrong password -> 401
        wrong = self.client.post(
            "/api/auth/login",
            json={"email": self.test_email, "password": "WrongPassword"},
        )
        self.assertEqual(wrong.status_code, 401)

        # Correct login -> 200
        good = self.client.post(
            "/api/auth/login",
            json={"email": self.test_email, "password": "ValidPassword99"},
        )
        self.assertEqual(good.status_code, 200)
        token = good.json()["token"]

        # Unauthenticated /me -> 401
        no_auth = self.client.get("/api/auth/me")
        self.assertEqual(no_auth.status_code, 401)

        # Authenticated /me -> 200
        me = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["user"]["email"], self.test_email)

        # Logout revokes session token
        out = self.client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(out.status_code, 200)

        after_logout = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(after_logout.status_code, 401)

    def test_03_document_persistence_endpoints(self):
        """3. Verifies GET /api/documents and GET /api/documents/{doc_id} enforce auth and restore docs."""
        # Unauthenticated requests must be rejected with 401
        self.assertEqual(self.client.get("/api/documents").status_code, 401)
        self.assertEqual(self.client.get("/api/documents/doc_2024_test").status_code, 401)

        reg = self.client.post(
            "/api/auth/register",
            json={
                "name": "Prof. Doc Persistence",
                "email": self.test_email,
                "password": "ValidPassword99",
                "confirm_password": "ValidPassword99",
            },
        )
        self.assertEqual(reg.status_code, 201)
        headers = {"Authorization": f"Bearer {reg.json()['token']}"}

        lst = self.client.get("/api/documents", headers=headers)
        self.assertEqual(lst.status_code, 200)
        self.assertTrue(lst.json()["success"])
        self.assertGreaterEqual(lst.json()["total"], 2)

        doc_resp = self.client.get("/api/documents/doc_2024_test", headers=headers)
        self.assertEqual(doc_resp.status_code, 200)
        doc_json = doc_resp.json()
        self.assertEqual(doc_json["doc_id"], "doc_2024_test")
        self.assertTrue(doc_json["success"])
        self.assertIsNotNone(doc_json.get("structured_data"))

        missing = self.client.get("/api/documents/nonexistent_doc_xyz", headers=headers)
        self.assertEqual(missing.status_code, 404)

    def test_04_pcra_compare_persists_base_and_target_analyses(self):
        """4. Verifies /api/pcra/compare enforces auth and stores both comparison and individual doc analyses."""
        unauth = self.client.post(
            "/api/pcra/compare",
            json={"base_doc_id": "doc_2024_test", "target_doc_id": "doc_2026_test"},
        )
        self.assertEqual(unauth.status_code, 401)

        reg = self.client.post(
            "/api/auth/register",
            json={
                "name": "Prof. PCRA Persistence",
                "email": self.test_email,
                "password": "ValidPassword99",
                "confirm_password": "ValidPassword99",
            },
        )
        self.assertEqual(reg.status_code, 201)
        headers = {"Authorization": f"Bearer {reg.json()['token']}"}

        resp = self.client.post(
            "/api/pcra/compare",
            headers=headers,
            json={
                "base_doc_id": "doc_2024_test",
                "target_doc_id": "doc_2026_test",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIsNotNone(get_pcra_analysis("doc_2024_test"))
        self.assertIsNotNone(get_pcra_analysis("doc_2026_test"))

    def test_05_expired_session_rejected_and_parser_regressions(self):
        """5. Verifies expired session tokens are rejected (401) and general parser rules prevent split fragments."""
        from datetime import datetime, timezone, timedelta
        from app.services.syllabus_parser import extract_topics_from_text

        # Register, expire session manually, verify 401
        reg = self.client.post(
            "/api/auth/register",
            json={
                "name": "Prof. Expiry Test",
                "email": self.test_email,
                "password": "ValidPassword99",
                "confirm_password": "ValidPassword99",
            },
        )
        self.assertEqual(reg.status_code, 201)
        tok = reg.json()["token"]

        sessions = json.loads(SESSIONS_FILE.read_text(encoding="utf-8"))
        sessions[tok]["expires_at"] = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        SESSIONS_FILE.write_text(json.dumps(sessions, indent=2), encoding="utf-8")

        expired_resp = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
        self.assertEqual(expired_resp.status_code, 401)

        # General parser regression rules (compound spacing, parenthetical commas, leading 'and ')
        raw_sample = (
            "Recovery and Atomicity  Log  Based Recovery, "
            "Types of Machine Learning (Supervised, Unsupervised and Reinforcement Learning), "
            "Sequential Search and Brute-Force String Matching, and Decrease and Conquer - Binary Search"
        )
        topics, _ = extract_topics_from_text(raw_sample, 1, raw_sample, 0)
        topic_names = [t["topic"] for t in topics]
        self.assertIn("Log-Based Recovery", topic_names)
        self.assertNotIn("Log", topic_names)
        self.assertNotIn("Based Recovery", topic_names)
        self.assertIn("Types of Machine Learning (Supervised, Unsupervised and Reinforcement Learning)", topic_names)
        self.assertIn("Decrease and Conquer", topic_names)
        self.assertNotIn("and Decrease and Conquer", topic_names)


if __name__ == "__main__":
    unittest.main(verbosity=2)
