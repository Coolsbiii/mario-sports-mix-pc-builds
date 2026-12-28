#!/usr/bin/env python3
"""Decodes chosen TPL textures from the decompressed menu files to PNG (with their palettes).

usage: tpl-dump.py <probe-in dir> <out dir>
"""
import re
import sys
import zlib
from pathlib import Path

BUDGET = {"left": 500_000}
FMT_NAMES = {0: "I4", 1: "I8", 2: "IA4", 3: "IA8", 4: "RGB565", 5: "RGB5A3", 6: "RGBA8",
             8: "CI4", 9: "CI8", 10: "CI14X2", 14: "CMPR"}
BLOCK = {0: (8, 8), 1: (8, 4), 2: (8, 4), 3: (4, 4), 4: (4, 4), 5: (4, 4), 6: (4, 4),
         8: (8, 8), 9: (8, 4), 10: (4, 4), 14: (8, 8)}
BPP = {0: 4, 1: 8, 2: 8, 3: 16, 4: 16, 5: 16, 6: 32, 8: 4, 9: 8, 10: 16, 14: 4}

# Which textures to look at: file stem -> regex on the TPL name
TARGETS = {
    "lyt_select_selMain": r"^(me_btn_(minus|back|plus|top|F_|Mii|B_|C_)|me_back_ico|me_add_|me_base_A|"
                          r"me_icon_|me_ope_|me_cursor_A|me_A_button|me_Z_button|me_cha_mii|me_recom_)",
    "lyt_select_selCha": r"^(me_A_button|me_btn_|me_back_ico|me_add_|me_base_|me_icon_|me_cursor)",
    "lyt_select_selMii": r"^(me_btn_|me_add_|me_base_|me_A_button|me_btn_H|me_btn_minus|me_btn_plus)",
    "lyt_select_selMult": r"^(me_btn_|me_A_button|me_back_ico|me_add_)",
    "lyt_select_selExNo": r"^(me_btn_|me_A_button|me_icon_|me_ope_)",
    "lyt_select_selEnt": r"^(me_btn_|me_A_button|me_btn_D|me_controller|me_remocon)",
    "lyt_select_selOpt": r"^(me_btn_|me_A_button|me_add_)",
    "lyt_cockpit_cptBA": r"^(me_A_button_01|me_Z_button_00|me_base_e_0|me_remocon_arrow_03_2|me_nunchaku)",
    "lyt_cockpit_cptBA0": r"^(me_A_button_04|me_back_ico_0|me_btn_back_0[23]|me_btn_minus|me_btn_plus|"
                          r"me_icon_BACK|me_icon_CAMERA|tut_A_button_00|tut_B_button_0[0-3]|tut_btn_one_0|"
                          r"tut_btn_two_0|tut_C_button_01|tut_plus_button_03|tut_cross_key_00|tut_remocon_tate$|"
                          r"me_ope_btn_A_00|me_ope_plus|me_ope_stick|me_ope_cross_key_01|me_ope_cont_updown|"
                          r"me_ope_yaji_down$)",
    "lyt_cockpit_cptDO": r"^(me_A_button_01|me_btn_|me_icon_BACK)",
}


def u16b(b, o):
    return int.from_bytes(b[o:o + 2], "big")


def u32b(b, o):
    return int.from_bytes(b[o:o + 4], "big")


