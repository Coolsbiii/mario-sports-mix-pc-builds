#!/usr/bin/env python3
"""Applies the mouse-and-keyboard prompts mod to an extracted Mario Sports Mix disc.

Every Wii button icon the game draws (the B badge on menu buttons, the embedded icon
fonts the HUD and the how-to-play texts use) is redrawn as the mouse or keyboard
control that does the same job on the PC port (see scripts/controllers.ini): A is the
left mouse button, B the right, and so on.

Icons live in the game's own files as pixels inside TPL / TEX0 textures and RFNT icon
font atlases. They are patched in place: same dimensions, same GX format, same byte
size, so nothing in the archives moves. The LH-compressed files are unpacked and
repacked with n.exe from MSM-Deluxe-Tools, and the disc's file table is rebuilt when a
repacked file's size changed.

usage: apply-mod.py <extracted disc folder> --ndir <folder with n.exe> [--wine PATH]
                    [--preview DIR] [--only lyt] [--verbose]
"""
import argparse
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gfx = _load("msm_gfx", "msm-gfx.py")
disc = _load("msm_disc", "msm-disc.py")

FMT_NAMES = {0: "I4", 1: "I8", 2: "IA4", 3: "IA8", 4: "RGB565", 5: "RGB5A3", 6: "RGBA8",
             14: "CMPR"}
BPP = {0: 4, 1: 8, 2: 8, 3: 16, 4: 16, 5: 16, 6: 32, 14: 4}

# The PC controls (scripts/controllers.ini) for each Wii button the game draws:
# mouse left = A, mouse right = B, and the keyboard for the rest.
KEYCAPS = {
    "a": "LMB", "b": "RMB", "1": "1", "2": "2", "plus": "=", "minus": "-",
    "home": "H", "shake": "Q", "d-pad": "WASD", "stick": "WASD", "point": "MOUSE",
    "c": "C", "z": "Z", "l": "X", "r": "C", "zl": "Z", "zr": "V",
}


def u16b(b, o):
    return int.from_bytes(b[o:o + 2], "big")


def u32b(b, o):
    return int.from_bytes(b[o:o + 4], "big")


def decode_gx(data, off, w, h, fmt):
    """GX-tiled texture -> RGBA bytes (w*h*4). Mirrors the probe's decoder."""
    out = bytearray(w * h * 4)
    wb8 = (w + 7) >> 3
    wb4 = (w + 3) >> 2
    try:
        if fmt == 0:  # I4
            for y in range(h):
                for x in range(w):
                    base = ((y >> 3) * wb8 + (x >> 3)) << 5
                    blk = ((y & 7) << 3) + (x & 7)
                    v = ((data[off + base + (blk >> 1)] >> (0 if blk & 1 else 4)) & 0xF) * 17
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


def blit_cell(page, page_w, page_h, cell, x0, y0, cell_w, cell_h):
    """Copies an RGBA cell into the page at (x0, y0) and clears the rest of the page
    cell rect (the glyph cell is the whole cell_w x cell_h box)."""
    for y in range(cell_h):
        for x in range(cell_w):
            si = (y * cell_w + x) * 4
            di = ((y0 + y) * page_w + x0 + x) * 4
            page[di:di + 4] = cell[si:si + 4]


# --------------------------------------------------------------- file formats

def scan_tpl(data):
    out = []
    pos, n = 0, len(data)
    while True:
        z = data.find(b"\x00\x20\xaf\x30", pos)
        if z < 0:
            break
        pos = z + 4
        if z + 0x14 > n:
            continue
        ntex, table = u32b(data, z + 4), u32b(data, z + 8)
        if not (1 <= ntex <= 32) or not (0x0C <= table <= 0x100):
            continue
        texs, okay = [], True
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
            texs.append(dict(w=w, h=h, fmt=fmt, off=z + doff, pal=bool(ph)))
        if okay and texs:
            out.append(dict(off=z, texs=texs))
    return out


def scan_tex0(data):
    out = []
    pos, n = 0, len(data)
    while True:
        z = data.find(b"TEX0", pos)
        if z < 0:
            break
        pos = z + 4
        if z + 0x40 > n:
            continue
        size, ver = u32b(data, z + 4), u32b(data, z + 8)
        if not (0x40 <= size <= n - z) or not (1 <= ver <= 3):
            continue
        w, h = u16b(data, z + 0x1C), u16b(data, z + 0x1E)
        fmt = data[z + 0x23]
        out.append(dict(off=z, size=size, w=w, h=h, fmt=fmt, flag=u32b(data, z + 0x18)))
    return out


