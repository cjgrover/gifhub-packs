"""Tests for the catalog scripts. Run: python3 -m unittest discover -s scripts -p 'test_*.py'"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, unittest, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import source_rules as sr  # noqa: E402

SCRIPTS = os.path.dirname(os.path.abspath(__file__))


def read_json(path):
    with open(path) as f:
        return json.load(f)


def write_json(path, value):
    with open(path, "w") as f:
        json.dump(value, f)


def write_bytes(path, data):
    with open(path, "wb") as f:
        f.write(data)


def manifest_of(path):
    with zipfile.ZipFile(path) as z:
        return json.loads(z.read("manifest.json"))


class SourceRulesTests(unittest.TestCase):
    def test_valid_links(self):
        for platform, url in [
            ("youtube", "https://www.youtube.com/@BlueyOfficialChannel"),
            ("youtube", "https://youtu.be/abc?t=4"),
            ("instagram", "https://instagram.com/bluey"),
            ("facebook", "https://fb.watch/xyz/"),
            ("tiktok", "https://www.tiktok.com/@bluey"),
            ("x", "https://twitter.com/bluey"),
            ("website", "https://bluey.tv/"),
        ]:
            self.assertEqual(sr.clean_link({"platform": platform, "url": url}), {"platform": platform, "url": url})
        self.assertEqual(sr.clean_link({"platform": "YouTube", "url": " https://youtube.com/a "})["platform"], "youtube")

    def test_rejects(self):
        bad = [
            {"platform": "x", "url": "http://x.com/bluey"},
            {"platform": "website", "url": "javascript:alert(1)"},
            {"platform": "instagram", "url": "https://evil.example/instagram.com"},
            {"platform": "youtube", "url": "https://notyoutube.com/a"},
            {"platform": "myspace", "url": "https://myspace.com/a"},
            {"platform": "website", "url": "https://user:pw@site.example/"},
            {"platform": "website", "url": "https://site.example:8443/"},
            {"platform": "website", "url": "https://127.0.0.1/"},
            {"platform": "website", "url": "https://site.example/a b"},
            {"platform": "website", "url": "https://site.example/" + "a" * 300},
            {"platform": "website"},
            "https://x.com",
        ]
        for link in bad:
            with self.assertRaises(ValueError, msg=link):
                sr.clean_link(link)

    def test_source(self):
        self.assertEqual(sr.clean_source(None, None), ("", []))
        title, links = sr.clean_source("  Bluey \n (TV) ", [{"platform": "website", "url": "https://bluey.tv/"}] * 2)
        self.assertEqual(title, "Bluey (TV)")
        self.assertEqual(len(links), 1)
        with self.assertRaises(ValueError):
            sr.clean_source("x" * 81, None)
        with self.assertRaises(ValueError):
            sr.clean_source("", [{"platform": "website", "url": f"https://s{i}.example/"} for i in range(6)])
        with self.assertRaises(ValueError):
            sr.clean_source("", "https://x.com")
        self.assertEqual(sr.source_fields("", []), {})
        self.assertEqual(sr.source_fields("Bluey", None), {"sourceTitle": "Bluey"})
        self.assertEqual(sr.parse_link_arg("x=https://x.com/a"), {"platform": "x", "url": "https://x.com/a"})
        with self.assertRaises(ValueError):
            sr.parse_link_arg("https://x.com/a")


class MakePackTests(unittest.TestCase):
    def test_source_goes_into_the_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "src")
            os.makedirs(src)
            write_bytes(os.path.join(src, "wave.gif"), b"GIF89a\x01\x00\x01\x00\x00\x00\x00;")
            out = os.path.join(d, "p.gifvaultpack")
            subprocess.run([sys.executable, os.path.join(SCRIPTS, "make_pack.py"), src, out, "--tags", "hi",
                            "--source-title", "Bluey", "--source-link", "youtube=https://www.youtube.com/@BlueyOfficialChannel"],
                           check=True, capture_output=True)
            manifest = manifest_of(out)
            self.assertEqual(manifest["sourceTitle"], "Bluey")
            self.assertEqual(manifest["sourceLinks"], [{"platform": "youtube", "url": "https://www.youtube.com/@BlueyOfficialChannel"}])
            subprocess.run([sys.executable, os.path.join(SCRIPTS, "make_pack.py"), src, out], check=True, capture_output=True)
            self.assertNotIn("sourceTitle", manifest_of(out))
            bad = subprocess.run([sys.executable, os.path.join(SCRIPTS, "make_pack.py"), src, out, "--source-link", "x=http://x.com/a"],
                                 capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)


def scratch_repo(d):
    """A copy of the scripts and the basic-reactions pack, so the tests don't touch the real repo."""
    root = os.path.join(d, "repo")
    shutil.copytree(SCRIPTS, os.path.join(root, "scripts"), ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(os.path.join(os.path.dirname(SCRIPTS), "packs", "basic-reactions"), os.path.join(root, "packs", "basic-reactions"))
    return root


def tiny_gif_pack(root, pid, names=("wave.gif",), with_zip=True, oversized=False):
    """A small pack under packs/<pid>, optionally without a zip."""
    folder = os.path.join(root, "packs", pid)
    src = os.path.join(folder, "source")
    os.makedirs(src, exist_ok=True)
    write_json(os.path.join(folder, "pack.json"), {
        "id": pid,
        "name": pid.replace("-", " ").title(),
        "description": "A test pack",
        "author": "Tests",
        "version": "1.0",
        "updated": "2026-11-30",
        "rating": "everyone",
        "tags": ["test"],
    })
    write_bytes(os.path.join(folder, "cover.gif"), b"GIF89a\x01\x00\x01\x00\x00\x00\x00;")
    for name in names:
        data = (b"GIF89a" + (b"\x00" * (20 * 1024 * 1024 + 1))) if oversized else b"GIF89a\x01\x00\x01\x00\x00\x00\x00;"
        write_bytes(os.path.join(src, name), data)
    if with_zip:
        subprocess.run(
            [sys.executable, os.path.join(root, "scripts", "make_pack.py"), src, os.path.join(folder, f"{pid}.gifvaultpack"), "--tags", "test"],
            check=True, capture_output=True,
        )
    return folder


class BuildIndexTests(unittest.TestCase):
    def run_index(self, root, *args):
        return subprocess.run([sys.executable, os.path.join(root, "scripts", "build_index.py"), *args], capture_output=True, text=True)

    def test_source_is_checked_and_copied(self):
        with tempfile.TemporaryDirectory() as d:
            root = scratch_repo(d)
            meta_path = os.path.join(root, "packs", "basic-reactions", "pack.json")
            meta = read_json(meta_path)
            self.assertEqual(self.run_index(root).returncode, 0)
            entry = read_json(os.path.join(root, "index.json"))["packs"][0]
            self.assertNotIn("sourceTitle", entry)
            self.assertNotIn("sourceLinks", entry)

            meta.update({"sourceTitle": " GifHub  Originals ", "sourceLinks": [{"platform": "website", "url": "https://github.com/cjgrover"}]})
            write_json(meta_path, meta)
            self.assertEqual(self.run_index(root).returncode, 0)
            entry = read_json(os.path.join(root, "index.json"))["packs"][0]
            self.assertEqual(entry["sourceTitle"], "GifHub Originals")
            self.assertEqual(entry["sourceLinks"], [{"platform": "website", "url": "https://github.com/cjgrover"}])

            meta["sourceLinks"] = [{"platform": "instagram", "url": "http://instagram.com/a"}]
            write_json(meta_path, meta)
            bad = self.run_index(root)
            self.assertEqual(bad.returncode, 1)
            self.assertIn("https://", bad.stdout)

    def test_zip_pack_also_gets_items_json(self):
        with tempfile.TemporaryDirectory() as d:
            root = scratch_repo(d)
            res = self.run_index(root)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            entry = read_json(os.path.join(root, "index.json"))["packs"][0]
            self.assertIn("download", entry)
            self.assertTrue(entry["download"].endswith(".gifvaultpack"))
            self.assertIn("sha256", entry)
            self.assertTrue(entry["itemsUrl"].endswith("/packs/basic-reactions/items.json"))
            self.assertEqual(len(entry["itemsSha256"]), 64)
            items_path = os.path.join(root, "packs", "basic-reactions", "items.json")
            items_doc = read_json(items_path)
            self.assertEqual(items_doc["schemaVersion"], 1)
            self.assertEqual(items_doc["id"], "basic-reactions")
            self.assertEqual(len(items_doc["items"]), entry["itemCount"])
            with open(items_path, "rb") as handle:
                raw = handle.read()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), entry["itemsSha256"])
            first = items_doc["items"][0]
            for key in ("filename", "url", "sha256", "bytes", "title", "kind"):
                self.assertIn(key, first)
            self.assertTrue(first["url"].endswith("/packs/basic-reactions/source/" + first["filename"]))
            # Older builds still get the zip size, not the unpacked total.
            zip_size = os.path.getsize(os.path.join(root, "packs", "basic-reactions", "basic-reactions.gifvaultpack"))
            self.assertEqual(entry["byteSize"], zip_size)

    def test_pack_without_a_zip_is_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            root = scratch_repo(d)
            tiny_gif_pack(root, "zip-free", names=("hello.gif", "bye.gif"), with_zip=False)
            res = self.run_index(root)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            entry = next(p for p in read_json(os.path.join(root, "index.json"))["packs"] if p["id"] == "zip-free")
            self.assertNotIn("download", entry)
            self.assertNotIn("sha256", entry)
            self.assertTrue(entry["itemsUrl"].endswith("/packs/zip-free/items.json"))
            items = read_json(os.path.join(root, "packs", "zip-free", "items.json"))["items"]
            self.assertEqual(len(items), 2)
            self.assertEqual(entry["itemCount"], 2)
            self.assertEqual(entry["byteSize"], sum(i["bytes"] for i in items))

    def test_oversized_item_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = scratch_repo(d)
            tiny_gif_pack(root, "too-big", names=("huge.gif",), with_zip=False, oversized=True)
            bad = self.run_index(root)
            self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
            self.assertIn("20 MB", bad.stdout)

    def test_mixed_pack_records_kinds_and_media_counts(self):
        with tempfile.TemporaryDirectory() as d:
            root = scratch_repo(d)
            folder = tiny_gif_pack(root, "mixed-media", names=("wave.gif",), with_zip=False)
            src = os.path.join(folder, "source")
            write_bytes(os.path.join(src, "still.png"), b"\x89PNG\r\n\x1a\n")
            write_bytes(os.path.join(src, "cheer.wav"), b"RIFF\x00\x00\x00\x00WAVEfmt ")
            res = self.run_index(root)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            entry = next(p for p in read_json(os.path.join(root, "index.json"))["packs"] if p["id"] == "mixed-media")
            self.assertEqual(entry["itemCount"], 3)
            self.assertEqual(entry["mediaCounts"], {"gif": 1, "image": 1, "audio": 1})
            self.assertEqual(entry["mediaKinds"], ["gif", "image", "audio"])
            # Previews skip audio.
            self.assertTrue(all(not u.endswith(".wav") for u in entry.get("previews") or []))
            items = {i["filename"]: i for i in read_json(os.path.join(folder, "items.json"))["items"]}
            self.assertEqual(items["wave.gif"]["kind"], "gif")
            self.assertEqual(items["still.png"]["kind"], "png")
            self.assertEqual(items["cheer.wav"]["kind"], "audio")

    def test_gif_only_pack_still_has_media_counts(self):
        with tempfile.TemporaryDirectory() as d:
            root = scratch_repo(d)
            res = self.run_index(root)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            entry = read_json(os.path.join(root, "index.json"))["packs"][0]
            self.assertIn("mediaCounts", entry)
            self.assertEqual(set(entry["mediaCounts"]), {"gif"})
            self.assertEqual(entry["mediaKinds"], ["gif"])

    def test_check_fails_when_items_json_is_stale(self):
        with tempfile.TemporaryDirectory() as d:
            root = scratch_repo(d)
            self.assertEqual(self.run_index(root).returncode, 0)
            self.assertEqual(self.run_index(root, "--check").returncode, 0)
            items_path = os.path.join(root, "packs", "basic-reactions", "items.json")
            write_bytes(items_path, b"{}\n")
            stale = self.run_index(root, "--check")
            self.assertEqual(stale.returncode, 1)
            self.assertIn("items.json is out of date", stale.stdout)


