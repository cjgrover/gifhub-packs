#!/usr/bin/env python3
"""Check every pack and rebuild index.json and per-pack items.json.

Each pack folder has a pack.json (the hand-written fields), a cover, and a source/
folder with the GIFs in the pack (also used as the in-app preview strip). A
`.gifvaultpack` zip is optional: existing packs keep theirs so older GifHub builds
can still install them, while every pack also gets an items.json so newer apps can
download GIFs one at a time. Packs without a zip are listed with itemsUrl only.

This script fills in itemCount, byteSize, checksums, and the URLs, checks the rules
the app enforces, and writes index.json plus packs/<id>/items.json.

    python3 scripts/build_index.py          # rewrite index.json and items.json
    python3 scripts/build_index.py --check  # exit 1 if anything is wrong or stale
"""
import hashlib, json, os, re, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from source_rules import source_fields  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = "https://raw.githubusercontent.com/cjgrover/gifhub-packs/main"
MAX_PACK = 50 * 1024 * 1024
MAX_ITEM = 20 * 1024 * 1024
MAX_ITEMS = 200
RATINGS = {"everyone", "teen"}
ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")
VERSION = re.compile(r"^\d{1,6}(\.\d{1,6}){0,3}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KIND = {
    ".gif": "gif",
    ".png": "png",
    ".jpg": "jpeg",
    ".jpeg": "jpeg",
    ".heic": "heic",
    ".webp": "webp",
    ".m4a": "audio",
    ".mp3": "audio",
    ".wav": "audio",
    ".caf": "audio",
    ".aiff": "audio",
    ".aif": "audio",
    ".aac": "audio",
}

# User-facing type groups written to index.json as mediaCounts.
MEDIA_GROUP = {
    "gif": "gif",
    "png": "image",
    "jpeg": "image",
    "heic": "image",
    "webp": "image",
    "audio": "audio",
}


def fail(msg):
    print("error:", msg)
    return 1


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_names(folder):
    source = os.path.join(folder, "source")
    if not os.path.isdir(source):
        return []
    return sorted(name for name in os.listdir(source) if os.path.splitext(name)[1].lower() in KIND)


def zip_by_hash(pack_path):
    """sha256 -> zip item metadata, or {} if the pack cannot be read."""
    out = {}
    try:
        with zipfile.ZipFile(pack_path) as zipped:
            manifest = json.loads(zipped.read("manifest.json"))
            for item in manifest.get("items") or []:
                sha = str(item.get("sha256") or "").lower()
                if sha:
                    out[sha] = item
    except Exception:  # noqa: BLE001
        return {}
    return out


def title_from_name(name):
    stem = os.path.splitext(name)[0].replace("-", " ").replace("_", " ").strip()
    return stem or name


def items_document(pid, names, folder, zip_meta):
    """Build the items.json object and any per-file errors."""
    errors = 0
    items = []
    source = os.path.join(folder, "source")
    for name in names:
        path = os.path.join(source, name)
        size = os.path.getsize(path)
        if size > MAX_ITEM:
            errors += fail(f"{pid}: {name} is over 20 MB")
        if size <= 0:
            errors += fail(f"{pid}: {name} is empty")
        sha = sha256_file(path)
        ext = os.path.splitext(name)[1].lower()
        kind = KIND[ext]
        meta = zip_meta.get(sha) or {}
        original = meta.get("filename") or name
        tags = meta.get("tags") if isinstance(meta.get("tags"), list) else []
        if meta.get("mediaKind") in {"gif", "png", "jpeg", "heic", "webp", "audio"}:
            kind = meta["mediaKind"]
        entry = {
            "filename": name,
            "url": f"{RAW}/packs/{pid}/source/{name}",
            "sha256": sha,
            "bytes": size,
            "title": title_from_name(original),
            "kind": kind,
        }
        clean_tags = sorted({str(tag).lower() for tag in tags if str(tag).strip()})
        if clean_tags:
            entry["tags"] = clean_tags
        items.append(entry)
    doc = {"schemaVersion": 1, "id": pid, "items": items}
    return doc, errors


