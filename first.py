import asyncio
import os
import subprocess
import tempfile
import threading
import time
import urllib.parse
import webbrowser
from datetime import datetime
import tkinter as tk
from tkinter import ttk
import edge_tts
import keyboard
import pyperclip

# Optional: load GEMINI_API_KEY from .env if python-dotenv is installed
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Paste your Gemini API key here OR set GEMINI_API_KEY in your .env file
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODEL_NAME = "gemini-3.5-flash-lite"

# Playback speed state
SPEEDS = [0.75, 1.0, 1.5, 2.0, 3.0]
current_speed_index = 1  # Starts at 1.0x

# Language toggle state (Indian + International)
LANGUAGES = [
    "Hindi", "Hinglish", "Punjabi", "Marathi", "Bhojpuri", "Bengali",
    "Gujarati", "Tamil", "Telugu", "Malayalam", "Kannada", "Urdu",
    "Haryanvi", "Rajasthani", "English", "Japanese", "Chinese",
    "Korean", "French", "German", "Spanish", "Russian", "Arabic",
    "Portuguese", "Italian", "Turkish"
]


current_lang_index = 0  # Starts at Hindi

VOICE_MAP = {
    "Hindi": "hi-IN-SwaraNeural",
    "Hinglish": "en-IN-NeerjaNeural",
    "Punjabi": "pa-IN-VaaniNeural",
    "Marathi": "mr-IN-AarohiNeural",
    "Bhojpuri": "hi-IN-SwaraNeural",
    "Bengali": "bn-IN-TanishaaNeural",
    "Gujarati": "gu-IN-DhwaniNeural",
    "Tamil": "ta-IN-PallaviNeural",
    "Telugu": "te-IN-ShrutiNeural",
    "Malayalam": "ml-IN-SobhanaNeural",
    "Kannada": "kn-IN-SapnaNeural",
    "Urdu": "ur-IN-GulNeural",
    "Haryanvi": "hi-IN-SwaraNeural",
    "Rajasthani": "hi-IN-SwaraNeural",
    "English": "en-IN-NeerjaNeural",
    "Japanese": "ja-JP-NanamiNeural",
    "Chinese": "zh-CN-XiaoxiaoNeural",
    "Korean": "ko-KR-SunHiNeural",
    "French": "fr-FR-DeniseNeural",
    "German": "de-DE-KatjaNeural",
    "Spanish": "es-ES-ElviraNeural",
    "Russian": "ru-RU-SvetlanaNeural",
    "Arabic": "ar-SA-ZariyahNeural",
    "Portuguese": "pt-BR-FranciscaNeural",
    "Italian": "it-IT-ElsaNeural",
    "Turkish": "tr-TR-EmelNeural",
}
current_audio_process = None
audio_lock = threading.Lock()
def clean_text(text: str) -> str:
    """Removes ** bold markers so text and speech stay clean."""
    return (text or "").replace("**", "").strip()

def grab_selected_text():
    old_clipboard = pyperclip.paste()
    pyperclip.copy("")  # Clear so old clipboard text isn't reused

    # Wait for Alt and E to release so Ctrl+C doesn't become Ctrl+Alt+C
    time.sleep(0.25)
    keyboard.release("alt")
    keyboard.release("e")

    keyboard.send("ctrl+c")
    time.sleep(0.2)

    selected = pyperclip.paste()
    pyperclip.copy(old_clipboard)  # Restore original clipboard
    return selected.strip()


def stop_audio():
    """Immediately stops any currently playing Read Aloud audio."""
    global current_audio_process
    with audio_lock:
        if current_audio_process and current_audio_process.poll() is None:
            try:
                current_audio_process.terminate()
            except Exception:
                pass
            current_audio_process = None


def speak_text(text, speed_multiplier=1.0, language=None):
    global current_audio_process
    text = clean_text(text)
    if not text:
        return

    stop_audio()

    try:
        # Use the selected language's voice if provided, otherwise auto-detect Hindi vs English
        if language and language in VOICE_MAP:
            voice = VOICE_MAP[language]
        else:
            has_hindi = any("\u0900" <= ch <= "\u097F" for ch in text)
            voice = "hi-IN-SwaraNeural" if has_hindi else "en-IN-NeerjaNeural"

        rate_percent = int((speed_multiplier - 1.0) * 100)
        rate_str = f"{rate_percent:+d}%"

        tmp_path = os.path.join(tempfile.gettempdir(), "ai_helper_tts.mp3")

        async def _generate():
            communicate = edge_tts.Communicate(text, voice, rate=rate_str)
            await communicate.save(tmp_path)

        print(f"Generating audio ({voice})...")
        asyncio.run(_generate())
        print("Playing audio:", tmp_path)

        ps_cmd = (
            f'Add-Type -AssemblyName presentationCore; '
            f'$m = New-Object system.windows.media.mediaplayer; '
            f'$m.open("{tmp_path}"); '
            f'$m.Play(); '
            f'Start-Sleep -Milliseconds 500; '
            f'while ($m.NaturalDuration.HasTimeSpan -eq $false) {{ Start-Sleep -Milliseconds 100 }}; '
            f'Start-Sleep -Seconds ([math]::Ceiling($m.NaturalDuration.TimeSpan.TotalSeconds))'
        )
        with audio_lock:
            current_audio_process = subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd]
            )
    except Exception as e:
        print("TTS Error:", e)



