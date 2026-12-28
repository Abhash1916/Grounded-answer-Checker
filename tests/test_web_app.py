"""Integration tests for the localhost HTTP adapter."""

from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from io import BytesIO
import json
from threading import Thread
from unittest.mock import Mock

import pytest
from pypdf import PdfReader

from web_app import CheckerHandler


@pytest.fixture
def server():
    with ThreadingHTTPServer(("127.0.0.1", 0), CheckerHandler) as httpd:
        thread = Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        yield httpd.server_port
        httpd.shutdown()
        thread.join()


def request(port, method, path, body=None, headers=None):
    connection = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


def test_assets_and_security_headers(server):
    for path, content_type in [("/", "text/html"), ("/styles.css", "text/css"),
                               ("/app.js", "text/javascript"), ("/favicon.svg", "image/svg+xml")]:
        status, headers, body = request(server, "GET", path)
        assert status == 200 and body
        assert headers["Content-Type"].startswith(content_type)
        assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert request(server, "GET", "/../main.py")[0] == 404


def test_api_uses_checker(server):
    payload = json.dumps({
        "reference": "Refunds are allowed.",
        "answer": "Refunds are allowed. Refunds are not allowed.",
    })
    status, _, body = request(server, "POST", "/api/check", payload,
                              {"Content-Type": "application/json"})
    result = json.loads(body)
    assert status == 200
    assert [item["verdict"] for item in result["assessments"]] == ["SUPPORTED", "UNSUPPORTED"]
    assert all(item["explanation"] for item in result["assessments"])


@pytest.mark.parametrize("payload", ["{", "[]", '{"reference": "", "answer": "Claim."}',
                                     '{"reference": 42, "answer": "Claim."}'])
def test_invalid_payload(server, payload):
    status, _, body = request(server, "POST", "/api/check", payload,
                              {"Content-Type": "application/json"})
    assert status == 400
    assert json.loads(body)["error"]


def test_cross_site_and_content_type_rejected(server):
    assert request(server, "POST", "/api/check", "{}", {"Content-Type": "text/plain"})[0] == 415
    assert request(server, "POST", "/api/check", "{}", {
        "Content-Type": "application/json", "Origin": "https://example.com"
    })[0] == 403
    assert request(server, "GET", "/", headers={"Host": "example.com"})[0] == 403


def test_cancelled_response_is_handled():
    handler = CheckerHandler.__new__(CheckerHandler)
    handler.send_response = Mock()
    handler.send_header = Mock()
    handler.end_headers = Mock()
    handler.wfile = Mock()
    handler.wfile.write.side_effect = BrokenPipeError()
    handler._send(200, b"{}", "application/json")


def test_import_then_check(server):
    status, _, body = request(server, "POST", "/api/import", b"Refunds are allowed.", {
        "Content-Type": "application/octet-stream",
        "X-File-Name": "policy.txt", "X-Document-Target": "reference",
    })
    assert status == 200
    reference = json.loads(body)["text"]
    status, _, body = request(server, "POST", "/api/check", json.dumps({
        "reference": reference, "answer": "Refunds are allowed."
    }), {"Content-Type": "application/json"})
    assert status == 200
    assert json.loads(body)["assessments"][0]["verdict"] == "SUPPORTED"


def test_import_rejects_invalid_type_and_target(server):
    headers = {"Content-Type": "application/octet-stream", "X-File-Name": "bad.exe",
               "X-Document-Target": "reference"}
    assert request(server, "POST", "/api/import", b"data", headers)[0] == 400
    headers["X-File-Name"] = "policy.txt"
    headers["X-Document-Target"] = "other"
    assert request(server, "POST", "/api/import", b"data", headers)[0] == 400


def test_import_rejects_empty_and_oversized_requests(server):
    headers = {"Content-Type": "application/octet-stream", "X-File-Name": "policy.txt",
               "X-Document-Target": "reference"}
    assert request(server, "POST", "/api/import", b"", headers)[0] == 413
    oversized = {**headers, "Content-Length": str(10 * 1024 * 1024 + 1)}
    assert request(server, "POST", "/api/import", b"", oversized)[0] == 413


def test_report_downloads_match_check(server):
    payload = {"reference": "Refunds are allowed.",
               "answer": "Refunds are allowed. Refunds are not allowed."}
    headers = {"Content-Type": "application/json"}
    status, _, body = request(server, "POST", "/api/check", json.dumps(payload), headers)
    assert status == 200
    expected = json.loads(body)
    for fmt in ("json", "pdf"):
        status, response_headers, body = request(
            server, "POST", "/api/report", json.dumps({**payload, "format": fmt}), headers)
        assert status == 200
        assert "attachment" in response_headers["Content-Disposition"]
        if fmt == "json":
            assert json.loads(body) == expected
        else:
            text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(body)).pages)
            assert "PARTIALLY SUPPORTED" in text
            assert "Refunds are not allowed." in text
            assert "Reference evidence" in text
            assert "Explanation" in text
    assert request(server, "POST", "/api/report", json.dumps({**payload, "format": []}), headers)[0] == 400
