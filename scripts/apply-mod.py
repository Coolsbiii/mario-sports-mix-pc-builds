#!/usr/bin/env python3
"""Applies the mouse-and-keyboard prompts mod to an extracted Mario Sports Mix disc.

Every Wii button prompt the game draws is redrawn as the mouse or keyboard control that
does the same job on the PC port (see scripts/controllers.ini):

  * the menu and dialog fonts (mEn.bin / sEn.bin, BRFNA archives whose glyph sheets are
    Huffman-compressed) have their PUA icon glyphs (U+E0xx) replaced with keycaps,
  * message strings that name a Wii button ("A Button", "shake the Wii Remote") say the
    PC control instead,
  * tutorial and menu button textures (tut_*, me_btn_minus_00, ...) become keycaps.

Textures are patched in place; a font file is re-laid out (its TGLP sheets are Huffman
re-compressed and the following sections shifted), compressed again with n.exe from
MSM-Deluxe-Tools, and the disc's file table is rebuilt when a file's size changed.

usage: apply-mod.py <extracted disc folder> --ndir <folder with n.exe> [--wine PATH]
                    [--preview DIR] [--verbose]
"""
import argparse
import importlib.util
import re
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gfx = _load("msm_gfx", "msm-gfx.py")
huf = _load("msm_huf", "msm-huf.py")
disc = _load("msm_disc", "msm-disc.py")

FMT_NAMES = {0: "I4", 1: "I8", 2: "IA4", 3: "IA8", 4: "RGB565", 5: "RGB5A3", 6: "RGBA8",
             8: "CI4", 9: "CI8", 14: "CMPR"}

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


def put32b(b, o, v):
    b[o:o + 4] = int(v).to_bytes(4, "big")


# --------------------------------------------------------------- GX images

def decode_gx(data, off, w, h, fmt, palette=None):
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
                    out[i:i + 4] = bytes(((v & 15) * 17, (v & 15) * 17, (v & 15) * 17, (v >> 4) * 17))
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
        elif fmt == 8:  # CI4
            for y in range(h):
                for x in range(w):
                    base = ((y >> 3) * wb8 + (x >> 3)) << 5
                    blk = ((y & 7) << 3) + (x & 7)
                    idx = (data[off + base + (blk >> 1)] >> (0 if blk & 1 else 4)) & 0xF
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes(palette[idx])
        elif fmt == 9:  # CI8
            for y in range(h):
                for x in range(w):
                    base = ((y >> 2) * wb8 + (x >> 3)) << 5
                    idx = data[off + base + ((y & 3) << 3) + (x & 7)]
                    i = (y * w + x) * 4
                    out[i:i + 4] = bytes(palette[idx])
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


def palette_rgba(data, pal):
    entries = []
    if pal["fmt"] == 0:  # IA8
        for i in range(pal["count"]):
            a, l = data[pal["off"] + i * 2], data[pal["off"] + i * 2 + 1]
            entries.append((l, l, l, a))
    elif pal["fmt"] == 1:  # RGB565
        for i in range(pal["count"]):
            val = (data[pal["off"] + i * 2] << 8) | data[pal["off"] + i * 2 + 1]
            r5, g6, b5 = (val >> 11) & 31, (val >> 5) & 63, val & 31
            entries.append(((r5 << 3) | (r5 >> 2), (g6 << 2) | (g6 >> 4),
                            (b5 << 3) | (b5 >> 2), 255))
    else:  # RGB5A3
        for i in range(pal["count"]):
            val = (data[pal["off"] + i * 2] << 8) | data[pal["off"] + i * 2 + 1]
            if val & 0x8000:
                r5, g5, b5 = (val >> 10) & 31, (val >> 5) & 31, val & 31
                entries.append(((r5 << 3) | (r5 >> 2), (g5 << 3) | (g5 >> 2),
                                (b5 << 3) | (b5 >> 2), 255))
            else:
                a3, r4, g4, b4 = (val >> 12) & 7, (val >> 8) & 15, (val >> 4) & 15, val & 15
                entries.append((r4 * 17, g4 * 17, b4 * 17,
                                (a3 << 5) | (a3 << 2) | (a3 >> 1)))
    while len(entries) < 256:
        entries.append((0, 0, 0, 0))
    return entries


