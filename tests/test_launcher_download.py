"""Exercise package recovery without contacting a release server or changing player data."""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import gzip
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import prepare_game_resources as resources


class LauncherDownloadTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name).resolve()
        self.project = base / "project"
        self.state = base / "state"
        (self.project / "runtime").mkdir(parents=True)
        self.source = self.project / "runtime/resource-base-url.txt"
        self.body = b"fixture package"
        self.package = resources.Package("revival", "tologra-revival-v014.apk", len(self.body),
                                         hashlib.sha256(self.body).hexdigest())
        self.cached = self.state / "data/apks" / self.package.name

    def launch(self, *args):
        argv = ["prepare_game_resources", "--state-root", str(self.state), "--need-revival", "--report-progress", *args]
        self.log = io.StringIO()
        with patch.object(resources, "PROJECT", self.project), patch.object(resources, "PACKAGES", (self.package,)), \
                patch.object(sys, "argv", argv), redirect_stderr(self.log), redirect_stdout(io.StringIO()):
            resources.main()

    def build_parts(self):
        from pack_game_resources import build
        original = self.state.parent / "original.apk"
        original.write_bytes(self.body)
        with redirect_stdout(io.StringIO()):
            build(self.project, {"revival": original}, (self.package,), chunk_size=6)
        return sorted((self.project / "resources/v1").iterdir())

    def test_complete_bundle_needs_no_remote_or_user_input(self):
        self.build_parts()
        with patch.object(resources, "ResourceStream", side_effect=AssertionError("unexpected network")):
            self.launch()
            self.assertIn("GRAVURE_RESOURCE_DONE=revival", self.log.getvalue())
            self.assertEqual(self.cached.read_bytes(), self.body)

    def test_clean_install_uses_public_release_parts(self):
        base = ("https://github.com/Capoeira-do-code/to-love-ru-gravure-chance-online/"
                "releases/download/resources-v1/")
        parts = self.build_parts()
        payloads = {base + part.name: part.read_bytes() for part in parts}
        for part in parts:
            part.unlink()

        def download(opener, request, **kwargs):
            self.assertTrue(any(isinstance(h, resources.GitHubAssetRedirect) for h in opener.handlers))
            return io.BytesIO(payloads[request.full_url])

        with patch.object(resources, "ResourceStream", side_effect=download) as stream:
            self.launch()
            self.assertEqual([call.args[1].full_url for call in stream.call_args_list], list(payloads))
            self.assertEqual(self.cached.read_bytes(), self.body)

    def test_unsafe_index_cannot_redirect_a_part_download(self):
        self.build_parts()
        manifest = self.project / "tools/resource-packs.json"
        data = json.loads(manifest.read_text())
        data[self.package.name]["parts"][0]["file"] = "../outside"
        manifest.write_text(json.dumps(data))
        with patch.object(resources, "ResourceStream", side_effect=AssertionError("unexpected network")):
            with self.assertRaises(SystemExit):
                self.launch()
        self.assertIn("Invalid part entry", self.log.getvalue())
        self.assertFalse(self.cached.exists())

    def test_correct_part_checksums_cannot_bypass_final_digest(self):
        parts = self.build_parts()
        manifest = self.project / "tools/resource-packs.json"
        data = json.loads(manifest.read_text())
        bad = gzip.compress(b"wrong!")
        parts[0].write_bytes(bad)
        data[self.package.name]["parts"][0].update(size=len(bad), sha256=hashlib.sha256(bad).hexdigest())
        manifest.write_text(json.dumps(data))
        with self.assertRaises(SystemExit):
            self.launch()
        self.assertIn("does not match the verified", self.log.getvalue())
        self.assertFalse(self.cached.exists())
        self.assertFalse(list(self.cached.parent.rglob(".apk-*")))

    def test_stop_after_first_member_leaves_original_parts_usable(self):
        parts = self.build_parts()
        stop = self.state.parent / "cancel"
        check = resources.matches

        def cancel(path, expected):
            if path == parts[0]:
                stop.touch()
            return check(path, expected)

        with patch.object(resources, "matches", side_effect=cancel):
            self.launch("--stop-file", str(stop))
        self.assertFalse(self.cached.exists())
        self.assertFalse(list(self.cached.parent.rglob(".apk-*")))
        self.launch()
        self.assertEqual(self.cached.read_bytes(), self.body)

    def test_repair_only_bad_parts_and_resume_after_interruption(self):
        parts = self.build_parts()
        calls = []
        served = {p.name: p.read_bytes() for p in parts}
        parts[0].write_bytes(b"bad")
        parts[2].unlink()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                calls.append(self.path)
                data = served[self.path.split("/")[-1]]
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(bytes(len(data)) if len(calls) == 2 else data)

            def log_message(self, *_):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            url = f"http://127.0.0.1:{server.server_port}/resources/v1/"
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                with self.assertRaises(SystemExit):
                    self.launch("--resource-base-url", url)
                self.assertFalse(self.cached.exists())
                self.assertFalse(list(self.cached.parent.rglob(".apk-*")))
                self.launch("--resource-base-url", url)
                self.assertEqual(self.cached.read_bytes(), self.body)
                self.assertEqual(calls, ["/resources/v1/" + parts[i].name for i in [0, 2, 2]])
                self.assertFalse(list(self.cached.parent.rglob("*.pak.*")))
            finally:
                server.shutdown()
                worker.join(3)

    def test_blank_source_requests_the_missing_package(self):
        self.source.write_text("\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.launch()
        self.assertIn("GRAVURE_RESOURCE_REQUIRED=revival", self.log.getvalue())
        self.assertIn("No download URL", self.log.getvalue())
        self.assertFalse(self.cached.exists())

    def test_missing_package_download_retry_and_reuse(self):
        calls = []
        body = self.body

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                calls.append(self.path)
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(bytes(len(body)) if len(calls) == 1 else body)

            def log_message(self, *_):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            url = f"http://127.0.0.1:{server.server_port}/files"
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                self.source.write_text(url, encoding="utf-8")
                with self.assertRaises(SystemExit):
                    self.launch()
                self.assertIn("GRAVURE_RESOURCE_REQUIRED=revival", self.log.getvalue())
                self.assertFalse(self.cached.exists())
                self.assertFalse(list(self.cached.parent.glob(".apk-*")))
                self.launch("--resource-base-url", url)
                self.assertEqual(self.cached.read_bytes(), body)
                self.assertIn("GRAVURE_RESOURCE_DONE=revival", self.log.getvalue())
                self.launch()
                self.assertEqual(calls, ["/files/" + self.package.name] * 2)
            finally:
                server.shutdown()
                worker.join(3)


if __name__ == "__main__":
    unittest.main()
