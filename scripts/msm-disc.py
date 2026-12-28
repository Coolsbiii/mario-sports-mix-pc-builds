#!/usr/bin/env python3
"""Helpers for working on an extracted Wii disc folder (used by apply-mod.py).

A disc extracted by recomp/tools/extract_disc.py keeps the game's files under files/,
and the file table (FST) that says where on the disc each one lives under sys/fst.bin.
When a file's size changes the table and the layout have to follow: every file keeps
its old disc offset when the files before it still fit, and the ones after a changed
file move up (aligned to 32 bytes). The disc header's DOL and FST pointers are updated
to match. sys/boot.bin, sys/bi2.bin and sys/apploader.img stay where they are.
"""
import subprocess
from pathlib import Path

WII_SHIFT = 2  # a Wii FST and header give disc offsets in 4-byte words


def word(data, at):
    return int.from_bytes(data[at:at + 4], "big")


def put_word(data, at, value):
    data[at:at + 4] = int(value).to_bytes(4, "big")


def parse_fst(fst):
    """The file table's files in entry order: dicts with entry index, path parts,
    disc offset (bytes) and size."""
    total = word(fst, 8)
    names = fst[total * 12:]
    files = []

    def name_of(no):
        return names[no:names.index(b"\0", no)].decode("latin-1")

    def walk(i, end, folder):
        while i < end:
            e = fst[i * 12:(i + 1) * 12]
            no = word(e, 0) & 0xFFFFFF
            nm = name_of(no)
            if e[0]:
                nxt = word(e, 8)
                walk(i + 1, nxt, folder + (nm,))
                i = nxt
            else:
                files.append(dict(entry=i, path=folder + (nm,), offset=word(e, 4) << WII_SHIFT,
                                  size=word(e, 8)))
                i += 1

    walk(1, total, ())
    return files


def rebuild_disc_layout(disc):
    """Lays the extracted disc's files out again from the sizes on disk and writes the
    updated sys/fst.bin and sys/boot.bin. Returns how many files moved."""
    disc = Path(disc)
    sysdir = disc / "sys"
    boot_path = sysdir / "boot.bin"
    boot = bytearray(boot_path.read_bytes())
    fst_path = sysdir / "fst.bin"
    fst = bytearray(fst_path.read_bytes())
    dol_path = sysdir / "main.dol"

    files = parse_fst(bytes(fst))
    items = []
    for f in files:
        p = disc.joinpath("files", *f["path"])
        items.append(dict(path=p, old_off=f["offset"], size=p.stat().st_size, entry=f["entry"], kind="file"))
    items.append(dict(path=dol_path, old_off=word(boot, 0x420) << WII_SHIFT,
                      size=dol_path.stat().st_size, kind="dol"))
    items.append(dict(path=fst_path, old_off=word(boot, 0x424) << WII_SHIFT,
                      size=len(fst), kind="fst"))

    fixed = [
        (0, sysdir / "boot.bin", len(boot)),
        (0x440, sysdir / "bi2.bin", (sysdir / "bi2.bin").stat().st_size),
        (0x2440, sysdir / "apploader.img", (sysdir / "apploader.img").stat().st_size),
    ]
    cursor = 0
    for off, _path, size in fixed:
        cursor = max(cursor, off + size)

    moved = 0
    for it in sorted(items, key=lambda d: d["old_off"]):
        off = it["old_off"]
        if off < cursor:
            off = (cursor + 0x1F) & ~0x1F
            moved += 1
        it["new_off"] = off
        cursor = off + it["size"]

    for it in items:
        if it["kind"] == "file":
            e = it["entry"] * 12
            put_word(fst, e + 4, it["new_off"] >> WII_SHIFT)
            put_word(fst, e + 8, it["size"])
        elif it["kind"] == "dol":
            put_word(boot, 0x420, it["new_off"] >> WII_SHIFT)
        elif it["kind"] == "fst":
            put_word(boot, 0x424, it["new_off"] >> WII_SHIFT)
            put_word(boot, 0x428, it["size"])
    fst_path.write_bytes(fst)
    boot_path.write_bytes(boot)
    return moved


