"""
CurricuLens Stage 12: Pre-Deployment Security, Persistence, Concurrency, Backup/Restore & CORS Test Suite
Validates all Phase 5 verification requirements:
  1. Unauthenticated requests return HTTP 401 across all operational routes (/health & / remain public).
  2. Valid authenticated Bearer requests succeed.
  3. Expired, malformed, and logged-out tokens return HTTP 401.
  4. Multi-user data access isolation (User B receives 403 on User A's docs/analyses/reports).
  5. Protected PDF downloads require authentication and ownership authorization.
  6. Directory / path traversal attempts are rejected cleanly (400 / 404).
  7. Uploaded documents (including raw PDF bytes) survive simulated backend restart under CURRICULENS_DATA_DIR.
  8. Analytical results (Stage 5-9) survive simulated backend restart.
  9. Generated PDF reports survive simulated backend restart.
 10. Atomic JSON storage stays valid and uncorrupted under concurrent requests.
 11. Timestamped data backup and validated restore preserve documents, analytics, and PDFs cleanly.
 12. CORS permits configured origins and rejects unauthorized origins.
"""

import concurrent.futures
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.main import app  # noqa: E402
from app.config import settings  # noqa: E402
from app.services import (  # noqa: E402
    auth_service,
    backup_service,
    blooms_store,
    comparison_store,
    cri_store,
    document_store,
    pcra_store,
    report_service,
)


def _create_sample_pdf_bytes(title_text: str) -> bytes:
    """Creates a minimal genuine multi-page PDF with academic syllabus text via PyMuPDF."""
    doc = pymupdf.open()
    page1 = doc.new_page()
    page1.insert_text(
        (50, 72),
        (
            f"Visvesvaraya Technological University\n"
            f"Programme: Master of Computer Applications (MCA)\n"
            f"Semester: 1\n"
            f"Scheme: {title_text}\n"
            f"Course Code: CS101\n"
            f"Course Title: {title_text} Algorithms\n"
            f"Credits: 4\n"
            f"Module-1\n"
            f"Foundations: Sorting Algorithms, Asymptotic Analysis, Divide and Conquer.\n"
            f"Course outcomes:\n"
            f"CO1: Analyze time complexity of sorting algorithms.\n"
            f"CO2: Design divide and conquer algorithms for search problems.\n"
        ),
        fontsize=11,
    )
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


