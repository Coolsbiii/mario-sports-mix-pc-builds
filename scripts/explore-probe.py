#!/usr/bin/env python3
"""Peek inside the menu files of the extracted disc: sizes, magic, TEX0 chunk counts,
directory shapes, and the strings of the message file. Runs in the explore workflow."""
import re
from pathlib import Path

root = Path("extracted/files")

print("== menu folder sizes")
for p in sorted((root / "menu").rglob("*")):
    if p.is_file() and p.suffix in (".bin", ".arc", ".tpl"):
        print(f"{p.stat().st_size:>9} {p.relative_to(root)}")

print("\n== magic + TEX0 chunks in menu/font, menu/mesg, menu/bin")
for sub in ("font", "mesg", "bin"):
    for p in sorted((root / "menu" / sub).glob("*")):
        data = p.read_bytes()
        tex0 = len(re.findall(b"TEX0", data))
        bres = len(re.findall(b"bres", data))
        print(f"{p.relative_to(root)}: {len(data)} B, magic {data[:4]!r}, TEX0 x{tex0}, bres x{bres}")

print("\n== mesg UsEn.bin strings (utf-16le, first 60)")
data = (root / "menu" / "mesg" / "UsEn.bin").read_bytes()
strs = [s.decode("utf-16le", "replace") for s in re.findall(rb"(?:[\x20-\x7e]\x00){3,}", data)]
for s in strs[:60]:
    print(repr(s))
print("utf-16 strings:", len(strs))
ascii_strs = re.findall(rb"[\x20-\x7e]{4,}", data)
print("ascii strings:", len(ascii_strs), [s.decode() for s in ascii_strs[:24]])

print("\n== lyt folders")
lyt = root / "lyt"
for d in sorted(p for p in lyt.iterdir() if p.is_dir()):
    print(d.name, len(list(d.rglob("*"))), "entries")

print("\n== lyt/lc12_UsEn bins: size, magic, TEX0 count")
en = lyt / "lc12_UsEn"
if en.is_dir():
    for p in sorted(en.rglob("*.bin")):
        b = p.read_bytes()
        print(f"{p.relative_to(en)}: {len(b)} B, {b[:4]!r}, TEX0 x{len(re.findall(b'TEX0', b))}")
else:
    print("no lc12_UsEn; folders above")