def save_all_to_files(selected_text, saved_outputs, output_box):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    saved_list = []

    if selected_text and selected_text.strip():
        with open("word_bank.txt", "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}]\n{selected_text.strip()}\n---\n")
        saved_list.append("word_bank.txt")

    if saved_outputs.get("translated") and saved_outputs["translated"].strip():
        with open("wordtext.txt", "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}]\n{saved_outputs['translated'].strip()}\n---\n")
        saved_list.append("wordtext.txt")

    if saved_outputs.get("simple") and saved_outputs["simple"].strip():
        with open("simple_versions.txt", "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}]\n{saved_outputs['simple'].strip()}\n---\n")
        saved_list.append("simple_versions.txt")

    output_box.delete("1.0", tk.END)
    if saved_list:
        output_box.insert(tk.END, f"Saved at {timestamp} to:\n" + ", ".join(saved_list))
    else:
        output_box.insert(tk.END, "Nothing to save yet.")


def ask_gemini(prompt):
    if not GEMINI_API_KEY:
        return "Add your GEMINI_API_KEY at the top of the script to enable AI explanations."
    try:
        from google import genai
        client = genai.Client(api_key=GEMINI_API_KEY)

        # आज की लाइव तारीख़ और समय निकालकर AI को बताओ
        now_str = datetime.now().strftime("%A, %d %B %Y, %I:%M %p")
        system_context = (
            f"Important: Today's exact current date and time is {now_str}. "
            f"The current year is {datetime.now().year}. Always answer using this current date and year.\n\n"
        )
        full_prompt = system_context + prompt

        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=full_prompt
                )
                return response.text
            except Exception as e:
                if "503" in str(e) and attempt < 2:
                    time.sleep(2)
                    continue
                raise e
    except Exception as e:
        return f"Server busy—please click again in a moment. ({e})"



