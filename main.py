
import os
import json
import time
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

TOKEN = os.environ.get("RUBIKA_TOKEN", "")
ADMIN_ID = os.environ.get("ADMIN_CHAT_ID", "")

API = f"https://botapi.rubika.ir/v3/{TOKEN}/"

users = set()
support_mode = set()

MENU = {
    "rows": [
        {"buttons": [
            {"id": "about", "type": "Simple", "button_text": "درباره ربات"},
            {"id": "help", "type": "Simple", "button_text": "راهنما"}
        ]},
        {"buttons": [
            {"id": "support", "type": "Simple", "button_text": "پشتیبانی"},
            {"id": "stats", "type": "Simple", "button_text": "آمار"}
        ]}
    ],
    "resize_keyboard": True,
    "one_time_keyboard": False
}


def api_call(method, data=None):
    url = API + method
    body = json.dumps(data or {}).encode("utf-8")
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=20) as response:
        result = json.loads(response.read().decode("utf-8"))

    if result.get("status") != "OK":
        raise RuntimeError("Rubika API error: " + str(result.get("status")))

    return result.get("data") or {}


def send(chat_id, text, menu=False):
    data = {"chat_id": chat_id, "text": text}

    if menu:
        data["chat_keypad"] = MENU
        data["chat_keypad_type"] = "New"

    api_call("sendMessage", data)


def welcome(chat_id):
    send(
        chat_id,
        "سلام! به RubiVexXBot خوش آمدید 🌟\n"
        "از منوی زیر یکی از بخش‌ها را انتخاب کنید.",
        menu=True
    )


def handle(update):
    chat_id = update.get("chat_id")
    if not chat_id:
        return

    if update.get("type") == "StartedBot":
        users.add(chat_id)
        welcome(chat_id)
        return

    if update.get("type") != "NewMessage":
        return

    msg = update.get("new_message") or {}

    if msg.get("sender_type") == "Bot":
        return

    users.add(chat_id)

    text = (msg.get("text") or "").strip()
    button = (msg.get("aux_data") or {}).get("button_id")

    if text == "/start":
        welcome(chat_id)

    elif text == "/admin":
        if ADMIN_ID and chat_id == ADMIN_ID:
            send(
                chat_id,
                f"پنل مدیریت\nتعداد کاربران فعال: {len(users)}"
            )
        else:
            send(chat_id, "شما دسترسی مدیریت ندارید.")

    elif button == "about":
        send(
            chat_id,
            "RubiVexXBot یک ربات عمومی فارسی است.\n"
            "نسخه اولیه در حال توسعه است."
        )

    elif button == "help":
        send(
            chat_id,
            "راهنما:\n"
            "برای شروع /start را بفرستید.\n"
            "برای ارتباط با پشتیبانی از دکمه پشتیبانی استفاده کنید."
        )

    elif button == "support":
        support_mode.add(chat_id)
        send(chat_id, "پیام خود را برای پشتیبانی ارسال کنید.")

    elif button == "stats":
        send(
            chat_id,
            f"تعداد کاربران فعال این اجرا: {len(users)}"
        )

    elif chat_id in support_mode and text:
        support_mode.discard(chat_id)

        if ADMIN_ID:
            send(
                ADMIN_ID,
                "پیام جدید پشتیبانی\n"
                f"شناسه گفتگو: {chat_id}\n"
                f"متن: {text[:1500]}"
            )
            send(chat_id, "پیام شما برای پشتیبانی ارسال شد. ✅")
        else:
            send(chat_id, "بخش پشتیبانی هنوز تنظیم نشده است.")

    elif text:
        send(
            chat_id,
            "پیام شما دریافت شد. برای دیدن امکانات از /start استفاده کنید."
        )


def bot_loop():
    if not TOKEN:
        print("ERROR: RUBIKA_TOKEN is missing.")
        return

    try:
        info = api_call("getMe")
        print("RubiVexXBot connected successfully.")
    except Exception as error:
        print("Bot connection failed:", error)
        return

    offset = None

    while True:
        try:
            params = {"limit": 20}
            if offset:
                params["offset_id"] = offset

            result = api_call("getUpdates", params)

            for update in result.get("updates", []):
                try:
                    handle(update)
                except Exception as error:
                    print("Update error:", error)

            offset = result.get("next_offset_id") or offset

            if len(result.get("updates", [])) < 20:
                time.sleep(2.5)

        except Exception as error:
            print("Polling error:", error)
            time.sleep(10)


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"RubiVexXBot is running!")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError("Set RUBIKA_TOKEN in Render environment.")

    threading.Thread(target=bot_loop, daemon=True).start()

    port = int(os.environ.get("PORT", "10000"))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    print("Web service started on port", port)
    server.serve_forever()
