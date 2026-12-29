"""Build the app's catalog from published game files and covers."""

import base64
import hashlib
import html
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
IMAGES = (".jpg", ".jpeg", ".png", ".webp")
GAME_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")
TITLE = re.compile(r"<title\b[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)


def find_cover(base):
    return next((base.with_suffix(ext) for ext in IMAGES if base.with_suffix(ext).is_file()), None)


def describe(game_id, entry, cover, files):
    content = entry.read_text(encoding="utf-8-sig")
    title_match = TITLE.search(content)
    title = html.unescape(title_match[1]).split(" | ")[0].strip() if title_match else game_id
    resources = {}
    for file in sorted(files):
        data = file.read_bytes()
        resources[file.relative_to(ROOT).as_posix()] = {
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
    return {
        "id": game_id,
        "title": title or game_id,
        "entry": entry.relative_to(ROOT).as_posix(),
        "cover": base64.b64encode(cover.read_bytes()).decode("ascii"),
        "files": resources,
    }


def build_catalog():
    games = {}
    for entry in sorted(ROOT.glob("*.html")):
        game_id = entry.stem
        if not GAME_ID.fullmatch(game_id):
            continue
        cover = find_cover(ROOT / ("penguin" if game_id == "resturan" else game_id))
        if cover is not None:
            games[game_id] = describe(game_id, entry, cover, [entry])

    for entry in sorted(ROOT.glob("games/*/index.html")):
        game_id = entry.parent.name
        if not GAME_ID.fullmatch(game_id):
            continue
        cover = find_cover(entry.parent / "cover")
        if cover is not None:
            files = [file for file in entry.parent.rglob("*") if file.is_file() and file != cover]
            games[game_id] = describe(game_id, entry, cover, files)

    catalog = {"version": 1, "games": list(games.values())}
    (ROOT / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    build_catalog()
