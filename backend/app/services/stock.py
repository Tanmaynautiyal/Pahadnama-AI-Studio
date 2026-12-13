"""Public stock discovery. Only server-issued cache references can be imported."""

import asyncio
import hashlib
import json
import logging
import re
import time
from typing import Protocol
from urllib.parse import urlsplit

import httpx

from app.core.config import settings
from app.core.exceptions import RateLimitError, ValidationAppError

# Pixabay authenticates via a query parameter. Never log HTTP URLs.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
lock = asyncio.Lock()
TTL = 86400


class MediaProvider(Protocol):
    async def find(
        self, c: httpx.AsyncClient, q: str, kind: str, page: int
    ) -> list[dict]: ...


def trusted(link, provider):
    try:
        url = urlsplit(link)
        domains = (
            ("pexels.com",)
            if provider == "pexels"
            else ("pixabay.com", "pixabay.net")
            if provider == "pixabay"
            else ("commons.wikimedia.org", "upload.wikimedia.org")
        )
        return (
            url.scheme == "https"
            and not url.username
            and not url.password
            and url.port in (None, 443)
            and any(
                url.hostname == d or (url.hostname or "").endswith("." + d)
                for d in domains
            )
        )
    except ValueError:
        return False


def item(provider, kind, key, author, url, preview, file, license_url=None):
    default_license = (
        "https://www.pexels.com/license/"
        if provider == "pexels"
        else "https://pixabay.com/service/license-summary/"
        if provider == "pixabay"
        else "https://creativecommons.org/licenses/"
    )
    return {
        "provider": provider,
        "kind": kind,
        "key": str(key),
        "author": author,
        "url": url,
        "preview": preview,
        "file": file,
        "license": license_url or default_license,
        "attribution": "Wikimedia Commons (open license)"
        if provider == "wikimedia"
        else "Illustrative stock",
        "retrieved": int(time.time()),
    }


class Pexels:
    async def find(self, c, q, kind, page):
        video = kind == "video"
        response = await c.get(
            "https://api.pexels.com/" + ("videos/search" if video else "v1/search"),
            headers={"Authorization": settings.PEXELS_API_KEY},
            params={"query": q, "per_page": 12, "page": page},
        )
        data = response.raise_for_status().json()
        found = []
        for r in data["videos" if video else "photos"]:
            if video:
                files = [
                    v
                    for v in r["video_files"]
                    if v.get("file_type") == "video/mp4"
                    and v.get("width")
                    and v.get("height")
                    and max(v["width"], v["height"]) <= 2160
                ]
                if not files:
                    continue
                link = max(files, key=lambda v: v["width"])["link"]
                found.append(
                    item(
                        "pexels",
                        kind,
                        r["id"],
                        r["user"]["name"],
                        r["url"],
                        r["image"],
                        link,
                    )
                )
            else:
                found.append(
                    item(
                        "pexels",
                        kind,
                        r["id"],
                        r["photographer"],
                        r["url"],
                        r["src"]["medium"],
                        r["src"]["large2x"],
                    )
                )
        return found


class Pixabay:
    async def find(self, c, q, kind, page):
        video = kind == "video"
        params = {
            "key": settings.PIXABAY_API_KEY,
            "q": q,
            "per_page": 12,
            "safesearch": "true",
            "page": page,
        }
        if not video:
            params["image_type"] = "photo"
        response = await c.get(
            "https://pixabay.com/api/" + ("videos/" if video else ""), params=params
        )
        found = []
        for r in response.raise_for_status().json()["hits"]:
            if video:
                v = r["videos"]["medium"]
                preview = v.get("thumbnail") or r["videos"]["small"].get("thumbnail")
                link = v["url"]
            else:
                preview, link = r["previewURL"], r["largeImageURL"]
            if preview and link:
                found.append(
                    item(
                        "pixabay", kind, r["id"], r["user"], r["pageURL"], preview, link
                    )
                )
        return found


_ALLOWED_WM_LICENSES = ("cc0", "cc by", "cc-by", "public domain")


