#!/usr/bin/env python3
"""Build a .gifvaultpack (GifHub pack format version 1) from a folder of GIFs.

    python3 scripts/make_pack.py packs/<id>/source packs/<id>/<id>.gifvaultpack \
        --tags reactions,text --collection "Pack Name" \
        --source-title "Show or creator" --source-link youtube=https://www.youtube.com/@channel

--source-title and --source-link (platform=url, up to 5) are optional credit stored in the
manifest; see source_rules.py for the rules.

A pack is a zip with no compression ("stored") holding manifest.json first and the media under
media/. Tags come from --tags plus words in each file name. Only standard-library Python.
"""
import argparse, hashlib, json, os, re, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from source_rules import parse_link_arg, source_fields  # noqa: E402

KINDS = {".gif": "gif", ".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".webp": "webp", ".heic": "heic"}
EXT = {"gif": "gif", "png": "png", "jpeg": "jpg", "webp": "webp", "heic": "heic"}
MAX_ITEM = 40 * 1024 * 1024


def build(source, out, tags, collection, credit=None):
    files = sorted(f for f in os.listdir(source) if os.path.splitext(f)[1].lower() in KINDS)
    if not files:
        sys.exit(f"No GIFs or images in {source}")
    items, payloads = [], []
    for index, name in enumerate(files):
        data = open(os.path.join(source, name), "rb").read()
        if len(data) > MAX_ITEM:
            sys.exit(f"{name} is over 40 MB")
        kind = KINDS[os.path.splitext(name)[1].lower()]
        digest = hashlib.sha256(data).hexdigest()
        stem = os.path.splitext(name)[0]
        words = [w for w in re.split(r"[^a-z0-9]+", stem.lower()) if len(w) > 1 and not w.isdigit()]
        item_tags = sorted(set(tags + words))
        path = f"media/{index}-{digest[:12]}.{EXT[kind]}"
        items.append({"filename": name, "mediaKind": kind, "path": path, "sha256": digest, "tags": item_tags})
        payloads.append((path, data))
    manifest = {"items": items, "version": 1, **(credit or {})}
    if collection:
        hashes = [i["sha256"] for i in items]
        manifest["collections"] = [{"cover": hashes[0], "items": hashes, "name": collection}]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as z:
        z.writestr(zipfile.ZipInfo("manifest.json", date_time=(2026, 1, 1, 0, 0, 0)),
                   json.dumps(manifest, indent=2, sort_keys=True))
        for path, data in payloads:
            z.writestr(zipfile.ZipInfo(path, date_time=(2026, 1, 1, 0, 0, 0)), data)
    print(f"{out}: {len(items)} items, {os.path.getsize(out)} bytes")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("out")
    p.add_argument("--tags", default="")
    p.add_argument("--collection", default="")
    p.add_argument("--source-title", default="", help="optional credit: the show, movie or creator")
    p.add_argument("--source-link", action="append", default=[], metavar="PLATFORM=URL",
                   help="optional credit link, up to 5 (youtube, instagram, facebook, tiktok, x, website)")
    a = p.parse_args()
    try:
        credit = source_fields(a.source_title, [parse_link_arg(t) for t in a.source_link])
    except ValueError as e:
        sys.exit(f"Source: {e}")
    build(a.source, a.out, [t.strip().lower() for t in a.tags.split(",") if t.strip()], a.collection.strip(), credit)
