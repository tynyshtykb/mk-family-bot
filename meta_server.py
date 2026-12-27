import hashlib
import hmac
import logging
import os
import re
from contextlib import closing
from io import BytesIO
from threading import Lock

import requests
from PIL import Image
from urllib3.exceptions import HTTPError
from dotenv import dotenv_values
from flask import Flask, abort, request
from waitress import serve

import server

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024
log = logging.getLogger("meta")
send_locks = [Lock() for _ in range(64)]


def credentials():
    values = dotenv_values(server.ROOT / ".env")
    return (values.get("META_APP_SECRET") or os.getenv("META_APP_SECRET"),
            values.get("META_ACCESS_TOKEN") or os.getenv("META_ACCESS_TOKEN"))


@app.get("/meta")
def verify():
    token = os.getenv("META_VERIFY_TOKEN")
    supplied = request.args.get("hub.verify_token", "")
    challenge = request.args.get("hub.challenge")
    if (not token or request.args.get("hub.mode") != "subscribe"
            or not hmac.compare_digest(token.encode(), supplied.encode())
            or not challenge):
        abort(403)
    log.info("Webhook verified")
    return challenge, 200, {"Content-Type": "text/plain"}


def messages(payload):
    if not isinstance(payload, dict) or payload.get("object") != "whatsapp_business_account":
        return
    for entry in payload.get("entry", []):
        if entry.get("id") != os.environ["META_WABA_ID"]:
            continue
        for change in entry.get("changes", []):
            value = change.get("value", {})
            if (change.get("field") != "messages"
                    or value.get("metadata", {}).get("phone_number_id") != os.environ["META_PHONE_NUMBER_ID"]):
                continue
            for message in value.get("messages", []):
                sender = message.get("from", "")
                event = message.get("id", "")
                body = message.get("text", {}).get("body", "")
                if (message.get("type") == "text" and re.fullmatch(r"[1-9][0-9]{6,14}", sender)
                        and event.startswith("wamid.") and event != "wamid.ID" and body.strip()):
                    yield sender, event, body


def graph_url(endpoint):
    version = os.getenv("META_GRAPH_VERSION", "v23.0")
    number = os.environ["META_PHONE_NUMBER_ID"]
    return f"https://graph.facebook.com/{version}/{number}/{endpoint}"


def upload_photo(url, token):
    """Use the original restaurant file, converting WebP for the WhatsApp transport."""
    if not url.startswith("https://static.tildacdn.pro/"):
        return None
    try:
        with requests.get(url, timeout=(3, 5), allow_redirects=False, stream=True) as response:
            if response.status_code != 200:
                return None
            content = response.raw.read(5_000_001, decode_content=True)
        if len(content) > 5_000_000:
            return None
        with Image.open(BytesIO(content), formats=("JPEG", "PNG", "WEBP")) as photo:
            if photo.format == "WEBP":
                encoded = BytesIO()
                photo.save(encoded, format="PNG")
                content = encoded.getvalue()
                if len(content) > 5_000_000:
                    return None
                kind = "png"
            else:
                kind = photo.format.lower()
                photo.verify()
        uploaded = requests.post(
            graph_url("media"), headers={"Authorization": "Bearer " + token},
            data={"messaging_product": "whatsapp", "type": "image/" + kind},
            files={"file": ("dish." + kind, content, "image/" + kind)},
            timeout=(3, 8), allow_redirects=False,
        )
        log.info("Photo upload status %d", uploaded.status_code)
        return uploaded.json().get("id") if uploaded.ok else None
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError, HTTPError):
        log.warning("Photo unavailable, sending text")
        return None


def send_message(recipient, text, token, media_id=None):
    message = {"messaging_product": "whatsapp", "to": recipient}
    if media_id:
        message.update(type="image", image={"id": media_id, "caption": text})
    else:
        message.update(type="text", text={"body": text})
    response = requests.post(
        graph_url("messages"),
        headers={"Authorization": "Bearer " + token},
        json=message,
        timeout=(3, 10), allow_redirects=False,
    )
    log.info("Graph API status %d", response.status_code)
    if 200 <= response.status_code < 300:
        return 0
    try:
        error = response.json().get("error", {})
        log.warning("Meta send failed: code=%s subcode=%s type=%s",
                    error.get("code"), error.get("error_subcode"), error.get("type"))
        return error.get("code") or -1
    except ValueError:
        log.warning("Non-JSON response from Graph API")
        return -1


