#!/usr/bin/env python3
"""Nintendo DS/Wii Huffman compression (8-bit "HUF8", magic 0x28) used by the game's
BRFNA (RFNA) font sheets.

Ported from CUE's Nintendo DS/GBA compressors (huffman.c, GPLv3), which is the only
reference implementation that encodes the 8-bit mode correctly: the tree is a flat byte
array in breadth-first order where leaves hold their symbol and inner nodes hold a 6-bit
distance to their children (reordered by an update pass so every offset fits). The
compressed stream is a 4-byte header (magic, 24-bit little-endian size), the tree bytes
and 32-bit little-endian words of bits read MSB-first.

usage (self-test): msm-huf.py <file>   -> prints decompressed/recompressed sizes
"""
import sys


HUF_LCHAR = 0x80
HUF_RCHAR = 0x40
HUF_NEXT = 0x3F


def is_huf(data, off=0):
    return off + 5 <= len(data) and data[off] in (0x24, 0x28)


def decompress(pak):
    """Huffman-decodes a Nintendo HUF4/HUF8 stream (header included) to bytes."""
    if not is_huf(pak):
        raise ValueError("not a Huffman stream")
    num_bits = pak[0] & 0x0F
    raw_len = int.from_bytes(pak[0:4], "little") >> 8
    tree = pak[4:]
    tree_len = (tree[0] + 1) << 1
    if 4 + tree_len > len(pak):
        raise ValueError("Huffman tree truncated")
    out = bytearray(raw_len)
    p = 4 + tree_len
    raw = 0
    pos = tree[1]
    nxt = 0
    code = 0
    mask4 = 0
    nbits = 0
    while raw < raw_len:
        mask4 >>= 1
        if not mask4:
            if p + 3 >= len(pak):
                break
            code = int.from_bytes(pak[p:p + 4], "little")
            p += 4
            mask4 = 0x80000000
        nxt += ((pos & HUF_NEXT) + 1) << 1
        if not (code & mask4):
            ch = pos & HUF_LCHAR
            pos = tree[nxt]
        else:
            ch = pos & HUF_RCHAR
            pos = tree[nxt + 1]
        if ch:
            out[raw] = pos & 0xFF
            raw += 1
            pos = tree[1]
            nxt = 0
    return bytes(out[:raw])


class _Node:
    __slots__ = ("symbol", "weight", "leafs", "dad", "lson", "rson")

    def __init__(self, symbol=0, weight=0, leafs=0, lson=None, rson=None):
        self.symbol = symbol
        self.weight = weight
        self.leafs = leafs
        self.dad = None
        self.lson = lson
        self.rson = rson


