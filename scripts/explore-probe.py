#!/usr/bin/env python3
"""Deep probe of the decompressed menu files of Mario Sports Mix (round 2).

Finds the TPL textures, TEX0 textures, embedded RFNT icon fonts and MSBT message
archives inside the decompressed files, reports what they hold and decodes the
interesting ones to PNG (font sheet images with a red border per glyph cell,
TEX0 and TPL textures as they are).

usage: explore-probe.py <probe-dir> <shots-dir> <report-file>
"""
import re
import sys
import time
import zlib
from pathlib import Path

BPP = {0: 4, 1: 8, 2: 8, 3: 16, 4: 16, 5: 16, 6: 32, 8: 4, 9: 8, 10: 16, 14: 4}
BUDGET = {"left": 2_500_000}


def spend(px):
    BUDGET["left"] -= px
FMT_NAMES = {0: "I4", 1: "I8", 2: "IA4", 3: "IA8", 4: "RGB565", 5: "RGB5A3", 6: "RGBA8",
             8: "CI4", 9: "CI8", 10: "CI14X2", 14: "CMPR"}
BLOCK = {0: (8, 8), 1: (8, 4), 2: (8, 4), 3: (4, 4), 4: (4, 4), 5: (4, 4), 6: (4, 4),
         8: (8, 8), 9: (8, 4), 10: (4, 4), 14: (8, 8)}
ICON_WORDS = re.compile(
    r"(back|btn|button|icon|ico|key|pad|wii|remote|con_|ctrl|operate|operation|guide|hint|"
    r"cursor|point|hand|mark|symbol|minus|plus|home|jump|shoot|pass|dunk|block|steal|shake|"
    r"item|special|attack|move|mouse|kb|key_|text|telop)", re.I)


def u16b(b, o):
    return int.from_bytes(b[o:o + 2], "big")


def u32b(b, o):
    return int.from_bytes(b[o:o + 4], "big")


def level_size(w, h, fmt, mips):
    bpp = BPP.get(fmt)
    if not bpp:
        return None
    bw, bh = BLOCK.get(fmt, (4, 4))
    total = 0
    for i in range(mips + 1):
        mw, mh = max(1, w >> i), max(1, h >> i)
        pw, ph = (mw + bw - 1) // bw * bw, (mh + bh - 1) // bh * bh
        total += pw * ph * bpp // 8
    return total


def scan_tex0(data):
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
                p = base + nameoff
                if 1 <= p < n:
                    ln = data[p - 1]
                    if 1 <= ln <= 64 and p + ln <= n:
                        s = data[p:p + ln]
                        if all(32 <= c < 127 for c in s):
                            name = s.decode("ascii")
                            break
        payload = size - 0x40
        expect = level_size(w, h, fmt, mips)
        swapped = False
        if expect is None or not (0 <= payload - expect < 0x100):
            alt = level_size(h, w, fmt, mips)
            if alt is not None and 0 <= payload - alt < 0x100:
                w, h, expect, swapped = h, w, alt, True
        found.append(dict(off=z, size=size, ver=ver, w=w, h=h, fmt=fmt, mips=mips, flag=flag,
                          name=name or "?", payload=payload, expect=expect, swapped=swapped,
                          ok=expect is not None and 0 <= payload - expect < 0x100))
    return found


