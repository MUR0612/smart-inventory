"""Cache Commons photos and confirm them for normalized vehicle keys."""

import hashlib
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import quote

from pydantic import BaseModel, Field

from app.core.errors import AppError, ErrorCode
from app.services.identity import normalize_text
from app.services.images import MAX_EDGE, MAX_STORED_BYTES, MAX_UPLOAD_BYTES, to_cover
from app.services.text import clean_line

from .cache import DIGEST, Cache, key, read_bytes, read_json, record
from .vehicles import Online
from .wikimedia import COMMONS, QID, WIKIDATA, Unavailable, Wikimedia

PhotoId = Annotated[str, Field(pattern=DIGEST)]


class Photo(BaseModel):
    photo_id: PhotoId
    width: int
    height: int
    author: str
    license: str
    source_url: str


class _StoredPhoto(Photo):
    digest: PhotoId


class PhotoPreview(BaseModel):
    photo: Photo | None
    online: Online


class _Confirmation(BaseModel):
    brand: str
    model_name: str
    generation: str | None
    photo_id: PhotoId


class ConfirmedPhoto(BaseModel):
    brand: str
    model_name: str
    generation: str | None
    photo: Photo


class ConfirmedPhotos(BaseModel):
    items: list[ConfirmedPhoto]


class _PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def _attribution(metadata: dict, field: str) -> str:
    value = metadata[field]["value"]
    if not isinstance(value, str) or len(value) > 16_384:
        raise Unavailable
    parser = _PlainText()
    try:
        parser.feed(value)
        parser.close()
    except AssertionError:
        raise Unavailable from None
    return clean_line(" ".join(parser.parts)) or ""


def _missing() -> AppError:
    return AppError(404, ErrorCode.REFERENCE_NOT_FOUND, "There is no such reference photo.")


def _cache_unavailable() -> AppError:
    return AppError(503, ErrorCode.REFERENCE_CACHE_UNAVAILABLE, "The reference photo cache is unavailable.")


class PhotoReference:
    def __init__(self, cache: Cache, wikimedia: Wikimedia):
        self._cache, self._wikimedia = cache, wikimedia

    def _photo(self, photo_id: Any) -> _StoredPhoto | None:
        if not isinstance(photo_id, str) or not re.fullmatch(DIGEST, photo_id):
            return None
        path = self._cache.path("photos", photo_id)
        photo = record(_StoredPhoto, read_json(path))
        return photo if photo is not None and photo.photo_id == photo_id else None

    def _image(self, photo: _StoredPhoto) -> bytes | None:
        data = read_bytes(self._cache.path("images", photo.digest, ".jpg"), MAX_STORED_BYTES)
        return data if data and hashlib.sha256(data).hexdigest() == photo.digest else None

    def content(self, photo_id: str) -> bytes:
        if (photo := self._photo(photo_id)) and (data := self._image(photo)):
            return data
        raise _missing()

    def preview(self, qid: str, online: bool) -> PhotoPreview:
        if not re.fullmatch(QID, qid):
            raise _missing()
        lookup = self._cache.path("entities", key(qid))
        photo = self._photo(read_json(lookup))
        if photo is not None and self._image(photo) is not None:
            return PhotoPreview(photo=photo, online="not_needed" if online else "off")
        if not online:
            return PhotoPreview(photo=None, online="off")
        try:
            photo = self._download(qid)
            if photo is not None:
                self._cache.write_json(lookup, photo.photo_id)
        except (Unavailable, AppError, OSError, AttributeError, LookupError, TypeError, ValueError):
            return PhotoPreview(photo=None, online="failed")
        return PhotoPreview(photo=photo, online="used")

    def _download(self, qid: str) -> Photo | None:
        result = self._wikimedia.api(WIKIDATA, action="wbgetentities", ids=qid, props="claims")
        entity = result["entities"][qid]
        if "missing" in entity:
            return None
        claims = entity.get("claims") or {}
        statements = sorted(claims.get("P18", []), key=lambda claim: claim.get("rank") != "preferred")
        filename = next(
            (
                claim["mainsnak"]["datavalue"]["value"]
                for claim in statements
                if claim.get("rank") != "deprecated" and claim["mainsnak"].get("snaktype") == "value"
            ),
            None,
        )
        if filename is None:
            return None
        if not isinstance(filename, str) or not 0 < len(filename) <= 512:
            raise Unavailable

        response = self._wikimedia.api(
            COMMONS,
            action="query",
            titles=f"File:{filename}",
            redirects="1",
            prop="imageinfo",
            iiprop="url|extmetadata",
            iiurlwidth=str(MAX_EDGE),
            iiextmetadatafilter="Artist|LicenseShortName",
        )
        page = response["query"]["pages"][0]
        if "missing" in page:
            return None
        info = page["imageinfo"][0]
        url = info.get("thumburl") or info["url"]
        title = page["title"]
        if not isinstance(url, str) or not isinstance(title, str) or not title.startswith("File:"):
            raise Unavailable
        author = _attribution(info["extmetadata"], "Artist")
        license_name = _attribution(info["extmetadata"], "LicenseShortName")
        if not author or not license_name:
            raise Unavailable
        source_url = f"https://{COMMONS}/wiki/{quote(title.replace(' ', '_'), safe=':')}"
        data, mime = self._wikimedia.get(url, MAX_UPLOAD_BYTES)
        cover = to_cover(data, mime)
        digest = cover.digest.hex()
        photo = _StoredPhoto(
            photo_id=key(source_url, digest),
            width=cover.width,
            height=cover.height,
            author=author,
            license=license_name,
            source_url=source_url,
            digest=digest,
        )
        image = self._cache.path("images", digest, ".jpg")
        if not self._image(photo):
            self._cache.write(image, cover.content)
        self._cache.write_json(self._cache.path("photos", photo.photo_id), photo.model_dump())
        return photo

    def _confirmation_path(self, brand: str, model_name: str, generation: str | None) -> Path:
        return self._cache.path("confirmed", key(*(normalize_text(v) for v in (brand, model_name, generation))))

    def confirm(self, brand: str, model_name: str, generation: str | None, photo_id: str) -> None:
        self.content(photo_id)
        item = _Confirmation(brand=brand, model_name=model_name, generation=generation, photo_id=photo_id)
        try:
            self._cache.write_json(self._confirmation_path(brand, model_name, generation), item.model_dump())
        except OSError:
            raise _cache_unavailable() from None

    def unconfirm(self, brand: str, model_name: str, generation: str | None) -> None:
        try:
            self._confirmation_path(brand, model_name, generation).unlink(missing_ok=True)
        except OSError:
            raise _cache_unavailable() from None

    def confirmed(self) -> ConfirmedPhotos:
        items = []
        try:
            paths = sorted((self._cache.root / "confirmed").glob("*.json"))
        except OSError:
            paths = []
        for path in paths:
            if not re.fullmatch(DIGEST, path.stem):
                continue
            item = record(_Confirmation, read_json(path))
            if item and (photo := self._photo(item.photo_id)) and self._image(photo):
                items.append(
                    ConfirmedPhoto(
                        brand=item.brand, model_name=item.model_name, generation=item.generation, photo=photo
                    )
                )
        return ConfirmedPhotos(items=items)
