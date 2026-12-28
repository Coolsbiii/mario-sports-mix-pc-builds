#!/usr/bin/env python3
"""Reads the game's menu fonts (mEn.bin / sEn.bin): how the U8 archive packs them, where
each FINF/TGLP/CWDH/CMAP section really is, how the glyph pages are stored and which
glyphs the PUA icon codes (U+E0xx) map to. Writes decoded pages to PNG for a look.

usage: font-probe.py <out dir> <decompressed font file>...
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("tpl_dump", HERE / "tpl-dump.py")
td = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(td)
_hspec = importlib.util.spec_from_file_location("msm_huf", HERE / "msm-huf.py")
huf = importlib.util.module_from_spec(_hspec)
_hspec.loader.exec_module(huf)


def u16(b, o):
    return int.from_bytes(b[o:o + 2], "big")


def u32(b, o):
    return int.from_bytes(b[o:o + 4], "big")


def hexdump(b, off, n, out):
    for i in range(0, n, 16):
        p = off + i
        if p >= len(b):
            break
        chunk = b[p:p + 16]
        out.append(f"    {p:06x}: {chunk.hex(' ')}")


def cstr(b, off, limit=80):
    end = b.find(b"\0", off, off + limit)
    if end < 0:
        end = min(len(b), off + limit)
    return "".join(chr(c) for c in b[off:end] if 32 <= c < 127)


# --------------------------------------------------------------- U8 archive

def parse_u8(data, out):
    if data[:4] != b"\x55\xaa\x38\x2d":
        out.append(f"  not a U8 archive (magic {data[:4].hex()})")
        return None
    root, hdr_size, data_off = u32(data, 4), u32(data, 8), u32(data, 0xC)
    out.append(f"  U8 root=0x{root:x} hdr=0x{hdr_size:x} data=0x{data_off:x}")
    n = u32(data, root + 8)
    if not (0 < n <= 4096):
        out.append(f"  U8 bad node count {n}")
        return None
    out.append(f"  U8 nodes={n}")
    strtab = root + n * 12
    entries = []
    for i in range(n):
        p = root + i * 12
        typ = data[p]
        name_off = int.from_bytes(data[p + 1:p + 4], "big")
        doff, size = u32(data, p + 4), u32(data, p + 8)
        name = cstr(data, strtab + name_off) if strtab + name_off < len(data) else "?"
        kind = "dir" if typ == 1 else "file"
        out.append(f"    node {i}: {kind} name={name!r} off=0x{doff:x} size=0x{size:x}")
        entries.append(dict(type=typ, name=name, off=doff, size=size))
    return entries


# ------------------------------------------------------------- LZ77 sheets

def lz77(data, off, max_out=8_000_000):
    """Nintendo LZ77 (0x10 / 0x11) at off -> (decompressed, consumed) or None."""
    if off + 4 > len(data) or data[off] not in (0x10, 0x11):
        return None
    typ = data[off]
    size = (data[off + 1] << 16) | (data[off + 2] << 8) | data[off + 3]
    if not (0 < size <= max_out):
        return None
    p = off + 4
    res = bytearray()
    try:
        while len(res) < size:
            flags = data[p]
            p += 1
            for i in range(8):
                if len(res) >= size:
                    break
                if flags & (0x80 >> i):
                    b = (data[p] << 8) | data[p + 1]
                    p += 2
                    nib = b >> 12
                    if typ == 0x11 and nib == 0:
                        len_ = data[p] + 0x12
                        p += 1
                    elif typ == 0x11:
                        len_ = nib + 2
                    else:
                        len_ = nib + 3
                    disp = (b & 0xFFF) + 1
                    if disp > len(res):
                        return None
                    for _ in range(len_):
                        res.append(res[-disp])
                else:
                    res.append(data[p])
                    p += 1
    except IndexError:
        return None
    return bytes(res), p - off


# ------------------------------------------------------------------ CMAP

def glyphs_from_cmap(data, cmap_off, base, out):
    glyph = {}
    off = cmap_off
    seen = set()
    for _ in range(32):
        if off in seen or off + 0x18 > len(data) or data[off:off + 4] != b"CMAP":
            out.append(f"      cmap stop at 0x{off:x}")
            break
        seen.add(off)
        size = u32(data, off + 4)
        first, last, typ = u16(data, off + 8), u16(data, off + 10), u16(data, off + 12)
        nxt = u32(data, off + 16)
        n = 0
        if typ == 0:
            first_idx = u16(data, off + 0x14)
            for i, c in enumerate(range(first, last + 1)):
                glyph[c] = first_idx + i
                n += 1
        elif typ == 1:
            for i, c in enumerate(range(first, last + 1)):
                g = u16(data, off + 0x14 + i * 2)
                if g != 0xFFFF:
                    glyph[c] = g
                    n += 1
        elif typ == 2:
            cnt = u16(data, off + 0x14)
            for i in range(min(cnt, 4096)):
                p = off + 0x16 + i * 4
                if p + 4 > len(data):
                    break
                glyph[u16(data, p)] = u16(data, p + 2)
                n += 1
        else:
            out.append(f"      cmap @0x{off:x} unknown type {typ}")
            break
        pua = sorted(c for c in glyph if 0xE000 <= c <= 0xE0FF)
        out.append(f"      cmap @0x{off:x}: {first:04x}..{last:04x} type={typ} size=0x{size:x} "
                   f"next=0x{nxt:x} entries={n} pua={len(pua)}")
        if pua:
            out.append("        pua: " + " ".join(f"{c:04x}->{glyph[c]}" for c in pua[:64]))
        if not nxt:
            break
        off = base + nxt - 8
    return glyph


# ------------------------------------------------------------------ fonts

def probe_font(data, finf, base, entry_end, stem, fi, out_dir, out):
    x, y, z = u32(data, finf + 0x10), u32(data, finf + 0x14), u32(data, finf + 0x18)
    out.append(f"    FINF @0x{finf:x}: type={data[finf + 8]} enc={data[finf + 15]} "
               f"X=0x{x:x} Y=0x{y:x} Z=0x{z:x}")
    tglp = base + x - 8
    if data[tglp:tglp + 4] != b"TGLP":
        out.append(f"      TGLP not at base+X-8 (0x{tglp:x}): {data[tglp:tglp + 4]!r}")
        return
    size = u32(data, tglp + 4)
    cell_w = data[tglp + 8] + 1
    cell_h = data[tglp + 9] + 1
    tex_size, tex_count, tex_fmt = u32(data, tglp + 12), u16(data, tglp + 16), u16(data, tglp + 18)
    cols, rows = u16(data, tglp + 20), u16(data, tglp + 22)
    w, h = u16(data, tglp + 24), u16(data, tglp + 26)
    tex_off = u32(data, tglp + 28)
    tex_abs = base + tex_off
    avail = min(len(data), base + (entry_end or len(data))) - tex_abs
    out.append(f"      TGLP @0x{tglp:x} size=0x{size:x} cell={cell_w}x{cell_h} "
               f"tex_size=0x{tex_size:x} count={tex_count} fmt=0x{tex_fmt:x} "
               f"cols={cols} rows={rows} img={w}x{h} tex_off=0x{tex_off:x} tex_abs=0x{tex_abs:x}")
    out.append(f"      tex data: {avail} bytes, raw needs {tex_size * tex_count}, "
               f"bytes@tex_abs={data[tex_abs:tex_abs + 24].hex()}")
    fmt = tex_fmt & 0xFF
    pages = []
    comp_lens = []
    if tex_fmt & 0x8000:
        p = tex_abs
        ok = True
        for pg in range(tex_count):
            if p + 4 > len(data):
                out.append(f"      sheet {pg}: out of data")
                ok = False
                break
            plen = u32(data, p)
            payload = data[p + 4:p + 4 + plen]
            if len(payload) != plen or not huf.is_huf(payload):
                out.append(f"      sheet {pg}: bad header len={plen} "
                           f"head={payload[:8].hex()}")
                ok = False
                break
            try:
                dec = huf.decompress(payload)
            except Exception as exc:  # noqa: BLE001
                out.append(f"      sheet {pg}: huffman failed {exc!r}")
                ok = False
                break
            if len(dec) != tex_size:
                out.append(f"      sheet {pg}: decoded {len(dec)} bytes, want {tex_size}")
                ok = False
                break
            pages.append(dec)
            comp_lens.append(plen)
            p += 4 + plen
        used = p - tex_abs
        out.append(f"      huf sheets: {len(pages)}/{tex_count}, used {used} of "
                   f"{avail} bytes, first lens {comp_lens[:6]}")
        if ok and pages:
            raw0 = pages[0]
            try:
                comp = huf.compress(raw0)
                same = huf.decompress(comp) == raw0
                out.append(f"      huf recompress page 0: {len(comp)} bytes "
                           f"(original {4 + comp_lens[0]}), round trip {same}")
            except Exception as exc:  # noqa: BLE001
                out.append(f"      huf compress failed: {exc!r}")
    if not pages:
        rgba = td.decode_gx(data, tex_abs, w, h, fmt)
        if rgba:
            name = f"fdiag_{stem}_{fi}_raw.png"
            td.write_png(out_dir / name, w, h, rgba)
            out.append(f"      wrote {name} raw ({w}x{h} fmt {fmt})")
    else:
        for pg in range(min(2, len(pages))):
            rgba = td.decode_gx(pages[pg], 0, w, h, fmt)
            if rgba:
                name = f"fdiag_{stem}_{fi}_p{pg}.png"
                td.write_png(out_dir / name, w, h, rgba)
                out.append(f"      wrote {name} ({w}x{h} fmt {fmt})")
    glyph = glyphs_from_cmap(data, base + z - 8, base, out)
    out.append(f"      total glyphs mapped: {len(glyph)}")
    pua = sorted(c for c in glyph if 0xE000 <= c <= 0xE0FF)
    if pua and pages:
        per = max(1, cols * rows)
        cw, ch = cell_w, cell_h
        cols_sheet = min(8, len(pua))
        rows_sheet = (len(pua) + cols_sheet - 1) // cols_sheet
        sw, sh = cols_sheet * (cw + 2), rows_sheet * (ch + 2)
        sheet = bytearray(bytes((56, 60, 70, 255)) * (sw * sh))
        cache = {}
        for idx, code in enumerate(pua):
            g = glyph[code]
            pg, cell = g // per, g % per
            if pg >= len(pages):
                continue
            if pg not in cache:
                cache[pg] = td.decode_gx(pages[pg], 0, w, h, fmt)
            rgba = cache[pg]
            if rgba is None:
                continue
            gx = (cell % cols) * cw
            gy = (cell // cols) * ch
            ox = (idx % cols_sheet) * (cw + 2) + 1
            oy = (idx // cols_sheet) * (ch + 2) + 1
            ascii_rows = []
            step_x = max(1, cw // 16)
            step_y = max(1, ch // 18)
            ink_px = 0
            for yy in range(ch):
                sy = gy + yy
                if sy >= h:
                    break
                for xx in range(cw):
                    sx = gx + xx
                    if sx >= w:
                        break
                    si = (sy * w + sx) * 4
                    r, g_, b, a = rgba[si:si + 4]
                    di = ((oy + yy) * sw + ox + xx) * 4
                    if a > 24:
                        # blend the glyph colour over the dark backdrop
                        sheet[di] = (r * a + 56 * (255 - a)) // 255
                        sheet[di + 1] = (g_ * a + 60 * (255 - a)) // 255
                        sheet[di + 2] = (b * a + 70 * (255 - a)) // 255
                        sheet[di + 3] = 255
                        ink_px += 1
            for ry in range(0, ch, step_y):
                line = []
                for rx in range(0, cw, step_x):
                    hit = 0
                    for dy in range(ry, min(ry + step_y, ch)):
                        sy = gy + dy
                        if sy >= h:
                            break
                        for dx in range(rx, min(rx + step_x, cw)):
                            sx = gx + dx
                            if sx >= w:
                                break
                            if rgba[(sy * w + sx) * 4 + 3] > 24:
                                hit += 1
                    line.append("#" if hit >= max(1, (step_x * step_y) // 3) else ".")
                ascii_rows.append("".join(line))
            out.append(f"      cell {idx:02d} {code:04x} glyph={g} ink={ink_px}:")
            out.extend("        " + row for row in ascii_rows)
        name = f"pua_{stem}_{fi}.png"
        td.write_png(out_dir / name, sw, sh, sheet)
        out.append(f"      wrote {name} ({sw}x{sh}, {len(pua)} cells, row-major): "
                   + " ".join(f"{i}:{c:04x}" for i, c in enumerate(pua)))
    # GLGR sheet-length table check
    if comp_lens:
        g_off = base + 0x10
        if data[g_off:g_off + 4] == b"GLGR":
            g_size = u32(data, g_off + 4)
            glgr = data[g_off:g_off + g_size]
            seq = b"".join(x.to_bytes(4, "big") for x in comp_lens)
            pos = glgr.find(seq)
            out.append(f"      GLGR @0x{g_off:x} size=0x{g_size:x} first={glgr[:48].hex()} "
                       f"lens_table_at={pos}")
        else:
            out.append(f"      no GLGR at 0x{g_off:x}: {data[g_off:g_off + 8].hex()}")
    # pointers into the font in the entry preamble
    hits = []
    for cand, label in ((x, "X"), (y, "Y"), (z, "Z"), (tex_off, "tex_off")):
        for delta in (0, -8, 8):
            v = (cand + delta) & 0xFFFFFFFF
            vb = v.to_bytes(4, "big")
            pos = data.find(vb, base, min(finf + 0x40, base + 0x600))
            if pos >= 0:
                hits.append(f"{label}{delta:+d}=0x{v:x}@0x{pos:x}")
    out.append(f"      pointer hits: {', '.join(hits) if hits else 'none'}")


def probe_file(path, out_dir, out):
    data = path.read_bytes()
    stem = path.stem.replace("_DECOMP", "")
    out.append(f"== {path.name}: {len(data)} bytes")
    entries = parse_u8(data, out)
    if entries is None:
        return
    for fi, e in enumerate(entries):
        if e["type"] == 1 or e["size"] == 0:
            continue
        start, end = e["off"], e["off"] + e["size"]
        head = data[start:min(end, start + 0x100)]
        out.append(f"  entry {fi} {e['name']!r} @0x{start:x} size=0x{e['size']:x} "
                   f"head={head[:32].hex()}")
        pos = start
        while True:
            finf = data.find(b"FINF", pos, end)
            if finf < 0:
                break
            pos = finf + 4
            try:
                probe_font(data, finf, start, e["size"], stem, fi, out_dir, out)
            except Exception as exc:  # noqa: BLE001 - keep probing the rest
                out.append(f"    error at FINF 0x{finf:x}: {exc!r}")


def main():
    out_dir = Path(sys.argv[1])
    out_dir.mkdir(parents=True, exist_ok=True)
    files = [Path(a) for a in sys.argv[2:]]
    out = []
    for p in files:
        if p.is_file():
            probe_file(p, out_dir, out)
        else:
            out.append(f"== {p}: missing")
    (out_dir / "fontdiag.txt").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