def blit_rgba(dst, dw, dh, src, sw, sh, x0, y0):
    for y in range(sh):
        ty = y0 + y
        if not (0 <= ty < dh):
            continue
        for x in range(sw):
            tx = x0 + x
            if not (0 <= tx < dw):
                continue
            si = (y * sw + x) * 4
            di = (ty * dw + tx) * 4
            dst[di:di + 4] = src[si:si + 4]


def draw_keycap_into(rgba, w, h, x0, y0, cw, ch, label, mono=False):
    cap = gfx.keycap(cw, ch, label, mono=mono)
    blit_rgba(rgba, w, h, cap, cw, ch, x0, y0)


# --------------------------------------------------------------- TPL textures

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
            if not (0 < w <= 2048 and 0 < h <= 2048 and 0 < doff < n - z and fmt <= 15):
                okay = False
                break
            pal = None
            if ph:
                if z + ph + 12 > n:
                    okay = False
                    break
                pal = dict(count=u16b(data, z + ph),
                           fmt=u32b(data, z + ph + 4),
                           off=z + u32b(data, z + ph + 8))
            texs.append(dict(w=w, h=h, fmt=fmt, off=z + doff, pal=pal))
        if okay and texs:
            out.append(dict(off=z, texs=texs))
    return out


def brres_strings(data):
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


def tpl_names(data, tpls):
    strings = brres_strings(data)
    names = []
    for tpl in tpls:
        nm = None
        if strings:
            parts = data[strings[1]:].split(b"\0")
            for i in range((strings[1] - strings[0]) // 12 + 1):
                e = strings[0] + i * 12
                if e + 12 > len(data):
                    break
                if u32b(data, e + 4) == tpl["off"] and i < len(parts):
                    clean = "".join(chr(c) for c in parts[i] if 32 <= c < 127)
                    if clean:
                        nm = clean
                        break
        names.append(nm)
    return names


def paint_texture(data, t, label):
    """Replaces a TPL texture with a keycap (handles paletted CI4/CI8 too)."""
    w, h, fmt = t["w"], t["h"], t["fmt"]
    if fmt not in (0, 1, 2, 3, 4, 5, 6, 8, 9, 14):
        return False
    pal = t.get("pal")
    if fmt in (8, 9):
        if not pal or pal["fmt"] not in (0, 1, 2):
            return False
        palette = palette_rgba(data, pal)
        rgba = decode_gx(data, t["off"], w, h, fmt, palette)
        if rgba is None:
            return False
        cap = gfx.keycap(w, h, label, mono=(pal["fmt"] == 0))
        for i in range(len(rgba)):
            rgba[i] = cap[i]
        entries, indices = gfx.quantize(rgba, max(2, min(pal["count"], 256)))
        gfx.write_palette(data, pal["off"], pal["count"], pal["fmt"], entries)
        new = gfx.write_ci_indices(data, t["off"], w, h, fmt, indices)
        data[:] = new
        return True
    rgba = decode_gx(data, t["off"], w, h, fmt)
    if rgba is None:
        return False
    cap = gfx.keycap(w, h, label, mono=fmt in (0, 1, 2))
    for i in range(len(rgba)):
        rgba[i] = cap[i]
    new = gfx.encode_gx(data, t["off"], w, h, fmt, rgba)
    data[:] = new
    return True


# TPL textures that are button prompts, by name (and size where the same name means
# something different in another layout).
TPL_RULES = [
    (r"^me_btn_minus_00$", "-", (40, 40)),
    (r"^me_btn_plus_00$", "=", (40, 40)),
    (r"^me_btn_top_00$", "=", (40, 40)),
    (r"^tut_btn_one_00$", "LMB", None),
    (r"^tut_btn_one_02$", "1", None),
    (r"^tut_btn_two_00$", "1", None),
    (r"^tut_btn_two_01$", "2", None),
    (r"^tut_B_button_00$", "2", None),
    (r"^tut_B_button_01$", "RMB", None),
    (r"^tut_B_button_02$", "RMB", None),
    (r"^tut_B_button_03$", "RMB", None),
    (r"^tut_cross_key_00$", "RMB", None),
    (r"^tut_cross_key_01$", "WASD", None),
    (r"^tut_C_button_01$", "WASD", None),
    (r"^me_ope_btn_A_00$", "LMB", (44, 44)),
    (r"^me_ope_btn_two_00$", "2", None),
    (r"^me_ope_cross_key_00$", "WASD", None),
    (r"^me_ope_cross_key_01$", "WASD", None),
    (r"^me_ope_stick$", "WASD", None),
    (r"^me_ope_stick_01$", "WASD", None),
]


def patch_tpls(stem, data, preview_dir=None, verbose=False):
    notes = []
    if b"\x00\x20\xaf\x30" not in data:
        return notes
    tpls = scan_tpl(data)
    if not tpls:
        return notes
    names = tpl_names(data, tpls)
    for ti, tpl in enumerate(tpls):
        nm = names[ti] or ""
        base = nm[:-4] if nm.lower().endswith(".tpl") else nm
        for pat, label, size in TPL_RULES:
            if not re.search(pat, base, re.I):
                continue
            for j, t in enumerate(tpl["texs"]):
                if size and (t["w"], t["h"]) != size:
                    continue
                if paint_texture(data, t, label):
                    notes.append(f"tpl:{nm}->{label}")
                    if preview_dir is not None and len(notes) <= 12:
                        pal = t.get("pal")
                        rgba = decode_gx(data, t["off"], t["w"], t["h"], t["fmt"],
                                         palette_rgba(data, pal) if t["fmt"] in (8, 9) else None)
                        if rgba is not None:
                            write_png(preview_dir / f"prev_tpl_{stem}_{ti}_{j}_{label}.png",
                                      t["w"], t["h"], rgba)
    return notes


def write_png(path, w, h, rgba):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgba[y * w * 4:(y + 1) * w * 4]

    def chunk(tag, payload):
        return (len(payload).to_bytes(4, "big") + tag + payload
                + (zlib.crc32(tag + payload) & 0xFFFFFFFF).to_bytes(4, "big"))

    path.write_bytes(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", w.to_bytes(4, "big") + h.to_bytes(4, "big")
                             + bytes((8, 6, 0, 0, 0)))
                     + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
                     + chunk(b"IEND", b""))


