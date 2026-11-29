import base64
import binascii
import json
import os
import re
import sqlite3
import threading
import uuid
from contextlib import closing, contextmanager
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import accounts
import weather
from gigachat import AIError, ai_ready
from photo_import import PhotoImportError, import_photo
from stylist import (
    CATEGORIES, DEMO, OCCASIONS, PHOTO_LIMIT, STYLES, WARMTH, WEATHER,
    ValidationError, context_fields, item_fields, make_outfits,
    option, outfit_key, recognize, text, visualize_outfit,
)


ROOT = Path(__file__).resolve().parent
COLLECTIONS = {"categories": CATEGORIES, "styles": STYLES, "warmth": WARMTH, "occasions": OCCASIONS, "weather": WEATHER}
LIMIT = 30
DEFAULT_PROFILE = {"name": "", "style": "any", "notes": ""}
visual_lock = threading.Lock()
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


def account_path(account_id):
    return accounts.data_root() / "users" / account_id / "wardrobe.sqlite3"


@contextmanager
def db(account_id):
    connection = sqlite3.connect(account_path(account_id))
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def provision_account(account_id, *, inherit=False):
    account_path(account_id).parent.mkdir(parents=True)
    with db(account_id) as connection:
        legacy = accounts.data_root() / "wardrobe.sqlite3"
        if inherit and legacy.is_file():
            with closing(sqlite3.connect(legacy.resolve().as_uri() + "?mode=ro", uri=True)) as original:
                original.backup(connection)
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS wardrobe (id TEXT PRIMARY KEY, details TEXT NOT NULL, photo BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK (id=1), details TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS outfits (id TEXT PRIMARY KEY, details TEXT NOT NULL, saved INTEGER NOT NULL, rating INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS outfit_visuals (id TEXT PRIMARY KEY, item_ids TEXT NOT NULL, image BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS weather_location (id INTEGER PRIMARY KEY CHECK (id=1), details TEXT NOT NULL);
        """)


def profile_for(connection):
    row = connection.execute("SELECT details FROM profile WHERE id=1").fetchone()
    return json.loads(row[0]) if row else DEFAULT_PROFILE


def items_for(connection):
    return [json.loads(row[0]) for row in connection.execute("SELECT details FROM wardrobe ORDER BY rowid DESC")]


def location_for(connection):
    row = connection.execute("SELECT details FROM weather_location WHERE id=1").fetchone()
    return json.loads(row[0]) if row else None


def state_for(connection, email):
    entries = connection.execute("SELECT id, details, saved, rating FROM outfits ORDER BY rowid DESC").fetchall()
    return {
        "items": items_for(connection), "demo": DEMO, "options": COLLECTIONS,
        "profile": profile_for(connection), "ai": ai_ready(), "limit": LIMIT,
        "account": {"email": email}, "location": location_for(connection),
        "saved": [json.loads(details) for _, details, saved, _ in entries if saved],
        "ratings": {item_id: rating for item_id, _, _, rating in entries if rating},
        "visuals": {key: json.loads(ids) for key, ids in connection.execute("SELECT id, item_ids FROM outfit_visuals")},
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


def outfit_items(connection, ids, *, allow_demo=False):
    if not isinstance(ids, list) or not 1 <= len(ids) <= 5 or not all(isinstance(value, str) for value in ids):
        raise ValidationError("Выберите от одной до пяти вещей.")
    own = {item["id"]: item for item in items_for(connection)}
    demo = {item["id"]: item for item in DEMO}
    collection = demo if allow_demo and set(ids) <= demo.keys() else own
    if len(set(ids)) != len(ids) or not set(ids) <= collection.keys():
        raise ValidationError("Некоторые вещи уже недоступны.")
    return [collection[item_id] for item_id in ids]


def validate_outfit_base(items):
    categories = {item["category"] for item in items}
    if "dress" not in categories and not {"top", "bottom"} <= categories:
        raise ValidationError("Выберите платье или пару «базовый верх + низ».")


def manual_outfit(ids, title):
    return {
        "id": outfit_key(ids), "item_ids": ids, "title": text(title, 90) or "Мой образ",
        "reason": "", "tip": "", "context": None, "source": "manual",
    }


def update_outfit(connection, body):
    source = option(body.get("source"), {"rules", "ai", "manual"}, "Источник")
    action = option(body.get("action"), {"save", "unsave", "like", "dislike", "reset"}, "Действие")
    ids = body.get("item_ids")
    items = outfit_items(connection, ids, allow_demo=source != "manual")
    key = outfit_key(ids)
    existing = connection.execute("SELECT details, saved, rating FROM outfits WHERE id=?", (key,)).fetchone()
    previous_details, saved, rating = existing if existing else (None, 0, 0)
    if source == "manual":
        if action == "save":
            validate_outfit_base(items)
        outfit = manual_outfit(ids, body.get("title"))
    else:
        outfit = {
            "id": key, "item_ids": ids, "title": text(body.get("title"), 90) or "Мой образ",
            "reason": text(body.get("reason"), 480), "tip": text(body.get("tip"), 400),
            "context": context_fields(body.get("context") if isinstance(body.get("context"), dict) else {}),
            "source": source,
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


def visual_inputs(connection, ids):
    placeholders = ",".join("?" for _ in ids)
    rows = {
        item_id: (details, photo) for item_id, details, photo in
        connection.execute(f"SELECT id, details, photo FROM wardrobe WHERE id IN ({placeholders})", ids)
    }
    return [rows[item_id] for item_id in ids if item_id in rows]


def clear_item_visuals(connection, item_id):
    keys = [(key,) for key, ids in connection.execute("SELECT id, item_ids FROM outfit_visuals") if item_id in json.loads(ids)]
    connection.executemany("DELETE FROM outfit_visuals WHERE id=?", keys)


def create_visual(account_id, ids, *, refresh=False):
    if (
        not isinstance(ids, list) or not 1 <= len(ids) <= 5
        or any(not isinstance(item_id, str) or not re.fullmatch(r"[a-f0-9]{32}", item_id) for item_id in ids)
        or len(set(ids)) != len(ids)
    ):
        raise ValidationError("Визуализация доступна для образов из ваших вещей с фото.")
    key = outfit_key(ids)
    if not refresh:
        with db(account_id) as connection:
            if connection.execute("SELECT 1 FROM outfit_visuals WHERE id=?", (key,)).fetchone():
                return key
    if not visual_lock.acquire(blocking=False):
        return None
    try:
        with db(account_id) as connection:
            if not refresh and connection.execute("SELECT 1 FROM outfit_visuals WHERE id=?", (key,)).fetchone():
                return key
            original = visual_inputs(connection, ids)
        if len(original) != len(ids):
            raise ValidationError("Некоторые вещи уже недоступны. Подберите образ заново.")
        items = [(json.loads(details), photo) for details, photo in original]
        validate_outfit_base([item for item, _ in items])
        image = visualize_outfit(items)
        with db(account_id) as connection:
            connection.execute("BEGIN IMMEDIATE")
            if visual_inputs(connection, ids) != original:
                raise ValidationError("Вещи изменились во время генерации. Подберите образ заново.")
            connection.execute(
                "INSERT INTO outfit_visuals VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE SET item_ids=excluded.item_ids, image=excluded.image",
                (key, json.dumps(ids), image),
            )
        return key
    finally:
        visual_lock.release()


class Handler(BaseHTTPRequestHandler):
    def send_content(self, code, content, kind, *, cookie=None):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, code, content, *, cookie=None):
        self.send_content(code, json.dumps(content, ensure_ascii=False).encode(), "application/json; charset=utf-8", cookie=cookie)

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
            parsed = urlsplit(self.path)
            path = parsed.path
            if method == "GET" and path in ASSETS:
                filename, kind = ASSETS[path]
                self.send_content(HTTPStatus.OK, (ROOT / filename).read_bytes(), kind)
                return
            if not path.startswith("/api/"):
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Страница не найдена."})
                return
            token = accounts.session_token(self.headers.get("Cookie"))
            if method == "POST" and path in {"/api/auth/register", "/api/auth/login", "/api/auth/logout"}:
                self.handle_auth(path, token)
                return
            account = accounts.account_for(token)
            if not account:
                self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "Войдите в свой аккаунт."})
                return
            account_id, email = account
            if method == "GET" and path == "/api/state":
                with db(account_id) as connection:
                    self.send_json(HTTPStatus.OK, state_for(connection, email))
            elif method == "GET" and path == "/api/weather/cities":
                city = text(parse_qs(parsed.query).get("name", [""])[0], 100)
                if len(city) < 2:
                    raise ValidationError("Введите хотя бы два символа названия города.")
                self.send_json(HTTPStatus.OK, {"cities": weather.search_cities(city)})
            elif method == "PUT" and path == "/api/weather/location":
                location = weather.location_fields(self.read_json())
                if not location:
                    raise ValidationError("Выберите город из результатов поиска.")
                with db(account_id) as connection:
                    connection.execute("INSERT OR REPLACE INTO weather_location VALUES (1, ?)", (json.dumps(location, ensure_ascii=False),))
                self.send_json(HTTPStatus.OK, location)
            elif method == "GET" and path == "/api/weather/current":
                with db(account_id) as connection:
                    location = location_for(connection)
                if not location:
                    raise ValidationError("Сначала выберите город.")
                self.send_json(HTTPStatus.OK, weather.current_forecast(location))
            elif method == "GET" and (match := re.fullmatch(r"/api/photos/([a-f0-9]{32})", path)):
                with db(account_id) as connection:
                    row = connection.execute("SELECT photo FROM wardrobe WHERE id=?", (match[1],)).fetchone()
                if row:
                    self.send_content(HTTPStatus.OK, row[0], "image/jpeg")
                else:
                    self.send_json(HTTPStatus.NOT_FOUND, {"error": "Фото не найдено."})
            elif method == "GET" and (match := re.fullmatch(r"/api/visuals/([a-f0-9]{24})", path)):
                with db(account_id) as connection:
                    row = connection.execute("SELECT image FROM outfit_visuals WHERE id=?", (match[1],)).fetchone()
                if row:
                    self.send_content(HTTPStatus.OK, row[0], "image/jpeg")
                else:
                    self.send_json(HTTPStatus.NOT_FOUND, {"error": "Визуализация не найдена."})
            elif method == "POST" and path == "/api/import-photo":
                photo, kind = import_photo(self.read_json().get("url"))
                self.send_content(HTTPStatus.OK, photo, kind)
            elif method == "POST" and path == "/api/analyze":
                photo = read_photo(self.read_json().get("photo"))
                self.send_json(HTTPStatus.OK, recognize(photo))
            elif method == "POST" and path == "/api/outfits":
                body = self.read_json()
                with db(account_id) as connection:
                    location = location_for(connection) if body.get("use_forecast") is True else None
                    wardrobe = DEMO if body.get("demo") is True else items_for(connection)
                    profile = profile_for(connection)
                    ratings = {key: (json.loads(details)["item_ids"], rating) for key, details, rating in connection.execute("SELECT id, details, rating FROM outfits WHERE rating != 0")}
                if location:
                    body.update(weather.current_forecast(location))
                context = context_fields(body)
                self.send_json(HTTPStatus.OK, make_outfits(wardrobe, context, profile, ratings, 1 if body.get("quick") is True else 3))
            elif method == "POST" and path == "/api/outfits/manual":
                body = self.read_json()
                ids = body.get("item_ids")
                with db(account_id) as connection:
                    validate_outfit_base(outfit_items(connection, ids))
                self.send_json(HTTPStatus.OK, manual_outfit(ids, body.get("title")))
            elif method == "POST" and path == "/api/outfits/action":
                body = self.read_json()
                with db(account_id) as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    update_outfit(connection, body)
                    result = state_for(connection, email)
                self.send_json(HTTPStatus.OK, result)
            elif method == "POST" and path == "/api/visuals":
                body = self.read_json()
                visual_id = create_visual(account_id, body.get("item_ids"), refresh=body.get("refresh") is True)
                if visual_id:
                    self.send_json(HTTPStatus.OK, {"id": visual_id})
                else:
                    self.send_json(HTTPStatus.CONFLICT, {"error": "Уже создаётся другой образ на манекене. Дождитесь результата."})
            elif method == "PUT" and path == "/api/profile":
                body = self.read_json()
                profile = {"name": text(body.get("name"), 36), "style": option(body.get("style"), STYLES, "Стиль"), "notes": text(body.get("notes"), 280)}
                with db(account_id) as connection:
                    connection.execute("INSERT OR REPLACE INTO profile VALUES (1, ?)", (json.dumps(profile, ensure_ascii=False),))
                self.send_json(HTTPStatus.OK, profile)
            elif method == "POST" and path == "/api/items":
                body = self.read_json()
                item_id = uuid.uuid4().hex
                item = {**item_fields(body), "id": item_id, "photo": f"/api/photos/{item_id}"}
                photo = read_photo(body.get("photo"))
                with db(account_id) as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    if connection.execute("SELECT COUNT(*) FROM wardrobe").fetchone()[0] >= LIMIT:
                        raise ValidationError(f"В MVP можно сохранить до {LIMIT} вещей.")
                    connection.execute("INSERT INTO wardrobe VALUES (?, ?, ?)", (item_id, json.dumps(item, ensure_ascii=False), photo))
                self.send_json(HTTPStatus.CREATED, item)
            elif method in {"PUT", "DELETE"} and (match := re.fullmatch(r"/api/items/([a-f0-9]{32})", path)):
                self.change_item(account, match[1], method)
            else:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Страница не найдена."})
        except (ValidationError, PhotoImportError) as error:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        except accounts.AuthError as error:
            self.send_json(error.status, {"error": str(error)})
        except weather.WeatherError as error:
            self.send_json(HTTPStatus.BAD_GATEWAY, {"error": str(error), "service": "weather"})
        except AIError as error:
            details = {"error": str(error)}
            if path == "/api/analyze" and error.raw_reply is not None:
                details["raw_reply"] = error.raw_reply
            self.send_json(HTTPStatus.BAD_GATEWAY, details)
        except (ConnectionError, TimeoutError):
            return
        except (OSError, sqlite3.Error):
            self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Ошибка локального хранилища. Проверьте права доступа к папке приложения."})

    def handle_auth(self, path, token):
        body = self.read_json()
        if path == "/api/auth/logout":
            accounts.logout(token)
            self.send_json(HTTPStatus.OK, {"ok": True}, cookie=accounts.session_cookie())
            return
        fields = (body.get("email"), body.get("password"), token)
        registering = path == "/api/auth/register"
        new_token = accounts.register(*fields, provision=provision_account) if registering else accounts.login(*fields)
        self.send_json(HTTPStatus.CREATED if registering else HTTPStatus.OK, {"ok": True}, cookie=accounts.session_cookie(new_token))

    def change_item(self, account, item_id, method):
        account_id, email = account
        body = self.read_json() if method == "PUT" else {}
        with db(account_id) as connection:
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
                clear_item_visuals(connection, item_id)
                result, code = item, HTTPStatus.OK
            else:
                connection.execute("DELETE FROM wardrobe WHERE id=?", (item_id,))
                clear_item_visuals(connection, item_id)
                invalid = [(key,) for key, details in connection.execute("SELECT id, details FROM outfits") if item_id in json.loads(details)["item_ids"]]
                connection.executemany("DELETE FROM outfits WHERE id=?", invalid)
                result, code = state_for(connection, email), HTTPStatus.OK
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
    accounts.init_accounts()
    port = int(os.getenv("STYLEOS_PORT", "8000"))
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"StyleOS: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
