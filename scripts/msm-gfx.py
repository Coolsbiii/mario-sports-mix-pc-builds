#!/usr/bin/env python3
"""Drawing and GX image encoding helpers for the Mario Sports Mix PC prompts mod.

Pure standard library: a small 5x7 bitmap font, keyboard-keycap drawing, and encoders
that write RGBA pixels back into GX-tiled Wii texture formats (I4, I8, IA4, IA8,
RGB565, RGB5A3, RGBA8, CMPR), so a patched texture keeps its size and format.
"""

FONT_5X7 = {
    "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "B": (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    "C": (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
    "D": (0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E),
    "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    "F": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    "G": (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0E),
    "H": (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "I": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x1F),
    "J": (0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C),
    "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    "L": (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    "M": (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    "O": (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    "Q": (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
    "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    "T": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    "U": (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "V": (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "W": (0x11, 0x11, 0x11, 0x15, 0x15, 0x15, 0x0A),
    "X": (0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11),
    "Y": (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
    "Z": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
    "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "2": (0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F),
    "3": (0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E),
    "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    "6": (0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E),
    "7": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
    "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C),
    "-": (0x00, 0x00, 0x00, 0x1F, 0x00, 0x00, 0x00),
    "+": (0x00, 0x04, 0x04, 0x1F, 0x04, 0x04, 0x00),
    "=": (0x00, 0x00, 0x1F, 0x00, 0x1F, 0x00, 0x00),
    "!": (0x04, 0x04, 0x04, 0x04, 0x04, 0x00, 0x04),
    "?": (0x0E, 0x11, 0x01, 0x02, 0x04, 0x00, 0x04),
    ".": (0x00, 0x00, 0x00, 0x00, 0x00, 0x0C, 0x0C),
    "/": (0x01, 0x01, 0x02, 0x04, 0x08, 0x10, 0x10),
    " ": (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00),
}

CHAR_W, CHAR_H, CHAR_GAP = 5, 7, 1


def text_size(text, scale=1):
    return (len(text) * (CHAR_W + CHAR_GAP) * scale - CHAR_GAP * scale, CHAR_H * scale)


def put_pixel(buf, w, h, x, y, r, g, b, a):
    if 0 <= x < w and 0 <= y < h:
        i = (y * w + x) * 4
        buf[i:i + 4] = bytes((r, g, b, a))


def draw_text(buf, w, h, x0, y0, text, scale, rgb, bold=False):
    r, g, b = rgb
    for ci, ch in enumerate(text.upper()):
        rows = FONT_5X7.get(ch, FONT_5X7["?"])
        bx = x0 + ci * (CHAR_W + CHAR_GAP) * scale
        for ry in range(7):
            bits = rows[ry]
            for rx in range(5):
                if bits & (0x10 >> rx):
                    wide = scale + (1 if bold else 0)
                    for sy in range(scale):
                        for sx in range(wide):
                            put_pixel(buf, w, h, bx + rx * scale + sx, y0 + ry * scale + sy, r, g, b, 255)


def draw_text_centered(buf, w, h, text, scale, rgb, bold=False):
    tw, th = text_size(text, scale)
    x0 = (w - tw) // 2
    y0 = (h - th) // 2
    draw_text(buf, w, h, x0, y0, text, scale, rgb, bold=bold)


def new_rgba(w, h, rgb=(0, 0, 0), a=0):
    return bytearray(bytes((rgb[0], rgb[1], rgb[2], a)) * (w * h))


def fill_rect(buf, w, h, x0, y0, x1, y1, rgb, a=255):
    r, g, b = rgb
    for y in range(max(0, y0), min(h, y1)):
        for x in range(max(0, x0), min(w, x1)):
            i = (y * w + x) * 4
            buf[i:i + 4] = bytes((r, g, b, a))


def keycap(w, h, label, scale=None, dark=False, mono=False):
    """A keyboard key with the label on it, as an RGBA image of w x h. `mono` draws a
    black-and-white key for single-channel (I4/I8) glyph fonts, where 0 is transparent."""
    buf = new_rgba(w, h)
    if scale is None:
        max_scale = max(1, min((w - 4) // max(1, len(label) * (CHAR_W + CHAR_GAP) - CHAR_GAP),
                               (h - 4) // CHAR_H))
        scale = max(1, min(4, max_scale))
    tw, th = text_size(label, scale)
    if mono:
        body, edge, shade, ink, hi = (255, 255, 255), (110, 110, 110), (190, 190, 190), (0, 0, 0), (255, 255, 255)
    elif dark:
        body, edge, shade, ink, hi = (58, 62, 72), (18, 20, 26), (34, 37, 45), (245, 247, 252), (84, 89, 102)
    else:
        body, edge, shade, ink, hi = (238, 240, 246), (28, 30, 38), (176, 182, 196), (18, 20, 28), (255, 255, 255)
    m = 1  # outer margin
    rad = max(2, min(w, h) // 6)
    for y in range(m, h - m):
        for x in range(m, w - m):
            # rounded corner cut
            cx = min(x - m, w - 1 - m - x)
            cy = min(y - m, h - 1 - m - y)
            if cx < rad and cy < rad and (rad - cx - 1) ** 2 + (rad - cy - 1) ** 2 > (rad + 0.3) ** 2:
                continue
            border = (x < m + 1 or y < m + 1 or x >= w - m - 1 or y >= h - m - 1)
            if border:
                col = edge
            elif y >= h - m - max(2, h // 8):
                col = shade
            elif y == m + 1 and x > m + rad:
                col = hi
            else:
                col = body
            i = (y * w + x) * 4
            buf[i:i + 4] = bytes((col[0], col[1], col[2], 255))
    if label:
        bold = scale == 1 and w >= 24
        tw += 1 if bold else 0
        x0 = (w - tw) // 2
        y0 = (h - th) // 2
        if len(label) > 1 and scale == 1:
            y0 = max(2, y0 - 1)
        draw_text(buf, w, h, x0, y0, label, scale, ink, bold=bold)
    return buf


# ---------------------------------------------------------------- GX encoding

def _rgb888_to_565(r, g, b):
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def _blend(a, b):
    return (a * 5 + b * 3) >> 3


def encode_gx(orig, off, w, h, fmt, rgba):
    """Writes rgba (w*h*4 bytes) into orig at off in the texture's own format and
    tile layout, touching only the w x h pixels (padding bytes stay as they were)."""
    data = bytearray(orig)
    wb8 = (w + 7) >> 3
    wb4 = (w + 3) >> 2

    def px(x, y):
        i = (y * w + x) * 4
        return rgba[i], rgba[i + 1], rgba[i + 2], rgba[i + 3]

    if fmt == 0:  # I4
        for y in range(h):
            for x in range(w):
                r, g, b, a = px(x, y)
                v = 0 if a < 128 else ((r * 77 + g * 150 + b * 29) >> 8) >> 4
                base = off + (((y >> 3) * wb8 + (x >> 3)) << 5)
                blk = ((y & 7) << 3) + (x & 7)
                o = base + (blk >> 1)
                if blk & 1:
                    data[o] = (data[o] & 0xF0) | (v & 15)
                else:
                    data[o] = (data[o] & 0x0F) | ((v & 15) << 4)
    elif fmt == 1:  # I8
        for y in range(h):
            for x in range(w):
                r, g, b, a = px(x, y)
                v = 0 if a < 128 else ((r * 77 + g * 150 + b * 29) >> 8)
                base = off + (((y >> 2) * wb8 + (x >> 3)) << 5)
                data[base + ((y & 3) << 3) + (x & 7)] = v
    elif fmt == 2:  # IA4
        for y in range(h):
            for x in range(w):
                r, g, b, a = px(x, y)
                lum = (r * 77 + g * 150 + b * 29) >> 8
                v = ((a >> 4) << 4) | (lum >> 4)
                base = off + (((y >> 2) * wb8 + (x >> 3)) << 5)
                data[base + ((y & 3) << 3) + (x & 7)] = v
    elif fmt == 3:  # IA8
        for y in range(h):
            for x in range(w):
                r, g, b, a = px(x, y)
                lum = (r * 77 + g * 150 + b * 29) >> 8
                base = ((y >> 2) * wb4 + (x >> 2)) << 4
                o = off + ((base + ((y & 3) << 2) + (x & 3)) << 1)
                data[o], data[o + 1] = a, lum
    elif fmt == 4:  # RGB565
        for y in range(h):
            for x in range(w):
                r, g, b, a = px(x, y)
                v = _rgb888_to_565(r, g, b)
                base = ((y >> 2) * wb4 + (x >> 2)) << 4
                o = off + ((base + ((y & 3) << 2) + (x & 3)) << 1)
                data[o], data[o + 1] = v >> 8, v & 0xFF
    elif fmt == 5:  # RGB5A3
        for y in range(h):
            for x in range(w):
                r, g, b, a = px(x, y)
                if a >= 248:
                    v = 0x8000 | ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3)
                else:
                    a3 = a >> 5
                    v = (a3 << 12) | ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4)
                base = ((y >> 2) * wb4 + (x >> 2)) << 4
                o = off + ((base + ((y & 3) << 2) + (x & 3)) << 1)
                data[o], data[o + 1] = v >> 8, v & 0xFF
    elif fmt == 6:  # RGBA8
        for y in range(h):
            for x in range(w):
                r, g, b, a = px(x, y)
                base = ((y >> 2) * wb4 + (x >> 2)) << 5
                o = off + ((base + (((y & 3) << 2) + (x & 3))) << 1)
                data[o], data[o + 1], data[o + 32], data[o + 33] = a, r, g, b
    elif fmt == 14:  # CMPR
        for ty in range(0, h, 4):
            for tx in range(0, w, 4):
                pixels = []
                for yy in range(4):
                    for xx in range(4):
                        sx, sy = min(tx + xx, w - 1), min(ty + yy, h - 1)
                        pixels.append(px(sx, sy))
                block = _cmpr_block(pixels)
                sdx, tdx = tx >> 2, ty >> 2
                blk = ((((tdx >> 1) * wb8 + (sdx >> 1)) << 2)
                       + (((tdx & 1) << 1) + (sdx & 1))) << 3
                data[off + blk:off + blk + 8] = block
    else:
        raise ValueError(f"unsupported GX format {fmt}")
    return bytes(data)


def _cmpr_block(pixels):
    opaque = [p for p in pixels if p[3] >= 128]
    if not opaque:
        return bytes(8)  # c1 = c2 = 0 -> index 3 is transparent
    # Pick the two colours farthest apart along brightness as endpoints.
    def lum(p):
        return p[0] * 77 + p[1] * 150 + p[2] * 29
    lo = min(opaque, key=lum)
    hi = max(opaque, key=lum)
    c1 = _rgb888_to_565(*lo[:3])
    c2 = _rgb888_to_565(*hi[:3])
    transparent_possible = len(opaque) < 16
    if transparent_possible:
        # c1 <= c2 turns the third palette entry into the transparent colour.
        if c1 > c2:
            c1, c2 = c2, c1
    elif c1 <= c2:
        # Opaque blocks need c1 > c2, else index 3 decodes as transparent.
        if c1 < c2:
            c1, c2 = c2, c1
        elif c1 > 0:
            c2 = c1 - 1
        else:
            c1, c2 = 1, 0
    pal = _cmpr_palette(c1, c2, transparent_possible)
    lines = [0, 0, 0, 0]
    for i, p in enumerate(pixels):
        if p[3] < 128:
            sel = 3 if transparent_possible else 0
        else:
            best, sel = 1 << 30, 0
            for si, (pr, pg, pb, pa) in enumerate(pal):
                if not pa:
                    continue
                d = (p[0] - pr) ** 2 + (p[1] - pg) ** 2 + (p[2] - pb) ** 2
                if d < best:
                    best, sel = d, si
        lines[i >> 2] |= sel << (6 - ((i & 3) << 1))
    return bytes((c1 >> 8, c1 & 0xFF, c2 >> 8, c2 & 0xFF) + tuple(lines))


def _expand5(v):
    return (v << 3) | (v >> 2)


def _expand6(v):
    return (v << 2) | (v >> 4)


# ------------------------------------------------- paletted (CI4 / CI8) art

def palette_value(fmt, r, g, b, a):
    """(r,g,b,a) -> 16-bit palette entry in the TPL palette format (0=IA8, 1=RGB565, 2=RGB5A3)."""
    if fmt == 0:  # IA8
        lum = (r * 77 + g * 150 + b * 29) >> 8
        return (a << 8) | lum
    if fmt == 1:  # RGB565
        return _rgb888_to_565(r, g, b)
    if a >= 248:
        return 0x8000 | ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3)
    a3 = a >> 5
    return (a3 << 12) | ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4)


def quantize(rgba, max_colors):
    """RGBA pixels -> (palette [(r,g,b,a)...], index bytes), with at most max_colors colours:
    the most frequent colours are kept, anything else maps to the nearest of them."""
    n = len(rgba) // 4
    pixels = [bytes(rgba[i * 4:i * 4 + 4]) for i in range(n)]
    counts = {}
    for c in pixels:
        counts[c] = counts.get(c, 0) + 1
    if len(counts) <= max_colors:
        pal = [tuple(c) for c in counts]
        lookup = {c: i for i, c in enumerate(counts)}
        return pal, bytearray(lookup[c] for c in pixels)
    keep = sorted(counts, key=lambda c: -counts[c])[:max_colors]
    pal = [tuple(c) for c in keep]
    lookup = {}
    indices = bytearray(n)
    for i, c in enumerate(pixels):
        j = lookup.get(c)
        if j is None:
            r, g, b, a = c
            best, j = 1 << 30, 0
            for k, (pr, pg, pb, pa) in enumerate(pal):
                d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2 + (a - pa) ** 2
                if d < best:
                    best, j = d, k
            lookup[c] = j
        indices[i] = j
    return pal, indices


def write_palette(data, pal_off, pal_count, pal_fmt, palette):
    for i in range(pal_count):
        r, g, b, a = palette[i] if i < len(palette) else (0, 0, 0, 0)
        v = palette_value(pal_fmt, r, g, b, a)
        data[pal_off + i * 2] = v >> 8
        data[pal_off + i * 2 + 1] = v & 0xFF


def write_ci_indices(orig, off, w, h, fmt, indices):
    """Writes CI4/CI8 palette indices into a GX-tiled texture (same layout as the decoder)."""
    data = bytearray(orig)
    wb8 = (w + 7) >> 3
    if fmt == 8:  # CI4
        for y in range(h):
            for x in range(w):
                base = ((y >> 3) * wb8 + (x >> 3)) << 5
                blk = ((y & 7) << 3) + (x & 7)
                o = off + base + (blk >> 1)
                v = indices[y * w + x] & 0x0F
                if blk & 1:
                    data[o] = (data[o] & 0xF0) | v
                else:
                    data[o] = (data[o] & 0x0F) | (v << 4)
    else:  # CI8
        for y in range(h):
            for x in range(w):
                base = ((y >> 2) * wb8 + (x >> 3)) << 5
                data[off + base + ((y & 3) << 3) + (x & 7)] = indices[y * w + x]
    return bytes(data)


def _cmpr_palette(c1, c2, transparent_possible):
    r1, g1, b1 = _expand5((c1 >> 11) & 31), _expand6((c1 >> 5) & 63), _expand5(c1 & 31)
    r2, g2, b2 = _expand5((c2 >> 11) & 31), _expand6((c2 >> 5) & 63), _expand5(c2 & 31)
    if c1 > c2:
        return [(r1, g1, b1, True), (r2, g2, b2, True),
                ((2 * r2 + r1) // 3, (2 * g2 + g1) // 3, (2 * b2 + b1) // 3, True),
                ((2 * r1 + r2) // 3, (2 * g1 + g2) // 3, (2 * b1 + b2) // 3, True)]
    if transparent_possible:
        return [(r1, g1, b1, True), (r2, g2, b2, True),
                ((r1 + r2) // 2, (g1 + g2) // 2, (b1 + b2) // 2, True),
                (0, 0, 0, False)]
    return [(r1, g1, b1, True), (r2, g2, b2, True),
            ((r1 + r2) // 2, (g1 + g2) // 2, (b1 + b2) // 2, True),
            ((r1 + r2) // 2, (g1 + g2) // 2, (b1 + b2) // 2, True)]
