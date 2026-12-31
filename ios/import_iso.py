"""Extract the game files from a user-supplied Xbox ISO into a new game directory."""
import argparse
import shutil
import struct
from pathlib import Path

SECTOR = 2048
MAGIC = b"MICROSOFT*XBOX*MEDIA"


def read_at(disc, offset, size):
    disc.seek(offset)
    data = disc.read(size)
    if len(data) != size:
        raise ValueError("Incomplete disc image")
    return data


def entries(disc, base, sector, size, prefix=Path(), depth=0):
    if not size:
        return
    if depth > 32 or size > 16 << 20 or size < 2:
        raise ValueError("Invalid directory")
    table = read_at(disc, base + sector * SECTOR, size)
    if table[:2] == b"\xff\xff":
        return
    pending = [0]
    seen = set()
    while pending:
        at = pending.pop()
        if at in seen or at + 14 > size:
            raise ValueError("Invalid directory entry")
        seen.add(at)
        left, right, extent, length, attributes, name_length = struct.unpack_from("<HHIIBB", table, at)
        if not name_length or at + 14 + name_length > size:
            raise ValueError("Invalid file name")
        name = table[at + 14:at + 14 + name_length].decode("ascii")
        if name in (".", "..") or any(ord(c) < 32 or c in '\\/:*?"<>|' for c in name):
            raise ValueError("Unsafe file name")
        path = prefix / name
        if attributes & 0x10:
            yield from entries(disc, base, extent, length, path, depth + 1)
        else:
            yield path, base + extent * SECTOR, length
        if right:
            pending.append(right * 4)
        if left:
            pending.append(left * 4)


def extract(iso, output):
    if output.exists():
        raise ValueError(f"Destination already exists: {output}")
    partial = output.with_name(output.name + ".partial")
    if partial.exists():
        raise ValueError(f"Partial destination already exists: {partial}")
    with iso.open("rb") as disc:
        for base in (0, 0x18300000, 0x0FD90000, 0x02080000):
            try:
                volume = read_at(disc, base + 32 * SECTOR, SECTOR)
            except ValueError:
                continue
            if volume[:20] == MAGIC and volume[-20:] == MAGIC:
                sector, size = struct.unpack_from("<II", volume, 20)
                break
        else:
            raise ValueError("Not an Xbox disc image")
        files = list(entries(disc, base, sector, size))
        executable = "segajsrf.xbe" if any(str(p).lower() == "segajsrf.xbe" for p, _, _ in files) else "default.xbe"
        selected = []
        for path, offset, length in files:
            if str(path).lower() == executable:
                selected.append((Path("default.xbe"), offset, length))
            elif path.parts[0].lower() == "media" and len(path.parts) > 1:
                selected.append((Path("Media", *path.parts[1:]), offset, length))
        if not any(str(p) == "default.xbe" for p, _, _ in selected) or len(selected) < 2:
            raise ValueError("Jet Set Radio Future files not found")
        partial.mkdir(parents=True)
        try:
            for path, offset, length in selected:
                target = partial / path
                target.parent.mkdir(parents=True, exist_ok=True)
                disc.seek(offset)
                with target.open("wb") as out:
                    while length:
                        chunk = disc.read(min(length, 1 << 20))
                        if not chunk:
                            raise ValueError("Incomplete disc image")
                        out.write(chunk)
                        length -= len(chunk)
            partial.rename(output)
        except BaseException:
            shutil.rmtree(partial)
            raise
    print(f"Extracted {len(selected)} files to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("iso", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    extract(args.iso, args.output)
