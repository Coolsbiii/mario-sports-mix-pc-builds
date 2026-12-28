#!/usr/bin/env python3
"""Deep probe of the decompressed menu files of Mario Sports Mix.

Lists every TEX0 texture it can find in the files (name, size, GX format), reads the
BRFNT font tables and the MSBT message archives, and decodes the interesting textures
to PNG so they can be looked at.

usage: explore-probe.py <probe-dir> <shots-dir> <report-file>
"""
import re
import sys
import zlib
from pathlib import Path

BPP = {0: 4, 1: 8, 2: 8, 3: 16, 4: 16, 5: 16, 6: 32, 8: 4, 9: 8, 10: 16, 14: 4}
FMT_NAMES = {0: "I4", 1: "I8", 2: "IA4", 3: "IA8", 4: "RGB565", 5: "RGB5A3", 6: "RGBA8",
             8: "CI4", 9: "CI8", 10: "CI14X2", 14: "CMPR"}
ICON_WORDS = re.compile(
    r"(back|btn|button|icon|ico|key|pad|wii|remote|con|ctrl|operate|operation|guide|hint|"
    r"cursor|point|hand|mark|symbol|minus|plus|home|jump|shoot|pass|dunk|block|steal|shake|"
    r"item|special|attack|move|chara|sel|logo|title)", re.I)


def u16b(b, o):
    return int.from_bytes(b[o:o + 2], "big")


def u32b(b, o):
    return int.from_bytes(b[o:o + 4], "big")


def mip_total(w, h, fmt, mips):
    bpp = BPP.get(fmt)
    if not bpp:
        return None
    total = 0
    for i in range(mips + 1):
        mw, mh = max(1, w >> i), max(1, h >> i)
        total += (mw * mh * bpp) // 8
    return total


def cstr_at(data, p):
    if not (1 <= p < len(data)):
        return None
    ln = data[p - 1]
    if 1 <= ln <= 64 and p + ln <= len(data):
        s = data[p:p + ln]
        if all(32 <= c < 127 for c in s):
            return s.decode("ascii")
    return None


def scan_tex0(data):
    """Every TEX0 chunk header in the file, with the fields the mod tools read there."""
    found = []
    pos = 0
    n = len(data)
    while True:
        z = data.find(b"TEX0", pos)
        if z < 0:
            break
        pos = z + 4
        if z + 0x40 > n:
            continue
        size = u32b(data, z + 4)
        ver = u32b(data, z + 8)
        if not (0x40 <= size <= n - z) or not (1 <= ver <= 3):
            continue
        w, h = u16b(data, z + 0x1C), u16b(data, z + 0x1E)
        fmt = data[z + 0x23]
        mipb = data[z + 0x27]
        mips = max(0, mipb - 1) if mipb else 0
        flag = u32b(data, z + 0x18)
        nameoff = u32b(data, z + 0x14)
        name = None
        if nameoff:
            for base in (z, 0):
                nm = cstr_at(data, base + nameoff)
                if nm:
                    name = nm
                    break
        payload = size - 0x40
        expect = mip_total(w, h, fmt, mips)
        swapped = False
        if expect is None or not (0 <= payload - expect < 0x20):
            alt = mip_total(h, w, fmt, mips)
            if alt is not None and 0 <= payload - alt < 0x20:
                w, h, expect, swapped = h, w, alt, True
        found.append({
            "off": z, "size": size, "ver": ver, "w": w, "h": h, "fmt": fmt, "mips": mips,
            "flag": flag, "name": name or "?", "payload": payload, "expect": expect,
            "swapped": swapped,
            "ok": expect is not None and 0 <= payload - expect < 0x20,
        })
    return found


