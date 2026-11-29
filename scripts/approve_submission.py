#!/usr/bin/env python3
"""Turn an in-app submission into a pack, or reject it.

Submissions from the app's Submit a Pack form are stored by the GifHub Worker for 30 days and
each one has an issue labelled `submission`. The issue shows the submission id and the command.

    export GIFHUB_MODERATOR_KEY=...        # the Worker's MODERATOR_KEY secret

    # New pack: creates packs/<id>/ (source GIFs, cover.gif, pack.json, the .gifvaultpack)
    python3 scripts/approve_submission.py <submission-id> --id happy-waves

    # Suggestion: adds the GIFs to an existing pack and bumps its version
    python3 scripts/approve_submission.py <submission-id> --into basic-reactions

    # Reject: deletes the upload from the Worker's storage
    python3 scripts/approve_submission.py <submission-id> --reject

Approving runs make_pack.py and build_index.py, then deletes the upload (use --keep to leave it).
Review packs/<id>/, edit pack.json if needed (name, description, author, rating, tags), re-run
build_index.py if you changed anything, commit, and close the issue.

--file lets you work from a pack you downloaded yourself; pass --name, --description and --tags
then, since the details come from the Worker otherwise. Only standard-library Python.
"""
import argparse, datetime, hashlib, io, json, os, re, shutil, subprocess, sys, urllib.error, urllib.request, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from source_rules import parse_link_arg, source_fields  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKER = "https://gifhub-feedback.gifhub.workers.dev"
SUB_ID = re.compile(r"^[a-f0-9]{32}$")
PACK_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")
MAX_ITEM = 40 * 1024 * 1024


def request(method, path, key, worker):
    req = urllib.request.Request(worker + path, method=method, headers={"X-GifHub-Moderator": key, "User-Agent": "gifhub-approve"})
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            return res.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            sys.exit(f"Submission not found (it may have expired after 30 days or already been handled): {path}")
        if e.code == 401:
            sys.exit("The Worker refused the moderator key. Check GIFHUB_MODERATOR_KEY.")
        sys.exit(f"{method} {path} failed with HTTP {e.code}")


def read_gifs(data):
    """The GIFs in a submitted pack, checked the same way the Worker checks them."""
    z = zipfile.ZipFile(io.BytesIO(data))
    manifest = json.loads(z.read("manifest.json"))
    if manifest.get("version") != 1:
        sys.exit("Manifest version must be 1")
    gifs = []
    for item in manifest["items"]:
        blob = z.read(item["path"])
        if hashlib.sha256(blob).hexdigest() != item["sha256"]:
            sys.exit(f"{item['path']} doesn't match its sha256")
        if blob[:6] not in (b"GIF87a", b"GIF89a"):
            sys.exit(f"{item['path']} is not a GIF")
        if len(blob) > MAX_ITEM:
            sys.exit(f"{item['path']} is over 40 MB")
        gifs.append((item.get("filename") or "gif.gif", blob, item["sha256"]))
    if not gifs:
        sys.exit("The submission has no GIFs")
    return gifs


def safe_name(filename, taken):
    stem = os.path.splitext(os.path.basename(filename))[0].lower()
    stem = re.sub(r"[^a-z0-9]+", "-", stem).strip("-")[:40] or "gif"
    name, n = f"{stem}.gif", 2
    while name in taken:
        name, n = f"{stem}-{n}.gif", n + 1
    taken.add(name)
    return name


def existing_hashes(source):
    out = set()
    if os.path.isdir(source):
        for f in os.listdir(source):
            out.add(hashlib.sha256(open(os.path.join(source, f), "rb").read()).hexdigest())
    return out


def bump(version):
    parts = str(version).split(".")
    while len(parts) < 2:
        parts.append("0")
    parts[1] = str(int(parts[1]) + 1)
    return ".".join(parts[:2] + parts[2:])


