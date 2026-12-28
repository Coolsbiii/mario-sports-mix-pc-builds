#!/usr/bin/env python3
"""Patches the pinned wii-recomp checkout for fixes it predates.

1. -D_FILE_OFFSET_BITS=64 on Windows. mingw-w64 keeps off_t and struct stat at 32 bits,
   so a .wrd disc image over 2 GB fails stat() with EOVERFLOW ("Value too large for
   defined data type") and the game never starts. Same two-line fix as upstream commit
   718e4636 on the windows-large-discs branch.

Idempotent: running it twice changes nothing. Usage: patch-runtime.py <runtime folder>
"""
import sys
from pathlib import Path

ANCHOR = 'if sys.platform == "linux" and os.uname().machine == "aarch64":'
FIX = ('if WINDOWS:\n'
       '    # Without this, off_t and struct stat are 32 bits in mingw-w64: a .wrd over\n'
       '    # 2 GB fails stat() with EOVERFLOW and fseeko() past 2 GB fails silently.\n'
       '    FLAGS += " -D_FILE_OFFSET_BITS=64"\n')


def patch(runtime_dir):
    path = Path(runtime_dir) / "recomp/translate/build_file.py"
    text = path.read_text()
    if "FILE_OFFSET_BITS" in text:
        return "already patched"
    if ANCHOR not in text:
        raise SystemExit(f"patch-runtime: anchor missing in {path} (runtime checkout changed?)")
    path.write_text(text.replace(ANCHOR, FIX + ANCHOR, 1))
    return "patched -D_FILE_OFFSET_BITS=64"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: patch-runtime.py <runtime folder>")
    print("patch-runtime:", patch(sys.argv[1]))