def decode_gx(data, t):
    w, h, fmt = t["w"], t["h"], t["fmt"]
    src = data[t["off"] + 0x40:t["off"] + 0x40 + (t["expect"] or 0)]
    out = bytearray(w * h * 4)
    wb8 = (w + 7) >> 3
    wb4 = (w + 3) >> 2
    try:
        if fmt == 0:  # I4
            for y in range(h):
                for x in range(w):
                    base = ((y >> 3) * wb8 + (x >> 3)) << 5
                    blk = ((y & 7) << 3) + (x & 7)
                    byte = src[base + (blk >> 1)]
                    v = ((byte >> (0 if blk & 1 else 4)) & 0xF) * 17
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes((v, v, v, v))
        elif fmt == 1:  # I8
            for y in range(h):
                for x in range(w):
                    base = ((y >> 2) * wb8 + (x >> 3)) << 5
                    v = src[base + ((y & 3) << 3) + (x & 7)]
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes((v, v, v, v))
        elif fmt == 2:  # IA4
            for y in range(h):
                for x in range(w):
                    base = ((y >> 2) * wb8 + (x >> 3)) << 5
                    v = src[base + ((y & 3) << 3) + (x & 7)]
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes((v & 15) * 17,) * 3 + bytes(((v >> 4) * 17,))
        elif fmt == 3:  # IA8
            for y in range(h):
                for x in range(w):
                    base = ((y >> 2) * wb4 + (x >> 2)) << 4
                    o = (base + ((y & 3) << 2) + (x & 3)) << 1
                    a, l = src[o], src[o + 1]
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes((l, l, l, a))
        elif fmt in (4, 5):  # RGB565 / RGB5A3
            for y in range(h):
                for x in range(w):
                    base = ((y >> 2) * wb4 + (x >> 2)) << 4
                    o = (base + ((y & 3) << 2) + (x & 3)) << 1
                    val = (src[o] << 8) | src[o + 1]
                    if fmt == 4:
                        r5, g6, b5 = (val >> 11) & 31, (val >> 5) & 63, val & 31
                        px = ((r5 << 3) | (r5 >> 2), (g6 << 2) | (g6 >> 4), (b5 << 3) | (b5 >> 2), 255)
                    elif val & 0x8000:
                        r5, g5, b5 = (val >> 10) & 31, (val >> 5) & 31, val & 31
                        px = ((r5 << 3) | (r5 >> 2), (g5 << 3) | (g5 >> 2), (b5 << 3) | (b5 >> 2), 255)
                    else:
                        a3, r4, g4, b4 = (val >> 12) & 7, (val >> 8) & 15, (val >> 4) & 15, val & 15
                        px = (r4 * 17, g4 * 17, b4 * 17, (a3 << 5) | (a3 << 2) | (a3 >> 1))
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes(px)
        elif fmt == 6:  # RGBA8
            for y in range(h):
                for x in range(w):
                    base = ((y >> 2) * wb4 + (x >> 2)) << 5
                    o = (base + (((y & 3) << 2) + (x & 3))) << 1
                    a, r, g, b = src[o], src[o + 1], src[o + 32], src[o + 33]
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes((r, g, b, a))
        elif fmt == 14:  # CMPR
            for y in range(h):
                for x in range(w):
                    sdx, tdx = x >> 2, y >> 2
                    blk = ((((tdx >> 1) * wb8 + (sdx >> 1)) << 2)
                           + (((tdx & 1) << 1) + (sdx & 1))) << 3
                    c1 = (src[blk] << 8) | src[blk + 1]
                    c2 = (src[blk + 2] << 8) | src[blk + 3]
                    lines = src[blk + 4:blk + 8]
                    sel = (lines[y & 3] >> (6 - ((x & 3) << 1))) & 3
                    sel |= 0 if c1 > c2 else 4
                    r1, g1, b1 = (c1 >> 11) & 31, (c1 >> 5) & 63, c1 & 31
                    r2, g2, b2 = (c2 >> 11) & 31, (c2 >> 5) & 63, c2 & 31
                    r1, g1, b1 = ((r1 << 3) | (r1 >> 2), (g1 << 2) | (g1 >> 4), (b1 << 3) | (b1 >> 2))
                    r2, g2, b2 = ((r2 << 3) | (r2 >> 2), (g2 << 2) | (g2 >> 4), (b2 << 3) | (b2 >> 2))
                    if sel in (0, 4):
                        px = (r1, g1, b1, 255)
                    elif sel in (1, 5):
                        px = (r2, g2, b2, 255)
                    elif sel == 2:
                        px = ((r1 + 2 * r2) // 3, (g1 + 2 * g2) // 3, (b1 + 2 * b2) // 3, 255)
                    elif sel == 3:
                        px = ((2 * r1 + r2) // 3, (2 * g1 + g2) // 3, (2 * b1 + b2) // 3, 255)
                    elif sel == 6:
                        px = ((r1 + r2) // 2, (g1 + g2) // 2, (b1 + b2) // 2, 255)
                    else:
                        px = ((r1 + r2) // 2, (g1 + g2) // 2, (b1 + b2) // 2, 0)
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes(px)
        else:
            return None
    except IndexError:
        return None
    return out


def write_png(path, w, h, rgba):
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw += rgba[y * stride:(y + 1) * stride]

    def chunk(tag, payload):
        return (len(payload).to_bytes(4, "big") + tag + payload
                + (zlib.crc32(tag + payload) & 0xFFFFFFFF).to_bytes(4, "big"))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", w.to_bytes(4, "big") + h.to_bytes(4, "big") + bytes((8, 6, 0, 0, 0)))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
           + chunk(b"IEND", b""))
    path.write_bytes(png)


def escape_text(s):
    return "".join(c if 32 <= ord(c) < 127 else ("\\u%04x" % ord(c)) for c in s)


def dump_msbt(data, start, say, strings_out):
    bom = data[start + 4:start + 6]
    order = "little" if bom == b"\xff\xfe" else "big"

    def rd16(o):
        return int.from_bytes(data[start + o:start + o + 2], order)

    def rd32(o):
        return int.from_bytes(data[start + o:start + o + 4], order)

    enc = data[start + 8]
    nsect = rd16(0x0A)
    fsize = rd32(0x0C)
    say(f"  MSBT @0x{start:x}: bom={bom.hex()} enc={enc} nsect={nsect} fsize={fsize} avail={len(data) - start}")
    say(f"    header: {data[start:start + 0x30].hex()}")
    pos = 0x20 + nsect * 16
    t2 = None
    for i in range(min(nsect, 24)):
        b = 0x20 + i * 16
        tag = data[start + b:start + b + 4]
        if len(tag) < 4:
            break
        sz = int.from_bytes(data[start + b + 4:start + b + 8], order)
        say(f"    sec {tag!r} at +0x{pos:x} size {sz}")
        if tag == b"TXT2":
            t2 = pos
        pos += sz
    if t2 is None:
        p = data.find(b"TXT2", start)
        if p < 0:
            return
        t2 = p - start
    p = start + t2
    say(f"    TXT2 header: {data[p:p + 0x20].hex()}")
    count = int.from_bytes(data[p + 0x10:p + 0x14], order)
    say(f"    TXT2 count @0x10: {count}")
    if not (0 < count < 100000):
        return
    for k in range(min(count, 5)):
        off = int.from_bytes(data[p + 0x14 + 4 * k:p + 0x18 + 4 * k], order)
        q = p + off
        say(f"    str[{k}] off=0x{off:x} raw={data[q:q + 48].hex()}")
    for k in range(count):
        off = int.from_bytes(data[p + 0x14 + 4 * k:p + 0x18 + 4 * k], order)
        q = p + off
        if q + 2 > len(data):
            continue
        ln = int.from_bytes(data[q:q + 2], order)
        s = None
        if 0 < ln <= 1000 and q + 2 + ln * 2 <= len(data):
            try:
                s = data[q + 2:q + 2 + ln * 2].decode("utf-16-be" if order == "big" else "utf-16-le")
            except Exception:
                s = None
        if s is None:
            s = "[raw] " + data[q:q + 24].hex()
        strings_out.append(f"[{k}] {escape_text(s.rstrip(chr(0)))}")


def dump_font(data, say, lines):
    rfnt = data.find(b"RFNT")
    say(f"    RFNT at {hex(rfnt) if rfnt >= 0 else rfnt}")
    tglp = data.find(b"TGLP")
    if tglp >= 0:
        cell_w, cell_h, baseline, maxw = data[tglp + 8:tglp + 12]
        img_size = u32b(data, tglp + 0x0C)
        img_count = u16b(data, tglp + 0x10)
        fmt = u16b(data, tglp + 0x12)
        cols, rows = u16b(data, tglp + 0x14), u16b(data, tglp + 0x16)
        img_w, img_h = u16b(data, tglp + 0x18), u16b(data, tglp + 0x1A)
        tex_off = u32b(data, tglp + 0x1C)
        say(f"    TGLP: cell {cell_w}x{cell_h} baseline {baseline} maxw {maxw}; "
            f"{img_w}x{img_h} x{img_count} fmt {fmt} ({FMT_NAMES.get(fmt, fmt)}), "
            f"cols {cols} rows {rows}, img_size {img_size}, tex_off 0x{tex_off:x}")
    cmap = data.find(b"CMAP")
    if cmap >= 0:
        first, last, method = u16b(data, cmap + 8), u16b(data, cmap + 0x0A), u16b(data, cmap + 0x0C)
        say(f"    CMAP @0x{cmap:x}: first 0x{first:x} last 0x{last:x} method {method} "
            f"head {data[cmap:cmap + 0x20].hex()}")
        if method == 0:
            entries = []
            p = cmap + 0x14
            while p + 4 <= len(data) and len(entries) < 4096:
                code, gidx = u16b(data, p), u16b(data, p + 2)
                if code == 0 and gidx == 0:
                    break
                entries.append((code, gidx))
                p += 4
            if entries:
                lines.append("    CMAP map: " + " ".join(f"{c:04x}:{g}" for c, g in entries[:200]))
                lines.append(f"    CMAP entries: {len(entries)}")
    cwdh = data.find(b"CWDH")
    if cwdh >= 0:
        say(f"    CWDH @0x{cwdh:x}: first {u16b(data, cwdh + 8)} last {u16b(data, cwdh + 0x0A)}")


def main():
    src_dir, shots_dir, report_path = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    shots_dir.mkdir(parents=True, exist_ok=True)
    lines = []

    def say(s=""):
        lines.append(s)

    all_strings = []
    png_count = 0
    budget = 220
    files = sorted(p for p in src_dir.iterdir() if p.is_file() and p.name.endswith(".bin")
                   and not p.name.endswith("_DECOMP.bin"))
    # n.exe writes <stem>_DECOMP.bin for a compressed input; pair them back up.
    entries = []
    for p in files:
        dec = p.with_name(p.stem + "_DECOMP.bin")
        entries.append((p, dec if dec.is_file() else p))

    for orig, p in entries:
        data = p.read_bytes()
        say()
        say(f"== {p.name} (from {orig.name}): {len(data)} B, magic {data[:8].hex()}")
        tags = []
        for tag in (b"RFNT", b"FINF", b"TGLP", b"CMAP", b"CWDH", b"FONT", b"MDL0", b"PLT0",
                    b"PAT0", b"SRT0", b"CLR0", b"CHR0", b"MsgStdBn"):
            c = data.count(tag)
            if c:
                tags.append(f"{tag.decode()}={c}")
        say("    tags: " + (" ".join(tags) or "none"))
        tex0s = scan_tex0(data)
        say(f"    TEX0 x{len(tex0s)}")
        for i, t in enumerate(tex0s):
            fmt = t["fmt"]
            say(f"      #{i:02d} off=0x{t['off']:x} name={t['name']} {t['w']}x{t['h']} "
                f"fmt={fmt}({FMT_NAMES.get(fmt, '?')}) mips={t['mips']} flag={t['flag']} "
                f"payload={t['payload']} expect={t['expect']} ok={t['ok']}"
                + (" SWAPPED" if t["swapped"] else ""))
            if not t["ok"] and i < 3:
                say(f"         header: {data[t['off']:t['off'] + 0x40].hex()}")
        if any(t.startswith("FINF=") for t in tags):
            try:
                dump_font(data, say, lines)
            except Exception as exc:  # noqa: BLE001
                say(f"    font parse failed: {exc}")
        if b"MsgStdBn" in data:
            start = 0
            n_msbt = 0
            while True:
                start = data.find(b"MsgStdBn", start)
                if start < 0 or n_msbt >= 80:
                    break
                try:
                    dump_msbt(data, start, say, all_strings)
                except Exception as exc:  # noqa: BLE001
                    say(f"  MSBT @0x{start:x} parse failed: {exc}")
                start += 8
                n_msbt += 1
        # Decode textures to PNG: everything from the font and message files, and the
        # icon-ish ones elsewhere (or all of them while the budget lasts on the main files).
        stem = re.sub(r"[^A-Za-z0-9_.-]", "_", p.stem.replace("_DECOMP", ""))
        whole_file = stem.startswith(("font_", "mesg_", "rulehelp_")) or stem in (
            "lyt_select_selMain", "lyt_select_selCha", "lyt_main_main")
        per_file = 0
        for i, t in enumerate(tex0s):
            if png_count >= budget or per_file >= 40:
                break
            if not t["ok"] or t["fmt"] not in (0, 1, 2, 3, 4, 5, 6, 14):
                continue
            if not whole_file and not ICON_WORDS.search(t["name"]) and t["w"] * t["h"] < 64 * 64:
                continue
            rgba = decode_gx(data, t)
            if rgba is None:
                continue
            nm = re.sub(r"[^A-Za-z0-9_.-]", "_", t["name"])[:40]
            out = shots_dir / f"tex__{stem}__{i:02d}__{nm}.png"
            write_png(out, t["w"], t["h"], rgba)
            png_count += 1
            per_file += 1
            say(f"      wrote {out.name}")

    say()
    say(f"== textures written: {png_count}")
    say(f"== message strings: {len(all_strings)}")
    for s in all_strings[:3000]:
        say(s)
    report_path.write_text("\n".join(lines) + "\n")
    print(f"probe done: {len(lines)} report lines, {png_count} PNGs")


if __name__ == "__main__":
    main()
