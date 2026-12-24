"""Test the compiled frontend in real browsers, against the real application and MySQL.

    python scripts/run_frontend_tests.py

Builds the application image, starts a disposable stack (scripts/run_tests.py) and runs frontend/e2e in Chrome and Edge
of this computer: with an empty database, with synthetic data, with the development server in front, then the tests that
write (catalog, items, exchange), and with the database stopped. Needs Docker, Node.js, "npm ci" in frontend/, Chrome and Edge. Port 5173 must be free.
Evidence: test-evidence/<run id>/frontend/. Synthetic data and generated pictures only.
"""

import json
import os
import shutil
import struct
import subprocess
import sys
import time
import urllib.request
import zlib

from run_tests import HEALTH, ROOT, Stack, add, api, check_gate_until_migrated, raw

FRONTEND = ROOT / "frontend"
NODE = shutil.which("node") or "node"
DEV_URL = "http://127.0.0.1:5173"
BRANDS = {"Nissan": "JP", "Toyota": "JP", "Mazda": "JP", "Honda": "JP", "Porsche": "DE", "Ferrari": "IT",
          "Lamborghini": "IT", "Holden": "AU", "Mitsubishi": "JP", "Demo Works": None}  # fmt: skip
MAKERS = ["Mini GT", "Tarmac Works", "Kyosho", "AutoArt", "Tomica", "Spark"]
WRITING = ("catalog", "items", "exchange")
LONG = "RX-7 Spirit R Type A 最終生產紀念仕様"
# brand, name, generation, edition, maker, scale, colour, livery, tuner, owned, preordered, wished for
ITEMS = [
    ("Honda", "Beat", "PP1", None, "Tomica", 64, "黃", "原廠塗裝", None, 1, 0, False),
    ("Holden", "Commodore", "VF II", "Final Edition", "AutoArt", 18, "黑", "原廠塗裝", None, 1, 0, False),
    ("Nissan", "180SX", "RPS13", None, "Tarmac Works", 64, "藍", "示範塗裝", "HKS", 1, 0, False),
    ("Lamborghini", "Huracán", None, "LBWK 寬體", "Mini GT", 64, "黃", "寬體套件", "Liberty Walk", 1, 0, False),
    ("Nissan", "GT-R", "R35", "LBWK 寬體", "Mini GT", 64, "黑", "寬體套件", "Liberty Walk", 1, 0, False),
    ("Nissan", "Skyline", "ER34", "LBWK Super Silhouette", "Tarmac Works", 43, "紅", "寬體套件", "Liberty Walk", 1, 0, False),
    ("Demo Works", "無比例的示範模型", None, None, "Spark", None, "mint", None, None, 2, 0, False),
    ("Mitsubishi", "Lancer Evolution VI", "CP9A", "Tommi Mäkinen Edition", "Spark", 43, "紅", "拉力彩繪", None, 1, 0, False),
    ("Ferrari", "F40", None, "Elite Edition", "Kyosho", 18, "紅", "原廠塗裝", None, 1, 0, False),
    ("Mazda", LONG, "FD3S", "25th Anniversary Collector Box with Display Plaque", "Kyosho", 43, "黃", "原廠塗裝",
     "RE Amemiya", 1, 0, False),
    ("Porsche", "911 GT3 RS", "992", "Weissach Package", "AutoArt", 18, "白", "紅色輪圈", None, 1, 0, False),
    ("Toyota", "Supra", "A80", "深夜藍限定", "Tarmac Works", 64, "藍", "原廠塗裝", "Top Secret", 1, 1, False),
    ("Nissan", "Skyline GT-R", "R34", "車庫 1:64 特別版", "Mini GT", 64, "銀", "原廠塗裝", None, 2, 0, False),
    ("Nissan", "Fairlady Z", "RZ34", None, "Mini GT", 64, "黃", "雙色車頂", None, 0, 2, False),
    ("Ferrari", "250 GTO", None, None, "Tomica", 64, "紅", "原廠塗裝", None, 0, 0, True),
]  # fmt: skip
WITHOUT_PHOTO = ("Supra", LONG, "無比例的示範模型", "Lancer Evolution VI", "Huracán")


PAINT = {"黃": (230, 180, 20), "黑": (45, 48, 54), "藍": (47, 111, 214), "紅": (212, 47, 47), "白": (232, 234, 237),
         "銀": (165, 172, 180), "mint": (120, 200, 170)}  # fmt: skip