class Wikimedia:
    async def find(self, c, q, kind, page):
        if kind != "image":
            return []
        offset = (page - 1) * 12
        response = await c.get(
            "https://commons.wikimedia.org/w/api.php",
            headers={"User-Agent": "PahadnamaStudio/1.0"},
            params={
                "action": "query",
                "format": "json",
                "generator": "search",
                "gsrnamespace": 6,
                "gsrsearch": f"{q} filetype:bitmap",
                "gsrlimit": 12,
                "gsroffset": offset,
                "prop": "imageinfo",
                "iiprop": "url|mime|extmetadata",
                "iiurlwidth": 800,
            },
        )
        pages = response.raise_for_status().json().get("query", {}).get("pages", {})
        found = []
        for page_id, p in pages.items():
            infos = p.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            if info.get("mime") not in ("image/jpeg", "image/png"):
                continue
            meta = info.get("extmetadata") or {}
            lic_name = (meta.get("LicenseShortName", {}).get("value") or "").lower()
            if not any(tag in lic_name for tag in _ALLOWED_WM_LICENSES):
                continue
            artist_raw = meta.get("Artist", {}).get("value") or "Wikimedia contributor"
            artist = re.sub(r"<[^>]+>", "", artist_raw).strip()[:120] or "Wikimedia contributor"
            lic_url = meta.get("LicenseUrl", {}).get("value") or "https://commons.wikimedia.org/wiki/Commons:Licensing"
            file_url = info.get("url")
            preview_url = info.get("thumburl") or file_url
            desc_url = info.get("descriptionurl") or f"https://commons.wikimedia.org/?curid={page_id}"
            if file_url and preview_url:
                found.append(
                    item(
                        "wikimedia",
                        "image",
                        page_id,
                        artist,
                        desc_url,
                        preview_url,
                        file_url,
                        license_url=lic_url,
                    )
                )
        return found


PROVIDERS: dict[str, MediaProvider] = {
    "pexels": Pexels(),
    "pixabay": Pixabay(),
    "wikimedia": Wikimedia(),
}


def cache():
    folder = settings.MEDIA_ROOT / "stock-cache"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def read(key):
    if not re.fullmatch("[0-9a-f]{64}", key):
        return None
    path = cache() / key
    if not path.is_file() or time.time() - path.stat().st_mtime >= TTL:
        return None
    try:
        return json.loads(path.read_text(encoding="utf8"))
    except ValueError:
        return None


async def search(name, kind, q, page):
    if name not in PROVIDERS or (
        name != "wikimedia" and not getattr(settings, name.upper() + "_API_KEY", "")
    ):
        raise ValidationAppError("Configure this stock provider on the server.")
    q = " ".join(q.split())
    if not q:
        raise ValidationAppError("Enter a search term.")
    digest = hashlib.sha256(
        json.dumps([name, kind, q.casefold(), page]).encode()
    ).hexdigest()
    async with lock:
        data = read(digest)
        if data is None:
            try:
                async with httpx.AsyncClient(timeout=20) as c:
                    results = await PROVIDERS[name].find(c, q, kind, page)
                data = [
                    v
                    for v in results
                    if all(trusted(v[k], name) for k in ("url", "preview", "file"))
                ]
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:
                    raise RateLimitError("Stock provider quota reached.") from None
                raise ValidationAppError(
                    "Provider rejected the request. Check credentials or page."
                ) from None
            except (httpx.HTTPError, KeyError, TypeError, ValueError):
                raise ValidationAppError("Stock service unavailable.") from None
            for path in cache().iterdir():
                if (
                    re.fullmatch("[0-9a-f]{64}", path.name)
                    and time.time() - path.stat().st_mtime >= TTL
                ):
                    path.unlink(missing_ok=True)
            (cache() / digest).write_text(json.dumps(data), encoding="utf8")
    return {
        "cache": digest,
        "results": [{k: v for k, v in row.items() if k != "file"} for row in data],
    }


async def download(row, save):
    link = row["file"]
    if not trusted(link, row["provider"]):
        raise ValidationAppError("Invalid provider file.")
    try:
        async with (
            asyncio.timeout(120),
            httpx.AsyncClient(timeout=25) as client,
            client.stream("GET", link) as resp,
        ):
            resp.raise_for_status()
            return await save(resp.aiter_bytes())
    except (TimeoutError, httpx.HTTPError):
        raise ValidationAppError(
            "Download unavailable. Retry with another file."
        ) from None