# --------------------------------------------------------------- messages (MSBT)

# Strings that name a Wii button outright.
TEXT_EXACT = {
    "HOME": "H",
    "HOME Button": "H",
}

# Substrings in longer sentences; every replacement is shorter than what it replaces, so
# the string still fits its slot and the MSBT offsets table never has to change.
TEXT_SUB = [
    ("A Button", "LMB"),
    ("B Button", "RMB"),
    ("C Button", "C"),
    ("Z Button", "Z"),
    ("1 Button", "1"),
    ("2 Button", "2"),
    ("- Button", "-"),
    ("+ Button", "="),
    ("HOME Button", "H"),
    ("shake the Wii Remote", "press Q"),
    ("shake the \nWii Remote", "press Q"),
    ("shake the\nWii Remote", "press Q"),
    ("shake the Wii \nRemote", "press Q"),
    ("shake the Wii\nRemote", "press Q"),
    ("shake the \nWii \nRemote", "press Q"),
    ("shake the\nWii\nRemote", "press Q"),
]


def apply_text_rules(text):
    if text in TEXT_EXACT:
        return TEXT_EXACT[text]
    for old, new in TEXT_SUB:
        if old in text:
            text = text.replace(old, new)
    return text


def parse_txt2(entry, e0, e1, debug=None):
    """Finds the TXT2 section of an MSBT entry and returns a list of
    (start_off, slot_end, text), or None."""
    t = entry.find(b"TXT2", e0, e1)
    if t < 0 or t + 0x20 > e1:
        return None
    tsize = u32b(entry, t + 4)
    t_end = min(t + tsize, e1)
    if tsize < 0x18 or t_end > e1:
        return None
    count = u32b(entry, t + 0x10)
    if not (0 < count < 20000) or t + 0x14 + count * 4 > t_end:
        return None
    offsets = [u32b(entry, t + 0x14 + i * 4) for i in range(count)]
    # The offsets are measured from the TXT2 count word (TXT2 + 0x10).
    for base_kind, base in (("c10", t + 0x10), ("area", t + 0x14 + count * 4),
                            ("t14", t + 0x14), ("t", t)):
        starts = [base + o for o in offsets]
        bad = None
        for i, s in enumerate(starts):
            if s < t or s >= t_end:
                bad = f"range[{i}]={s - t:#x}"
                break
            p = s
            while p + 2 <= t_end:
                if entry[p] == 0 and entry[p + 1] == 0:
                    break
                p += 2
            else:
                bad = f"nonul[{i}]={s - t:#x}"
                break
        if debug is not None and bad is None:
            debug["bases"][base_kind] = debug["bases"].get(base_kind, 0) + 1
        if bad is not None:
            if debug is not None and base_kind == "c10":
                debug["why"] = bad
                debug["offs"] = [f"{o:#x}" for o in offsets[:16]]
            continue
        order = sorted(set(starts))
        strings = []
        for s in starts:
            k = order.index(s)
            slot_end = order[k + 1] if k + 1 < len(order) else t_end
            p = s
            while p + 2 <= t_end and (entry[p] or entry[p + 1]):
                p += 2
            raw = bytes(entry[s:p])
            try:
                text = raw.decode("utf-16-be")
            except UnicodeDecodeError:
                text = raw.decode("utf-16-be", errors="replace")
            strings.append((s, slot_end, text))
        return strings
    return None


