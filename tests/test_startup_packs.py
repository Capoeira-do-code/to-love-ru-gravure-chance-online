"""Small offline fixtures for the Windows game's optional first-run packs."""

import gzip
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import pack_startup
import prepare_game_resources as game
import startup_packs as startup
from resource_download import TransferCancelled


def sha(data):
    return hashlib.sha256(data).hexdigest()


class StartupTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        base = Path(work.name).resolve()
        self.state = base / "state"
        self.state.mkdir()
        self.project = base / "client"
        self.project.mkdir()
        self.index = self.project / "startup-packs.json"
        self.enterContext(patch.object(startup, "INDEX", self.index))
        for module in (game, startup):
            self.enterContext(patch.object(module, "PROJECT", self.project))
        self.files = {"en/v80/catalog.json": b"catalog", "stock/built_in/title.lzs": b"title"}
        self.paths = [self.state / "localization" / name for name in self.files]
        self.parts = {}
        for n, data in enumerate(self.files.values(), 1):
            self.parts[f"tlr-104-english.pak.{n:03}"] = gzip.compress(data)
        whole = b"".join(self.files.values())
        self.entry = dict(size=len(whole), sha256=sha(whole), parts=[
            dict(file=name, size=len(data), sha256=sha(data)) for name, data in self.parts.items()
        ])
        self.metadata = {"localization": {name: [len(data), sha(data)] for name, data in self.files.items()},
                         "tlr-104-english.bin": self.entry}
        self.save()
        self.requested = []
        self.enterContext(patch.object(game, "ResourceStream", self.fetch))

    def save(self):
        self.index.write_text(json.dumps(self.metadata), encoding="utf-8")

    def fetch(self, opener, request, **kwargs):
        self.assertIn(startup.RELEASE, request.full_url)
        self.assertTrue(any(isinstance(h, game.GitHubAssetRedirect) for h in opener.handlers))
        name = request.full_url.split("/")[-1]
        self.requested.append(name)
        return io.BytesIO(self.parts[name])

    def test_release_and_repeat_install(self):
        self.assertEqual(startup.RELEASE, game.GITHUB_PACKS.replace("resources-v1", "v1.0.4"))
        self.assertTrue(startup.install(self.state, "english"))
        self.assertTrue(startup.install(self.state, "english"))
        self.assertEqual(self.requested, list(self.parts))
        self.assertEqual([p.read_bytes() for p in self.paths], list(self.files.values()))
        self.assertFalse(list(self.state.rglob("*.pak.*")))

    def test_keep_local_override_and_never_request_new_data(self):
        self.paths[0].parent.mkdir(parents=True)
        self.paths[0].write_bytes(b"custom!")
        self.assertFalse(startup.install(self.state, "english"))
        self.assertEqual(self.paths[0].read_bytes(), b"custom!")
        self.assertFalse(self.paths[1].exists())
        self.assertFalse(self.requested)

    def test_resume_only_verified_parts_after_corruption(self):
        second = list(self.parts)[1]
        original = self.parts[second]
        self.parts[second] = original[:-1] + b"!"
        with self.assertRaises(game.InvalidApk):
            startup.install(self.state, "english")
        self.assertFalse(any(path.exists() for path in self.paths))
        self.parts[second] = original
        self.assertTrue(startup.install(self.state, "english"))
        self.assertEqual(self.requested, [*self.parts, second])

    def test_bad_file_digest_never_publishes_any_file(self):
        self.metadata["localization"]["stock/built_in/title.lzs"][1] = "0"*64
        self.save()
        with self.assertRaises(ValueError):
            startup.install(self.state, "english")
        self.assertFalse(any(path.exists() for path in self.paths))
        self.assertFalse(list(self.state.glob(".startup-*")))

    def test_invalid_index_cannot_read_or_write_private_files(self):
        for name in ("../profile.json", "en/../controller/settings.json", "python/site.py",
                     "controller/config.json", "en/v80/a:b.lzs", "en/v80/../../server/secret.bin"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                startup.records("english", {"localization": {name: [1, sha(b"x")]}})
        self.entry["parts"][0]["file"] = "../elsewhere"
        self.save()
        with self.assertRaises(ValueError):
            startup.install(self.state, "english")
        self.assertFalse(self.requested)

    def test_cancel_does_not_fall_back(self):
        stop = self.state / "stop"
        stop.touch()
        with self.assertRaises(TransferCancelled):
            startup.try_install(self.state, "english", stop_file=stop)
        self.assertFalse(self.requested)

    def test_cancel_while_unpacking_reuses_all_verified_parts(self):
        with patch.object(startup, "unpack", side_effect=TransferCancelled):
            with self.assertRaises(TransferCancelled):
                startup.try_install(self.state, "english")
        self.assertFalse(any(path.exists() for path in self.paths))
        self.assertEqual(len(list(self.state.rglob("*.pak.*"))), 2)
        self.assertTrue(startup.install(self.state, "english"))
        self.assertEqual(self.requested, list(self.parts))
        self.assertFalse(list(self.state.rglob("*.pak.*")))

    def test_respect_disabled_network_and_custom_mirror(self):
        (self.project / "runtime").mkdir()
        (self.project / "runtime/resource-base-url.txt").write_text("\n")
        with self.assertRaises(ValueError):
            startup.install(self.state, "english")
        self.assertFalse(self.requested)
        for url in ("http://127.0.0.1:1234/resources/v1/", "https://example.test/resources/v1"):
            self.assertEqual(startup.source_url(url), url)
        self.assertFalse(startup.source_url("https://example.test/apks/"))

    def test_local_revival_suppresses_duplicate_assets(self):
        self.assertTrue(startup.use_direct_assets(self.state))
        local = self.state / "data/apks" / game.REVIVAL.name
        local.parent.mkdir(parents=True)
        local.touch()
        self.assertFalse(startup.use_direct_assets(self.state))

    def test_unavailable_release_falls_back_to_revival(self):
        argv = ["prepare_game_resources", "--state-root", str(self.state), "--need-revival",
                "--startup-english", "--startup-online"]
        log = io.StringIO()
        result = io.StringIO()
        with patch.object(sys, "argv", argv), redirect_stderr(log), redirect_stdout(result), \
                patch.object(game, "ResourceStream", side_effect=OSError("unavailable")), \
                patch.object(game, "acquire", return_value=self.project / game.REVIVAL.name) as acquire:
            game.main()
        self.assertIn("Using local preparation", log.getvalue())
        self.assertEqual(acquire.call_args.args[0], game.REVIVAL)
        self.assertIn("revival", json.loads(result.getvalue()))

    def test_direct_online_assets_do_not_need_revival(self):
        argv = ["prepare_game_resources", "--state-root", str(self.state), "--need-revival",
                "--need-stock", "--startup-english", "--startup-online"]
        result = io.StringIO()
        ready = startup.ROOTS["assets"]
        from recover_revival_assets import Recovery
        recovery = Recovery(self.state / ready, 0, 742, 742)
        with patch.object(sys, "argv", argv), redirect_stdout(result), \
                patch.object(startup, "try_install", return_value=True) as install, \
                patch("recover_revival_assets.verify_complete_resources", side_effect=[None, recovery]), \
                patch.object(game, "acquire", return_value=self.project / game.STOCK.name) as acquire:
            game.main()
        self.assertEqual([call.args[1] for call in install.call_args_list], ["english", "assets"])
        self.assertEqual(acquire.call_count, 1)
        self.assertEqual(acquire.call_args.args[0], game.STOCK)
        self.assertEqual(json.loads(result.getvalue())["resourceTotal"], 742)

    def test_builder_never_collects_unlisted_content(self):
        for target, content in zip(self.paths, self.files.values()):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        extra = self.state / "localization/en/v80/user.json"
        extra.write_bytes(b"private")
        asset = self.state / "data/recovered-assets/menu/test.lzs"
        asset.parent.mkdir(parents=True)
        asset.write_bytes(b"game")
        with patch.object(startup, "resource_records", return_value={"menu/test.lzs": (4, sha(b"game"))}):
            pack_startup.build(self.project, self.state)
        folder = self.project / "resources" / startup.FOLDER
        self.assertEqual(gzip.decompress((folder / "tlr-104-english.pak.001").read_bytes()), b"catalogtitle")
        self.assertEqual(gzip.decompress((folder / "tlr-104-assets.pak.001").read_bytes()), b"game")


if __name__ == "__main__":
    unittest.main()
