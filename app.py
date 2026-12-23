import asyncio
import json
import os
import tempfile
import time
from datetime import datetime
import subprocess
import sys
import edge_tts
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file
from google import genai

load_dotenv()

app = Flask(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODEL_NAME = "gemini-3.5-flash-lite"

# Language registry with Indian & International categories + Edge-TTS male/female voices
LANGUAGES = {
    "indian": [
        {"name": "Hindi", "code": "hi", "male": "hi-IN-MadhurNeural", "female": "hi-IN-SwaraNeural", "popular": True},
        {"name": "Hinglish", "code": "hi-Latn", "male": "en-IN-PrabhatNeural", "female": "en-IN-NeerjaNeural", "popular": True},
        {"name": "Punjabi", "code": "pa", "male": "pa-IN-OjasNeural", "female": "pa-IN-VaaniNeural", "regional": True},
        {"name": "Marathi", "code": "mr", "male": "mr-IN-ManoharNeural", "female": "mr-IN-AarohiNeural", "regional": True},
        {"name": "Bhojpuri", "code": "bho", "male": "hi-IN-MadhurNeural", "female": "hi-IN-SwaraNeural", "regional": True},
        {"name": "Bengali", "code": "bn", "male": "bn-IN-BashkarNeural", "female": "bn-IN-TanishaaNeural", "regional": True, "popular": True},
        {"name": "Gujarati", "code": "gu", "male": "gu-IN-NiranjanNeural", "female": "gu-IN-DhwaniNeural"},
        {"name": "Tamil", "code": "ta", "male": "ta-IN-ValluvarNeural", "female": "ta-IN-PallaviNeural", "popular": True},
        {"name": "Telugu", "code": "te", "male": "te-IN-MohanNeural", "female": "te-IN-ShrutiNeural"},
        {"name": "Malayalam", "code": "ml", "male": "ml-IN-MidhunNeural", "female": "ml-IN-SobhanaNeural"},
        {"name": "Kannada", "code": "kn", "male": "kn-IN-GaganNeural", "female": "kn-IN-SapnaNeural"},
        {"name": "Urdu", "code": "ur", "male": "ur-IN-SalmanNeural", "female": "ur-IN-GulNeural"},
        {"name": "Haryanvi", "code": "bgc", "male": "hi-IN-MadhurNeural", "female": "hi-IN-SwaraNeural", "regional": True},
        {"name": "Rajasthani", "code": "raj", "male": "hi-IN-MadhurNeural", "female": "hi-IN-SwaraNeural", "regional": True},
    ],
    "international": [
        {"name": "English", "code": "en", "male": "en-US-GuyNeural", "female": "en-US-AriaNeural", "popular": True},
        {"name": "Japanese", "code": "ja", "male": "ja-JP-KeitaNeural", "female": "ja-JP-NanamiNeural", "popular": True},
        {"name": "Chinese", "code": "zh", "male": "zh-CN-YunxiNeural", "female": "zh-CN-XiaoxiaoNeural"},
        {"name": "Korean", "code": "ko", "male": "ko-KR-InJoonNeural", "female": "ko-KR-SunHiNeural"},
        {"name": "French", "code": "fr", "male": "fr-FR-HenriNeural", "female": "fr-FR-DeniseNeural", "popular": True},
        {"name": "German", "code": "de", "male": "de-DE-ConradNeural", "female": "de-DE-KatjaNeural"},
        {"name": "Spanish", "code": "es", "male": "es-ES-AlvaroNeural", "female": "es-ES-ElviraNeural", "popular": True},
        {"name": "Russian", "code": "ru", "male": "ru-RU-DmitryNeural", "female": "ru-RU-SvetlanaNeural"},
        {"name": "Arabic", "code": "ar", "male": "ar-SA-HamedNeural", "female": "ar-SA-ZariyahNeural"},
        {"name": "Portuguese", "code": "pt", "male": "pt-BR-AntonioNeural", "female": "pt-BR-FranciscaNeural"},
        {"name": "Italian", "code": "it", "male": "it-IT-DiegoNeural", "female": "it-IT-ElsaNeural"},
        {"name": "Turkish", "code": "tr", "male": "tr-TR-AhmetNeural", "female": "tr-TR-EmelNeural"},
    ],
}

ALL_LANGS = {lang["name"]: lang for group in LANGUAGES.values() for lang in group}


def call_gemini(prompt: str, expect_json: bool = False):
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is missing. Add it to your .env file.")
    client = genai.Client(api_key=GEMINI_API_KEY)
    for attempt in range(3):
        try:
            config = {"response_mime_type": "application/json"} if expect_json else None
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=config,
            )
            text = (response.text or "").strip()
            if expect_json:
                return json.loads(text)
            return text
        except Exception as e:
            if "503" in str(e) and attempt < 2:
                time.sleep(2)
                continue
            raise e


