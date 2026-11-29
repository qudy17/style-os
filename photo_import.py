import http.client
import ipaddress
import re
import socket
import ssl
import time
from functools import lru_cache
from urllib.parse import quote, urljoin, urlsplit


MAX_SIZE = 15 * 1024 * 1024
MAX_REDIRECTS = 4
SOCKET_TIMEOUT = 6
PUBLIC_IPV6 = ipaddress.IPv6Network("2000::/3")
REDIRECTS = {301, 302, 303, 307, 308}


class PhotoImportError(Exception):
    pass


@lru_cache(maxsize=1)
def tls_context():
    return ssl.create_default_context()


class ImageConnection(http.client.HTTPConnection):
    def __init__(self, host, port, address, secure):
        super().__init__(host, port, timeout=SOCKET_TIMEOUT)
        self.address = address
        self.secure = secure

    def connect(self):
        connection = socket.create_connection((self.address, self.port), self.timeout)
        if self.secure:
            try:
                connection = tls_context().wrap_socket(connection, server_hostname=self.host)
            except OSError:
                connection.close()
                raise
        self.sock = connection


def is_public(address):
    if not address.is_global or address.is_multicast:
        return False
    return address.version == 4 or (address in PUBLIC_IPV6 and not address.sixtofour and not address.teredo)


def resolve_url(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 4096 or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise PhotoImportError("Вставьте корректную прямую ссылку на изображение.")
    try:
        parsed = urlsplit(value.strip())
        host = (parsed.hostname or "").rstrip(".").encode("idna").decode("ascii")
        valid_host = re.fullmatch(r"[a-z0-9.-]+", host, re.IGNORECASE) or (
            ":" in host and ipaddress.IPv6Address(host).scope_id is None
        )
        if parsed.scheme not in {"http", "https"} or not valid_host or parsed.username is not None or "\\" in parsed.netloc:
            raise ValueError
        secure = parsed.scheme == "https"
        port = 443 if secure else 80
        if parsed.port not in {None, port}:
            raise ValueError
    except (ValueError, UnicodeError):
        raise PhotoImportError("Нужна публичная ссылка на изображение с http:// или https://.") from None

    try:
        records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        addresses = list(dict.fromkeys(ipaddress.ip_address(record[4][0]) for record in records))
    except (OSError, ValueError):
        raise PhotoImportError("Не удалось найти сайт по ссылке.") from None
    if not addresses or not all(is_public(address) for address in addresses):
        raise PhotoImportError("Можно загружать изображения только с публичных сайтов.")

    path = quote(parsed.path or "/", safe="/%:@!$&'()*+,;=-._~")
    if parsed.query:
        path += "?" + quote(parsed.query, safe="/?%:@!$&'()*+,;=-._~")
    addresses.sort(key=lambda address: address.version)
    return host, port, path, secure, addresses


def download_body(response, deadline):
    length = response.getheader("Content-Length")
    if length and length.isdecimal() and int(length) > MAX_SIZE:
        raise PhotoImportError("Изображение больше 15 МБ.")
    chunks = bytearray()
    while True:
        if time.monotonic() >= deadline:
            raise PhotoImportError("Загрузка изображения заняла слишком много времени.")
        chunk = response.read1(min(65536, MAX_SIZE + 1 - len(chunks)))
        if not chunk:
            return bytes(chunks)
        chunks.extend(chunk)
        if len(chunks) > MAX_SIZE:
            raise PhotoImportError("Изображение больше 15 МБ.")


def image_type(data):
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    raise PhotoImportError("По ссылке нет файла JPEG, PNG или WebP. Скопируйте адрес самого изображения, а не страницы.")


def import_photo(url):
    deadline = time.monotonic() + 20
    for _ in range(MAX_REDIRECTS + 1):
        host, port, path, secure, addresses = resolve_url(url)
        location = None
        for address in addresses[:4]:
            if time.monotonic() >= deadline:
                raise PhotoImportError("Загрузка изображения заняла слишком много времени.")
            connection = ImageConnection(host, port, str(address), secure)
            try:
                connection.request("GET", path, headers={
                    "Accept": "image/jpeg,image/png,image/webp",
                    "Accept-Encoding": "identity",
                    "User-Agent": "StyleOS/1.0 (image import)",
                    "Connection": "close",
                })
                with connection.getresponse() as response:
                    if response.status in REDIRECTS:
                        location = response.getheader("Location")
                        if not location:
                            raise PhotoImportError("Сайт перенаправил запрос без адреса изображения.")
                        break
                    if response.status != 200:
                        raise PhotoImportError(f"Сайт не отдал изображение (HTTP {response.status}). Попробуйте скачать фото и загрузить его файлом.")
                    data = download_body(response, deadline)
                    return data, image_type(data)
            except (OSError, http.client.HTTPException):
                continue
            finally:
                connection.close()
        if location is None:
            raise PhotoImportError("Не удалось загрузить изображение. Проверьте ссылку или загрузите фото файлом.")
        try:
            url = urljoin(url, location)
        except ValueError:
            raise PhotoImportError("Сайт перенаправил запрос на недопустимый адрес.") from None
    raise PhotoImportError("Слишком много перенаправлений. Вставьте прямую ссылку на изображение.")