def show_popup(text):
    if not text:
        return

    root = tk.Tk()
    root.title("AI Helper")
    root.attributes("-topmost", True)
    root.geometry("440x650")

    output_box = tk.Text(root, height=8, wrap="word")
    saved_outputs = {"simple": "", "translated": "", "answer": ""}

    def toggle_speed():
        global current_speed_index
        current_speed_index = (current_speed_index + 1) % len(SPEEDS)
        speed = SPEEDS[current_speed_index]
        speed_btn.config(text=f"Speed: {speed}x (Click to Toggle)")

    lang_var = tk.StringVar(value=LANGUAGES[current_lang_index])

    def get_selected_language():
        global current_lang_index
        lang = lang_var.get()
        if lang in LANGUAGES:
            current_lang_index = LANGUAGES.index(lang)
        return lang

    def on_lang_change(event=None):
        get_selected_language()


    def on_read_selected():
        speed = SPEEDS[current_speed_index]
        # Auto-detects voice for the original selected text
        threading.Thread(target=speak_text, args=(text, speed, None), daemon=True).start()

    def on_read_simple():
        if not saved_outputs["simple"]:
            output_box.delete("1.0", tk.END)
            output_box.insert(tk.END, "Pehle '1. Different Simple Versions' dabaiye.")
            return
        speed = SPEEDS[current_speed_index]
        lang = LANGUAGES[current_lang_index]
        threading.Thread(target=speak_text, args=(saved_outputs["simple"], speed, lang), daemon=True).start()

    def on_read_translated():
        if not saved_outputs["translated"]:
            output_box.delete("1.0", tk.END)
            output_box.insert(tk.END, "Pehle '2. Translate & Explain' dabaiye.")
            return
        speed = SPEEDS[current_speed_index]
        lang = LANGUAGES[current_lang_index]
        threading.Thread(target=speak_text, args=(saved_outputs["translated"], speed, lang), daemon=True).start()


    def on_simple_versions():
        lang = LANGUAGES[current_lang_index]
        output_box.delete("1.0", tk.END)
        output_box.insert(tk.END, f"Generating simple versions in {lang}...")

        def worker():
            prompt = f"Give 3 very short, simple versions of this text in {lang}:\n\n{text}"
            result = ask_gemini(prompt)
            saved_outputs["simple"] = result
            root.after(0, lambda: (
                output_box.delete("1.0", tk.END),
                output_box.insert(tk.END, result)
            ))

        threading.Thread(target=worker, daemon=True).start()

    def on_translate():
        lang = LANGUAGES[current_lang_index]
        output_box.delete("1.0", tk.END)
        output_box.insert(tk.END, f"Translating & explaining in {lang}...")

        def worker():
            prompt = (
                f"You are a friendly AI Teacher. For the text below:\n"
                f"1. Give a natural translation in simple {lang}.\n"
                f"2. Explain the actual meaning in easy {lang} (1-2 sentences).\n"
                f"3. Give 1 short real-world example sentence.\n\n"
                f"Text: {text}"
            )
            result = ask_gemini(prompt)
            saved_outputs["translated"] = result
            root.after(0, lambda: (
                output_box.delete("1.0", tk.END),
                output_box.insert(tk.END, result)
            ))

        threading.Thread(target=worker, daemon=True).start()

    def on_pause_and_ask():
        stop_audio()
        question = ask_entry.get().strip()
        if not question:
            output_box.delete("1.0", tk.END)
            output_box.insert(tk.END, "Audio paused! Type your question above and click 'Pause & Ask'.")
            return

        lang = LANGUAGES[current_lang_index]
        output_box.delete("1.0", tk.END)
        output_box.insert(tk.END, f"Answering your question in {lang}...")

        def worker():
            prompt = (
                f"You are a friendly AI Teacher. The student was reading this text:\n"
                f"\"{text}\"\n\n"
                f"They paused and asked: \"{question}\"\n"
                f"Answer clearly and simply in {lang} (2-4 short sentences)."
            )
            result = ask_gemini(prompt)
            saved_outputs["answer"] = result
            root.after(0, lambda: (
                output_box.delete("1.0", tk.END),
                output_box.insert(tk.END, result)
            ))
            speed = SPEEDS[current_speed_index]
            speak_text(result, speed, lang)


        threading.Thread(target=worker, daemon=True).start()

    def on_open_dashboard():
        stop_audio()
        encoded = urllib.parse.quote(text)
        webbrowser.open("https://parakram-2026.onrender.com/")
        root.destroy()

    # --- UI Layout ---
    tk.Label(root, text=f"Selected: {text[:60]}...", wraplength=400, justify="left").pack(pady=6)

    lang_frame = tk.Frame(root)
    lang_frame.pack(fill="x", padx=20, pady=4)
    tk.Label(lang_frame, text="Language:").pack(side="left", padx=(0, 8))
    lang_dropdown = ttk.Combobox(
        lang_frame,
        textvariable=lang_var,
        values=LANGUAGES,
        state="readonly"
    )
    lang_dropdown.pack(side="left", fill="x", expand=True)
    lang_dropdown.bind("<<ComboboxSelected>>", on_lang_change)

    tk.Button(root, text="Read Aloud (Selected Text)", command=on_read_selected).pack(fill="x", padx=20, pady=2)

    tk.Button(root, text="1. Different Simple Versions", command=on_simple_versions).pack(fill="x", padx=20, pady=2)
    tk.Button(root, text="Read Aloud (Simple Versions)", command=on_read_simple).pack(fill="x", padx=20, pady=2)

    tk.Button(root, text="2. Translate & Explain", command=on_translate).pack(fill="x", padx=20, pady=2)
    tk.Button(root, text="Read Aloud (Translated / Explanation)", command=on_read_translated).pack(fill="x", padx=20, pady=2)

    speed_btn = tk.Button(
        root,
        text=f"Speed: {SPEEDS[current_speed_index]}x (Click to Toggle)",
        command=toggle_speed
    )
    speed_btn.pack(fill="x", padx=20, pady=2)

    tk.Button(root, text="Pause / Stop Audio", command=stop_audio).pack(fill="x", padx=20, pady=2)

    tk.Label(root, text="Ask a question about this text:").pack(pady=(6, 0))
    ask_entry = tk.Entry(root)
    ask_entry.pack(fill="x", padx=20, pady=2)
    tk.Button(root, text="Pause & Ask AI Teacher", command=on_pause_and_ask).pack(fill="x", padx=20, pady=2)

    tk.Button(
        root,
        text="3. Save All (word_bank + wordtext + simple)",
        command=lambda: save_all_to_files(text, saved_outputs, output_box)
    ).pack(fill="x", padx=20, pady=2)

    tk.Button(
        root,
        text="Open Full Web Dashboard",
        command=on_open_dashboard
    ).pack(fill="x", padx=20, pady=2)

    output_box.pack(fill="both", expand=True, padx=20, pady=8)

    def close_on_click_outside(event):
        if root.focus_get() is None:
            stop_audio()
            root.destroy()

    root.update_idletasks()
    root.focus_force()
    root.bind("<FocusOut>", close_on_click_outside)
    root.mainloop()


if __name__ == "__main__":
    keyboard.add_hotkey("ctrl+alt+e", lambda: show_popup(grab_selected_text()))
    print("Running in background... Select text anywhere and press Ctrl+Alt+E.")
    keyboard.wait()