def decode_gx(data, off, w, h, fmt):
    """GX-tiled texture -> RGBA bytes (w*h*4). Returns None for unsupported formats."""
    out = bytearray(w * h * 4)
    wb8 = (w + 7) >> 3
    wb4 = (w + 3) >> 2
    try:
        if fmt == 0:  # I4
            for y in range(h):
                for x in range(w):
                    base = ((y >> 3) * wb8 + (x >> 3)) << 5
                    blk = ((y & 7) << 3) + (x & 7)
                    byte = data[off + base + (blk >> 1)]
                    v = ((byte >> (0 if blk & 1 else 4)) & 0xF) * 17
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes((v, v, v, v))
        elif fmt == 1:  # I8
            for y in range(h):
                for x in range(w):
                    base = ((y >> 2) * wb8 + (x >> 3)) << 5
                    v = data[off + base + ((y & 3) << 3) + (x & 7)]
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes((v, v, v, v))
        elif fmt == 2:  # IA4
            for y in range(h):
                for x in range(w):
                    base = ((y >> 2) * wb8 + (x >> 3)) << 5
                    v = data[off + base + ((y & 3) << 3) + (x & 7)]
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes((v & 15) * 17,) * 3 + bytes(((v >> 4) * 17,))
        elif fmt == 3:  # IA8
            for y in range(h):
                for x in range(w):
                    base = ((y >> 2) * wb4 + (x >> 2)) << 4
                    o = off + ((base + ((y & 3) << 2) + (x & 3)) << 1)
                    a, l = data[o], data[o + 1]
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes((l, l, l, a))
        elif fmt in (4, 5):  # RGB565 / RGB5A3
            for y in range(h):
                for x in range(w):
                    base = ((y >> 2) * wb4 + (x >> 2)) << 4
                    o = off + ((base + ((y & 3) << 2) + (x & 3)) << 1)
                    val = (data[o] << 8) | data[o + 1]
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
                    o = off + ((base + (((y & 3) << 2) + (x & 3))) << 1)
                    a, r, g, b = data[o], data[o + 1], data[o + 32], data[o + 33]
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes((r, g, b, a))
        elif fmt == 14:  # CMPR
            for y in range(h):
                for x in range(w):
                    sdx, tdx = x >> 2, y >> 2
                    blk = ((((tdx >> 1) * wb8 + (sdx >> 1)) << 2)
                           + (((tdx & 1) << 1) + (sdx & 1))) << 3
                    o = off + blk
                    c1 = (data[o] << 8) | data[o + 1]
                    c2 = (data[o + 2] << 8) | data[o + 3]
                    sel = (data[o + 4 + (y & 3)] >> (6 - ((x & 3) << 1))) & 3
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
                        px = ((2 * r2 + r1) // 3, (2 * g2 + g1) // 3, (2 * b2 + b1) // 3, 255)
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


def scan_tpl(data):
    """TPL textures (magic 0x0020AF30) in a file: size, images with shape and format."""
    out = []
    pos = 0
    n = len(data)
    while True:
        z = data.find(b"\x00\x20\xaf\x30", pos)
        if z < 0:
            break
        pos = z + 4
        if z + 0x14 > n:
            continue
        ntex = u32b(data, z + 4)
        table = u32b(data, z + 8)
        if not (1 <= ntex <= 32) or not (0x0C <= table <= 0x100):
            continue
        texs = []
        okay = True
        for i in range(ntex):
            d = z + table + i * 8
            if d + 8 > n:
                okay = False
                break
            th, ph = u32b(data, d), u32b(data, d + 4)
            if not (table + ntex * 8 <= th < n - z):
                okay = False
                break
            h, w = u16b(data, z + th), u16b(data, z + th + 2)
            fmt, doff = u32b(data, z + th + 4), u32b(data, z + th + 8)
            if not (0 < w <= 2048 and 0 < h <= 2048 and 0 < doff < n - z):
                okay = False
                break
            pal = None
            if ph:
                pc = u16b(data, z + ph)
                pf = u32b(data, z + ph + 4)
                po = u32b(data, z + ph + 8)
                pal = dict(count=pc, fmt=pf, off=z + po)
            texs.append(dict(w=w, h=h, fmt=fmt, off=z + doff, pal=pal))
        if okay and texs:
            out.append(dict(off=z, texs=texs))
    return out


def brres_strings(data):
    """(table_start, strings_start) of a 0x55AA382D archive's string pool, or None."""
    if data[:4] != b"\x55\xaa\x38\x2d":
        return None
    fs = u32b(data, 4)
    end = fs + u32b(data, 8)
    if not (0x20 <= fs < end <= len(data)):
        return None
    z = end - 1
    k = 0
    while z > fs and (0x1F < k < 0x7F or k == 0):
        k = data[z]
        z -= 1
    z += 1
    while z < end and not (0x1F < data[z] < 0x7F):
        z += 1
    return fs, z


def name_for_offset(data, strings, fs, target):
    """The string-table entry whose table slot names a blob at target, or None."""
    if strings is None or fs is None:
        return None
    for i in range((strings[1] - fs) // 12 + 1):
        e = fs + i * 12
        if e + 12 > len(data):
            break
        doff, size = u32b(data, e + 4), u32b(data, e + 8)
        if doff == target:
            parts = data[strings[1]:].split(b"\0")
            if i < len(parts):
                clean = "".join(chr(c) for c in parts[i] if 32 <= c < 127)
                if clean:
                    return clean
    return None


def cells_sheet(cells, scale=3, per_row=8, gutter=4):
    """Contact sheet of glyph cells (list of (w,h,rgba)), each in a red frame."""
    if not cells:
        return None
    cw = max(c[0] for c in cells)
    ch = max(c[1] for c in cells)
    rows = (len(cells) + per_row - 1) // per_row
    W = per_row * (cw * scale + gutter) + gutter
    H = rows * (ch * scale + gutter) + gutter
    out = bytearray(bytes((24, 24, 28, 255)) * (W * H))
    for k, (w, h, rgba) in enumerate(cells):
        cx = gutter + (k % per_row) * (cw * scale + gutter)
        cy = gutter + (k // per_row) * (ch * scale + gutter)
        for yy in range(h * scale):
            sy = yy // scale
            for xx in range(w * scale):
                sx = xx // scale
                si = (sy * w + sx) * 4
                r, g, b, a = rgba[si], rgba[si + 1], rgba[si + 2], rgba[si + 3]
                if a < 255:
                    r = (r * a + 24 * (255 - a)) // 255
                    g = (g * a + 24 * (255 - a)) // 255
                    b = (b * a + 28 * (255 - a)) // 255
                di = ((cy + yy) * W + cx + xx) * 4
                edge = xx < scale or yy < scale or xx >= w * scale - scale or yy >= h * scale - scale
                if edge:
                    out[di:di + 4] = bytes((230, 40, 40, 255))
                else:
                    out[di:di + 4] = bytes((r, g, b, 255))
    return W, H, bytes(out)


def crop_cell(rgba, page_w, x0, y0, cw, ch):
    out = bytearray()
    for y in range(ch):
        src = ((y0 + y) * page_w + x0) * 4
        out += rgba[src:src + cw * 4]
    return cw, ch, bytes(out)


def parse_font_sections(data, say, prefix="", hint=0):
    """Finds FINF and the TGLP/CWDH/CMAP beside it; returns the parsed pieces."""
    finf = data.find(b"FINF", max(0, hint - 0x40) if hint else 0)
    if finf < 0:
        return None
    order = "little" if data[finf - 8:finf - 6] == b"\xff\xfe" else "big"
    rfnt = data.rfind(b"RFNT", 0, finf)
    hdr = rfnt if rfnt >= 0 and finf - rfnt < 0x40 else finf - 0x20

    def r16(o):
        return int.from_bytes(data[o:o + 2], order)

    def r32(o):
        return int.from_bytes(data[o:o + 4], order)

    say(f"{prefix}FINF @0x{finf:x} (RFNT @{hex(rfnt) if rfnt >= 0 else rfnt}, order {order})")
    say(f"{prefix}  hdr {data[hdr:hdr + 0x20].hex()}")
    say(f"{prefix}  finf {data[finf:finf + 0x20].hex()}")
    x, y, z = r32(finf + 0x10), r32(finf + 0x14), r32(finf + 0x18)
    say(f"{prefix}  FINF offsets TGLP=0x{x:x} CWDH=0x{y:x} CMAP=0x{z:x}")
    spots = {}
    for name, rel in (("TGLP", x), ("CWDH", y), ("CMAP", z)):
        for base in (finf, hdr, 0):
            p = base + rel
            if 0 <= p <= len(data) - 4 and data[p:p + 4] == name.encode():
                spots[name] = p
                break
        if name not in spots:
            p = data.find(name.encode(), finf)
            if p >= 0:
                spots[name] = p
    say(f"{prefix}  located { {k: hex(v) for k, v in spots.items()} }")
    info = dict(order=order, spots=spots)
    tglp = spots.get("TGLP")
    if tglp is not None:
        say(f"{prefix}  TGLP hdr {data[tglp:tglp + 0x20].hex()}")
        cell_w, cell_h = data[tglp + 8], data[tglp + 9]
        img_size = r32(tglp + 0x0C)
        img_count = r16(tglp + 0x10)
        fmt_raw = r16(tglp + 0x12)
        fmt = fmt_raw & 0xFF
        cols, rows = r16(tglp + 0x14), r16(tglp + 0x16)
        img_w, img_h = r16(tglp + 0x18), r16(tglp + 0x1A)
        tex_off = r32(tglp + 0x1C)
        say(f"{prefix}  TGLP cell {cell_w}x{cell_h} img {img_w}x{img_h} x{img_count} "
            f"fmt {fmt_raw:#x}->{fmt}({FMT_NAMES.get(fmt, '?')}) cols {cols} rows {rows} "
            f"img_size {img_size} tex_off 0x{tex_off:x}")
        pages = []
        base = tglp + tex_off
        bpp = BPP.get(fmt)
        one = (img_w * img_h * bpp // 8) if bpp else 0
        pages_wanted = img_count if img_count <= 6 else 2
        if img_w * img_h > 200_000:
            pages_wanted = 0  # big font pages are slow to decode pixel by pixel; skip
        say(f"{prefix}  img head {data[base:base + 24].hex() if 0 <= base < len(data) else '-'}")
        t0 = time.time()
        if (0 < img_w <= 1024 and 0 < img_h <= 1024 and 0 < img_count <= 32
                and fmt in (0, 1, 2, 3, 4, 5, 6, 14) and base + img_size <= len(data)
                and one == img_size and img_w * img_h * pages_wanted <= BUDGET["left"]):
            for i in range(pages_wanted):
                px = decode_gx(data, base + i * img_size, img_w, img_h, fmt)
                if px is None:
                    break
                spend(img_w * img_h)
                pages.append(px)
        if pages:
            say(f"{prefix}  decoded {len(pages)} page(s) in {time.time() - t0:.1f}s "
                f"(budget left {BUDGET['left']})")
        info.update(cell_w=cell_w, cell_h=cell_h, img_w=img_w, img_h=img_h, cols=cols, rows=rows,
                    img_count=img_count, fmt=fmt, pages=pages)
    cmap = spots.get("CMAP")
    if cmap is not None:
        say(f"{prefix}  CMAP {data[cmap:cmap + 0x40].hex()}")
        try:
            first, last, method = r16(cmap + 8), r16(cmap + 0x0A), r16(cmap + 0x0C)
            size = r32(cmap + 4)
            pairs = []
            section_end = min(cmap + size, len(data))
            if method == 0:
                p = cmap + 0x14
                while p + 4 <= section_end and len(pairs) < 65536:
                    code, g = r16(p), r16(p + 2)
                    pairs.append((code, g))
                    p += 4
            elif method == 1:
                for i in range(min(last - first + 1, 65536)):
                    g = r16(cmap + 0x14 + i * 2)
                    if g != 0xFFFF:
                        pairs.append((first + i, g))
            else:
                cnt = r16(cmap + 0x14)
                p = cmap + 0x16
                for _ in range(min(cnt, 2048)):
                    if p + 4 > section_end:
                        break
                    pairs.append((r16(p), r16(p + 2)))
                    p += 4
            say(f"{prefix}  CMAP first=0x{first:x} last=0x{last:x} method={method} "
                f"size=0x{size:x} pairs={len(pairs)}")
            say(f"{prefix}  CMAP map: " + " ".join(f"{c:04x}->{g}" for c, g in pairs[:80]))
            info["cmap"] = pairs
        except Exception as exc:  # noqa: BLE001
            say(f"{prefix}  CMAP parse failed: {exc}")
    cwdh = spots.get("CWDH")
    if cwdh is not None:
        last_glyph = r16(cwdh + 0x0A)
        say(f"{prefix}  CWDH first={r16(cwdh + 8)} last={last_glyph}")
        info["glyphs"] = last_glyph + 1
    return info


def dump_msbt(data, start, say, strings_out):
    if data[start:start + 8] != b"MsgStdBn":
        return
    p = data.find(b"TXT2", start, min(len(data), start + 0x40000))
    if p < 0:
        return
    enc = data[start + 0x0C]
    tsize = u32b(data, p + 4)
    count = u32b(data, p + 0x10)
    say(f"  MSBT @0x{start:x}: enc={enc} TXT2 @0x{p:x} count={count} tsize=0x{tsize:x} "
        f"head={data[start:start + 0x20].hex()}")
    if not (0 < count <= 4000) or tsize > len(data) - p or tsize < 0x14 + count * 4:
        return
    table_end = p + 0x14 + count * 4
    for k in range(count):
        off = u32b(data, p + 0x14 + 4 * k)
        q = p + 0x10 + off
        if not (table_end <= q < p + tsize):
            strings_out.append(f"[{k}] <bad offset 0x{off:x}>")
            continue
        end = min(p + tsize, q + 800)
        s = []
        j = q
        while j + 2 <= end:
            cu = u16b(data, j)
            if cu == 0:
                break
            s.append(chr(cu))
            j += 2
        text = "".join(c if 32 <= ord(c) < 127 else ("\\u%04x" % ord(c)) for c in s)
        strings_out.append(f"[{k}] {text}")


def main():
    src_dir, shots_dir, report_path = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    shots_dir.mkdir(parents=True, exist_ok=True)
    lines = []
    report = report_path.open("w", encoding="utf-8")

    def say(s=""):
        lines.append(s)
        report.write(s + "\n")
        report.flush()

    all_strings = []
    png_count = 0
    budget = 260
    files = sorted(p for p in src_dir.iterdir()
                   if p.is_file() and p.name.endswith(".bin") and not p.name.endswith("_DECOMP.bin"))
    entries = []
    for p in files:
        dec = p.with_name(p.stem + "_DECOMP.bin")
        entries.append((p, dec if dec.is_file() else p))

    sheet_stems = {"lyt_cockpit_cptBA", "lyt_cockpit_cptBA0", "lyt_cockpit_cptDO",
                   "lyt_cockpit_cptVO0", "lyt_cockpit_cptHO2", "lyt_cockpit_cptTO"}

    # The files whose output is needed most go first: the menu fonts and messages, the
    # rule-help pages, the sample icon-font layouts, then select, main and the rest.
    def file_rank(entry):
        name = entry[1].name
        stem = name.replace("_DECOMP.bin", "").replace(".bin", "")
        if stem in sheet_stems:
            return 3
        for rank, prefix in enumerate(("mesg_", "font_", "rulehelp_", "lyt_select_",
                                       "lyt_main_", "lyt_cockpit_")):
            if name.startswith(prefix):
                return rank if rank < 3 else rank + 4
        return 9
    entries.sort(key=file_rank)

    for orig, p in entries:
        print(f"probe: {p.name}", flush=True)
        data = p.read_bytes()
        stem = re.sub(r"[^A-Za-z0-9_.-]", "_", p.stem.replace("_DECOMP", ""))
        say()
        say(f"== {p.name} (from {orig.name}): {len(data)} B, magic {data[:8].hex()}")
        strings = brres_strings(data)
        if strings:
            say(f"    archive table at 0x{strings[0]:x}, end 0x{strings[1]:x}, "
                f"{(strings[1] - strings[0]):d} string bytes")
        # TPL textures
        tpls = scan_tpl(data)
        tpl_names = []
        for ti, tpl in enumerate(tpls):
            nm = name_for_offset(data, strings, strings[0] if strings else None, tpl["off"]) if strings else None
            nm = nm or "?"
            tpl_names.append(nm)
            for j, t in enumerate(tpl["texs"]):
                say(f"    TPL#{ti} @0x{tpl['off']:x} name={nm} tex{j} {t['w']}x{t['h']} "
                    f"fmt={t['fmt']}({FMT_NAMES.get(t['fmt'], '?')})"
                    + (f" pal count={t['pal']['count']} fmt={t['pal']['fmt']}" if t["pal"] else ""))
        # TEX0 textures
        tex0s = scan_tex0(data)
        if tex0s:
            say(f"    TEX0 x{len(tex0s)}")
            for i, t in enumerate(tex0s):
                say(f"      TEX0#{i} off=0x{t['off']:x} name={t['name']} {t['w']}x{t['h']} "
                    f"fmt={t['fmt']}({FMT_NAMES.get(t['fmt'], '?')}) mips={t['mips']} "
                    f"flag={t['flag']} payload={t['payload']} expect={t['expect']} ok={t['ok']}")
        # Embedded RFNT fonts (lyt icon fonts)
        rfnt_count = data.count(b"RFNT")
        finf_count = data.count(b"FINF")
        if rfnt_count or finf_count:
            say(f"    fonts: RFNT x{rfnt_count}, FINF x{finf_count}")
            offs = [m.start() for m in re.finditer(b"RFNT", data)]
            if not offs:
                offs = [m.start() for m in re.finditer(b"FINF", data)]
            for fi, fo in enumerate(offs[:6]):
                try:
                    info = parse_font_sections(data, say, prefix="      ", hint=fo)
                except Exception as exc:  # noqa: BLE001
                    say(f"      font parse failed: {exc}")
                    info = None
                want_sheet = (stem in sheet_stems or stem.startswith(("font_", "rulehelp_")))
                if info and info.get("pages") is not None and want_sheet:
                    cells = []
                    pages = info["pages"]
                    per_img = max(1, info["cols"] * info["rows"])
                    nglyphs = info.get("glyphs") or len(pages) * per_img
                    for g in range(min(nglyphs, 64)):
                        pi = g // per_img
                        if pi >= len(pages):
                            break
                        c = g % per_img
                        col, row = c % info["cols"], c // info["cols"]
                        cells.append(crop_cell(pages[pi], info["img_w"], col * info["cell_w"],
                                               row * info["cell_h"], info["cell_w"], info["cell_h"]))
                    sheet = cells_sheet(cells[:48], scale=2)
                    if sheet and png_count < budget:
                        out = shots_dir / f"fnt__{stem}__{fi}.png"
                        write_png(out, *sheet)
                        png_count += 1
                        say(f"      wrote {out.name} ({len(cells[:48])} glyph cells)")
                # Also write the raw atlas pages for the big menu fonts.
                if info and info.get("pages") and png_count < budget and (
                        info["img_count"] <= 6 or stem.startswith("font_")):
                    for pi, page in enumerate(info["pages"][:2]):
                        out = shots_dir / f"atl__{stem}__{fi}__{pi}.png"
                        write_png(out, info["img_w"], info["img_h"], page)
                        png_count += 1
                        say(f"      wrote {out.name} atlas page {pi}")
        # MSBT messages
        n_msbt = data.count(b"MsgStdBn")
        if n_msbt:
            say(f"    MSBT x{n_msbt}")
            start = 0
            done = 0
            while done < 80:
                start = data.find(b"MsgStdBn", start)
                if start < 0:
                    break
                try:
                    dump_msbt(data, start, say, all_strings)
                except Exception as exc:  # noqa: BLE001
                    say(f"  MSBT @0x{start:x} parse failed: {exc}")
                start += 8
                done += 1
        # ---- PNG output ----
        # TPL textures: decode the icon-ish ones and every TPL in the select/main/rulehelp files.
        want_all = stem.startswith(("rulehelp_", "font_")) or stem in (
            "lyt_select_selMain", "lyt_select_selCha", "lyt_main_main")
        per_file = 0
        for ti, tpl in enumerate(tpls):
            nm = tpl_names[ti]
            for j, t in enumerate(tpl["texs"]):
                if png_count >= budget or per_file >= 12:
                    break
                if t["fmt"] not in (0, 1, 2, 3, 4, 5, 6, 14):
                    continue
                if t["pal"] is not None:
                    continue
                iconish = bool(ICON_WORDS.search(nm or ""))
                if not want_all and not iconish:
                    continue
                if t["w"] * t["h"] > (256 if not iconish else 512) ** 2:
                    continue
                if t["w"] * t["h"] > BUDGET["left"]:
                    continue
                rgba = decode_gx(data, t["off"], t["w"], t["h"], t["fmt"])
                if rgba is None:
                    continue
                spend(t["w"] * t["h"])
                clean = re.sub(r"[^A-Za-z0-9_.-]", "_", nm or f"t{ti}")[:40]
                out = shots_dir / f"tpl__{stem}__{ti}_{j}__{clean}.png"
                write_png(out, t["w"], t["h"], rgba)
                png_count += 1
                per_file += 1
        # TEX0 textures: rulehelp pages and anything small/icon-ish.
        for i, t in enumerate(tex0s):
            if png_count >= budget or not t["ok"]:
                continue
            if t["fmt"] not in (0, 1, 2, 3, 4, 5, 6, 14):
                continue
            if t["w"] * t["h"] > 1024 * 512 or t["w"] * t["h"] > BUDGET["left"]:
                continue
            if not stem.startswith("rulehelp_") and not ICON_WORDS.search(t["name"]):
                continue
            rgba = decode_gx(data, t["off"] + 0x40, t["w"], t["h"], t["fmt"])
            if rgba is None:
                continue
            spend(t["w"] * t["h"])
            out = shots_dir / f"tex__{stem}__{i:02d}__{re.sub(r'[^A-Za-z0-9_.-]', '_', t['name'])[:40]}.png"
            write_png(out, t["w"], t["h"], rgba)
            png_count += 1

    say()
    say(f"== textures written: {png_count}")
    say(f"== message strings: {len(all_strings)}")
    for s in all_strings[:3000]:
        say(s)
    report.close()
    print(f"probe done: {len(lines)} report lines, {png_count} PNGs", flush=True)


if __name__ == "__main__":
    main()