def scan_fonts(data):
    """Every embedded RFNT font: its TGLP atlas pages and the CMAP code -> glyph map."""
    fonts = []
    for m in re.finditer(b"RFNT", data):
        rfnt = m.start()
        finf = data.find(b"FINF", rfnt, rfnt + 0x200)
        if finf < 0:
            continue
        bom = data[rfnt + 4:rfnt + 6]
        order = "little" if bom == b"\xff\xfe" else "big"

        def r16(o):
            return int.from_bytes(data[o:o + 2], order)

        def r32(o):
            return int.from_bytes(data[o:o + 4], order)

        x, y, z = r32(finf + 0x10), r32(finf + 0x14), r32(finf + 0x18)
        spots = {}
        for name, rel in (("TGLP", x), ("CWDH", y), ("CMAP", z)):
            for base in (finf, rfnt, 0):
                p = base + rel
                if 0 <= p <= len(data) - 4 and data[p:p + 4] == name.encode():
                    spots[name] = p
                    break
        if "TGLP" not in spots:
            p = data.find(b"TGLP", rfnt)
            if p >= 0:
                spots["TGLP"] = p
        tglp = spots["TGLP"]
        font = dict(rfnt=rfnt, tglp=tglp,
                    cell_w=data[tglp + 8], cell_h=data[tglp + 9],
                    img_size=r32(tglp + 0x0C), img_count=r16(tglp + 0x10),
                    fmt=r16(tglp + 0x12) & 0xFF,
                    cols=r16(tglp + 0x14), rows=r16(tglp + 0x16),
                    img_w=r16(tglp + 0x18), img_h=r16(tglp + 0x1A),
                    tex_off=r32(tglp + 0x1C), cmap={})
        cwdh = spots.get("CWDH")
        if cwdh is not None:
            font["glyphs"] = r16(cwdh + 0x0A) + 1
        cmap = spots.get("CMAP")
        if cmap is not None:
            first, last, method = r16(cmap + 8), r16(cmap + 0x0A), r16(cmap + 0x0C)
            size = r32(cmap + 4)
            if method == 0:
                p = cmap + 0x14
                while p + 4 <= cmap + size:
                    font["cmap"][r16(p)] = r16(p + 2)
                    p += 4
            elif method == 1:
                for i in range(min(last - first + 1, 65536)):
                    g = r16(cmap + 0x14 + i * 2)
                    if g != 0xFFFF:
                        font["cmap"][first + i] = g
            else:
                cnt = r16(cmap + 0x14)
                p = cmap + 0x16
                for _ in range(min(cnt, 4096)):
                    if p + 4 > len(data):
                        break
                    font["cmap"][r16(p)] = r16(p + 2)
                    p += 4
        fonts.append(font)
    return fonts


def font_page_off(font, page):
    return font["tglp"] + font["tex_off"] + page * font["img_size"]


def font_glyph_rect(font, glyph):
    """(page, x, y) of a glyph index in the font's TGLP atlas."""
    per = max(1, font["cols"] * font["rows"])
    page = glyph // per
    c = glyph % per
    return page, (c % font["cols"]) * font["cell_w"], (c // font["cols"]) * font["cell_h"]


def paint_keycap(data, font, glyph, label, dark=False):
    """Replaces one glyph cell of an RFNT icon font with a drawn keycap."""
    per = max(1, font["cols"] * font["rows"])
    page = glyph // per
    if page >= font["img_count"] or font["fmt"] not in (0, 1, 2, 3, 4, 5, 6, 14):
        return False
    _, gx, gy = font_glyph_rect(font, glyph)
    cw, ch = font["cell_w"], font["cell_h"]
    base = font_page_off(font, page)
    # Decode only the cell's rows via the full page decode (pages are small).
    rgba = decode_gx(data, base, font["img_w"], font["img_h"], font["fmt"])
    if rgba is None:
        return False
    cap = gfx.keycap(cw, ch, label, dark=dark)
    blit_cell(rgba, font["img_w"], font["img_h"], cap, gx, gy, cw, ch)
    new = gfx.encode_gx(data, base, font["img_w"], font["img_h"], font["fmt"], rgba)
    data[:] = new
    return True


def paint_texture(data, t, label, dark=False, full=False):
    """Replaces a TPL/TEX0 texture's pixels with a keycap (or with full keycap art)."""
    w, h, fmt = t["w"], t["h"], t["fmt"]
    if fmt not in (0, 1, 2, 3, 4, 5, 6, 14):
        return False
    rgba = decode_gx(data, t["off"], w, h, fmt)
    if rgba is None:
        return False
    if full:
        cap = gfx.keycap(w, h, label, dark=dark)
        for i in range(len(rgba)):
            rgba[i] = cap[i]
    else:
        cap = gfx.keycap(w, h, label, dark=dark)
        for i in range(len(rgba)):
            rgba[i] = cap[i]
    new = gfx.encode_gx(data, t["off"], w, h, fmt, rgba)
    data[:] = new
    return True


def compress_png_preview(path, w, h, rgba):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgba[y * w * 4:(y + 1) * w * 4]
    import zlib

    def chunk(tag, payload):
        return (len(payload).to_bytes(4, "big") + tag + payload
                + (zlib.crc32(tag + payload) & 0xFFFFFFFF).to_bytes(4, "big"))

    path.write_bytes(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", w.to_bytes(4, "big") + h.to_bytes(4, "big")
                             + bytes((8, 6, 0, 0, 0)))
                     + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
                     + chunk(b"IEND", b""))
