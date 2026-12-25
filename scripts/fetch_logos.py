"""Fetch brand logos from Wikimedia Commons, only with a licence that allows redistribution.

    python scripts/fetch_logos.py car|maker|tuner LIST.json

LIST.json: [{"name": "Nissan", "wikidata_id": "Q20165"}] or with "commons_file": "Some logo.svg".
The file is the one that Wikidata names as the logo (P154), never an image search result. The licence is read from
the metadata of Commons. Results: frontend/src/assets/logos/<kind>/ and the manifest logos_<kind>.json.
Run again any time: entries that are already "ok" are kept.
"""

import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENT = "DCMS-SmartCatalog/1.1 (personal local collection tool; logo packaging)"
HOSTS = {"www.wikidata.org", "commons.wikimedia.org", "upload.wikimedia.org", "thumb.wikimedia.org"}
MAX_SVG, MAX_PNG = 200_000, 300_000
FREE = re.compile(r"(public domain|pd([ -].*)?|cc0.*|cc[ -]by([ -]sa)?([ -]\d.*)?)", re.I)
SVG_NS = "http://www.w3.org/2000/svg"


def slug(name: str) -> str:
    plain = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def get(url: str, limit: int = 3_000_000) -> bytes:
    if urllib.parse.urlsplit(url).scheme != "https" or urllib.parse.urlsplit(url).hostname not in HOSTS:
        raise ValueError(f"host not allowed: {url}")
    for attempt in range(4):
        time.sleep(1.0)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=20) as answer:
                data = answer.read(limit + 1)
                if len(data) > limit:
                    raise ValueError("too large")
                return data
        except urllib.error.HTTPError as error:
            if error.code not in (429, 503) or attempt == 3 or int(error.headers.get("Retry-After") or 0) > 60:
                raise  # a long Retry-After cannot be waited out; asking again would ignore it
            time.sleep(min(int(error.headers.get("Retry-After") or 0) or 10 * (attempt + 1), 60))
    raise ValueError("no answer")


def api(host: str, **params: str) -> dict:
    return json.loads(get(f"https://{host}/w/api.php?{urllib.parse.urlencode({**params, 'format': 'json'})}"))


def logo_file(wikidata_id: str) -> str | None:
    claims = api("www.wikidata.org", action="wbgetclaims", entity=wikidata_id, property="P154").get("claims", {})
    found = sorted(claims.get("P154", []), key=lambda claim: claim.get("rank") != "preferred")
    return next((c["mainsnak"]["datavalue"]["value"] for c in found if c.get("rank") != "deprecated" and "datavalue" in c["mainsnak"]), None)


