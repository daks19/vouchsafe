"""Live provider smoke test for Vouchsafe. Run from repo root via uv run python <path>.
No credentials are printed. --phone requires a dedicated test bot and explicit confirmation.
"""
import argparse
import os
import re
import secrets
import sys
import time

from gstagent.channels import telegram, voice
from gstagent.llm import load_dotenv

SAMPLES = {
    "en-IN": "This is a fictional Vouchsafe voice test. Please review the invoice.",
    "ta-IN": "இது வவுச்சேஃப் குரல் சோதனை. விலைப்பட்டியலை சரிபார்க்கவும்.",
    "hi-IN": "यह वाउचसेफ की आवाज़ की जाँच है। कृपया बिल की जाँच करें।",
    "kn-IN": "ಇದು ವೌಚ್‌ಸೇಫ್ ಧ್ವನಿ ಪರೀಕ್ಷೆ. ದಯವಿಟ್ಟು ಬಿಲ್ ಪರಿಶೀಲಿಸಿ.",
}

def status(name, result, detail=""):
    print(f"{name}: {result}" + (f" ({detail})" if detail else ""), flush=True)

def safe_error(exc):
    # Extract only known operation names, numeric statuses, and transport error types.
    provider = re.match(
        r"^(Telegram (?:getMe|getChat|getWebhookInfo|getUpdates|getFile|sendMessage|sendVoice|file download)"
        r"|Sarvam(?: text-to-speech| speech-to-text)?)"
        r"(?: HTTP ([1-5][0-9]{2})\b|: (ConnectError|ReadError|WriteError|ConnectTimeout|ReadTimeout|"
        r"WriteTimeout|PoolTimeout|RemoteProtocolError|ProxyError)\b)",
        str(exc),
    )
    if provider:
        operation, code, transport = provider.groups()
        return f"{operation} HTTP {code}" if code else f"{operation}: {transport}"
    return type(exc).__name__

def poll_updates(offset):
    params = {"offset": offset, "timeout": 3, "allowed_updates": ["message"]}
    try:
        return telegram._call("getUpdates", **params)
    except telegram.TelegramError as exc:
        detail = safe_error(exc)
        if not re.fullmatch(
            r"Telegram getUpdates(?: HTTP 50[234]|: (?:ConnectError|ReadError|WriteError|ConnectTimeout|"
            r"ReadTimeout|WriteTimeout|PoolTimeout|RemoteProtocolError|ProxyError))",
            detail,
        ):
            raise
        status("Telegram polling", "RETRY", detail)
        return telegram._call("getUpdates", **params)

def check_audio(audio):
    if not audio or not audio.startswith(b"OggS"):
        raise ValueError("Expected Ogg audio from existing Sarvam adapter")

def phone_roundtrip(chat, audio, seconds):
    try:
        target = telegram._call("getChat", chat_id=chat)
        if target.get("type") != "private":
            status("Phone test", "SKIPPED", "configured demo chat must be private")
            return False
        info = telegram._call("getWebhookInfo")
        if info.get("url"):
            status("Phone test", "SKIPPED", "bot has an active webhook; use a dedicated polling test bot")
            return False
        print("This test sends one fictional text and voice note to the configured PRIVATE demo chat.")
        print("Stop other bot polling processes first. Use a dedicated test bot only.")
        if input("Confirm that this is your own test chat and type SEND: ").strip() != "SEND":
            status("Phone test", "SKIPPED", "not confirmed")
            return False
        old = telegram._call("getUpdates", timeout=0)
        offset = old[-1]["update_id"] + 1 if old else 0
        code = secrets.token_hex(3).upper()
        text = (f"Vouchsafe fictional test {code}. Please swipe/reply to THIS text with a voice note "
                "saying: 'The invoice has arrived.' No real invoice or payment is involved.")
        mid = telegram.send_text(text, chat_id=chat)
        status("Telegram text send", "PASS")
        telegram.send_voice(audio, chat_id=chat)
        status("Telegram voice send", "PASS")
        print("On your phone, reply to the text (not the voice note) with a new voice recording.")
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            updates = poll_updates(offset)
            if updates:
                offset = updates[-1]["update_id"] + 1
            for item in telegram.messages(updates):
                if item["from"] != chat or item["type"] != "audio" or item.get("reply_to") != mid:
                    continue
                audio_in, mime = telegram.download(item["media_id"])
                if not audio_in:
                    raise ValueError("Empty incoming voice")
                status("Telegram voice receive/download", "PASS")
                words, language = voice.transcribe(audio_in, mime)
                if not words.strip():
                    status("Phone speech-to-text", "FAIL", "empty transcript")
                    return False
                status("Phone speech-to-text", "PASS", "non-empty transcript")
                print(f"Fictional test transcript: {words!r}")
                print("Manually confirm its meaning matches what you said.")
                return True
        status("Telegram voice receive/download", "FAIL", "no matching reply before timeout")
    except (telegram.TelegramError, voice.VoiceError, ValueError, KeyError, TypeError) as exc:
        status("Phone test", "FAIL", safe_error(exc))
    return False

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", choices=SAMPLES, default="ta-IN")
    parser.add_argument("--phone", action="store_true")
    parser.add_argument("--wait", type=int, choices=range(15, 181), default=90, metavar="SECONDS")
    args = parser.parse_args(argv)
    load_dotenv()
    required = ["SARVAM_API_KEY", "TELEGRAM_BOT_TOKEN"] + (["TELEGRAM_DEMO_CHAT"] if args.phone else [])
    missing = [key for key in required if not os.environ.get(key)]
    for key in required:
        status(key, "MISSING" if key in missing else "PRESENT")
    if missing:
        print("Keep the credentials in the local git-ignored .env or environment. Do not send them in chat.")
        return 2
    audio = None
    speech_ok = False
    try:
        audio = voice.speak(SAMPLES[args.lang], args.lang)
        check_audio(audio)
        status("Sarvam text-to-speech", "PASS", f"Ogg audio, {len(audio)} bytes")
        words, _ = voice.transcribe(audio, "audio/ogg")
        speech_ok = bool(words.strip())
        status("Sarvam speech-to-text", "PASS" if speech_ok else "FAIL", "non-empty transcript" if speech_ok else "empty transcript")
        if speech_ok:
            print(f"Fictional round-trip transcript: {words!r}")
            print("Manually check the meaning; this is not a word-accuracy benchmark.")
    except (voice.VoiceError, ValueError, KeyError, TypeError) as exc:
        status("Sarvam", "FAIL", safe_error(exc))
    telegram_ok = False
    try:
        telegram_ok = bool(telegram.bot_username())
        status("Telegram bot authentication", "PASS" if telegram_ok else "FAIL")
    except (telegram.TelegramError, ValueError, KeyError, TypeError) as exc:
        status("Telegram bot authentication", "FAIL", safe_error(exc))
    phone_ok = not args.phone
    if args.phone and speech_ok and telegram_ok:
        phone_ok = phone_roundtrip(os.environ["TELEGRAM_DEMO_CHAT"], audio, args.wait)
    elif args.phone:
        status("Phone test", "SKIPPED", "provider preflight failed")
    else:
        status("Phone test", "NOT RUN", "use --phone to enable")
    ok = speech_ok and telegram_ok and phone_ok
    status("Requested smoke checks", "PASS" if ok else "FAIL")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