def drawing(paint: tuple[int, int, int], width: int = 320, height: int = 240) -> bytes:
    """A drawn car as a PNG: clearly not a photo of a real model."""

    def colour(x: int, y: int) -> tuple[int, int, int]:
        if any((x - centre) ** 2 + (y - 160) ** 2 < 20**2 for centre in (95, 225)):
            return (20, 21, 23)
        if (125 <= y < 160 and 45 <= x < 280) or (90 <= y < 125 and 100 - (125 - y) // -2 <= x < 215 - (125 - y) // 2):
            return (30, 34, 40) if 97 <= y < 120 and 125 <= x < 200 else paint
        shade = 205 - y // 3 if y < 175 else 110
        return (shade, shade, shade + 6)

    rows = b"".join(b"\0" + bytes(part for x in range(width) for part in colour(x, y)) for y in range(height))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    head = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    parts = chunk(b"IHDR", head), chunk(b"IDAT", zlib.compress(rows)), chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + b"".join(parts)


def countries(stack: Stack) -> dict[str, int]:
    status, answer = api(stack, "GET", "/countries")
    assert status == 200, status
    return {entry["code"]: entry["id"] for entry in json.loads(answer)["items"]}


def seed(stack: Stack) -> None:
    codes = countries(stack)
    brands = {
        name: add(stack, "/car-brands", name=name, origin_country_id=codes.get(code or ""))["id"]
        for name, code in BRANDS.items()
    }
    makers = {name: add(stack, "/manufacturers", name=name)["id"] for name in MAKERS}
    tags = [add(stack, "/tags", name=name)["id"] for name in ("JDM", "展示櫃")]
    plain = [
        ("Honda", f"示範車款 {number:02}", None, None, "Tomica", 64, "白", None, None, 1, 0, False) for number in range(1, 21)
    ]
    for number, item in enumerate([*plain, *ITEMS]):
        brand, name, generation, edition, maker, scale, colour, livery, tuner, owned, preordered, wished = item
        made = add(
            stack, "/models", car_brand_id=brands[brand], model_manufacturer_id=makers[maker], model_name=name,
            generation=generation, edition=edition, scale_denominator=scale, color=colour, livery=livery, tuner=tuner,
            is_customized=tuner is not None, vehicle_category="tuned" if tuner else "road", tag_ids=tags if number % 3 == 0 else [],
            collection={"owned_quantity": owned, "preorder_quantity": preordered, "is_wishlist": wished,
                        "notes": "<b>展示櫃</b> & 備註 ｶﾅ" if name == LONG else None},
        )  # fmt: skip
        if item in ITEMS and name not in WITHOUT_PHOTO:
            path = f"/models/{made['id']}/cover?expected_revision={made['revision']}"
            status, answer = raw(stack, "PUT", path, drawing(PAINT[colour or ""]), "image/png")
            assert status == 200, (status, answer)


def browse(stack: Stack, phase: str, url: str) -> bool:
    print(f"== {phase}", flush=True)
    environment = {**os.environ, "DCMS_E2E_URL": url, "DCMS_E2E_PHASE": phase,
                   "DCMS_E2E_EVIDENCE": str(stack.evidence / "frontend")}  # fmt: skip
    command = [NODE, "node_modules/@playwright/test/cli.js", "test", f"e2e/{phase}.spec.ts"]
    return subprocess.run(command, cwd=FRONTEND, env=environment).returncode == 0


def with_development_server(stack: Stack) -> bool:
    environment = {**os.environ, "DCMS_BACKEND_PORT": str(stack.port)}
    server = subprocess.Popen([NODE, "node_modules/vite/bin/vite.js"], cwd=FRONTEND, env=environment,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip
    try:
        for _ in range(60):
            if server.poll() is not None:
                raise RuntimeError("the development server did not start; is port 5173 in use?")
            try:
                urllib.request.urlopen(DEV_URL, timeout=2).close()
                break
            except OSError:
                time.sleep(0.25)
        return browse(stack, "dev", DEV_URL)
    finally:
        server.terminate()
        server.wait(10)


def main() -> int:
    stack = Stack(ROOT / "test-evidence")
    url = f"http://127.0.0.1:{stack.port}"
    print(f"run {stack.run_id}: project {stack.project}, port {stack.port}", flush=True)
    results: dict[str, bool] = {}
    try:
        stack.compose("build", "app")
        stack.compose("up", "-d", "app")
        if not stack.check("TC-ARC-014", check_gate_until_migrated):
            raise RuntimeError("the application is not usable")
        stack.compose("up", "-d", "--wait", "--wait-timeout", "60", "app")
        stack.wait_for(HEALTH, 200)
        results["empty"] = browse(stack, "empty", url)
        seed(stack)
        results["app"] = browse(stack, "app", url)
        results["dev"] = with_development_server(stack)
        for phase in WRITING:  # one after the other: each counts what the others add
            results[phase] = browse(stack, phase, url)
        stack.compose("stop", "db")
        results["outage"] = browse(stack, "outage", url)
    finally:
        stack.remove(restores=False)
    ok = len(results) == 4 + len(WRITING) and all(results.values())
    print(f"{'PASSED' if ok else 'FAILED'} {results} - evidence in {stack.evidence}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
