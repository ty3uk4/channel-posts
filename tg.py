"""Публикация постов в Telegram-канал. Команды: test | publish."""
import json, os, pathlib, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

CHANNEL = "@restaraunt_assistant"
TZ = timezone(timedelta(hours=5))


def call(method, **data):
    token = os.environ.get("TG_TOKEN", "").strip()
    if not token:
        sys.exit("Секрет TG_TOKEN не найден или пустой")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        json.dumps(data).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)["result"]
    except urllib.error.HTTPError as e:
        sys.exit(f"{method}: {e.code} {e.read().decode()}")


def test():
    me = call("getMe")
    chat = call("getChat", chat_id=CHANNEL)
    print("Бот:", me["username"], "| Канал:", chat["title"])
    m = call("getChatMember", chat_id=CHANNEL, user_id=me["id"])
    print("Права:", m["status"], {k: v for k, v in m.items() if k.startswith("can_") and v})
    msg = call("sendMessage", chat_id=CHANNEL, disable_notification=True,
               text="Проверка связи. Сообщение сейчас удалится.")
    print("Отправлено, id", msg["message_id"])
    time.sleep(3)
    print("Удалено:", call("deleteMessage", chat_id=CHANNEL, message_id=msg["message_id"]))


def publish():
    """Файлы posts/ГГГГ-ММ-ДД-название.txt, срок которых наступил."""
    today = datetime.now(TZ).date().isoformat()
    due = [p for p in sorted(pathlib.Path("posts").glob("*.txt")) if p.name[:10] <= today]
    if not due:
        print("Сегодня публиковать нечего")
    for p in due:
        text = p.read_text(encoding="utf-8").strip()
        # Сначала помечаем пост опубликованным, чтобы сбой не дал дубль в канале.
        for cmd in (["git", "mv", str(p), f"published/{p.name}"],
                    ["git", "commit", "-m", f"Опубликован {p.name}"], ["git", "push"]):
            subprocess.run(cmd, check=True)
        print(p.name, "id", call("sendMessage", chat_id=CHANNEL, text=text)["message_id"])


{"test": test, "publish": publish}[sys.argv[1]]()