def save_log_file(filename: str, content: str):
    if not content or not content.strip():
        return
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(filename, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}]\n{content.strip()}\n---\n")


@app.route("/")
def index():
    prefill = request.args.get("text", "")
    return render_template("index.html", languages=LANGUAGES, prefill=prefill)


@app.route("/api/languages")
def get_languages():
    return jsonify(LANGUAGES)


@app.route("/api/translate", methods=["POST"])
def translate():
    data = request.get_json(force=True)
    text = (data.get("text") or "").strip()
    source = data.get("source") or "Auto Detect"
    target = data.get("target") or "Hindi"
    tone = data.get("tone") or "natural"  # natural | formal | informal
    mode = data.get("mode") or "standard"  # standard | hinglish | regional | summarize | grammar

    if not text:
        return jsonify({"error": "Please enter text to translate."}), 400

    try:
        if mode == "summarize":
            prompt = (
                f"Summarize the following text in 2-3 clear bullet points in {target}. "
                f"Preserve the core meaning.\n\nText: {text}"
            )
            result_text = call_gemini(prompt)
            return jsonify({"detected_language": source, "translation": result_text})

        if mode == "grammar":
            prompt = (
                f"Correct the grammar, spelling, and punctuation of the following text. "
                f"Return JSON with keys: \"corrected\", \"changes_summary\".\n\nText: {text}"
            )
            res = call_gemini(prompt, expect_json=True)
            return jsonify({
                "detected_language": source,
                "translation": res.get("corrected", text),
                "notes": res.get("changes_summary", ""),
            })

        extra_instruction = ""
        if mode == "hinglish" or target == "Hinglish":
            extra_instruction = (
                "Use natural, everyday Hinglish (Hindi written in English/Roman script mixed with common English words). "
                "Make it effortless to understand, like how friends talk in India."
            )
        elif mode == "regional":
            extra_instruction = (
                f"Translate into authentic, natural spoken {target} regional dialect—reflecting real local idioms, "
                "sentence flow, and speaking style rather than stiff textbook translation."
            )

        prompt = (
            f"You are an expert multilingual AI translator.\n"
            f"Source Language: {source}\n"
            f"Target Language: {target}\n"
            f"Tone: {tone}\n"
            f"{extra_instruction}\n\n"
            f"Return STRICT JSON with keys:\n"
            f"- \"detected_language\": string (name of source language detected)\n"
            f"- \"translation\": string (the translated text only)\n"
            f"- \"pronunciation\": string (simple Romanized phonetic guide if non-Latin script, else empty string)\n\n"
            f"Text:\n{text}"
        )
        res = call_gemini(prompt, expect_json=True)

        # Preserve compatibility with your original log files
        save_log_file("word_bank.txt", text)
        save_log_file("wordtext.txt", res.get("translation", ""))

        return jsonify(res)
    except Exception as e:
        return jsonify({"error": f"Translation failed: {e}"}), 500


@app.route("/api/explain", methods=["POST"])
def explain():
    data = request.get_json(force=True)
    text = (data.get("text") or "").strip()
    translation = (data.get("translation") or "").strip()
    target = data.get("target") or "Hindi"

    if not text:
        return jsonify({"error": "No text provided for explanation."}), 400

    try:
        prompt = (
            f"You are a friendly AI Language Teacher. Analyze this translation from the original text to {target}.\n"
            f"Original: \"{text}\"\n"
            f"Translation: \"{translation}\"\n\n"
            f"Return STRICT JSON with these exact keys:\n"
            f"- \"original\": string\n"
            f"- \"translated\": string\n"
            f"- \"word_meanings\": array of objects [{{\"word\": \"...\", \"meaning\": \"...\"}}]\n"
            f"- \"grammar\": string (clear grammar breakdown)\n"
            f"- \"tense\": string (tense identification and why)\n"
            f"- \"examples\": array of 2-3 short example sentences\n"
            f"- \"synonyms\": array of strings\n"
            f"- \"antonyms\": array of strings\n"
            f"- \"hinglish_explanation\": string (easy, conversational Hinglish explanation of the meaning)"
        )
        res = call_gemini(prompt, expect_json=True)
        save_log_file("simple_versions.txt", res.get("hinglish_explanation", ""))
        return jsonify(res)
    except Exception as e:
        return jsonify({"error": f"Explanation failed: {e}"}), 500


