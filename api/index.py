from __future__ import annotations
import os
import asyncio
from flask import Flask, request, jsonify, render_template, send_from_directory, url_for
from werkzeug.utils import secure_filename
from PyPDF2 import PdfReader

# Import from parent directory
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blog_reader import (
    fetch_html,
    extract_main_text,
    detect_lang_or_hinglish,
    translate_to_hindi,
    choose_voice,
    synthesize_to_file,
    safe_filename_from_url,
)

app = Flask(__name__, 
           static_url_path='/static', 
           static_folder='../static',
           template_folder='../templates')

import tempfile

# Use temporary directories for serverless environment
OUTPUT_DIR = tempfile.mkdtemp(prefix="outputs_")
UPLOAD_DIR = tempfile.mkdtemp(prefix="uploads_")

ALLOWED_PDF_EXT = {"pdf"}


def _process_text_to_audio(text: str, base_name: str, mode: str | None = None):
    if not text or len(text.strip()) < 10:
        return None, "Text too short to synthesize"
    lang = detect_lang_or_hinglish(text)

    # Normalize mode
    mode = (mode or "").lower().strip() or None
    if mode not in (None, "original", "translate_hi"):
        mode = None

    if mode == "translate_hi":
        text_for_tts = translate_to_hindi(text)
        voice = choose_voice("hi")
        normalized_lang = "hi"
    elif mode == "original":
        if lang == "hi":
            text_for_tts = text
            voice = choose_voice("hi")
            normalized_lang = "hi"
        elif lang == "en":
            text_for_tts = text
            voice = choose_voice("en")
            normalized_lang = "en"
        elif lang == "hinglish":
            # Keep original (no translation); read with English voice
            text_for_tts = text
            voice = choose_voice("en")
            normalized_lang = "en"
        else:
            text_for_tts = text
            voice = choose_voice("en")
            normalized_lang = "en"
    else:
        if lang == "hinglish":
            text_for_tts = translate_to_hindi(text)
            voice = choose_voice("hi")
            normalized_lang = "hi"
        elif lang == "hi":
            text_for_tts = text
            voice = choose_voice("hi")
            normalized_lang = "hi"
        else:
            text_for_tts = text
            voice = choose_voice("en")
            normalized_lang = "en"

    filename = secure_filename(base_name) + ".mp3"
    outpath = os.path.join(OUTPUT_DIR, filename)
    asyncio.run(synthesize_to_file(text_for_tts, voice, outpath))
    return {
        "ok": True,
        "audio_url": url_for("serve_output", filename=filename),
        "voice": voice,
        "lang": normalized_lang,
    }, None


@app.get("/")
def index():
    return render_template("index.html")


def _read_mode_from_request():
    data = request.get_json(silent=True) or {}
    mode = data.get("mode") or request.form.get("mode")
    if not mode:
        mode = None
    return mode


@app.post("/api/synthesize")
def api_synthesize():
    data = request.get_json(silent=True) or {}
    url = data.get("url") or request.form.get("url")
    mode = data.get("mode") or request.form.get("mode")
    if not url:
        return jsonify({"ok": False, "error": "Missing 'url'"}), 400
    try:
        html = fetch_html(url)
        text = extract_main_text(html, url)
        if not text or len(text) < 50:
            return jsonify({"ok": False, "error": "Could not extract sufficient text"}), 422
        base_name = safe_filename_from_url(url)
        res, err = _process_text_to_audio(text, base_name, mode)
        if err:
            return jsonify({"ok": False, "error": err}), 422
        return jsonify(res)
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.post("/api/synthesize-text")
def api_synthesize_text():
    try:
        payload = request.get_json(silent=True) or {}
        text = payload.get("text") or request.form.get("text")
        mode = payload.get("mode") or request.form.get("mode")
        if not text:
            return jsonify({"ok": False, "error": "Missing 'text'"}), 400
        res, err = _process_text_to_audio(text, base_name="custom_text", mode=mode)
        if err:
            return jsonify({"ok": False, "error": err}), 422
        return jsonify(res)
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.post("/api/synthesize-pdf")
def api_synthesize_pdf():
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "Missing file"}), 400
    f = request.files["file"]
    if f.filename == "":
        return jsonify({"ok": False, "error": "Empty filename"}), 400
    ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
    if ext not in ALLOWED_PDF_EXT:
        return jsonify({"ok": False, "error": "Only PDF files are allowed"}), 400
    safe_name = secure_filename(f.filename)
    saved_path = os.path.join(UPLOAD_DIR, safe_name)
    f.save(saved_path)

    try:
        reader = PdfReader(saved_path)
        text_parts = []
        for page in reader.pages:
            text_parts.append(page.extract_text() or "")
        text = "\n\n".join([t.strip() for t in text_parts if t and t.strip()])
        mode = request.form.get("mode")
        res, err = _process_text_to_audio(text, base_name=os.path.splitext(safe_name)[0], mode=mode)
        if err:
            return jsonify({"ok": False, "error": err}), 422
        return jsonify(res)
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.get("/outputs/<path:filename>")
def serve_output(filename: str):
    return send_from_directory(OUTPUT_DIR, filename, as_attachment=False)


@app.get("/api/health")
def health():
    return jsonify({"ok": True})




if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)