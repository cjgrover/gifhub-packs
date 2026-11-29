#!/usr/bin/env python3
"""Check every pack and rebuild index.json.

Each pack folder has a pack.json (the hand-written fields) next to its .gifvaultpack, a cover, and
a source/ folder with the GIFs that went into the pack (also used as the in-app preview strip).
This script fills in itemCount, byteSize, sha256, and the URLs, checks the rules the app enforces,
and writes index.json. Run with --check in CI to fail when index.json is out of date.

    python3 scripts/build_index.py          # rewrite index.json
    python3 scripts/build_index.py --check  # exit 1 if anything is wrong or stale
"""
import hashlib, json, os, re, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from source_rules import source_fields  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = "https://raw.githubusercontent.com/cjgrover/gifhub-packs/main"
MAX_PACK = 50 * 1024 * 1024
MAX_ITEMS = 500
RATINGS = {"everyone", "teen"}
ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")
VERSION = re.compile(r"^\d{1,6}(\.\d{1,6}){0,3}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def fail(msg):
    print("error:", msg)
    return 1


def pack_entry(folder):
    errors = 0
    pid = os.path.basename(folder)
    meta = json.load(open(os.path.join(folder, "pack.json")))
    if meta.get("id") != pid or not ID.match(pid):
        errors += fail(f"{pid}: id must match the folder name and use a-z, 0-9, and dashes")
    for key in ("name", "description", "author", "version", "updated", "rating", "tags"):
        if not meta.get(key):
            errors += fail(f"{pid}: pack.json needs {key}")
    if meta.get("rating") not in RATINGS:
        errors += fail(f"{pid}: rating must be one of {sorted(RATINGS)} (no NSFW packs)")
    if not VERSION.match(str(meta.get("version", ""))):
        errors += fail(f"{pid}: version must look like 1.0 or 1.2.3")
    if not DATE.match(str(meta.get("updated", ""))):
        errors += fail(f"{pid}: updated must be YYYY-MM-DD")
    try:
        credit = source_fields(meta.get("sourceTitle"), meta.get("sourceLinks"))
    except ValueError as e:
        credit = {}
        errors += fail(f"{pid}: {e}")
    pack_path = os.path.join(folder, f"{pid}.gifvaultpack")
    if not os.path.exists(pack_path):
        return None, errors + fail(f"{pid}: missing {pid}.gifvaultpack")
    data = open(pack_path, "rb").read()
    if len(data) > MAX_PACK:
        errors += fail(f"{pid}: pack is over 50 MB")
    try:
        z = zipfile.ZipFile(pack_path)
        manifest = json.loads(z.read("manifest.json"))
        if manifest.get("version") != 1:
            errors += fail(f"{pid}: manifest version must be 1")
        for info in z.infolist():
            if info.compress_type != zipfile.ZIP_STORED:
                errors += fail(f"{pid}: {info.filename} is compressed; packs store files uncompressed")
        names = set(z.namelist())
        for item in manifest["items"]:
            if item["path"] not in names:
                errors += fail(f"{pid}: {item['path']} is missing")
            elif hashlib.sha256(z.read(item["path"])).hexdigest() != item["sha256"]:
                errors += fail(f"{pid}: {item['path']} doesn't match its sha256")
        count = len(manifest["items"])
    except Exception as e:  # noqa: BLE001
        return None, errors + fail(f"{pid}: not a valid pack ({e})")
    if not 0 < count <= MAX_ITEMS:
        errors += fail(f"{pid}: needs 1 to {MAX_ITEMS} items")
    cover = next((c for c in ("cover.gif", "cover.png", "cover.jpg") if os.path.exists(os.path.join(folder, c))), None)
    if not cover:
        errors += fail(f"{pid}: add a cover.gif or cover.png")
    source = os.path.join(folder, "source")
    previews = sorted(f for f in os.listdir(source) if f.lower().endswith((".gif", ".png", ".jpg"))) if os.path.isdir(source) else []
    entry = {
        "id": pid,
        "name": meta["name"],
        "description": meta["description"],
        "author": meta["author"],
        **({"authorURL": meta["authorURL"]} if meta.get("authorURL") else {}),
        "cover": f"{RAW}/packs/{pid}/{cover}",
        **({"previews": [f"{RAW}/packs/{pid}/source/{p}" for p in previews[:8]]} if previews else {}),
        "itemCount": count,
        "byteSize": len(data),
        "tags": sorted({t.lower() for t in meta["tags"]}),
        "rating": meta["rating"],
        "version": str(meta["version"]),
        "updated": meta["updated"],
        "download": f"{RAW}/packs/{pid}/{pid}.gifvaultpack",
        "sha256": hashlib.sha256(data).hexdigest(),
        **({"removed": True} if meta.get("removed") else {}),
        **({"minimumBuild": int(meta["minimumBuild"])} if meta.get("minimumBuild") else {}),
        **credit,
    }
    return entry, errors


def main():
    check = "--check" in sys.argv
    errors, packs = 0, []
    base = os.path.join(ROOT, "packs")
    for pid in sorted(os.listdir(base)):
        folder = os.path.join(base, pid)
        if os.path.isdir(folder):
            entry, e = pack_entry(folder)
            errors += e
            if entry:
                packs.append(entry)
    packs.sort(key=lambda p: (p["updated"], p["id"]), reverse=True)
    index = {"schemaVersion": 1, "updated": max((p["updated"] for p in packs), default=None), "packs": packs}
    text = json.dumps(index, indent=2, ensure_ascii=False) + "\n"
    path = os.path.join(ROOT, "index.json")
    if check:
        current = open(path).read() if os.path.exists(path) else ""
        if current != text:
            errors += fail("index.json is out of date; run python3 scripts/build_index.py and commit it")
    elif errors == 0:
        open(path, "w").write(text)
        print(f"index.json: {len(packs)} packs")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
