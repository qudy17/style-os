import base64
import binascii
import json
import os
import re
import sqlite3
import uuid
from contextlib import contextmanager
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from gigachat import AIError, ai_ready
from photo_import import PhotoImportError, import_photo
from stylist import (
    CATEGORIES, DEMO, OCCASIONS, PHOTO_LIMIT, STYLES, WARMTH, WEATHER,
    ValidationError, context_fields, item_fields, make_outfits,
    option, outfit_key, recognize, text,
)


ROOT = Path(__file__).resolve().parent
COLLECTIONS = {"categories": CATEGORIES, "styles": STYLES, "warmth": WARMTH, "occasions": OCCASIONS, "weather": WEATHER}
LIMIT = 30
DEFAULT_PROFILE = {"name": "", "style": "any", "notes": ""}
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/garments.svg": ("garments.svg", "image/svg+xml"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
    "/favicon.ico": ("favicon.svg", "image/svg+xml"),
}


def load_env():
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", key.strip()):
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            os.environ.setdefault(key.strip(), value)


@contextmanager
def db():
    connection = sqlite3.connect(Path(os.getenv("STYLEOS_DATA_DIR") or ROOT / "data") / "wardrobe.sqlite3")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db():
    Path(os.getenv("STYLEOS_DATA_DIR") or ROOT / "data").mkdir(parents=True, exist_ok=True)
    with db() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS wardrobe (id TEXT PRIMARY KEY, details TEXT NOT NULL, photo BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK (id=1), details TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS outfits (id TEXT PRIMARY KEY, details TEXT NOT NULL, saved INTEGER NOT NULL, rating INTEGER NOT NULL);
        """)


def profile_for(connection):
    row = connection.execute("SELECT details FROM profile WHERE id=1").fetchone()
    return json.loads(row[0]) if row else DEFAULT_PROFILE


def items_for(connection):
    return [json.loads(row[0]) for row in connection.execute("SELECT details FROM wardrobe ORDER BY rowid DESC")]


def state_for(connection):
    entries = connection.execute("SELECT id, details, saved, rating FROM outfits ORDER BY rowid DESC").fetchall()
    return {
        "items": items_for(connection), "demo": DEMO, "options": COLLECTIONS,
        "profile": profile_for(connection), "ai": ai_ready(), "limit": LIMIT,
        "saved": [json.loads(details) for _, details, saved, _ in entries if saved],
        "ratings": {item_id: rating for item_id, _, _, rating in entries if rating},
    }


def read_photo(value):
    prefix = "data:image/jpeg;base64,"
    if not isinstance(value, str) or not value.startswith(prefix):
        raise ValidationError("Загрузите фотографию одежды.")
    try:
        photo = base64.b64decode(value[len(prefix):], validate=True)
    except (ValueError, binascii.Error):
        raise ValidationError("Фотография повреждена.") from None
    if len(photo) > PHOTO_LIMIT:
        raise ValidationError("Фото слишком большое после сжатия. Выберите другое.")
    if len(photo) < 32 or not photo.startswith(b"\xff\xd8\xff") or not photo.endswith(b"\xff\xd9"):
        raise ValidationError("Не удалось прочитать JPEG.")
    return photo


def update_outfit(connection, body):
    ids = body.get("item_ids")
    if not isinstance(ids, list) or not 1 <= len(ids) <= 5 or not all(isinstance(value, str) for value in ids):
        raise ValidationError("Некорректный комплект.")
    real_ids = {item['id'] for item in items_for(connection)}
    demo_ids = {item['id'] for item in DEMO}
    if len(set(ids)) != len(ids) or not (set(ids) <= real_ids or set(ids) <= demo_ids):
        raise ValidationError("Некоторые вещи уже недоступны.")
    key = outfit_key(ids)
    action = option(body.get("action"), {"save", "unsave", "like", "dislike", "reset"}, "Действие")
    existing = connection.execute("SELECT details, saved, rating FROM outfits WHERE id=?", (key,)).fetchone()
    previous_details, saved, rating = existing if existing else (None, 0, 0)
    outfit = {
        "id": key, "item_ids": ids, "title": text(body.get("title"), 90) or "Мой образ",
        "reason": text(body.get("reason"), 480), "tip": text(body.get("tip"), 400),
        "context": context_fields(body.get("context") if isinstance(body.get("context"), dict) else {}),
        "source": option(body.get("source"), {"rules", "ai"}, "Источник"),
    }
    if action in {"save", "unsave"}:
        saved = int(action == "save")
    else:
        rating = {"like": 1, "dislike": -1, "reset": 0}[action]
    if not saved and not rating:
        connection.execute("DELETE FROM outfits WHERE id=?", (key,))
    else:
        details = previous_details if previous_details and action != "save" else json.dumps(outfit, ensure_ascii=False)
        connection.execute("INSERT INTO outfits VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET details=excluded.details, saved=excluded.saved, rating=excluded.rating", (key, details, saved, rating))


class Handler(BaseHTTPRequestHandler):
    def send_content(self, code, content, kind):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, code, content):
        self.send_content(code, json.dumps(content, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def read_json(self):
        if self.headers.get_content_type() != "application/json":
            raise ValidationError("Ожидаются данные в формате JSON.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2_100_000:
                raise ValidationError("Запрос пустой или слишком большой.")
            body = json.loads(self.rfile.read(length))
        except (ValueError, RecursionError):
            raise ValidationError("Не удалось прочитать данные запроса.") from None
        if not isinstance(body, dict):
            raise ValidationError("Некорректный запрос.")
        return body

    def handle_app(self, method):
        port = self.server.server_port
        allowed = {f"localhost:{port}", f"127.0.0.1:{port}"}
        if port == 80:
            allowed.update({"localhost", "127.0.0.1"})
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        if host not in allowed or (origin and origin != f"http://{host}"):
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Приложение доступно только локально."})
            return
        try:
            path = urlsplit(self.path).path
            if method == "GET" and path in ASSETS:
                filename, kind = ASSETS[path]
                self.send_content(HTTPStatus.OK, (ROOT / filename).read_bytes(), kind)
            elif method == "GET" and path == "/api/state":
                with db() as connection:
                    self.send_json(HTTPStatus.OK, state_for(connection))
            elif method == "GET" and (match := re.fullmatch(r"/api/photos/([a-f0-9]{32})", path)):
                with db() as connection:
                    row = connection.execute("SELECT photo FROM wardrobe WHERE id=?", (match[1],)).fetchone()
                if row:
                    self.send_content(HTTPStatus.OK, row[0], "image/jpeg")
                else:
                    self.send_json(HTTPStatus.NOT_FOUND, {"error": "Фото не найдено."})
            elif method == "POST" and path == "/api/import-photo":
                photo, kind = import_photo(self.read_json().get("url"))
                self.send_content(HTTPStatus.OK, photo, kind)
            elif method == "POST" and path == "/api/analyze":
                photo = read_photo(self.read_json().get("photo"))
                self.send_json(HTTPStatus.OK, recognize(photo))
            elif method == "POST" and path == "/api/outfits":
                body = self.read_json()
                context = context_fields(body)
                with db() as connection:
                    wardrobe = DEMO if body.get("demo") is True else items_for(connection)
                    profile = profile_for(connection)
                    ratings = {key: (json.loads(details)["item_ids"], rating) for key, details, rating in connection.execute("SELECT id, details, rating FROM outfits WHERE rating != 0")}
                self.send_json(HTTPStatus.OK, make_outfits(wardrobe, context, profile, ratings, 1 if body.get("quick") is True else 3))
            elif method == "POST" and path == "/api/outfits/action":
                body = self.read_json()
                with db() as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    update_outfit(connection, body)
                    result = state_for(connection)
                self.send_json(HTTPStatus.OK, result)
            elif method == "PUT" and path == "/api/profile":
                body = self.read_json()
                profile = {"name": text(body.get("name"), 36), "style": option(body.get("style"), STYLES, "Стиль"), "notes": text(body.get("notes"), 280)}
                with db() as connection:
                    connection.execute("INSERT OR REPLACE INTO profile VALUES (1, ?)", (json.dumps(profile, ensure_ascii=False),))
                self.send_json(HTTPStatus.OK, profile)
            elif method == "POST" and path == "/api/items":
                body = self.read_json()
                item_id = uuid.uuid4().hex
                item = {**item_fields(body), "id": item_id, "photo": f"/api/photos/{item_id}"}
                photo = read_photo(body.get("photo"))
                with db() as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    if connection.execute("SELECT COUNT(*) FROM wardrobe").fetchone()[0] >= LIMIT:
                        raise ValidationError(f"В MVP можно сохранить до {LIMIT} вещей.")
                    connection.execute("INSERT INTO wardrobe VALUES (?, ?, ?)", (item_id, json.dumps(item, ensure_ascii=False), photo))
                self.send_json(HTTPStatus.CREATED, item)
            elif method in {"PUT", "DELETE"} and (match := re.fullmatch(r"/api/items/([a-f0-9]{32})", path)):
                self.change_item(match[1], method)
            else:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Страница не найдена."})
        except (ValidationError, PhotoImportError) as error:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        except AIError as error:
            details = {"error": str(error)}
            if path == "/api/analyze" and error.raw_reply is not None:
                details["raw_reply"] = error.raw_reply
            self.send_json(HTTPStatus.BAD_GATEWAY, details)
        except (ConnectionError, TimeoutError):
            return
        except (OSError, sqlite3.Error):
            self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Ошибка локального хранилища. Проверьте права доступа к папке приложения."})

    def change_item(self, item_id, method):
        body = self.read_json() if method == "PUT" else {}
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT details FROM wardrobe WHERE id=?", (item_id,)).fetchone()
            if not row:
                result, code = {"error": "Вещь не найдена."}, HTTPStatus.NOT_FOUND
            elif method == "PUT":
                photo_url = json.loads(row[0])["photo"]
                photo = read_photo(body["photo"]) if "photo" in body else None
                if photo:
                    photo_url = f"/api/photos/{item_id}?v={uuid.uuid4().hex[:8]}"
                item = {**item_fields(body), "id": item_id, "photo": photo_url}
                connection.execute("UPDATE wardrobe SET details=?, photo=COALESCE(?, photo) WHERE id=?", (json.dumps(item, ensure_ascii=False), photo, item_id))
                result, code = item, HTTPStatus.OK
            else:
                connection.execute("DELETE FROM wardrobe WHERE id=?", (item_id,))
                invalid = [(key,) for key, details in connection.execute("SELECT id, details FROM outfits") if item_id in json.loads(details)["item_ids"]]
                connection.executemany("DELETE FROM outfits WHERE id=?", invalid)
                result, code = state_for(connection), HTTPStatus.OK
        self.send_json(code, result)

    def do_GET(self):
        self.handle_app("GET")

    def do_POST(self):
        self.handle_app("POST")

    def do_PUT(self):
        self.handle_app("PUT")

    def do_DELETE(self):
        self.handle_app("DELETE")


def main():
    load_env()
    init_db()
    port = int(os.getenv("STYLEOS_PORT", "8000"))
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"StyleOS: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
