"""Tests for the catalog scripts. Run: python3 -m unittest discover -s scripts -p 'test_*.py'"""
import json, os, subprocess, sys, tempfile, unittest, zipfile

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
    import shutil
    root = os.path.join(d, "repo")
    shutil.copytree(SCRIPTS, os.path.join(root, "scripts"), ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(os.path.join(os.path.dirname(SCRIPTS), "packs", "basic-reactions"), os.path.join(root, "packs", "basic-reactions"))
    return root


class BuildIndexTests(unittest.TestCase):
    def run_index(self, root):
        return subprocess.run([sys.executable, os.path.join(root, "scripts", "build_index.py")], capture_output=True, text=True)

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

            bad = subprocess.run(args[:-2] + ["--source-link", "x=http://x.com/a", "--id", "waves2"], capture_output=True, text=True, cwd=root)
            self.assertNotEqual(bad.returncode, 0)
            self.assertFalse(os.path.exists(os.path.join(root, "packs", "waves2")))


if __name__ == "__main__":
    unittest.main()