def patch_msbt_file(data, notes, verbose=False):
    entries = disc.u8_entries(bytes(data))
    if entries is None:
        notes.append("msbt: not a U8 archive")
        return False
    replaced = 0
    scanned = 0
    parsed_files = 0
    total_strings = 0
    failed = 0
    pua = {}
    samples = []
    debug = {"bases": {}, "why": "", "offs": []}
    for e in entries:
        if e["type"] != 0 or e["size"] < 0x20:
            continue
        e0, e1 = e["off"], e["off"] + e["size"]
        if data[e0:e0 + 8] != b"MsgStdBn":
            continue
        scanned += 1
        parsed = parse_txt2(data, e0, e1, debug)
        if parsed is None:
            failed += 1
            if failed <= 2:
                t = data.find(b"TXT2", e0, e1)
                if t >= 0 and t + 0x30 < e1:
                    notes.append(f"msbt:failed {e['name']} t={t - e0} "
                                 f"tsize={u32b(data, t + 4):#x} count={u32b(data, t + 0x10)} "
                                 f"why={debug['why']} offs={','.join(debug['offs'])} "
                                 f"safehdr={bytes(data[t:t + 0x18]).hex()}")
                else:
                    notes.append(f"msbt:failed {e['name']} no TXT2")
            continue
        parsed_files += 1
        for s, slot_end, text in parsed:
            total_strings += 1
            for ch in text:
                if 0xE000 <= ord(ch) <= 0xE0FF:
                    pua[ord(ch)] = pua.get(ord(ch), 0) + 1
            if len(samples) < 6 and ("Button" in text or "Wii" in text):
                samples.append(repr(text[:40]))
            new = apply_text_rules(text)
            if new == text:
                continue
            blob = new.encode("utf-16-be") + b"\0\0"
            if len(blob) > slot_end - s:
                if verbose and len(samples) < 12:
                    samples.append("SKIP:" + repr(text[:30]))
                continue
            data[s:s + len(blob)] = blob
            replaced += 1
    notes.append(f"msbt:{replaced} replaced, {total_strings} strings in {parsed_files}/"
                 f"{scanned} files parsed ({failed} failed) bases={debug['bases']}")
    if samples:
        notes.append("msbt:samples " + " | ".join(samples))
    if pua:
        notes.append("pua-used:" + ",".join(f"{c:04x}x{n}" for c, n in sorted(pua.items())))
    return replaced > 0


# --------------------------------------------------------------- fonts (BRFNA)