def verify_disc_layout(disc):
    """Stops if two files overlap or a file isn't where the table says (what
    make_disc.py checks before packing the image)."""
    disc = Path(disc)
    sysdir = disc / "sys"
    boot = (sysdir / "boot.bin").read_bytes()
    fst = (sysdir / "fst.bin").read_bytes()
    entries = [(0, sysdir / "boot.bin"), (0x440, sysdir / "bi2.bin"),
               (0x2440, sysdir / "apploader.img"),
               (word(boot, 0x420) << WII_SHIFT, sysdir / "main.dol"),
               (word(boot, 0x424) << WII_SHIFT, sysdir / "fst.bin")]
    for f in parse_fst(fst):
        entries.append((f["offset"], disc.joinpath("files", *f["path"])))
    entries.sort(key=lambda e: e[0])
    last_end, last_name = 0, None
    for offset, path in entries:
        if offset < last_end:
            raise SystemExit(f"layout: {path.name} at {offset:#x} overlaps {last_name}")
        last_end = offset + path.stat().st_size
        last_name = path.name


# ------------------------------------------------------------------ U8 archives

def u8_entries(data):
    """The file entries of a U8 (0x55AA382D) archive, or None when it isn't one."""
    if data[:4] != b"\x55\xaa\x38\x2d":
        return None
    root = word(data, 4)
    n = word(data, root + 8)
    if not (1 <= n <= 4096) or root + n * 12 > len(data):
        return None
    strtab = root + n * 12
    out = []
    for i in range(n):
        p = root + i * 12
        typ = data[p]
        no = int.from_bytes(data[p + 1:p + 4], "big")
        z = data.find(b"\0", strtab + no)
        if z < 0 or (typ == 0 and word(data, p + 4) + word(data, p + 8) > len(data)):
            return None
        out.append(dict(index=i, type=typ, name=data[strtab + no:z].decode("latin-1"),
                        off=word(data, p + 4), size=word(data, p + 8)))
    return out


def rebuild_u8(data, bodies):
    """Rebuilds a U8 archive with the given files replaced ({entry index: bytes}), the rest
    kept as they are. Files are laid out again from the same header, 0x40-aligned."""
    entries = u8_entries(data)
    if entries is None:
        raise SystemExit("not a U8 archive")
    root = word(data, 4)
    files = [e for e in entries if e["type"] == 0]
    head_end = min((e["off"] for e in files), default=word(data, 0xC))
    out = bytearray(data[:head_end])
    for e in files:
        body = bodies.get(e["index"])
        if body is None:
            body = data[e["off"]:e["off"] + e["size"]]
        out += b"\0" * ((-len(out)) % 0x40)
        p = root + e["index"] * 12
        put_word(out, p + 4, len(out))
        put_word(out, p + 8, len(body))
        out += body
    put_word(out, 0xC, head_end)
    return bytes(out)


class N:
    """The MSM mod tools' n.exe (LH decompress / compress), run directly on Windows or
    through Wine elsewhere. A call that hangs is killed after two minutes."""

    def __init__(self, ndir, wine=None):
        self.exe = (Path(ndir) / "n.exe").resolve()
        if not self.exe.is_file():
            raise SystemExit(f"n.exe not found in {ndir}")
        self.wine = wine

    def run(self, args, cwd):
        import os
        import subprocess
        cmd = ([self.wine, str(self.exe)] if self.wine else [str(self.exe)]) + list(args)
        env = dict(os.environ)
        if self.wine:
            env.setdefault("WINEDEBUG", "-all")
            env.setdefault("WINEDLLOVERRIDES", "mscoree,mshtml=")
            env.setdefault("WINEPREFIX", str(self.exe.parent.parent / ".wine"))
        try:
            result = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, env=env,
                                    timeout=120)
        except subprocess.TimeoutExpired:
            raise SystemExit(f"n.exe {' '.join(args)} timed out (wine hung)")
        if result.returncode:
            tail = (result.stdout + result.stderr).strip()[-400:]
            raise SystemExit(f"n.exe {' '.join(args)} failed ({result.returncode}): {tail}")
        return result


def decompress(n, path):
    """Decompresses an LH file in place beside itself; returns the decompressed path."""
    path = Path(path)
    dec = path.with_name(path.stem + "_DECOMP" + path.suffix)
    if dec.exists():
        dec.unlink()
    n.run([path.name, "-x"], path.parent)
    if not dec.is_file():
        raise SystemExit(f"n.exe didn't decompress {path.name}")
    return dec


def compress(n, decompressed, target):
    """Compresses decompressed back into target (same folder); target replaces it."""
    decompressed, target = Path(decompressed), Path(target)
    tmp = target.with_name(target.stem + "_MOD" + target.suffix)
    if tmp.exists():
        tmp.unlink()
    n.run([decompressed.name, "-lh", "-o", tmp.name, "-A32"], target.parent)
    if not tmp.is_file():
        raise SystemExit(f"n.exe didn't compress {decompressed.name}")
    tmp.replace(target)
