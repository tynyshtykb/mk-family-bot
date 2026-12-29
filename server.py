import csv
import hashlib
import json
import os
import re
import sqlite3
import sys
import webbrowser
from threading import Timer
from contextlib import closing
from datetime import datetime, timezone, timedelta
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, request, abort, send_from_directory
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse
from waitress import serve

import dialog
import conversation
import dish_photos
from voice import transcribe

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
app = Flask(__name__, static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024
DATABASE = ROOT / "demo.sqlite"
# Отдельный порт для публичной ссылки. На нём доступны только чат и меню.
PUBLIC_PORT = os.getenv("MK_PUBLIC_PORT")
PUBLIC_PATHS = {"/", "/api/menu", "/api/chat"}
with (ROOT / "menu.csv").open(encoding="utf-8-sig", newline="") as source:
    menu = [dict(row, price_kzt=int(row["price_kzt"])) for row in csv.DictReader(source)]
by_id = {row["id"]: row for row in menu}
food_words = set(re.findall(r"[а-яёa-z]{3,}", " ".join(
    row["name"] + " " + row["category"] + " " + row["restaurant"] for row in menu
).casefold()))
food_words.update("ананас ананасами пиццу пиццы лобстер омар трюфель устрицы суши дракон азиатское казахское детское турецкое веганское".split())


def query_label(text, result):
    words = [w for w in re.findall(r"[а-яёa-z]{3,}", text.casefold()) if w in food_words]
    if words:
        return " ".join(words[:5])
    if result.get("miss"):
        return "Другой запрос или ограничение бюджета"
    return by_id[result["items"][0][0]]["name"]


def now():
    return datetime.now(timezone(timedelta(hours=5)))


def connect():
    db = sqlite3.connect(DATABASE, timeout=10)
    db.row_factory = sqlite3.Row
    return db


with closing(connect()) as db:
    db.executescript("""
        CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, state TEXT);
        CREATE TABLE IF NOT EXISTS tickets(
            id INTEGER PRIMARY KEY, created TEXT, channel TEXT, kind TEXT,
            summary TEXT, status TEXT DEFAULT 'Новый');
        CREATE TABLE IF NOT EXISTS queries(
            term TEXT, miss INTEGER, count INTEGER, PRIMARY KEY(term,miss));
        CREATE TABLE IF NOT EXISTS receipts(
            session TEXT, event TEXT, result TEXT, PRIMARY KEY(session,event));
    """)


def clean(text):
    return re.sub(r"(?<!\d)(?:\+?\d[\s()-]*){7,}", "[номер] ", text.strip())[:500]


def answer(sid, event, text, channel):
    text = clean(text)
    if not text:
        abort(400)
    with closing(connect()) as db, db:
        # Run model inference outside the SQLite write transaction. If another
        # request advanced this session, interpret against the newer state.
        lookup = "SELECT state FROM sessions WHERE id=?"
        receipt = "SELECT result FROM receipts WHERE session=? AND event=?"
        while True:
            previous = db.execute(receipt, (sid, event)).fetchone()
            if previous:
                return json.loads(previous[0])
            row = db.execute(lookup, (sid,)).fetchone()
            state = json.loads(row[0]) if row else {}
            moment = now()
            result = dish_photos.respond(text, state, by_id)
            if result is None:
                result = conversation.respond(text, state, menu, by_id, moment)
                dish_photos.attach(text, state, result, by_id)
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute(receipt, (sid, event)).fetchone()
            if previous:
                return json.loads(previous[0])
            if db.execute(lookup, (sid,)).fetchone() == row:
                break
            db.rollback()
        if result.get("miss") or (result.get("items") and not result.get("order") and
                                  (not row or not json.loads(row[0]).get("items"))):
            term = query_label(text, result)
            db.execute("""INSERT INTO queries VALUES(?,?,1)
                       ON CONFLICT(term,miss) DO UPDATE SET count=count+1""",
                       (term, int(bool(result.get("miss")))))
        for key, kind in [("order", "Заказ"), ("handoff", "Вопрос")]:
            if result.get(key):
                ticket = db.execute("""INSERT INTO tickets(created,channel,kind,summary)
                                     VALUES(?,?,?,?)""",
                                    (moment.strftime("%d.%m %H:%M"), channel, kind, result[key]))
                result["reply"] += f" · №{ticket.lastrowid:03}"
        result["basket"] = [dict(name=by_id[i]["name"], price=by_id[i]["price_kzt"],
                                 restaurant=by_id[i]["restaurant"], qty=q)
                            for i, q in result.get("items", [])]
        db.execute("INSERT OR REPLACE INTO sessions VALUES(?,?)", (sid, json.dumps(state)))
        db.execute("INSERT INTO receipts VALUES(?,?,?)", (sid, event, json.dumps(result)))
        return result


@app.before_request
def local_only():
    if PUBLIC_PORT and request.environ["SERVER_PORT"] == PUBLIC_PORT:
        if request.path not in PUBLIC_PATHS and not request.path.startswith("/static/"):
            abort(403)
        if request.method == "POST" and request.headers.get("X-Demo") != "1":
            abort(403)
        return
    if request.path == "/whatsapp":
        return
    if request.host.split(":")[0] not in {"127.0.0.1", "localhost"} or request.headers.get("X-Forwarded-For"):
        abort(403)
    if request.method == "POST" and request.headers.get("X-Demo") != "1":
        abort(403)


@app.get("/")
@app.get("/staff")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/menu")
def catalog():
    moment = now()
    return dict(menu=[{k: row[k] for k in ("id", "restaurant", "name", "category",
                 "spiciness", "price_kzt", "portion", "description", "composition")}
                 for row in menu], open=dialog.open_restaurants(moment),
                hours=dialog.HOURS, time=moment.strftime("%H:%M"))


@app.post("/api/chat")
def chat():
    data = request.get_json()
    if not all(re.fullmatch("[a-f0-9-]{36}", str(data.get(k))) for k in ("sid", "event")):
        abort(400)
    return answer(data["sid"], data["event"], data["text"], "Веб")


@app.post("/api/voice")
def voice():
    try:
        return dict(text=transcribe(request.get_data()))
    except Exception:
        app.logger.exception("Voice recognition failed")
        return dict(error="Не удалось разобрать запись. Попробуйте ещё раз или напишите текст."), 422


@app.get("/api/staff")
def staff():
    with closing(connect()) as db:
        tickets = db.execute("SELECT * FROM tickets ORDER BY id DESC")
        queries = db.execute("SELECT * FROM queries ORDER BY count DESC,rowid DESC")
        return dict(tickets=list(map(dict, tickets)), queries=list(map(dict, queries)))


@app.post("/api/staff/<int:number>")
def update(number):
    status = request.json["status"]
    if status not in ("В работе", "Готово", "Новый"):
        abort(400)
    with closing(connect()) as db, db:
        db.execute("UPDATE tickets SET status=? WHERE id=?", (status, number))
    return dict(ok=True)


@app.post("/whatsapp")
def whatsapp():
    token = os.getenv("TWILIO_AUTH_TOKEN")
    url = os.getenv("TWILIO_WEBHOOK_URL")
    if not token or not url:
        abort(503)
    signature = request.headers.get("X-Twilio-Signature", "")
    if not RequestValidator(token).validate(url, request.form, signature):
        abort(403)
    sid = hashlib.sha256((token + request.form["From"]).encode()).hexdigest()
    response = MessagingResponse()
    text = request.form.get("Body", "").strip()
    if not text:
        response.message("Напишите заказ текстом. Голосовой ввод доступен в веб-чате.")
    else:
        result = answer(sid, request.form["MessageSid"], text, "WhatsApp")
        response.message(result["reply"] + "\n" + " · ".join(result.get("choices", [])))
    return str(response), 200, {"Content-Type": "application/xml"}


if __name__ == "__main__":
    print("MK Family http://127.0.0.1:8765", flush=True)
    if "--open" in sys.argv:
        Timer(1, webbrowser.open, args=["http://127.0.0.1:8765/"]).start()
    listen = "127.0.0.1:8765" + (f" 127.0.0.1:{PUBLIC_PORT}" if PUBLIC_PORT else "")
    serve(app, listen=listen, threads=6)