# PUA icon codes -> which Wii button they draw (from the fonts' PUA sheets). The same
# codes mean the same buttons in both mEn and sEn.
ICON_CODES = {
    0xE041: "d-pad",
    0xE042: "a",
    0xE043: "b",
    0xE044: "home",
    0xE045: "plus",
    0xE046: "minus",
    0xE047: "1",
    0xE048: "2",
    0xE049: "stick",
    0xE04A: "c",
    0xE04B: "z",
    0xE06C: "shake",
}


def parse_cmap_chain(body, cmap_off):
    glyph = {}
    off = cmap_off
    seen = set()
    for _ in range(48):
        if off in seen or off + 0x18 > len(body) or body[off:off + 4] != b"CMAP":
            break
        seen.add(off)
        first, last, typ = u16b(body, off + 8), u16b(body, off + 10), u16b(body, off + 12)
        nxt = u32b(body, off + 0x10)
        if typ == 0:
            first_idx = u16b(body, off + 0x14)
            for i, c in enumerate(range(first, last + 1)):
                glyph[c] = first_idx + i
        elif typ == 1:
            for i, c in enumerate(range(first, last + 1)):
                g = u16b(body, off + 0x14 + i * 2)
                if g != 0xFFFF:
                    glyph[c] = g
        elif typ == 2:
            cnt = u16b(body, off + 0x14)
            for i in range(min(cnt, 4096)):
                p = off + 0x16 + i * 4
                if p + 4 > len(body):
                    break
                glyph[u16b(body, p)] = u16b(body, p + 2)
        else:
            break
        if not nxt:
            break
        off = nxt - 8
    return glyph


