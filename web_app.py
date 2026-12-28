"""Serve the local checker interface using only the Python standard library."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from grounded_checker.checker import check_answer
from grounded_checker.document_import import MAX_FILE_BYTES, extract_document
from grounded_checker.reporting import pdf_report, report_data

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}
MAX_BODY = 600_000
MAX_REFERENCE = 100_000
MAX_ANSWER = 30_000


class CheckerHandler(BaseHTTPRequestHandler):
    """Serve fixed assets and accept local JSON checks."""

    def _send(self, status: int, body: bytes, content_type: str, filename: str | None = None) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; script-src 'self'; style-src 'self'; "
                             "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # Resetting the form can cancel an in-flight browser request.
            pass

    def _json(self, status: int, data: dict) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _local_request(self) -> bool:
        port = self.server.server_address[1]
        host = self.headers.get("Host", "")
        if host not in {f"localhost:{port}", f"127.0.0.1:{port}"}:
            self._json(403, {"error": "Only localhost requests are accepted."})
            return False
        origin = self.headers.get("Origin")
        if (origin and origin != f"http://{host}") or self.headers.get("Sec-Fetch-Site") == "cross-site":
            self._json(403, {"error": "Cross-site requests are not accepted."})
            return False
        return True

    def do_GET(self) -> None:
        if not self._local_request():
            return
        if urlsplit(self.path).path == "/api/config":
            self._json(200, {"upload_limit": MAX_FILE_BYTES, "hosted": False})
            return
        asset = STATIC.get(urlsplit(self.path).path)
        if not asset:
            self._json(404, {"error": "Not found."})
            return
        filename, content_type = asset
        self._send(200, (ROOT / "web" / filename).read_bytes(), content_type)

    def do_POST(self) -> None:
        if not self._local_request():
            return
        if urlsplit(self.path).path == "/api/import":
            self._import_document()
            return
        path = urlsplit(self.path).path
        if path not in {"/api/check", "/api/report"}:
            self._json(404, {"error": "Not found."})
            return
        if self.headers.get_content_type() != "application/json":
            self._json(415, {"error": "Expected JSON input."})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > MAX_BODY:
                self._json(413, {"error": "Request is empty or too large."})
                return
            payload = json.loads(self.rfile.read(size).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("Expected a JSON object.")
            reference, answer = payload.get("reference"), payload.get("answer")
            if not isinstance(reference, str) or not isinstance(answer, str):
                raise ValueError("Reference and answer must be text.")
            if len(reference) > MAX_REFERENCE or len(answer) > MAX_ANSWER:
                raise ValueError("Reference or answer exceeds the input limit.")
            if path == "/api/report" and payload.get("format") not in ("pdf", "json"):
                raise ValueError("Choose PDF or JSON report format.")
            result = check_answer(reference, answer)
            if path == "/api/report":
                if payload["format"] == "pdf":
                    self._send(200, pdf_report(result), "application/pdf", "grounded-report.pdf")
                else:
                    body = json.dumps(report_data(result), ensure_ascii=False, indent=2).encode("utf-8")
                    self._send(200, body, "application/json; charset=utf-8", "grounded-results.json")
                return
        except (ValueError, UnicodeError) as error:
            self._json(400, {"error": str(error)})
            return
        except Exception:
            self._json(500, {"error": "The check could not be completed. Please try again."})
            return
        self._json(200, report_data(result))

    def _import_document(self) -> None:
        """Read one bounded upload and return plain text for editing."""
        if self.headers.get_content_type() != "application/octet-stream":
            self._json(415, {"error": "Expected a file upload."})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > MAX_FILE_BYTES:
                self._json(413, {"error": "Choose a non-empty file no larger than 10 MB."})
                return
            target = self.headers.get("X-Document-Target", "")
            if target not in {"reference", "answer"}:
                raise ValueError("Invalid document destination.")
            filename = unquote(self.headers.get("X-File-Name", ""))
            data = self.rfile.read(size)
            if len(data) != size:
                raise ValueError("The upload was incomplete.")
            text = extract_document(data, filename, MAX_REFERENCE if target == "reference" else MAX_ANSWER)
        except ValueError as error:
            self._json(400, {"error": str(error)})
            return
        except Exception:
            self._json(500, {"error": "The document could not be imported."})
            return
        self._json(200, {"text": text})


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local Grounded Answer Checker interface.")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), CheckerHandler) as server:
        print(f"Grounded Answer Checker listening at http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
