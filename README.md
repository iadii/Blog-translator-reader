# Blog Voice Reader

Turn any blog URL, your own text, or a PDF into natural speech. The app auto-detects English, Hindi, or Hinglish (code-mixed) input and speaks with a fitting voice. A modern, all‑black UI presents a compact player card with a dummy cover image, play/pause, seek, and time display.

## Features
- Three inputs: Blog URL, free text, or drag & drop PDF (server extracts and reads the text)
- Language aware:
  - English → English neural voice
  - Hindi → Hindi neural voice
  - Hinglish → Automatically translated to Hindi, then read in Hindi
- Text‑to‑Speech: Microsoft Edge neural TTS (primary) with automatic fallback to gTTS when needed
- Outputs MP3 to an outputs/ folder and serves it back to the UI
- Simple API for programmatic use

## Tech Stack
- Backend: Flask
- Parsing: requests, readability-lxml, BeautifulSoup, lxml
- Language: langdetect + lightweight Hinglish heuristic
- Translation (Hinglish→Hindi): deep-translator (GoogleTranslator)
- TTS: edge-tts (primary), gTTS (fallback)
- PDF: PyPDF2
- Frontend: Single HTML template with a custom music-player-style UI

## Project Structure
```
pdf_reader/
├── api/
│   └── index.py           # Flask app + endpoints (Vercel-compatible)
├── blog_reader.py         # Fetching, parsing, language detection, translation, TTS
├── static/
│   ├── app.js            # Frontend JavaScript
│   └── styles.css        # CSS styles
├── templates/
│   └── index.html        # UI (URL/Text/PDF + top-right player card)
├── outputs/              # Generated MP3 files (local dev)
├── uploads/              # Uploaded PDFs (local dev)
├── vercel.json           # Vercel deployment configuration
├── .vercelignore         # Files to exclude from deployment
└── requirements.txt      # Python dependencies
```

## Requirements
- Python 3.10+ (tested on macOS)
- Internet access (for fetching pages, translation, and cloud TTS)

## Quick Start
1) Create and activate a virtual environment
- macOS/Linux
  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  ```
- Windows (PowerShell)
  ```powershell
  python -m venv .venv
  .venv\Scripts\Activate.ps1
  ```

2) Install dependencies
```bash
python -m pip install -r requirements.txt
```

3) Run the server
```bash
python api/index.py
```

4) Open the app
- http://127.0.0.1:5000/ (or http://127.0.0.1:5051/ if port 5000 is in use)

## Deployment on Vercel

This project is configured for easy deployment on Vercel:

1) Install Vercel CLI:
```bash
npm i -g vercel
```

2) Login and deploy:
```bash
vercel login
vercel
```

3) For production deployment:
```bash
vercel --prod
```

The project includes:
- `vercel.json` - Deployment configuration
- `api/index.py` - Serverless-compatible Flask app
- `.vercelignore` - Files excluded from deployment

## How to Use (Web UI)
- 1. Read a blog URL: paste a link and click Read. The app extracts the main article text and synthesizes speech.
- 2. Read your own text: type/paste, click Read Text.
- 3. Read a PDF: drag & drop a PDF file (or click the zone to pick one).
- The top-right player card appears after audio is generated—use Play/Pause, scrub with the seek bar, and watch the time update.

## API
Base URL: http://127.0.0.1:5000

- POST /api/synthesize
  - Body (JSON): { "url": "https://example.com/article" }
  - Response (JSON): { ok, audio_url, voice, lang } on success

- POST /api/synthesize-text
  - Body (form-data): text=<your text>
  - Response (JSON): { ok, audio_url, voice, lang } on success

- POST /api/synthesize-pdf
  - Body (form-data): file=@/path/to/file.pdf
  - Response (JSON): { ok, audio_url, voice, lang } on success

- GET /outputs/<filename>
  - Serves the generated MP3 files

- GET /api/health
  - Basic liveness check → { ok: true }

## Language & Voices
- Detection combines:
  - langdetect
  - A Hinglish heuristic that looks for common Romanized Hindi tokens
- Voice selection (see blog_reader.py → choose_voice):
  - English → en-US-AriaNeural
  - Hindi/Hinglish → hi-IN-NeerjaNeural
- Hinglish inputs are translated to Hindi before TTS for more natural output.

## TTS Fallback Behavior
- edge-tts is the primary engine (neural voices via Microsoft Read Aloud endpoint)
- On network/API issues (e.g., 403), the app automatically falls back to gTTS per chunk and keeps producing a single MP3
- No UI change is required; the same MP3 URL is returned

## Customization Tips
- Change default voices in blog_reader.py → choose_voice(lang)
- Adjust the player UI in templates/index.html (top row, right-side card)
- Saved audio location: outputs/ (served via GET /outputs/<filename>)

## Troubleshooting
- ModuleNotFoundError: No module named 'flask'
  - You likely ran python app.py with the system interpreter. Activate the venv first:
    - macOS/Linux: `source .venv/bin/activate`
    - Windows: `.venv\Scripts\Activate.ps1`

- 403 Invalid response status (edge-tts WebSocket)
  - The app will auto-fallback to gTTS. Ensure your network allows outbound requests. Try again later if you hit temporary rate or regional blocks.

- Unexpected token '<' ... is not valid JSON (front-end)
  - Fixed by ensuring backend routes return JSON even on errors and by robust client-side parsing. If you see it again, check the server logs.

- Audio generated but not playing
  - Check the browser console for CORS or network errors
  - Verify the MP3 exists in outputs/ and is served via /outputs/<filename>

## Development Notes
- Debug server runs on 127.0.0.1:5000 by default (see app.py)
- The app writes to outputs/ and uploads/; these folders are created automatically