def has_rows(header: bytes, pixels: bytes) -> bool:
    """The image data opens completely and holds every row that the header announces."""
    try:
        width, height = int.from_bytes(header[:4], "big"), int.from_bytes(header[4:8], "big")
        depth, colour, interlaced = header[8], header[9], header[12]
        bits = depth * {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour]
        size = len(zlib.decompress(pixels))
    except (IndexError, KeyError, zlib.error):
        return False
    # Interlaced rows are laid out in passes; there the data only has to be present.
    needed = height * (1 + (width * bits + 7) // 8)
    return width > 0 and height > 0 and (size > 0 if interlaced else size == needed)


def whole_png(data: bytes) -> bool:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return False
    at = 8
    seen: list[bytes] = []
    pixels = b""
    while at + 12 <= len(data):
        end = at + 12 + int.from_bytes(data[at : at + 4], "big")
        if end > len(data) or zlib.crc32(data[at + 4 : end - 4]) != int.from_bytes(data[end - 4 : end], "big"):
            return False
        seen.append(data[at + 4 : at + 8])
        if seen[-1] == b"IDAT":
            pixels += data[at + 8 : end - 4]
        if seen[-1] == b"IEND":
            return end == len(data) and seen[0] == b"IHDR" and has_rows(data[16:29], pixels)
        at = end
    return False


def kept(entry: dict, folder: Path) -> bool:
    path = folder / (entry.get("file") or "")
    try:
        if entry.get("status") != "ok" or not path.is_file():
            return False
        return path.suffix != ".png" or whole_png(path.read_bytes())
    except OSError:
        return False


def clean_svg(data: bytes) -> bytes | None:
    """No script, no foreign content, no reference to anything outside the file. None: not usable."""
    if b"<!ENTITY" in data:
        return None
    ET.register_namespace("", SVG_NS)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return None
    if root.tag != f"{{{SVG_NS}}}svg":
        return None

    def outside(value: str) -> bool:
        low = value.lower()
        return "javascript:" in low or "@import" in low or bool(re.search(r"url\(\s*['\"]?\s*(?!#)[^)\s'\"]", low))

    def walk(element: ET.Element) -> None:
        for child in list(element):
            local = child.tag.rsplit("}", 1)[-1]
            if not child.tag.startswith(f"{{{SVG_NS}}}") or local in ("script", "foreignObject", "iframe", "a", "animate", "set", "metadata"):
                element.remove(child)
            elif local == "style" and outside(child.text or ""):
                element.remove(child)
            else:
                walk(child)
        for name, value in list(element.attrib.items()):
            local = name.rsplit("}", 1)[-1]
            if local.lower().startswith("on") or (local == "href" and not value.startswith(("#", "data:image/png", "data:image/jpeg"))) or outside(value):
                del element.attrib[name]

    walk(root)
    return ET.tostring(root, encoding="utf-8")


def fetch(entry: dict, folder: Path) -> dict:
    result = {"name": entry["name"], "slug": slug(entry["name"]), "file": None, "status": "not_found", "source_url": None, "author": None, "license": None}
    title = entry.get("commons_file") or (logo_file(entry["wikidata_id"]) if entry.get("wikidata_id") else None)
    if not title or not result["slug"]:
        return result
    pages = api("commons.wikimedia.org", action="query", titles=f"File:{title}", prop="imageinfo", iiprop="url|size|mime|extmetadata", iiurlwidth="320")["query"]["pages"]
    info = next(iter(pages.values())).get("imageinfo")
    if not info:
        return result
    info = info[0]
    meta = {key: str(value.get("value", "")) for key, value in info.get("extmetadata", {}).items()}
    license_name = meta.get("LicenseShortName", "").strip()
    result["source_url"] = info.get("descriptionurl")
    result["license"] = license_name or None
    result["author"] = re.sub(r"<[^>]+>", "", meta.get("Artist", "")).strip()[:200] or None
    if not FREE.fullmatch(license_name) or meta.get("NonFree"):
        result["status"] = "unverified"
        return result
    data, suffix = None, None
    if info["mime"] == "image/svg+xml" and info.get("size", 0) <= MAX_SVG:
        try:
            data, suffix = clean_svg(get(info["url"], MAX_SVG)), "svg"
        except urllib.error.HTTPError as error:
            if error.code != 429:  # originals are throttled harder than thumbnails: take the PNG
                raise
    if data is None and info.get("thumburl"):
        thumb = get(info["thumburl"], MAX_PNG)
        if whole_png(thumb):
            data, suffix = thumb, "png"
    if data is None:
        return result
    (folder / f"{result['slug']}.{suffix}").write_bytes(data)
    result["file"], result["status"] = f"{result['slug']}.{suffix}", "ok"
    return result


def main(kind: str, source: str) -> int:
    if kind not in ("car", "maker", "tuner"):
        print(__doc__)
        return 2
    folder = ROOT / "frontend" / "src" / "assets" / "logos" / kind
    manifest = ROOT / "backend" / "app" / "services" / "reference" / "data" / f"logos_{kind}.json"
    folder.mkdir(parents=True, exist_ok=True)
    manifest.parent.mkdir(parents=True, exist_ok=True)
    done = {e["slug"]: e for e in json.loads(manifest.read_text(encoding="utf-8"))} if manifest.exists() else {}
    for entry in json.loads(Path(source).read_text(encoding="utf-8")):
        key = slug(entry["name"])
        if kept(done.get(key, {}), folder):
            continue
        try:
            done[key] = fetch(entry, folder)
        except (OSError, ValueError, KeyError) as error:
            done[key] = {"name": entry["name"], "slug": key, "file": None, "status": "not_found", "source_url": None, "author": None, "license": None}
            print(f"  {entry['name']}: {type(error).__name__}")
        print(f"{done[key]['status']:10} {entry['name']}", flush=True)
        manifest.write_text(json.dumps([done[k] for k in sorted(done)], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    counts = {status: sum(e["status"] == status for e in done.values()) for status in ("ok", "unverified", "not_found")}
    print(counts)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]) if len(sys.argv) == 3 else main("", ""))
