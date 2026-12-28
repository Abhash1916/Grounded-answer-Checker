"""Tests for the Vercel WSGI entry point."""

from io import BytesIO

from app import app


def test_hosted_assets_and_config():
    client = app.test_client()
    for path in ("/", "/app.js", "/styles.css", "/favicon.svg"):
        assert client.get(path).status_code == 200
    config = client.get("/api/config").get_json()
    assert config == {"hosted": True, "upload_limit": 4 * 1024 * 1024}
    assert client.get("/unknown").status_code == 404


def test_hosted_import_check_and_reports():
    client = app.test_client()
    response = client.post("/api/import", data=b"Refunds are available for 30 days.",
                           content_type="application/octet-stream",
                           headers={"X-File-Name": "policy.txt", "X-Document-Target": "reference"})
    reference = response.get_json()["text"]
    payload = {"reference": reference, "answer": "Refunds are available for 30 days."}
    checked = client.post("/api/check", json=payload).get_json()
    assert checked["overall_verdict"] == "SUPPORTED"
    exported = client.post("/api/report", json={**payload, "format": "json"})
    assert exported.get_json() == checked
    pdf = client.post("/api/report", json={**payload, "format": "pdf"})
    assert pdf.data.startswith(b"%PDF-")


def test_hosted_rejects_cross_origin_and_oversized_upload():
    client = app.test_client()
    assert client.post("/api/check", json={}, headers={"Origin": "https://other.example"}).status_code == 403
    response = client.post("/api/import", data=BytesIO(b"x" * (4 * 1024 * 1024 + 1)),
                           content_type="application/octet-stream",
                           headers={"X-File-Name": "file.txt", "X-Document-Target": "answer"})
    assert response.status_code == 413