def compress(raw, num_bits=8):
    """Huffman-encodes raw bytes in the 8-bit (magic 0x28) Nintendo format."""
    max_symbols = 1 << num_bits
    freqs = [0] * max_symbols
    for ch in raw:
        freqs[ch] += 1
    num_leafs = sum(1 for f in freqs if f)
    if num_leafs < 2:
        if num_leafs == 1:
            for i in range(max_symbols):
                if freqs[i]:
                    freqs[i] = 1
                    break
        while num_leafs < 2:
            for i in range(max_symbols):
                if not freqs[i]:
                    freqs[i] = 2
                    break
            num_leafs += 1
    num_nodes = (num_leafs << 1) - 1

    tree = []
    for i in range(max_symbols):
        if freqs[i]:
            tree.append(_Node(symbol=i, weight=freqs[i], leafs=1))
    while len(tree) < num_nodes:
        lnode = rnode = None
        lweight = rweight = 0
        for node in tree:
            if node.dad is None:
                if not lweight or node.weight < lweight:
                    rweight, rnode = lweight, lnode
                    lweight, lnode = node.weight, node
                elif not rweight or node.weight < rweight:
                    rweight, rnode = node.weight, node
        n = _Node(symbol=len(tree) - num_leafs + max_symbols,
                  weight=lnode.weight + rnode.weight, leafs=lnode.leafs + rnode.leafs,
                  lson=lnode, rson=rnode)
        lnode.dad = rnode.dad = n
        tree.append(n)
    root = tree[num_nodes - 1]

    max_nodes = (((num_leafs - 1) | 1) + 1) << 1
    size = max_nodes + 16
    codetree = [0] * size
    codemask = [0] * size
    codetree[0] = (num_leafs - 1) | 1

    def create_branch(node, p, q):
        if node.leafs <= HUF_NEXT + 1:
            stack = [None] * (2 * node.leafs + 2)
            s = r = 0
            stack[r] = node
            r += 1
            while s < r:
                cur = stack[s]
                s += 1
                if cur.leafs == 1:
                    if s == 1:
                        codetree[p] = cur.symbol
                        codemask[p] = 0xFF
                    else:
                        codetree[q] = cur.symbol
                        codemask[q] = 0xFF
                        q += 1
                else:
                    mask = 0
                    if cur.lson.leafs == 1:
                        mask |= HUF_LCHAR
                    if cur.rson.leafs == 1:
                        mask |= HUF_RCHAR
                    if s == 1:
                        codetree[p] = (r - s) >> 1
                        codemask[p] = mask
                    else:
                        codetree[q] = (r - s) >> 1
                        codemask[q] = mask
                        q += 1
                    stack[r] = cur.lson
                    r += 1
                    stack[r] = cur.rson
                    r += 1
        else:
            mask = 0
            if node.lson.leafs == 1:
                mask |= HUF_LCHAR
            if node.rson.leafs == 1:
                mask |= HUF_RCHAR
            codetree[p] = 0
            codemask[p] = mask
            if node.lson.leafs <= node.rson.leafs:
                l_leafs = create_branch(node.lson, q, q + 2)
                create_branch(node.rson, q + 1, q + (l_leafs << 1))
                codetree[q + 1] = l_leafs - 1
            else:
                r_leafs = create_branch(node.rson, q + 1, q + 2)
                create_branch(node.lson, q, q + (r_leafs << 1))
                codetree[q] = r_leafs - 1
        return node.leafs

    def update_code_tree():
        max_ = (codetree[0] + 1) << 1
        i = 1
        while i < max_:
            if codemask[i] != 0xFF and codetree[i] > HUF_NEXT:
                if (i & 1) and codetree[i - 1] == HUF_NEXT:
                    i -= 1
                    inc = 1
                elif not (i & 1) and codetree[i + 1] == HUF_NEXT:
                    i += 1
                    inc = 1
                else:
                    inc = codetree[i] - HUF_NEXT
                n1 = (i >> 1) + 1 + codetree[i]
                n0 = n1 - inc
                l1 = n1 << 1
                l0 = n0 << 1
                tmp0 = (codetree[l1], codetree[l1 + 1])
                tmp1 = (codemask[l1], codemask[l1 + 1])
                j = l1
                while j > l0:
                    codetree[j] = codetree[j - 2]
                    codetree[j + 1] = codetree[j - 1]
                    codemask[j] = codemask[j - 2]
                    codemask[j + 1] = codemask[j - 1]
                    j -= 2
                codetree[l0], codetree[l0 + 1] = tmp0
                codemask[l0], codemask[l0 + 1] = tmp1
                codetree[i] -= inc
                for j in range(i + 1, l0):
                    if codemask[j] != 0xFF:
                        k = (j >> 1) + 1 + codetree[j]
                        if n0 <= k < n1:
                            codetree[j] += 1
                if codemask[l0] != 0xFF:
                    codetree[l0] += inc
                if codemask[l0 + 1] != 0xFF:
                    codetree[l0 + 1] += inc
                for j in range(l0 + 2, l1 + 2):
                    if codemask[j] != 0xFF:
                        k = (j >> 1) + 1 + codetree[j]
                        if k > n1:
                            codetree[j] -= 1
                i = (i | 1) - 2
            i += 1

    create_branch(root, 1, 2)
    update_code_tree()
    i = (codetree[0] + 1) << 1
    while i > 1:
        i -= 1
        if codemask[i] != 0xFF:
            codetree[i] |= codemask[i]

    codes = {}
    for leaf in tree[:num_leafs]:
        bits = []
        n = leaf
        while n.dad is not None:
            bits.append(0 if n.dad.lson is n else 1)
            n = n.dad
        bits.reverse()
        codes[leaf.symbol] = bits

    tree_len = (codetree[0] + 1) << 1
    out = bytearray()
    out += (0x20 + num_bits).to_bytes(1, "little")
    out += len(raw).to_bytes(3, "little")
    out += bytes(c & 0xFF for c in codetree[:tree_len])

    # pack bits MSB-first into 32-bit little-endian words (bit 31 first)
    words = []
    addr = 0
    word = 0
    for b in raw:
        for bit in codes[b]:
            word |= bit << (31 - addr)
            addr += 1
            if addr == 32:
                words.append(word)
                word = 0
                addr = 0
    if addr:
        words.append(word)
    for w in words:
        out += w.to_bytes(4, "little")
    return bytes(out)


def main():
    data = open(sys.argv[1], "rb").read()
    raw = decompress(data)
    print(f"decompressed {len(data)} -> {len(raw)} bytes")
    back = compress(raw)
    print(f"recompressed -> {len(back)} bytes, round trip "
          f"{'OK' if decompress(back) == raw else 'MISMATCH'}")


if __name__ == "__main__":
    main()