def validate_zip(pid, pack_path):
    """Returns (byte_size, sha256, item_count, errors). size is None on a fatal zip error."""
    errors = 0
    data = open(pack_path, "rb").read()
    if len(data) > MAX_PACK:
        errors += fail(f"{pid}: pack is over 50 MB")
    try:
        zipped = zipfile.ZipFile(pack_path)
        manifest = json.loads(zipped.read("manifest.json"))
        if manifest.get("version") != 1:
            errors += fail(f"{pid}: manifest version must be 1")
        for info in zipped.infolist():
            if info.compress_type != zipfile.ZIP_STORED:
                errors += fail(f"{pid}: {info.filename} is compressed; packs store files uncompressed")
        names = set(zipped.namelist())
        for item in manifest["items"]:
            if item["path"] not in names:
                errors += fail(f"{pid}: {item['path']} is missing")
            elif hashlib.sha256(zipped.read(item["path"])).hexdigest() != item["sha256"]:
                errors += fail(f"{pid}: {item['path']} does not match its sha256")
        count = len(manifest["items"])
    except Exception as exc:  # noqa: BLE001
        return None, None, 0, errors + fail(f"{pid}: not a valid pack ({exc})")
    if not 0 < count <= MAX_ITEMS:
        errors += fail(f"{pid}: needs 1 to {MAX_ITEMS} items")
    return (len(data), hashlib.sha256(data).hexdigest(), count, errors)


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
    except ValueError as exc:
        credit = {}
        errors += fail(f"{pid}: {exc}")

    names = source_names(folder)
    if not names:
        return None, None, errors + fail(f"{pid}: add GIFs in source/")

    pack_path = os.path.join(folder, f"{pid}.gifvaultpack")
    has_zip = os.path.exists(pack_path)
    zip_meta = zip_by_hash(pack_path) if has_zip else {}
    zip_info = None
    if has_zip:
        zip_info = validate_zip(pid, pack_path)
        if zip_info[0] is None:
            return None, None, errors + zip_info[3]
        errors += zip_info[3]

    items_doc, item_errors = items_document(pid, names, folder, zip_meta)
    errors += item_errors
    count = len(items_doc["items"])
    if not 0 < count <= MAX_ITEMS:
        errors += fail(f"{pid}: needs 1 to {MAX_ITEMS} items in source/")

    cover = next((c for c in ("cover.gif", "cover.png", "cover.jpg") if os.path.exists(os.path.join(folder, c))), None)
    if not cover:
        errors += fail(f"{pid}: add a cover.gif or cover.png")
        return None, None, errors

    items_text = json.dumps(items_doc, indent=2, ensure_ascii=False) + "\n"
    items_sha = hashlib.sha256(items_text.encode("utf-8")).hexdigest()
    items_bytes = sum(item["bytes"] for item in items_doc["items"])

    entry = {
        "id": pid,
        "name": meta["name"],
        "description": meta["description"],
        "author": meta["author"],
        **({"authorURL": meta["authorURL"]} if meta.get("authorURL") else {}),
        "cover": f"{RAW}/packs/{pid}/{cover}",
        **({"previews": [f"{RAW}/packs/{pid}/source/{name}" for name in names if KIND[os.path.splitext(name)[1].lower()] != "audio"][:8]} if names else {}),
        "itemCount": count,
        "byteSize": zip_info[0] if zip_info else items_bytes,
        "tags": sorted({t.lower() for t in meta["tags"]}),
        "rating": meta["rating"],
        "version": str(meta["version"]),
        "updated": meta["updated"],
        **({"download": f"{RAW}/packs/{pid}/{pid}.gifvaultpack", "sha256": zip_info[1]} if zip_info else {}),
        "itemsUrl": f"{RAW}/packs/{pid}/items.json",
        "itemsSha256": items_sha,
        **({"removed": True} if meta.get("removed") else {}),
        **({"minimumBuild": int(meta["minimumBuild"])} if meta.get("minimumBuild") else {}),
        **credit,
    }
    groups = {}
    for item in items_doc["items"]:
        group = MEDIA_GROUP.get(item.get("kind"), "gif")
        groups[group] = groups.get(group, 0) + 1
    order = ["gif", "image", "audio"]
    entry["mediaCounts"] = {key: groups[key] for key in order if key in groups}
    entry["mediaKinds"] = [key for key in order if key in groups]
    return entry, items_text, errors


def main():
    check = "--check" in sys.argv
    errors, packs, planned = 0, [], {}
    base = os.path.join(ROOT, "packs")
    for pid in sorted(os.listdir(base)):
        folder = os.path.join(base, pid)
        if os.path.isdir(folder):
            entry, items_text, err = pack_entry(folder)
            errors += err
            if entry and items_text is not None:
                packs.append(entry)
                planned[pid] = items_text
    packs.sort(key=lambda p: (p["updated"], p["id"]), reverse=True)
    index = {"schemaVersion": 1, "updated": max((p["updated"] for p in packs), default=None), "packs": packs}
    text = json.dumps(index, indent=2, ensure_ascii=False) + "\n"
    path = os.path.join(ROOT, "index.json")
    if check:
        current = open(path).read() if os.path.exists(path) else ""
        if current != text:
            errors += fail("index.json is out of date; run python3 scripts/build_index.py and commit it")
        for pid, items_text in planned.items():
            items_path = os.path.join(ROOT, "packs", pid, "items.json")
            current_items = open(items_path).read() if os.path.exists(items_path) else ""
            if current_items != items_text:
                errors += fail(f"packs/{pid}/items.json is out of date; run python3 scripts/build_index.py and commit it")
    elif errors == 0:
        open(path, "w").write(text)
        for pid, items_text in planned.items():
            open(os.path.join(ROOT, "packs", pid, "items.json"), "w").write(items_text)
        print(f"index.json: {len(packs)} packs")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
