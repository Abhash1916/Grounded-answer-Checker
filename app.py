"""Vercel WSGI entry point for the Grounded Answer Checker."""

import json
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit

from flask import Flask, Response, jsonify, request, send_from_directory

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from grounded_checker.checker import check_answer
from grounded_checker.document_import import extract_document
from grounded_checker.reporting import pdf_report, report_data
from web_app import MAX_ANSWER, MAX_BODY, MAX_REFERENCE

app = Flask(__name__, static_folder=None)
# Stay below the default Vercel Functions request limit.
UPLOAD_LIMIT = 4 * 1024 * 1024
app.config["MAX_CONTENT_LENGTH"] = UPLOAD_LIMIT
ASSETS = {"app.js", "styles.css", "favicon.svg"}


@app.before_request
def same_origin():
    origin = request.headers.get("Origin")
    parsed = urlsplit(origin) if origin else None
    if (parsed and (parsed.scheme not in {"http", "https"} or parsed.netloc != request.host)) or request.headers.get("Sec-Fetch-Site") == "cross-site":
        return jsonify(error="Cross-site requests are not accepted."), 403


@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(413)
def too_large(_error):
    return jsonify(error="The request exceeds the hosted upload limit of 4 MB."), 413


@app.get("/")
def index():
    return send_from_directory(ROOT / "web", "index.html")


@app.get("/<asset>")
def static_asset(asset):
    if asset not in ASSETS:
        return jsonify(error="Not found."), 404
    return send_from_directory(ROOT / "web", asset)


@app.get("/api/config")
def config():
    return jsonify(upload_limit=UPLOAD_LIMIT, hosted=True)


@app.post("/api/import")
def import_document():
    if request.mimetype != "application/octet-stream":
        return jsonify(error="Expected a file upload."), 415
    if request.content_length is None or request.content_length > UPLOAD_LIMIT:
        return jsonify(error="The request exceeds the hosted upload limit of 4 MB."), 413
    try:
        target = request.headers.get("X-Document-Target", "")
        if target not in {"reference", "answer"}:
            raise ValueError("Invalid document destination.")
        filename = unquote(request.headers.get("X-File-Name", ""))
        text = extract_document(request.get_data(), filename,
                                MAX_REFERENCE if target == "reference" else MAX_ANSWER)
        return jsonify(text=text)
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except Exception:
        return jsonify(error="The document could not be imported."), 500


@app.post("/api/check")
@app.post("/api/report")
def evaluate():
    if request.mimetype != "application/json":
        return jsonify(error="Expected JSON input."), 415
    if request.content_length is None or request.content_length > MAX_BODY:
        return jsonify(error="Request is empty or too large."), 413
    try:
        payload = json.loads(request.get_data().decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Expected a JSON object.")
        reference, answer = payload.get("reference"), payload.get("answer")
        if not isinstance(reference, str) or not isinstance(answer, str):
            raise ValueError("Reference and answer must be text.")
        if len(reference) > MAX_REFERENCE or len(answer) > MAX_ANSWER:
            raise ValueError("Reference or answer exceeds the input limit.")
        reporting = request.path == "/api/report"
        if reporting and payload.get("format") not in ("pdf", "json"):
            raise ValueError("Choose PDF or JSON report format.")
        result = check_answer(reference, answer)
        if reporting and payload["format"] == "pdf":
            return Response(pdf_report(result), mimetype="application/pdf",
                            headers={"Content-Disposition": 'attachment; filename="grounded-report.pdf"'})
        response = jsonify(report_data(result))
        if reporting:
            response.headers["Content-Disposition"] = 'attachment; filename="grounded-results.json"'
        return response
    except (ValueError, UnicodeError) as error:
        return jsonify(error=str(error)), 400
    except Exception:
        return jsonify(error="The check could not be completed. Please try again."), 500
