"""Build versioned, independently verifiable gzip parts for the Windows launcher."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from prepare_game_resources import PACKAGES, PROJECT, matches

CHUNK = 40 * 1024 * 1024


def pack_parts(folder: Path, sources: dict, packages, chunk_size: int = CHUNK):
    for package in packages:
        if not matches(sources[package.key], package):
            raise ValueError(f"Expected the verified {package.name}")
    folder.mkdir(parents=True, exist_ok=True)
    index = {}
    for package in packages:
        parts = []
        with sources[package.key].open("rb") as stream:
            while data := stream.read(chunk_size):
                filename = f"{Path(package.name).stem}.pak.{len(parts) + 1:03}"
                packed = gzip.compress(data, compresslevel=6, mtime=0)
                # Normalize the gzip OS header byte on Python 3.11/3.12.
                packed = packed[:9] + b"\xff" + packed[10:]
                target = folder / filename
                if target.exists():
                    if target.read_bytes() != packed:
                        raise ValueError(f"Conflicting part {target}. Use a fresh output directory.")
                else:
                    with target.open("xb") as output:
                        output.write(packed)
                parts.append(dict(file=filename, size=len(packed), sha256=hashlib.sha256(packed).hexdigest()))
                print(filename, len(packed), flush=True)
        index[package.name] = dict(sha256=package.sha256, size=package.size, parts=parts)
    return index


def build(project: Path, sources: dict, packages=PACKAGES, chunk_size: int = CHUNK):
    index = pack_parts(project / "resources" / "v1", sources, packages, chunk_size)
    (project / "tools").mkdir(exist_ok=True)
    (project / "tools" / "resource-packs.json").write_text(
        json.dumps(index, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=PROJECT)
    for package in PACKAGES:
        parser.add_argument(f"--{package.key}", type=Path, required=True)
    args = parser.parse_args()
    build(args.output.resolve(), {p.key: getattr(args, p.key).resolve() for p in PACKAGES})
