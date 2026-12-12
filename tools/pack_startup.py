"""Rebuild first-launch release assets from allowlisted, byte-verified game files only."""

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from pack_game_resources import pack_parts
from prepare_game_resources import Package
from recover_revival_assets import checked_resource, read_resource
from startup_packs import FOLDER, ROOTS, filename, read_index, records


def build(output, state, offline_state=None):
    index = read_index()
    result = {"localization": index["localization"]}
    for key, subfolder in ROOTS.items():
        files = records(key, index)
        with tempfile.TemporaryDirectory() as work:
            payload = Path(work).resolve() / filename(key)
            digest = hashlib.sha256()
            with payload.open("xb") as stream:
                for name in sorted(files):
                    root = offline_state if offline_state and name.startswith("offline-") else state
                    source = checked_resource(root / subfolder, name)
                    data = read_resource(source, name, *files[name])
                    stream.write(data)
                    digest.update(data)
            package = Package(key, payload.name, payload.stat().st_size, digest.hexdigest())
            result.update(pack_parts(output / "resources" / FOLDER, {key: payload}, [package]))
    (output / "tools").mkdir(exist_ok=True)
    (output / "tools/startup-packs.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", type=Path, required=True)
    parser.add_argument("--offline-state", type=Path, help="Optional separate clean Offline preparation")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.output.resolve(), args.state_root.resolve(), args.offline_state and args.offline_state.resolve())
