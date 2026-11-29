import base64
import binascii
import json
import logging
import os
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
API_URL = "https://api.giga.chat/v1"
SCOPES = {"GIGACHAT_API_PERS", "GIGACHAT_API_B2B", "GIGACHAT_API_CORP"}
AUTH_KEY_VAR = "GIGACHAT_AUTHORIZATION_KEY"
CA_FILE = Path(__file__).with_name("gigachat-ca.pem")
IMAGE_LIMIT = 8 * 1024 * 1024
token_lock = threading.Lock()
cached_token = ("", 0.0)


class AIError(Exception):
    def __init__(self, message, *, raw_reply=None):
        super().__init__(message)
        self.raw_reply = raw_reply


@dataclass(frozen=True)
class ChatReply:
    data: dict
    raw: str


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def ai_ready():
    return bool(os.getenv(AUTH_KEY_VAR, "").strip())


def authorization_key():
    value = os.getenv(AUTH_KEY_VAR, "").strip()
    if not value:
        raise AIError(f"Укажите {AUTH_KEY_VAR} в .env и перезапустите приложение.")
    try:
        client_id, separator, secret = base64.b64decode(value, validate=True).partition(b":")
        if not (client_id and separator and secret):
            raise ValueError
    except (binascii.Error, ValueError):
        raise AIError("Нужен ключ авторизации GigaChat из кабинета, а не Client ID или Client Secret.") from None
    return value


@lru_cache(maxsize=1)
def tls_context():
    context = ssl.create_default_context()
    context.load_verify_locations(cafile=str(CA_FILE))
    return context


def request_bytes(url, data, headers, *, method, timeout, limit):
    request = urllib.request.Request(url, data, headers, method=method)
    try:
        opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=tls_context()))
        with opener.open(request, timeout=timeout) as response:
            payload = response.read(limit + 1)
        if len(payload) > limit:
            raise AIError("Ответ GigaChat оказался слишком большим.")
        return payload
    except urllib.error.HTTPError:
        raise
    except urllib.error.URLError as error:
        if isinstance(error.reason, ssl.SSLCertVerificationError):
            raise AIError("Не удалось проверить сертификат GigaChat. Сверьте дату на компьютере и файл gigachat-ca.pem.") from None
        raise AIError("Нет связи с GigaChat. Проверьте интернет и доступность сервиса.") from None
    except (OSError, ValueError):
        raise AIError("Не удалось прочитать ответ GigaChat. Проверьте сеть и попробуйте снова.") from None


def request_json(url, data, headers, *, timeout=35):
    payload = request_bytes(url, data, {**headers, "Accept": "application/json"}, method="POST", timeout=timeout, limit=1_000_000)
    try:
        result = json.loads(payload) if payload else {}
        if isinstance(result, dict):
            return result
    except (ValueError, RecursionError):
        pass
    raise AIError("GigaChat вернул ответ в неожиданном формате.")


def access_token(rejected=None):
    global cached_token
    with token_lock:
        token, valid_until = cached_token
        if token != rejected and time.monotonic() < valid_until:
            return token
        key = authorization_key()
        scope = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS").strip()
        if scope not in SCOPES:
            raise AIError("Проверьте GIGACHAT_SCOPE в файле .env.")
        try:
            result = request_json(
                OAUTH_URL,
                urllib.parse.urlencode({"scope": scope}).encode(),
                {
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Authorization": f"Basic {key}",
                    "RqUID": str(uuid.uuid4()),
                },
            )
        except urllib.error.HTTPError as error:
            code = error.code
            error.close()
            if code in {400, 401, 403}:
                raise AIError("GigaChat не выдал токен. Проверьте ключ авторизации и соответствие GIGACHAT_SCOPE вашему проекту.") from None
            if code == 429:
                raise AIError("Слишком много запросов авторизации GigaChat. Попробуйте чуть позже.") from None
            raise AIError(f"Ошибка авторизации GigaChat: HTTP {code}.") from None

        token, expires_at = result.get("access_token"), result.get("expires_at")
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9._~+/=-]+", token):
            raise AIError("GigaChat не вернул токен доступа.")
        if type(expires_at) not in {int, float}:
            raise AIError("GigaChat не указал срок действия токена.")
        expires_at = expires_at / 1000 if expires_at > 100_000_000_000 else expires_at
        remaining = expires_at - time.time()
        if not 0 < remaining < float("inf"):
            raise AIError("Получен просроченный токен GigaChat. Проверьте дату и время на компьютере.")
        cached_token = (token, time.monotonic() + max(0, min(remaining, 1800) - 45))
        return token