def run(*args):
    subprocess.run([sys.executable, *args], cwd=ROOT, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("submission")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--id", help="new pack id (a-z, 0-9, dashes)")
    mode.add_argument("--into", help="existing pack id to add the GIFs to")
    mode.add_argument("--reject", action="store_true", help="delete the submission")
    p.add_argument("--file", help="use this downloaded .gifvaultpack instead of fetching it")
    p.add_argument("--name")
    p.add_argument("--description")
    p.add_argument("--tags", help="comma-separated pack tags")
    p.add_argument("--author", help="credit line (default: the submitter's, or 'GifHub community')")
    p.add_argument("--rating", default="everyone", choices=["everyone", "teen"])
    p.add_argument("--source-title", help="credit: the show, movie or creator (default: the submitter's)")
    p.add_argument("--source-link", action="append", metavar="PLATFORM=URL",
                   help="credit link, repeatable, up to 5 (default: the submitter's links)")
    p.add_argument("--no-source", action="store_true", help="leave out the submitter's source")
    p.add_argument("--keep", action="store_true", help="don't delete the upload after approving")
    p.add_argument("--worker", default=os.environ.get("GIFHUB_WORKER_URL", WORKER))
    a = p.parse_args()

    if not SUB_ID.match(a.submission):
        sys.exit("The submission id is the 32-character id from the issue")
    key = os.environ.get("GIFHUB_MODERATOR_KEY", "")
    needs_worker = a.reject or not a.file or not a.keep
    if needs_worker and not key:
        sys.exit("Set GIFHUB_MODERATOR_KEY (the Worker's MODERATOR_KEY secret)")
    base = f"/v1/packs/submissions/{a.submission}"

    if a.reject:
        request("DELETE", base, key, a.worker)
        print(f"Deleted submission {a.submission}. Close its issue with a short note on why.")
        return

    info = {}
    if not a.file:
        info = json.loads(request("GET", base, key, a.worker))["submission"]
        data = request("GET", base + "/pack", key, a.worker)
    else:
        data = open(a.file, "rb").read()
    gifs = read_gifs(data)
    today = datetime.date.today().isoformat()

    # Source credit: flags win, then whatever the submitter gave (re-checked here; the Worker
    # already checked it). Links are only ever https on the platform they name.
    try:
        if a.no_source:
            credit = {}
        else:
            title = a.source_title if a.source_title is not None else info.get("sourceTitle")
            links = [parse_link_arg(t) for t in a.source_link] if a.source_link else info.get("sourceLinks")
            credit = source_fields(title, links)
    except ValueError as e:
        sys.exit(f"Source: {e}. Fix it with --source-title / --source-link, or pass --no-source.")
    if credit:
        print("Source:", credit.get("sourceTitle", "(no title)"))
        for link in credit.get("sourceLinks", []):
            print(f"  {link['platform']}: {link['url']}")

    if a.id:
        pid = a.id
        if not PACK_ID.match(pid):
            sys.exit("Pack ids use a-z, 0-9, and dashes, 2 to 64 characters")
        folder = os.path.join(ROOT, "packs", pid)
        if os.path.exists(folder):
            sys.exit(f"packs/{pid} already exists. Pick another id, or use --into {pid}")
        name = a.name or info.get("name")
        description = a.description or info.get("description")
        tags = [t.strip().lower() for t in (a.tags.split(",") if a.tags else info.get("tags") or []) if t.strip()]
        if not name or not description:
            sys.exit("Pass --name and --description (the Worker had none for this submission)")
        if not tags:
            tags = ["community"]
        source = os.path.join(folder, "source")
        os.makedirs(source)
        taken = set()
        for filename, blob, _ in gifs:
            open(os.path.join(source, safe_name(filename, taken)), "wb").write(blob)
        open(os.path.join(folder, "cover.gif"), "wb").write(gifs[0][1])
        meta = {
            "id": pid,
            "name": name,
            "description": description,
            "author": a.author or info.get("author") or "GifHub community",
            "tags": tags,
            "rating": a.rating,
            "version": "1.0",
            "updated": today,
            "submission": a.submission,
            "license": "CC0-1.0",
            **credit,
        }
        added = len(gifs)
    else:
        pid = a.into
        folder = os.path.join(ROOT, "packs", pid)
        meta_path = os.path.join(folder, "pack.json")
        if not os.path.exists(meta_path):
            sys.exit(f"packs/{pid} doesn't exist")
        meta = json.load(open(meta_path))
        source = os.path.join(folder, "source")
        os.makedirs(source, exist_ok=True)
        have = existing_hashes(source)
        taken = set(os.listdir(source))
        added = 0
        for filename, blob, digest in gifs:
            if digest in have:
                continue
            open(os.path.join(source, safe_name(filename, taken)), "wb").write(blob)
            have.add(digest)
            added += 1
        if added == 0:
            sys.exit(f"Every GIF in this submission is already in {pid}. Reject it instead.")
        meta["version"] = bump(meta.get("version", "1.0"))
        meta["updated"] = today
        if credit and (a.source_title is not None or a.source_link):
            meta.pop("sourceTitle", None)
            meta.pop("sourceLinks", None)
            meta.update(credit)
        elif credit and not (meta.get("sourceTitle") or meta.get("sourceLinks")):
            meta.update(credit)
        elif credit:
            print(f"packs/{pid} already has a source, so the submitter's was left out. Pass --source-title/--source-link to replace it.")

    with open(os.path.join(folder, "pack.json"), "w") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
        f.write("\n")
    pack_args = ["--tags", ",".join(meta["tags"]), "--collection", meta["name"]]
    if meta.get("sourceTitle"):
        pack_args += ["--source-title", meta["sourceTitle"]]
    for link in meta.get("sourceLinks", []):
        pack_args += ["--source-link", f"{link['platform']}={link['url']}"]
    run("scripts/make_pack.py", f"packs/{pid}/source", f"packs/{pid}/{pid}.gifvaultpack", *pack_args)
    try:
        run("scripts/build_index.py")
    except subprocess.CalledProcessError:
        sys.exit(f"build_index.py found a problem. Fix packs/{pid}/ and run it again. The upload was kept.")

    if not a.keep:
        request("DELETE", base, key, a.worker)
        print(f"Deleted the upload for {a.submission}.")
    verb = "Created" if a.id else f"Added {added} GIFs to"
    print(f"{verb} packs/{pid} (version {meta['version']}). Review it, then:")
    print(f"  git add packs/{pid} index.json && git commit -m \"{'Add' if a.id else 'Update'} {pid} from submission {a.submission[:8]}\"")
    print("  and close the submission issue with a link to the commit.")


if __name__ == "__main__":
    main()
