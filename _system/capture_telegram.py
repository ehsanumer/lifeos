#!/usr/bin/env python3
"""
LifeOS Telegram Capture
Polls a personal Telegram bot for new messages (text or voice) from the owner's
chat and writes each one as a raw markdown file into the _inbox/ folder.

Run periodically (e.g. via cron / launchd every few minutes).
State (last processed update_id) is kept in _system/telegram_state.json so
re-runs don't duplicate captures.
"""
import json
import os
import re
import subprocess
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

# --- Config ---
# Load secrets from .env file in vault root (never committed to git)
def _load_env():
    vault = Path.home() / "Library/CloudStorage/GoogleDrive-umer.ehsan@news.co.uk/My Drive/LifeOS"
    env_file = vault / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

_load_env()

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
OWNER_CHAT_ID = int(os.environ.get("TELEGRAM_OWNER_CHAT_ID", "5990856507"))
VAULT = os.path.expanduser("~/Library/CloudStorage/GoogleDrive-umer.ehsan@news.co.uk/My Drive/LifeOS")
INBOX = os.path.join(VAULT, "_inbox")
STATE_FILE = os.path.join(VAULT, "_system", "telegram_state.json")
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

def curl_get(url):
    out = subprocess.check_output(["curl", "-s", url], timeout=60)
    return json.loads(out)

def curl_download(url, dest):
    subprocess.check_call(["curl", "-s", "-o", dest, url])

def api_call(method, params=None):
    url = f"{API}/{method}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    return curl_get(url)

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            return json.load(f)
    return {"last_update_id": 0}

def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)

def slugify(text, max_len=40):
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text[:max_len] or "note"

def write_inbox_note(text, source="telegram", extra_meta=None):
    ts = datetime.now(timezone.utc).astimezone()
    timestamp = ts.strftime("%Y%m%d-%H%M%S")
    slug = slugify(text.split("\n")[0] if text else "voice-note")
    filename = f"{timestamp}-{slug}.md"
    path = os.path.join(INBOX, filename)

    front_matter = {
        "captured": ts.isoformat(),
        "source": source,
        "status": "new",
    }
    if extra_meta:
        front_matter.update(extra_meta)

    fm_lines = "\n".join(f"{k}: {v}" for k, v in front_matter.items())
    content = f"---\n{fm_lines}\n---\n\n{text}\n"

    with open(path, "w") as f:
        f.write(content)
    print(f"  -> wrote {filename}")

def transcribe_voice(file_id):
    """
    Placeholder for voice transcription.
    Telegram gives us a downloadable .ogg file; transcription requires an
    external service (e.g. Whisper API). For now we save a note that flags
    it for manual listen, plus the raw file path, so nothing is lost.
    """
    file_info = api_call("getFile", {"file_id": file_id})
    file_path = file_info["result"]["file_path"]
    file_url = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{file_path}"

    local_dir = os.path.join(INBOX, "_voice")
    os.makedirs(local_dir, exist_ok=True)
    local_name = os.path.basename(file_path)
    local_path = os.path.join(local_dir, local_name)
    curl_download(file_url, local_path)

    return f"[VOICE NOTE — not yet transcribed. Audio saved to _inbox/_voice/{local_name}. Listen and replace this text, or wire up Whisper transcription.]"

def main():
    state = load_state()
    last_id = state.get("last_update_id", 0)

    updates = api_call("getUpdates", {"offset": last_id + 1, "timeout": 0})
    if not updates.get("ok"):
        print("Telegram API error:", updates)
        return

    results = updates["result"]
    if not results:
        print("No new messages.")
        return

    new_last_id = last_id
    for upd in results:
        new_last_id = max(new_last_id, upd["update_id"])
        msg = upd.get("message")
        if not msg:
            continue
        if msg["chat"]["id"] != OWNER_CHAT_ID:
            continue  # ignore anyone else

        if "text" in msg:
            text = msg["text"]
            if text.strip().startswith("/"):
                continue  # skip bot commands like /start
            print(f"Captured text: {text[:60]!r}")
            write_inbox_note(text, source="telegram-text")

        elif "voice" in msg:
            print("Captured voice note, downloading...")
            text = transcribe_voice(msg["voice"]["file_id"])
            write_inbox_note(text, source="telegram-voice",
                             extra_meta={"needs_transcription": "true"})

        elif "photo" in msg or "document" in msg:
            caption = msg.get("caption", "")
            note = f"[Attachment received via Telegram — caption: {caption or '(none)'}]"
            write_inbox_note(note, source="telegram-attachment")

    state["last_update_id"] = new_last_id
    save_state(state)

if __name__ == "__main__":
    os.makedirs(INBOX, exist_ok=True)
    main()