def authorized_call(action, send):
    token = access_token()
    for attempt in range(2):
        try:
            return send({"Authorization": f"Bearer {token}"})
        except urllib.error.HTTPError as error:
            code = error.code
            error.close()
            if code == 401 and not attempt:
                token = access_token(rejected=token)
                continue
            messages = {
                401: "GigaChat отклонил токен. Проверьте настройки проекта.",
                402: "Недостаточно средств или токенов для запроса к GigaChat.",
                403: "В проекте GigaChat нет доступа к выбранной модели или операции.",
                404: "Ресурс GigaChat не найден. Проверьте доступность модели для вашего проекта.",
                429: "Достигнут лимит запросов к GigaChat. Попробуйте позже.",
            }
            raise AIError(messages.get(code, f"GigaChat: {action} — ошибка HTTP {code}.")) from None


def api_request(path, data, content_type, action, *, timeout=35):
    return authorized_call(action, lambda headers: request_json(
        f"{API_URL}{path}", data, {**headers, "Content-Type": content_type}, timeout=timeout,
    ))


def upload_photo(photo):
    boundary = uuid.uuid4().hex
    body = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="purpose"\r\n\r\ngeneral\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="wardrobe.jpg"\r\n'
        'Content-Type: image/jpeg\r\n\r\n'
    ).encode() + photo + f"\r\n--{boundary}--\r\n".encode()
    response = api_request("/files", body, f"multipart/form-data; boundary={boundary}", "загрузка фото")
    file_id = response.get("id")
    if not isinstance(file_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", file_id):
        raise AIError("GigaChat не вернул идентификатор фото.")
    return file_id


def delete_file(file_id):
    try:
        api_request(f"/files/{file_id}/delete", b"", "application/json", "удаление файла")
    except AIError:
        logging.getLogger(__name__).warning("Не удалось удалить временный файл из хранилища GigaChat.")


def completion_text(payload, *, timeout=35):
    result = api_request("/chat/completions", json.dumps(payload, ensure_ascii=False).encode(), "application/json", "генерация ответа", timeout=timeout)
    try:
        answer = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        answer = None
    if not isinstance(answer, str) or not answer.strip():
        raise AIError("GigaChat не вернул текст ответа.")
    return answer


def chat(system, content, *, photo=None):
    file_id = upload_photo(photo) if photo is not None else None
    try:
        user = {"role": "user", "content": content}
        if file_id:
            user["attachments"] = [file_id]
        model = (
            os.getenv("GIGACHAT_VISION_MODEL", "").strip() or "GigaChat-2-Pro"
            if file_id else os.getenv("GIGACHAT_MODEL", "").strip() or "GigaChat-2"
        )
        payload = {
            "model": model,
            "messages": [{"role": "system", "content": system + " Верни только JSON, без пояснений и разметки."}, user],
            "temperature": 0.1,
        }
        raw_reply = completion_text(payload)
        answer = raw_reply.strip()
        fenced = re.fullmatch(r"\x60{3}(?:json)?\s*(.*?)\s*\x60{3}", answer, re.IGNORECASE | re.DOTALL)
        try:
            parsed = json.loads(fenced[1] if fenced else answer)
        except (ValueError, RecursionError):
            parsed = None
        if not isinstance(parsed, dict):
            raise AIError("GigaChat не вернул JSON в ожидаемом формате.", raw_reply=raw_reply)
        return ChatReply(parsed, raw_reply)
    finally:
        if file_id:
            delete_file(file_id)


def generate_image(prompt):
    answer = completion_text({
        "model": os.getenv("GIGACHAT_IMAGE_MODEL", "").strip() or "GigaChat-3-Ultra",
        "messages": [{"role": "user", "content": prompt}],
        "function_call": "auto",
    }, timeout=110)
    file_id = re.search(r"""<img\b[^>]*?\s+src\s*=\s*["']([a-f0-9-]{36})["']""", answer, re.IGNORECASE)
    if not file_id:
        raise AIError("GigaChat не создал изображение. Повторите попытку или проверьте доступность генерации в проекте.")
    try:
        result_id = str(uuid.UUID(file_id[1]))
    except ValueError:
        raise AIError("GigaChat вернул некорректный идентификатор изображения.") from None
    try:
        payload = authorized_call("скачивание изображения", lambda headers: request_bytes(
            f"{API_URL}/files/{result_id}/content", None, {**headers, "Accept": "application/jpg"},
            method="GET", timeout=35, limit=IMAGE_LIMIT,
        ))
        if not payload.startswith(b"\xff\xd8\xff") or not payload.endswith(b"\xff\xd9"):
            raise AIError("GigaChat вернул файл не в формате JPEG.")
        return payload
    finally:
        delete_file(result_id)