def patch_brfna(body, notes, preview_dir=None, verbose=False, tag=""):
    """Patches the PUA icon glyphs of one BRFNA font. Returns the new bytes."""
    if body[:4] != b"RFNA":
        return body
    pos = 0
    while True:
        finf = body.find(b"FINF", pos)
        if finf < 0:
            break
        pos = finf + 4
        x, y, z = u32b(body, finf + 0x10), u32b(body, finf + 0x14), u32b(body, finf + 0x18)
        tglp = x - 8
        cwdh = y - 8
        cmap0 = z - 8
        if not (0 <= tglp < cwdh <= len(body)) or body[tglp:tglp + 4] != b"TGLP":
            if verbose:
                notes.append(f"font: TGLP not at 0x{tglp:x}")
            continue
        cell_w = body[tglp + 8] + 1
        cell_h = body[tglp + 9] + 1
        tex_size, tex_count = u32b(body, tglp + 12), u16b(body, tglp + 16)
        tex_fmt = u16b(body, tglp + 18)
        cols, rows = u16b(body, tglp + 20), u16b(body, tglp + 22)
        img_w, img_h = u16b(body, tglp + 24), u16b(body, tglp + 26)
        tex_abs = u32b(body, tglp + 28)
        if not (tex_fmt & 0x8000):
            continue
        fmt = tex_fmt & 0xFF
        if fmt not in (0, 1, 2, 3, 6, 14):
            notes.append(f"font: fmt {fmt} unsupported")
            continue
        pages, payloads, plens = [], [], []
        p = tex_abs
        ok = True
        for pg in range(tex_count):
            if p + 4 > len(body):
                ok = False
                break
            plen = u32b(body, p)
            payload = bytes(body[p + 4:p + 4 + plen])
            if len(payload) != plen or not huf.is_huf(payload):
                ok = False
                break
            try:
                dec = huf.decompress(payload)
            except Exception:  # noqa: BLE001
                ok = False
                break
            if len(dec) != tex_size:
                ok = False
                break
            pages.append(dec)
            payloads.append(payload)
            plens.append(plen)
            p += 4 + plen
        if not ok or not pages:
            notes.append("font: sheet unpack failed")
            continue
        glyph = parse_cmap_chain(body, cmap0)
        if not glyph:
            continue
        per = max(1, cols * rows)
        edits = {}
        for code, button in ICON_CODES.items():
            g = glyph.get(code)
            if g is None or button not in KEYCAPS:
                continue
            pg, cell = g // per, g % per
            if pg >= len(pages):
                continue
            edits.setdefault(pg, []).append((code, cell, KEYCAPS[button]))
        if not edits:
            continue
        rgba_pages = {}
        for pg, items in edits.items():
            rgba = decode_gx(pages[pg], 0, img_w, img_h, fmt)
            if rgba is None:
                continue
            rgba_pages[pg] = rgba
            for code, cell, label in items:
                cx = (cell % cols) * cell_w
                cy = (cell // cols) * cell_h
                draw_keycap_into(rgba, img_w, img_h, cx, cy, cell_w, cell_h, label,
                                 mono=fmt in (0, 1))
                notes.append(f"font:{code:04x}->{label}")
                if preview_dir is not None and len(notes) <= 24:
                    rgba_cell = bytearray(cell_w * cell_h * 4)
                    for yy in range(cell_h):
                        sy = cy + yy
                        if sy >= img_h:
                            break
                        for xx in range(cell_w):
                            sx = cx + xx
                            if sx >= img_w:
                                break
                            si = (sy * img_w + sx) * 4
                            di = (yy * cell_w + xx) * 4
                            rgba_cell[di:di + 4] = rgba[si:si + 4]
                    write_png(preview_dir / f"prev_font_{tag}_{code:04x}_{label}.png",
                              cell_w, cell_h, rgba_cell)
        if not rgba_pages:
            continue
        new_payloads = list(payloads)
        new_plens = list(plens)
        for pg, rgba in rgba_pages.items():
            page = gfx.encode_gx(pages[pg], 0, img_w, img_h, fmt, rgba)
            comp = huf.compress(page)
            if huf.decompress(comp) != page:
                notes.append(f"font: page {pg} round trip mismatch")
                continue
            new_payloads[pg] = comp
            new_plens[pg] = len(comp)
        new_data = bytearray()
        for plen, payload in zip(new_plens, new_payloads):
            new_data += int(plen).to_bytes(4, "big")
            new_data += payload
        head = bytearray(body[tglp:tex_abs])
        new_tglp = head + new_data
        put32b(new_tglp, 4, len(new_tglp))
        old_len = cwdh - tglp
        delta = len(new_tglp) - old_len
        if delta == 0 and bytes(new_tglp) == bytes(body[tglp:cwdh]):
            continue
        new_body = bytearray()
        new_body += body[:tglp]
        new_body += new_tglp
        new_body += body[cwdh:]
        if delta:
            put32b(new_body, finf + 0x14, u32b(body, finf + 0x14) + delta)
            put32b(new_body, finf + 0x18, u32b(body, finf + 0x18) + delta)
            put32b(new_body, 8, u32b(body, 8) + delta)
            c = cmap0 + delta
            seen = set()
            while 0 <= c < len(new_body) - 0x18 and new_body[c:c + 4] == b"CMAP" and c not in seen:
                seen.add(c)
                nxt = u32b(new_body, c + 0x10)
                if not nxt:
                    break
                put32b(new_body, c + 0x10, nxt + delta)
                c = nxt + delta - 8
            cw = cwdh + delta
            if new_body[cw:cw + 4] == b"CWDH":
                nxt = u32b(new_body, cw + 0x0C)
                if 0 < nxt < len(new_body):
                    put32b(new_body, cw + 0x0C, nxt + delta)
        if plens != new_plens:
            seq = b"".join(v.to_bytes(4, "big") for v in plens)
            gpos = new_body.find(seq, 0x10, finf)
            if gpos >= 0:
                new_seq = b"".join(v.to_bytes(4, "big") for v in new_plens)
                new_body[gpos:gpos + len(seq)] = new_seq
            else:
                notes.append("font: GLGR sheet table not found")
        body = bytes(new_body)
    return body


def patch_font_file(data, notes, preview_dir=None, verbose=False, stem=""):
    entries = disc.u8_entries(bytes(data))
    if entries is None:
        return False
    bodies = {}
    for e in entries:
        if e["type"] != 0 or e["size"] < 0x20:
            continue
        raw = bytes(data[e["off"]:e["off"] + e["size"]])
        if raw[:4] != b"RFNA":
            continue
        tag = re.sub(r"[^A-Za-z0-9]+", "", f"{stem}{e['index']}")[:16]
        new = patch_brfna(raw, notes, preview_dir, verbose, tag=tag)
        if new != raw:
            bodies[e["index"]] = new
    if not bodies:
        return False
    data[:] = disc.rebuild_u8(bytes(data), bodies)
    return True


# --------------------------------------------------------------- main

def process_target(task):
    path, kind, disc_dir, n, preview_dir, verbose = task
    raw = path.read_bytes()
    compressed = raw[:1] == b"@"
    dec = None
    notes = []
    stem = path.stem.replace("_DECOMP", "")
    try:
        if compressed:
            dec = disc.decompress(n, path)
            data = bytearray(dec.read_bytes())
        else:
            data = bytearray(raw)
        if kind == "tpl":
            notes = patch_tpls(stem, data, preview_dir, verbose)
            patched = bool(notes)
        elif kind == "font":
            patched = patch_font_file(data, notes, preview_dir, verbose, stem=stem)
        else:
            patched = patch_msbt_file(data, notes, verbose)
    except (Exception, SystemExit) as exc:  # noqa: BLE001
        patched = False
        notes.append(f"error: {exc}")
        if verbose:
            import traceback
            traceback.print_exc()
    if patched:
        try:
            if compressed:
                dec.write_bytes(bytes(data))
                disc.compress(n, dec, path)
                dec.unlink()
            else:
                path.write_bytes(bytes(data))
        except (Exception, SystemExit) as exc:  # noqa: BLE001
            patched = False
            notes.append(f"error writing back: {exc}")
    elif dec is not None and dec.exists():
        dec.unlink()
    return path, patched, notes


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("disc", type=Path, help="extracted disc folder (sys/, files/)")
    parser.add_argument("--ndir", required=True, help="folder holding n.exe")
    parser.add_argument("--wine", help="wine to run n.exe with (Linux); omit on Windows")
    parser.add_argument("--preview", type=Path, help="write PNG previews of the patches here")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--jobs", type=int, default=0, help="parallel file workers")
    args = parser.parse_args()
    disc_dir = args.disc
    if not (disc_dir / "sys" / "fst.bin").is_file():
        raise SystemExit(f"{disc_dir} isn't an extracted disc folder")
    if args.preview:
        args.preview.mkdir(parents=True, exist_ok=True)
    n = disc.N(args.ndir, args.wine)

    targets = []
    lyt = disc_dir / "files" / "lyt" / "lc10_UsEn"
    if lyt.is_dir():
        targets += [(p, "tpl") for p in sorted(lyt.rglob("*.bin"))]
    for extra in ("mEn.bin", "sEn.bin"):
        p = disc_dir / "files" / "menu" / "font" / extra
        if p.is_file():
            targets.append((p, "font"))
    mesg = disc_dir / "files" / "menu" / "mesg" / "UsEn.bin"
    if mesg.is_file():
        targets.append((mesg, "msbt"))

    import os
    from concurrent.futures import ThreadPoolExecutor
    jobs = args.jobs or min(4, max(1, os.cpu_count() or 2))
    tasks = [(path, kind, disc_dir, n, args.preview, args.verbose) for path, kind in targets]
    results = []
    if jobs > 1 and len(tasks) > 1:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            results = list(pool.map(process_target, tasks))
    else:
        results = [process_target(t) for t in tasks]

    changed = 0
    for path, patched, notes in results:
        if patched:
            changed += 1
            summary = ", ".join(notes[:6])
            more = f" (+{len(notes) - 6})" if len(notes) > 6 else ""
            print(f"{path.relative_to(disc_dir)}: {summary}{more}", flush=True)
        for line in notes:
            if line.startswith(("pua-used:", "msbt:", "font: GLGR", "font: sheet",
                                "font: fmt", "font: page", "error")):
                print(f"  {path.name}: {line}", flush=True)
    if changed:
        moved = disc.rebuild_disc_layout(disc_dir)
        disc.verify_disc_layout(disc_dir)
        print(f"disc layout rebuilt, {moved} files moved")
    print(f"done: patched {changed} of {len(targets)} files")
    if changed == 0:
        raise SystemExit("apply-mod: nothing was patched")


if __name__ == "__main__":
    main()