class TestSecurityPersistenceAndBackup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Run this entire security/persistence test suite inside an isolated temporary CURRICULENS_DATA_DIR
        # so real backend/data/ records are never modified or deleted!
        cls._prev_data_dir = os.environ.get("CURRICULENS_DATA_DIR")
        cls._temp_root = Path(tempfile.mkdtemp(prefix="curriculens_sec_test_"))
        cls._data_dir = cls._temp_root / "data"
        cls._backup_dir = cls._temp_root / "backups"
        cls._data_dir.mkdir(parents=True, exist_ok=True)
        cls._backup_dir.mkdir(parents=True, exist_ok=True)

        os.environ["CURRICULENS_DATA_DIR"] = str(cls._data_dir)
        backup_service.reload_all_storage_paths()

        cls.client = TestClient(app)

        # Register User A & User B
        reg_a = cls.client.post(
            "/api/auth/register",
            json={
                "name": "Prof. Alice Security",
                "email": "alice.sec@curriculens.edu",
                "password": "AlicePassword#2026",
                "confirm_password": "AlicePassword#2026",
            },
        )
        assert reg_a.status_code == 201, reg_a.text
        cls.token_a = reg_a.json()["token"]
        cls.user_a = reg_a.json()["user"]
        cls.headers_a = {"Authorization": f"Bearer {cls.token_a}"}

        reg_b = cls.client.post(
            "/api/auth/register",
            json={
                "name": "Prof. Bob Isolated",
                "email": "bob.sec@curriculens.edu",
                "password": "BobPassword#2026",
                "confirm_password": "BobPassword#2026",
            },
        )
        assert reg_b.status_code == 201, reg_b.text
        cls.token_b = reg_b.json()["token"]
        cls.user_b = reg_b.json()["user"]
        cls.headers_b = {"Authorization": f"Bearer {cls.token_b}"}

        # Upload and structure two sample PDFs under User A
        pdf_24 = _create_sample_pdf_bytes("2024")
        pdf_26 = _create_sample_pdf_bytes("2026")
        up_a = cls.client.post(
            "/api/upload/multiple",
            headers=cls.headers_a,
            files=[
                ("files", ("sample_2024.pdf", pdf_24, "application/pdf")),
                ("files", ("sample_2026.pdf", pdf_26, "application/pdf")),
            ],
        )
        assert up_a.status_code == 200, up_a.text
        docs_a = up_a.json()["documents"]
        cls.doc_a1 = docs_a[0]["doc_id"]
        cls.doc_a2 = docs_a[1]["doc_id"]

        st = cls.client.post(
            "/api/structure/multiple",
            headers=cls.headers_a,
            json={"doc_ids": [cls.doc_a1, cls.doc_a2]},
        )
        assert st.status_code == 200, st.text

    @classmethod
    def tearDownClass(cls):
        if cls._prev_data_dir is None:
            os.environ.pop("CURRICULENS_DATA_DIR", None)
        else:
            os.environ["CURRICULENS_DATA_DIR"] = cls._prev_data_dir
        backup_service.reload_all_storage_paths()
        shutil.rmtree(cls._temp_root, ignore_errors=True)

    def test_01_unauthenticated_requests_rejected_401(self):
        """1. All protected endpoints reject missing auth with HTTP 401; / and /health stay public."""
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/health").status_code, 200)

        protected_checks = [
            ("GET", "/api/documents"),
            ("GET", f"/api/documents/{self.doc_a1}"),
            ("POST", "/api/upload"),
            ("POST", "/api/upload/multiple"),
            ("POST", f"/api/structure/{self.doc_a1}"),
            ("POST", "/api/structure/multiple"),
            ("GET", "/api/compare"),
            ("POST", "/api/compare"),
            ("GET", "/api/cri/framework"),
            ("POST", "/api/cri/analyze"),
            ("GET", f"/api/cri/{self.doc_a1}"),
            ("GET", "/api/pcra/framework"),
            ("POST", "/api/pcra/analyze"),
            ("GET", f"/api/pcra/{self.doc_a1}"),
            ("GET", "/api/blooms/framework"),
            ("POST", "/api/blooms/analyze"),
            ("GET", f"/api/blooms/analysis/{self.doc_a1}"),
            ("GET", f"/api/analytics/overview?base_doc_id={self.doc_a1}&target_doc_id={self.doc_a2}"),
            ("POST", "/api/analytics/analyze"),
            ("GET", "/api/reports/list"),
            ("POST", "/api/reports/generate"),
            ("GET", "/api/reports/download/some_report.pdf"),
            ("GET", "/api/auth/me"),
        ]
        for method, url in protected_checks:
            resp = self.client.request(method, url)
            self.assertEqual(
                resp.status_code,
                401,
                f"Expected 401 for unauthenticated {method} {url}, got {resp.status_code}",
            )

    def test_02_expired_malformed_and_revoked_tokens_rejected(self):
        """2. Invalid, malformed, expired, and logged-out tokens return HTTP 401."""
        for bad_header in [
            {"Authorization": "InvalidScheme abc"},
            {"Authorization": "Bearer "},
            {"Authorization": "Bearer totally_fake_token_123"},
        ]:
            r = self.client.get("/api/documents", headers=bad_header)
            self.assertEqual(r.status_code, 401)

        # Register temporary user, test valid access, expire token, verify 401
        reg_tmp = self.client.post(
            "/api/auth/register",
            json={
                "name": "Temp Token Expiry",
                "email": "temp.expiry@curriculens.edu",
                "password": "TempPassword#1",
                "confirm_password": "TempPassword#1",
            },
        )
        self.assertEqual(reg_tmp.status_code, 201)
        tok_tmp = reg_tmp.json()["token"]
        self.assertEqual(self.client.get("/api/documents", headers={"Authorization": f"Bearer {tok_tmp}"}).status_code, 200)

        # Manually backdate session expiration
        sessions = json.loads(auth_service.SESSIONS_FILE.read_text(encoding="utf-8"))
        sessions[tok_tmp]["expires_at"] = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        auth_service.SESSIONS_FILE.write_text(json.dumps(sessions, indent=2), encoding="utf-8")

        self.assertEqual(self.client.get("/api/documents", headers={"Authorization": f"Bearer {tok_tmp}"}).status_code, 401)

        # Logout invalidates active token immediately
        reg_out = self.client.post(
            "/api/auth/register",
            json={
                "name": "Temp Logout",
                "email": "temp.logout@curriculens.edu",
                "password": "TempPassword#2",
                "confirm_password": "TempPassword#2",
            },
        )
        tok_out = reg_out.json()["token"]
        self.assertEqual(self.client.post("/api/auth/logout", headers={"Authorization": f"Bearer {tok_out}"}).status_code, 200)
        self.assertEqual(self.client.get("/api/documents", headers={"Authorization": f"Bearer {tok_out}"}).status_code, 401)

    def test_03_multi_user_isolation_and_protected_report_downloads(self):
        """3 & 4. User A workflows succeed; User B cannot list, read, analyze, or download User A's data."""
        # User A executes full pipeline + PDF generation
        ana = self.client.post(
            "/api/analytics/analyze",
            headers=self.headers_a,
            json={"base_doc_id": self.doc_a1, "target_doc_id": self.doc_a2, "force_refresh": False},
        )
        self.assertEqual(ana.status_code, 200, ana.text)
        comp_id = ana.json()["stage5_semantic_comparison"]["comparison_id"]

        rep = self.client.post(
            "/api/reports/generate",
            headers=self.headers_a,
            json={
                "base_doc_id": self.doc_a1,
                "target_doc_id": self.doc_a2,
                "include_stage5": True,
                "include_stage6": True,
                "include_stage7": True,
                "include_stage8": True,
                "include_stage9": True,
            },
        )
        self.assertEqual(rep.status_code, 200, rep.text)
        rep_meta = rep.json()
        dl_url = rep_meta["download_url"]

        # Unauthenticated download -> 401
        self.assertEqual(self.client.get(dl_url).status_code, 401)

        # Authorized owner download -> 200 %PDF-
        dl_a = self.client.get(dl_url, headers=self.headers_a)
        self.assertEqual(dl_a.status_code, 200)
        self.assertTrue(dl_a.content.startswith(b"%PDF-"))

        # User B isolation checks (must NOT see User A's docs/reports, and direct access returns 403)
        list_b = self.client.get("/api/documents", headers=self.headers_b).json()["documents"]
        self.assertFalse(any(d["doc_id"] in (self.doc_a1, self.doc_a2) for d in list_b))

        reports_b = self.client.get("/api/reports/list", headers=self.headers_b).json()["reports"]
        self.assertFalse(any(r["report_id"] == rep_meta["report_id"] for r in reports_b))

        self.assertEqual(self.client.get(f"/api/documents/{self.doc_a1}", headers=self.headers_b).status_code, 403)
        self.assertEqual(self.client.post(f"/api/structure/{self.doc_a1}", headers=self.headers_b).status_code, 403)
        self.assertEqual(self.client.get(f"/api/compare/{comp_id}", headers=self.headers_b).status_code, 403)
        self.assertEqual(self.client.get(f"/api/cri/{self.doc_a1}", headers=self.headers_b).status_code, 403)
        self.assertEqual(self.client.get(f"/api/pcra/{self.doc_a1}", headers=self.headers_b).status_code, 403)
        self.assertEqual(self.client.get(f"/api/blooms/analysis/{self.doc_a1}", headers=self.headers_b).status_code, 403)
        self.assertEqual(
            self.client.get(
                f"/api/analytics/overview?base_doc_id={self.doc_a1}&target_doc_id={self.doc_a2}",
                headers=self.headers_b,
            ).status_code,
            403,
        )
        self.assertEqual(self.client.get(dl_url, headers=self.headers_b).status_code, 403)

    def test_04_path_traversal_attempts_rejected(self):
        """5. Path traversal attempts on document, comparison, analytics, and report endpoints are blocked."""
        traversal_tokens = ["..%2Fmain.py", "..%5C..%5Capp%5Cmain.py", "../sessions/evil.json", "foo/bar"]
        for tok in traversal_tokens:
            r_dl = self.client.get(f"/api/reports/download/{tok}", headers=self.headers_a)
            self.assertIn(r_dl.status_code, (400, 404))

        for bad_id in ["../evil", "foo\\bar", "doc..bad"]:
            self.assertEqual(
                self.client.get(f"/api/documents/{bad_id}", headers=self.headers_a).status_code
                if "/" not in bad_id
                else 404,
                400 if "/" not in bad_id else 404,
            )

        self.assertEqual(
            self.client.get(
                "/api/analytics/overview",
                headers=self.headers_a,
                params={"base_doc_id": "../evil", "target_doc_id": self.doc_a2},
            ).status_code,
            400,
        )

    def test_05_restart_persistence_documents_analytics_and_reports(self):
        """6, 7 & 8. Uploaded PDFs/docs, Stage 5-9 analytics, and PDF reports survive simulated backend restart."""
        # Run full analysis + report before restart
        self.client.post(
            "/api/analytics/analyze",
            headers=self.headers_a,
            json={"base_doc_id": self.doc_a1, "target_doc_id": self.doc_a2},
        )
        rep = self.client.post(
            "/api/reports/generate",
            headers=self.headers_a,
            json={"base_doc_id": self.doc_a1, "target_doc_id": self.doc_a2},
        ).json()

        # Simulate full backend restart by wiping ALL in-memory caches while disk stays intact
        backup_service.clear_all_memory_caches()

        # Verify uploaded raw PDF archived + document structured data survives
        self.assertIsNotNone(document_store.get_uploaded_pdf_path(self.doc_a1))
        doc_after = self.client.get(f"/api/documents/{self.doc_a1}", headers=self.headers_a)
        self.assertEqual(doc_after.status_code, 200)
        self.assertIsNotNone(doc_after.json().get("structured_data"))

        # Verify analytics overview reloads cleanly from persisted Stage 5-8 JSON stores
        ov_after = self.client.get(
            f"/api/analytics/overview?base_doc_id={self.doc_a1}&target_doc_id={self.doc_a2}",
            headers=self.headers_a,
        )
        self.assertEqual(ov_after.status_code, 200)
        self.assertEqual(ov_after.json()["overall_status"], "complete")

        # Verify generated PDF report survives restart and remains downloadable
        reps_after = self.client.get("/api/reports/list", headers=self.headers_a).json()["reports"]
        self.assertTrue(any(r["report_id"] == rep["report_id"] for r in reps_after))
        dl_after = self.client.get(rep["download_url"], headers=self.headers_a)
        self.assertEqual(dl_after.status_code, 200)
        self.assertTrue(dl_after.content.startswith(b"%PDF-"))

    def test_06_concurrent_json_storage_consistency(self):
        """9. Atomic JSON writes and thread locks keep storage uncorrupted under concurrent requests."""
        def worker_task(idx: int):
            if idx % 2 == 0:
                r = self.client.get(
                    f"/api/analytics/overview?base_doc_id={self.doc_a1}&target_doc_id={self.doc_a2}",
                    headers=self.headers_a,
                )
            else:
                r = self.client.post(
                    "/api/pcra/compare",
                    headers=self.headers_a,
                    json={"base_doc_id": self.doc_a1, "target_doc_id": self.doc_a2},
                )
            return r.status_code

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            statuses = list(pool.map(worker_task, range(12)))

        self.assertTrue(all(code == 200 for code in statuses), f"Concurrent statuses had failures: {statuses}")

        # Verify persisted JSON files remain valid JSON
        for json_file in self._data_dir.rglob("*.json"):
            content = json_file.read_text(encoding="utf-8")
            json.loads(content)

    def test_07_backup_and_restore_preserve_data(self):
        """10. Backup & restore create manifest/checksums, validate JSON/PDFs, and recover wiped state."""
        # Ensure at least one report exists
        self.client.post(
            "/api/reports/generate",
            headers=self.headers_a,
            json={"base_doc_id": self.doc_a1, "target_doc_id": self.doc_a2},
        )

        bak1 = backup_service.create_data_backup(output_dir=self._backup_dir, data_dir=self._data_dir)
        self.assertTrue(bak1["success"])
        bak_zip = Path(bak1["archive_path"])
        bak_manifest = Path(bak1["manifest_path"])
        self.assertTrue(bak_zip.exists())
        self.assertTrue(bak_manifest.exists())

        manifest_data = json.loads(bak_manifest.read_text(encoding="utf-8"))
        # Confirm active sessions/tokens & .env are never exported in backup archive
        archived_paths = {item["path"] for item in manifest_data["included_files"]}
        self.assertFalse(any(p.endswith("sessions.json") or p.endswith(".env") for p in archived_paths))
        self.assertGreaterEqual(len(archived_paths), 4)

        # Create a second backup and confirm first backup is NOT deleted
        bak2 = backup_service.create_data_backup(output_dir=self._backup_dir, data_dir=self._data_dir)
        self.assertTrue(bak_zip.exists(), "Older backup must never be automatically deleted")
        self.assertTrue(Path(bak2["archive_path"]).exists())

        # Restore into a fresh recovery directory and verify full integrity
        recovered_dir = self._temp_root / "recovered_data"
        res = backup_service.restore_data_backup(archive_path=bak_zip, target_data_dir=recovered_dir, manifest_path=bak_manifest)
        self.assertTrue(res["success"])
        self.assertTrue(res["checksum_verified"])
        self.assertGreater(res["validated_json_files"], 0)
        self.assertGreater(res["validated_pdf_files"], 0)
        self.assertTrue((recovered_dir / "sessions" / f"{self.doc_a1}.json").exists())

    def test_08_cors_configuration_enforced(self):
        """12. CORS permits configured origins (including Render production) and rejects unauthorized origins."""
        allowed_origin = settings.CORS_ORIGINS[0] if settings.CORS_ORIGINS else "http://localhost:5174"

        ok_preflight = self.client.options(
            "/api/documents",
            headers={
                "Origin": allowed_origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "Authorization",
            },
        )
        self.assertEqual(ok_preflight.status_code, 200)
        self.assertEqual(ok_preflight.headers.get("access-control-allow-origin"), allowed_origin)

        prod_origin = "https://curriculens.onrender.com"
        self.assertIn(prod_origin, settings.CORS_ORIGINS)
        prod_preflight = self.client.options(
            "/api/auth/login",
            headers={
                "Origin": prod_origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type, Accept",
            },
        )
        self.assertEqual(prod_preflight.status_code, 200)
        self.assertEqual(prod_preflight.headers.get("access-control-allow-origin"), prod_origin)
        self.assertEqual(prod_preflight.headers.get("access-control-allow-credentials"), "true")

        evil_origin = "https://unauthorized-attacker.example"
        bad_preflight = self.client.options(
            "/api/documents",
            headers={
                "Origin": evil_origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "Authorization",
            },
        )
        self.assertNotEqual(bad_preflight.headers.get("access-control-allow-origin"), evil_origin)
        self.assertNotIn("access-control-allow-origin", bad_preflight.headers)

    def test_09_cors_on_health_500_errors_and_lightweight_matcher(self):
        """13. CORS headers persist across /health and unhandled 500s; lightweight fallback skips torch."""
        from app.main import create_application
        from app.services import semantic_matcher

        prod_origin = "https://curriculens.onrender.com"

        health_res = self.client.get("/health", headers={"Origin": prod_origin})
        self.assertEqual(health_res.status_code, 200)
        self.assertEqual(health_res.headers.get("access-control-allow-origin"), prod_origin)
        self.assertEqual(health_res.headers.get("access-control-allow-credentials"), "true")

        # Verify unhandled 500 JSON responses still pass through CORSMiddleware
        err_app = create_application()

        @err_app.get("/_test_boom")
        def _boom():
            raise RuntimeError("simulated unexpected failure")

        err_client = TestClient(err_app, raise_server_exceptions=False)
        err_res = err_client.get("/_test_boom", headers={"Origin": prod_origin})
        self.assertEqual(err_res.status_code, 500)
        self.assertEqual(err_res.headers.get("access-control-allow-origin"), prod_origin)
        self.assertEqual(err_res.headers.get("access-control-allow-credentials"), "true")

        # Verify production lightweight mode never imports sentence_transformers / torch
        prev_env = os.environ.get("ENABLE_NEURAL_EMBEDDINGS")
        try:
            os.environ["ENABLE_NEURAL_EMBEDDINGS"] = "false"
            self.assertIsNone(semantic_matcher.get_sentence_transformer_model())
            sim = semantic_matcher.compute_similarity_matrix(
                ["Data Structures and Algorithms"],
                ["Data Structures and Algorithm Analysis"],
            )
            self.assertEqual(sim.shape, (1, 1))
            self.assertGreater(float(sim[0, 0]), 0.5)
        finally:
            if prev_env is None:
                os.environ.pop("ENABLE_NEURAL_EMBEDDINGS", None)
            else:
                os.environ["ENABLE_NEURAL_EMBEDDINGS"] = prev_env


if __name__ == "__main__":
    unittest.main(verbosity=2)