class ApproveSubmissionTests(unittest.TestCase):
    def test_new_pack_from_a_file_keeps_the_source(self):
        with tempfile.TemporaryDirectory() as d:
            root = scratch_repo(d)
            src = os.path.join(d, "gifs")
            os.makedirs(src)
            write_bytes(os.path.join(src, "wave.gif"), b"GIF89a\x01\x00\x01\x00\x00\x00\x00;")
            upload = os.path.join(d, "upload.gifvaultpack")
            subprocess.run([sys.executable, os.path.join(SCRIPTS, "make_pack.py"), src, upload], check=True, capture_output=True)
            args = [sys.executable, os.path.join(root, "scripts", "approve_submission.py"), "a" * 32, "--id", "waves",
                    "--file", upload, "--keep", "--name", "Waves", "--description", "Hello", "--tags", "wave",
                    "--source-title", "Wave Show", "--source-link", "youtube=https://www.youtube.com/@waves"]
            res = subprocess.run(args, capture_output=True, text=True, cwd=root)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            meta = read_json(os.path.join(root, "packs", "waves", "pack.json"))
            self.assertEqual(meta["sourceTitle"], "Wave Show")
            self.assertEqual(meta["sourceLinks"], [{"platform": "youtube", "url": "https://www.youtube.com/@waves"}])
            index = read_json(os.path.join(root, "index.json"))
            entry = next(p for p in index["packs"] if p["id"] == "waves")
            self.assertEqual(entry["sourceTitle"], "Wave Show")
            manifest = manifest_of(os.path.join(root, "packs", "waves", "waves.gifvaultpack"))
            self.assertEqual(manifest["sourceTitle"], "Wave Show")
            self.assertTrue(entry["itemsUrl"].endswith("/packs/waves/items.json"))
            self.assertTrue(os.path.exists(os.path.join(root, "packs", "waves", "items.json")))

            bad = subprocess.run(args[:-2] + ["--source-link", "x=http://x.com/a", "--id", "waves2"], capture_output=True, text=True, cwd=root)
            self.assertNotEqual(bad.returncode, 0)
            self.assertFalse(os.path.exists(os.path.join(root, "packs", "waves2")))


if __name__ == "__main__":
    unittest.main()
