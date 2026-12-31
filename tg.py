"""Публикация постов в Telegram-канал. Команды: test | publish."""
import json, os, pathlib, subprocess, sys, time, urllib.error, urllib.request, uuid
from datetime import datetime, timedelta, timezone

CHANNEL = "@restaraunt_assistant"
API = os.environ.get("TG_API", "https://api.telegram.org")
TZ = timezone(timedelta(hours=5))


def call(method, photo=None, **data):
    token = os.environ.get("TG_TOKEN", "").strip()
    if not token:
        sys.exit("Секрет TG_TOKEN не найден или пустой")
    body, kind = json.dumps(data).encode(), "application/json"
    if photo:  # картинка уходит формой
        edge = uuid.uuid4().hex
        body = b"".join(
            f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
            for k, v in data.items())
        body += (f'--{edge}\r\nContent-Disposition: form-data; name="photo"; filename="p.jpg"\r\n'
                 "Content-Type: image/jpeg\r\n\r\n").encode()
        body += photo + f"\r\n--{edge}--\r\n".encode()
        kind = f"multipart/form-data; boundary={edge}"
    req = urllib.request.Request(f"{API}/bot{token}/{method}", body, {"Content-Type": kind})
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
    """Посты posts/ГГГГ-ММ-ДД-название.txt, срок которых наступил.

    Рядом .jpg с тем же именем — уйдёт картинкой с подписью. Файл .json вместо .txt — опрос:
    {"question": "...", "options": ["...", "..."]}.
    """
    today = datetime.now(TZ).date().isoformat()
    found = [p for p in pathlib.Path("posts").iterdir() if p.suffix in (".txt", ".json")]
    due = sorted(p for p in found if p.name[:10] <= today)
    if not due:
        print("Сегодня публиковать нечего")
    for p in due:
        raw, picture = p.read_text(encoding="utf-8").strip(), p.with_suffix(".jpg")
        photo = picture.read_bytes() if picture.exists() else None
        if photo and len(raw) > 1024:
            sys.exit(f"{p.name}: подпись длиннее 1024 знаков")
        # Сначала помечаем пост опубликованным, чтобы сбой не дал дубль в канале.
        files = [str(p)] + ([str(picture)] if photo else [])
        for cmd in (["git", "mv", *files, "published/"],
                    ["git", "commit", "-m", f"Опубликован {p.name}"], ["git", "push"]):
            subprocess.run(cmd, check=True)
        if p.suffix == ".json":
            sent = call("sendPoll", chat_id=CHANNEL, is_anonymous=True, **json.loads(raw))
        elif photo:
            sent = call("sendPhoto", photo=photo, chat_id=CHANNEL, caption=raw)
        else:
            sent = call("sendMessage", chat_id=CHANNEL, text=raw)
        print(p.name, "id", sent["message_id"])


{"test": test, "publish": publish}[sys.argv[1]]()