def reply(sender, event, body, token):
    session = "meta:" + hashlib.sha256(sender.encode()).hexdigest()
    with send_locks[hash(session) % len(send_locks)]:
        deliver(session, sender, event, body, token)


def deliver(session, sender, event, body, token):
    with closing(server.connect()) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS meta_replies (event TEXT PRIMARY KEY)")
        if db.execute("SELECT 1 FROM meta_replies WHERE event=?", (event,)).fetchone():
            return
    result = server.answer(session, event, body, "WhatsApp")
    parts = [result["reply"]]
    if result.get("photo") and len(result.get("items", [])) > 1 and not result["reply"].endswith(result["photo_name"]):
        parts.append(("Суретте " if result.get("kk") else "На фото — ") + result["photo_name"])
    if result.get("menu_url"):
        parts.append(("Толық мәзір " if result.get("kk") else "Полное меню ") + result["menu_url"])
    parts.append(" · ".join(result.get("choices", [])))
    text = "\n\n".join(filter(None, parts))
    media_id = None
    if result.get("photo") and len(text) <= 1024:
        media_id = upload_photo(result["photo"], token)
    if result.get("photo") and not media_id:
        text = (text + "\n" + result["photo"]).strip()
    try:
        recipient = sender
        code = send_message(recipient, text, token, media_id)
        # The KZ test console can insert the domestic prefix after the country code.
        sandbox = os.getenv("META_KZ_SANDBOX_PHONE_ID") == os.environ["META_PHONE_NUMBER_ID"]
        if code == 131030 and sandbox and re.fullmatch(r"77[0-9]{9}", sender):
            log.info("Retrying with the recipient format shown by Meta Sandbox")
            recipient = "78" + sender[1:]
            code = send_message(recipient, text, token, media_id)
        if media_id and code in (100, 131053, 131052, 132012):
            code = send_message(recipient, text + "\n" + result["photo"], token)
        if code == 0:
            with closing(server.connect()) as db, db:
                db.execute("INSERT OR IGNORE INTO meta_replies VALUES (?)", (event,))
            return
        if code == 131030:
            log.warning("Recipient unavailable in test list. Awaiting a new message after verification.")
            return
    except (requests.RequestException, UnicodeError):
        log.warning("Graph API request failed")
    abort(503)


@app.post("/meta")
def webhook():
    secret, token = credentials()
    if not secret:
        abort(503)
    signature = "sha256=" + hmac.digest(secret.encode(), request.get_data(), "sha256").hex()
    if not hmac.compare_digest(signature.encode(), request.headers.get("X-Hub-Signature-256", "").encode()):
        abort(403)
    payload = request.get_json()
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for status in change.get("value", {}).get("statuses", []):
                log.info("Delivery status=%s codes=%s", status.get("status"),
                         [e.get("code") for e in status.get("errors", [])])
    for sender, event, body in messages(payload):
        if not token or not token.isascii() or any(ch.isspace() for ch in token):
            log.error("Missing or malformed META_ACCESS_TOKEN")
            abort(503)
        reply(sender, event, body, token)
    return "OK"


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    required = ("META_VERIFY_TOKEN",
                "META_WABA_ID", "META_PHONE_NUMBER_ID")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise SystemExit("Missing settings " + ", ".join(missing))
    if not re.fullmatch(r"v[0-9]+\.[0-9]+", os.getenv("META_GRAPH_VERSION", "v23.0")):
        raise SystemExit("Invalid META_GRAPH_VERSION")
    if not os.environ["META_PHONE_NUMBER_ID"].isdigit():
        raise SystemExit("Invalid META_PHONE_NUMBER_ID")
    serve(app, host="127.0.0.1", port=8766)