@app.route("/api/multi-translate", methods=["POST"])
def multi_translate():
    data = request.get_json(force=True)
    text = (data.get("text") or "").strip()
    targets = data.get("targets") or ["Hindi", "Hinglish", "Spanish", "French", "Japanese"]
    tone = data.get("tone") or "natural"

    if not text:
        return jsonify({"error": "Please enter text to translate."}), 400

    targets = targets[:5]
    try:
        prompt = (
            f"Translate the following text into ALL of these languages simultaneously with a {tone} tone: "
            f"{', '.join(targets)}.\n"
            f"Return STRICT JSON with key \"results\" as an array of objects: "
            f"[{{\"language\": \"...\", \"translation\": \"...\", \"pronunciation\": \"...\"}}]\n\n"
            f"Text: {text}"
        )
        res = call_gemini(prompt, expect_json=True)
        return jsonify(res)
    except Exception as e:
        return jsonify({"error": f"Multi-translation failed: {e}"}), 500


@app.route("/api/tts", methods=["POST"])
def tts():
    data = request.get_json(force=True)
    text = (data.get("text") or "").strip()
    language = data.get("language") or "English"
    gender = data.get("gender") or "female"
    speed = float(data.get("speed") or 1.0)
    speed = max(0.5, min(2.0, speed))

    if not text:
        return jsonify({"error": "No text to speak."}), 400

    lang_info = ALL_LANGS.get(language, ALL_LANGS["English"])
    voice = lang_info.get(gender, lang_info["female"])
    rate_percent = int((speed - 1.0) * 100)
    rate_str = f"{rate_percent:+d}%"

    try:
        fd, tmp_path = tempfile.mkstemp(suffix=".mp3")
        os.close(fd)

        async def _generate():
            comm = edge_tts.Communicate(text, voice, rate=rate_str)
            await comm.save(tmp_path)

        asyncio.run(_generate())
        return send_file(tmp_path, mimetype="audio/mpeg", as_attachment=False)
    except Exception as e:
        return jsonify({"error": f"TTS failed: {e}"}), 500
    hotkey_process = None

@app.route("/api/hotkey/status")
def hotkey_status():
    global hotkey_process
    running = hotkey_process is not None and hotkey_process.poll() is None
    return jsonify({"running": running})

@app.route("/api/hotkey/toggle", methods=["POST"])
def hotkey_toggle():
    global hotkey_process
    if hotkey_process is not None and hotkey_process.poll() is None:
        # Turn OFF
        hotkey_process.terminate()
        hotkey_process = None
        return jsonify({"running": False})
    else:
        # Turn ON (starts first.py in the same folder as app.py)
        script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "first.py")
        if not os.path.exists(script_path):
            return jsonify({"error": "first.py not found in the same folder as app.py"}), 404
        hotkey_process = subprocess.Popen([sys.executable, script_path])
        return jsonify({"running": True})
from datetime import datetime
from flask import request, jsonify

def _append_log(filename, text, timestamp):
    if text and text.strip():
        with open(filename, "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}]\n{text.strip()}\n---\n")

@app.route("/api/sync", methods=["POST"])
def api_sync():
    data = request.get_json(silent=True) or {}
    timestamp = data.get("timestamp") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    synced = []
    if data.get("selected_text"):
        _append_log("word_bank.txt", data["selected_text"], timestamp)
        synced.append("word_bank.txt")
    if data.get("translated"):
        _append_log("wordtext.txt", data["translated"], timestamp)
        synced.append("wordtext.txt")
    if data.get("simple"):
        _append_log("simple_versions.txt", data["simple"], timestamp)
        synced.append("simple_versions.txt")

    return jsonify({"status": "ok", "timestamp": timestamp, "synced": synced})



if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