def decode_gx(data, off, w, h, fmt, palette=None):
    out = bytearray(w * h * 4)
    wb8 = (w + 7) >> 3
    wb4 = (w + 3) >> 2

    def put(i, r, g, b, a):
        out[i:i + 4] = bytes((r, g, b, a))

    if fmt == 0:  # I4
        for y in range(h):
            for x in range(w):
                base = ((y >> 3) * wb8 + (x >> 3)) << 5
                blk = ((y & 7) << 3) + (x & 7)
                v = ((data[off + base + (blk >> 1)] >> (0 if blk & 1 else 4)) & 0xF) * 17
                put((y * w + x) * 4, v, v, v, v)
    elif fmt == 1:  # I8
        for y in range(h):
            for x in range(w):
                base = ((y >> 2) * wb8 + (x >> 3)) << 5
                v = data[off + base + ((y & 3) << 3) + (x & 7)]
                put((y * w + x) * 4, v, v, v, v)
    elif fmt == 2:  # IA4
        for y in range(h):
            for x in range(w):
                base = ((y >> 2) * wb8 + (x >> 3)) << 5
                v = data[off + base + ((y & 3) << 3) + (x & 7)]
                put((y * w + x) * 4, (v & 15) * 17, (v & 15) * 17, (v & 15) * 17, (v >> 4) * 17)
    elif fmt == 3:  # IA8
        for y in range(h):
            for x in range(w):
                base = ((y >> 2) * wb4 + (x >> 2)) << 4
                o = off + ((base + ((y & 3) << 2) + (x & 3)) << 1)
                a, l = data[o], data[o + 1]
                put((y * w + x) * 4, l, l, l, a)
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
                put((y * w + x) * 4, *px)
    elif fmt == 6:  # RGBA8
        for y in range(h):
            for x in range(w):
                base = ((y >> 2) * wb4 + (x >> 2)) << 5
                o = off + ((base + (((y & 3) << 2) + (x & 3))) << 1)
                a, r, g, b = data[o], data[o + 1], data[o + 32], data[o + 33]
                put((y * w + x) * 4, r, g, b, a)
    elif fmt == 8:  # CI4
        for y in range(h):
            for x in range(w):
                base = ((y >> 3) * wb8 + (x >> 3)) << 5
                blk = ((y & 7) << 3) + (x & 7)
                idx = (data[off + base + (blk >> 1)] >> (0 if blk & 1 else 4)) & 0xF
                put((y * w + x) * 4, *palette[idx])
    elif fmt == 9:  # CI8
        for y in range(h):
            for x in range(w):
                base = ((y >> 2) * wb8 + (x >> 3)) << 5
                idx = data[off + base + ((y & 3) << 3) + (x & 7)]
                put((y * w + x) * 4, *palette[idx])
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
                put((y * w + x) * 4, *px)
    else:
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

    path.write_bytes(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", w.to_bytes(4, "big") + h.to_bytes(4, "big")
                             + bytes((8, 6, 0, 0, 0)))
                     + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
                     + chunk(b"IEND", b""))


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


def main():
    src_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = []
    written = 0
    by_stem = {}
    for p in sorted(src_dir.iterdir()):
        if not p.name.endswith(".bin"):
            continue
        stem = p.stem.replace("_DECOMP", "")
        if stem not in TARGETS:
            continue
        # prefer the decompressed copy for a stem, whichever of the two was listed first
        if stem not in by_stem or p.stem.endswith("_DECOMP"):
            by_stem[stem] = p
    for stem in sorted(by_stem):
        dec = by_stem[stem]
        data = dec.read_bytes()
        regex = TARGETS[stem]
        tpls = scan_tpl(data)
        names = tpl_names(data, tpls)
        lines.append(f"== {stem}: {len(tpls)} tpls")
        for ti, tpl in enumerate(tpls):
            nm = names[ti] or ""
            if not re.search(regex, nm):
                continue
            t = tpl["texs"][0]
            if t["fmt"] not in (0, 1, 2, 3, 4, 5, 6, 8, 9, 14):
                lines.append(f"  skip {nm} fmt {t['fmt']}")
                continue
            px = t["w"] * t["h"]
            if px > BUDGET["left"]:
                lines.append(f"  later {nm} {t['w']}x{t['h']} (budget)")
                continue
            pal = palette_rgba(data, t["pal"]) if t["fmt"] in (8, 9) else None
            if t["fmt"] in (8, 9) and t["pal"] is None:
                lines.append(f"  skip {nm} CI without palette")
                continue
            rgba = decode_gx(data, t["off"], t["w"], t["h"], t["fmt"], pal)
            if rgba is None:
                continue
            BUDGET["left"] -= px
            clean = re.sub(r"[^A-Za-z0-9_.-]", "_", nm)
            out = out_dir / f"dump__{stem}__{clean}.png"
            write_png(out, t["w"], t["h"], rgba)
            written += 1
            lines.append(f"  wrote {clean} {t['w']}x{t['h']} {FMT_NAMES.get(t['fmt'], t['fmt'])}")
    (out_dir / "dump.txt").write_text("\n".join(lines) + "\n")
    print(f"tpl-dump: {written} pngs, budget left {BUDGET['left']}", flush=True)


if __name__ == "__main__":
    main()
