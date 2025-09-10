#!/usr/bin/env python3
import asyncio
import os
import re
import time
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from readability import Document
from langdetect import detect, DetectorFactory
from deep_translator import GoogleTranslator
import edge_tts
from gtts import gTTS
import aiohttp

# Make langdetect deterministic
DetectorFactory.seed = 0

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

HINDI_STOPWORDS_ROMAN = set(
    [
        "hai", "hain", "tha", "thi", "the", "raha", "rahe", "rha", "rhe",
        "kya", "kyu", "kyun", "kyon",
        "nahi", "nahin", "nai",
        "mein", "mai", "hum", "tum", "aap", "woh", "vo", "wo",
        "se", "ke", "ka", "ki", "ko", "par", "per",
        "kar", "kr", "krna", "karna", "karta", "krta", "karti", "krti",
        "hogaya", "hogya", "hogai", "hogayi", "hogaye",
        "hoga", "hogi", "honge",
        "aur", "yaar", "bhai", "bahut", "bohot",
    ]
)

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


def fetch_html(url: str) -> str:
    headers = {"User-Agent": USER_AGENT}
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    return resp.text


def extract_main_text(html: str, url: str | None = None) -> str:
    try:
        doc = Document(html)
        summary_html = doc.summary(html_partial=True)
        soup = BeautifulSoup(summary_html, "lxml")
        text = soup.get_text("\n")
    except Exception:
        soup = BeautifulSoup(html, "lxml")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = soup.get_text("\n")
    return normalize_text(text)


def normalize_text(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines()]
    cleaned = []
    for ln in lines:
        if not ln:
            if cleaned and cleaned[-1] != "":
                cleaned.append("")
            continue
        cleaned.append(re.sub(r"\s+", " ", ln))
    out = "\n".join(cleaned).strip()
    out = re.sub(r"(?:\n\s*){3,}", "\n\n", out)
    return out


def detect_lang_or_hinglish(text: str) -> str:
    if DEVANAGARI_RE.search(text):
        return "hi"
    sample = text[:2000]
    try:
        code = detect(sample)
    except Exception:
        code = "en"
    if code != "en":
        return code
    tokens = re.findall(r"[a-zA-Z]+", sample.lower())
    if not tokens:
        return code
    matches = sum(1 for t in tokens if t in HINDI_STOPWORDS_ROMAN)
    if matches >= 8 or (len(tokens) > 0 and matches / len(tokens) >= 0.06):
        return "hinglish"
    return code


def chunk_text(text: str, max_chars: int = 2500) -> list[str]:
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks = []
    cur = ""
    for p in paras:
        if len(cur) + len(p) + 2 <= max_chars:
            cur = f"{cur}\n\n{p}" if cur else p
        else:
            if cur:
                chunks.append(cur)
            if len(p) <= max_chars:
                cur = p
            else:
                sentences = re.split(r"(?<=[.!?])\s+", p)
                cur = ""
                for s in sentences:
                    if len(cur) + len(s) + 1 <= max_chars:
                        cur = f"{cur} {s}".strip()
                    else:
                        if cur:
                            chunks.append(cur)
                        cur = s
    if cur:
        chunks.append(cur)
    return chunks


def safe_filename_from_url(url: str) -> str:
    parsed = urlparse(url)
    base = (parsed.netloc + parsed.path).strip("/").replace("/", "_")
    base = re.sub(r"[^a-zA-Z0-9._-]", "_", base)
    return base or "article"


async def synthesize_to_file(text: str, voice: str, outfile: str):
    chunks = chunk_text(text)
    os.makedirs(os.path.dirname(outfile) or ".", exist_ok=True)
    # reset file
    with open(outfile, "wb") as f:
        pass
    async def synth_edge(chunk):
        communicate = edge_tts.Communicate(chunk, voice=voice)
        async for msg in communicate.stream():
            if msg["type"] == "audio":
                with open(outfile, "ab") as f:
                    f.write(msg["data"])
    for ch in chunks:
        try:
            await synth_edge(ch)
            await asyncio.sleep(0.2)
        except Exception as e:
            # Fallback to gTTS on failure (e.g., 403 from edge-tts)
            lang = "hi" if voice.startswith("hi-") else "en"
            try:
                tts = gTTS(text=ch, lang=lang)
                tmp = outfile + ".tmp.mp3"
                tts.save(tmp)
                # append to outfile
                with open(tmp, "rb") as src, open(outfile, "ab") as dst:
                    dst.write(src.read())
                os.remove(tmp)
            except Exception:
                raise e


def choose_voice(lang: str) -> str:
    if lang in ("hi", "hinglish"):
        return "hi-IN-NeerjaNeural"
    return "en-US-AriaNeural"


def translate_to_hindi(text: str) -> str:
    translator = GoogleTranslator(source="auto", target="hi")
    chunks = chunk_text(text, max_chars=4000)
    out_parts = []
    for ch in chunks:
        out_parts.append(translator.translate(ch))
        time.sleep(0.2)
    return "\n\n".join(out_parts)