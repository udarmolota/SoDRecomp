"""Finds code and data of State of Decay's base executable in its title update's image, to
move the config's addresses and the runtime's hooks to the update's build (after DAORecomp's
scripts/match_build.py and pair_data.py).

Images are xexdump's output (image.bin + info.txt, base 0x82000000): analysis/base, and
analysis/tu, the base default.xex with the update's default.xexp applied.

A function is matched by its words with what moves with the layout masked out (branch
offsets, the 16-bit immediates of address-forming instructions). Functions with one such
match in each image are anchors; the ones between two anchors pair by their order when both
images have the same number there. A function that changed is then looked for by the longest
run of its words that occurs once in the update. A code address inside a function with an
inline jump table (whose words are addresses, so the bodies differ) is taken at the same
offset when the update's function has the same size and the same instruction there. Data is
matched through an instruction pair (lis + low part) at the same position in a matched
function. Check each match that isn't "exact" by hand.

usage: match_build.py <address>...     one line per address (function, code or data)
       match_build.py --all <out.txt>  every .pdata function: "<base> <update> <how> <size>"
"""
import bisect
import os
import re
import struct
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
BASE = 0x82000000
# addi, addis, ori, and loads/stores: the low 16 bits move with the layout.
IMM16 = {14, 15, 24, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55,
         58, 62}


def mask(word):
    op = word >> 26
    if op == 18:            # b/bl
        return word & 0xFC000003
    if op == 16:            # bc
        return word & 0xFFFF0003
    if op in IMM16:
        return word & 0xFFFF0000
    return word


class Image:
    def __init__(self, variant):
        folder = os.path.join(ROOT, 'analysis', variant)
        self.data = open(os.path.join(folder, 'image.bin'), 'rb').read()
        info = open(os.path.join(folder, 'info.txt')).read()
        self.sections = {m.group(1): (int(m.group(2), 16), int(m.group(3), 16))
                         for m in re.finditer(r'^section (\S+) \w+ (0x[0-9A-F]+) (0x[0-9A-F]+)', info, re.M)}
        self.code = [self.sections['.text'], self.sections['PSFD00']]
        self.words = struct.unpack_from(f'>{len(self.data) // 4}I', self.data)
        # The image with every code word masked (data words kept), for byte searches.
        out = list(self.words)
        for lo, size in self.code:
            first = (lo - BASE) // 4
            for i in range(first, first + size // 4):
                out[i] = mask(out[i])
        self.masked = struct.pack(f'>{len(out)}I', *out)
        lo, size = self.sections['.pdata']
        self.pdata = []
        for o in range(lo, lo + size, 8):
            start, packed = struct.unpack_from('>II', self.data, o - BASE)
            if start:
                self.pdata.append((start, ((packed >> 8) & 0x3FFFFF) * 4))
        self.pdata.sort()
        self.starts = [s for s, _ in self.pdata]

    def u32(self, a):
        return self.words[(a - BASE) // 4]

    def is_code(self, a):
        return any(lo <= a < lo + size for lo, size in self.code)

    def body(self, start, size):
        return self.masked[start - BASE:start - BASE + size]

    def func_of(self, a):
        i = bisect.bisect_right(self.starts, a) - 1
        if i >= 0 and self.pdata[i][0] <= a < self.pdata[i][0] + self.pdata[i][1]:
            return self.pdata[i]
        return None

    def find_all(self, pattern, limit=3):
        """Word-aligned code addresses of a masked byte pattern."""
        hits, i = [], self.masked.find(pattern)
        while i != -1 and len(hits) < limit:
            if i % 4 == 0 and self.is_code(BASE + i):
                hits.append(BASE + i)
            i = self.masked.find(pattern, i + 1)
        return hits


V1 = Image('base')
TU = Image(os.environ.get('SOD_TU_VARIANT', 'tu'))


def all_functions():
    """{base start: (update start or None, how)} for every .pdata function, without scanning."""
    by_body = {}
    for j, (start, size) in enumerate(TU.pdata):
        by_body.setdefault(TU.body(start, size), []).append(j)
    base_count = {}
    for start, size in V1.pdata:
        key = V1.body(start, size)
        base_count[key] = base_count.get(key, 0) + 1
    # Anchors: a body that occurs once in each image; then the longest run of them that is
    # in order in both (a stray equal body elsewhere doesn't break the pairing).
    candidates = []
    for i, (start, size) in enumerate(V1.pdata):
        key = V1.body(start, size)
        hits = by_body.get(key)
        if hits and len(hits) == 1 and base_count[key] == 1:
            candidates.append((i, hits[0]))
    tails, links, back = [], [], {}
    for n, (i, j) in enumerate(candidates):
        k = bisect.bisect_left(tails, j)
        if k == len(tails):
            tails.append(j)
            links.append(n)
        else:
            tails[k] = j
            links[k] = n
        back[n] = links[k - 1] if k else None
    chain, n = [], links[-1] if links else None
    while n is not None:
        chain.append(candidates[n])
        n = back[n]
    chain.reverse()
    result = {V1.pdata[i][0]: (TU.pdata[j][0], 'exact') for i, j in chain}
    edges = [(-1, -1)] + chain + [(len(V1.pdata), len(TU.pdata))]
    for (i0, j0), (i1, j1) in zip(edges, edges[1:]):
        for d in range(1, i1 - i0):
            bs, bz = V1.pdata[i0 + d]
            if i1 - i0 != j1 - j0:
                result[bs] = (None, f'gap:{i1 - i0 - 1}v{j1 - j0 - 1}')
                continue
            ts, tz = TU.pdata[j0 + d]
            same = V1.body(bs, bz) == TU.body(ts, tz)
            result[bs] = (ts, 'exact' if same else ('order:samesize' if bz == tz else f'order:size{tz:X}'))
    return result


def scan_function(start, size):
    """A function the pairing left out: its whole body, or its longest run found once."""
    pattern = V1.body(start, size)
    hits = TU.find_all(pattern, limit=8)
    if len(hits) == 1:
        return hits[0], 'exact'
    if len(hits) > 1:
        return None, 'ambiguous: ' + ' '.join(f'{h:08X}' for h in hits)
    count = size // 4
    for length in (64, 32, 16, 8):
        if length > count:
            continue
        for offset in range(0, count - length + 1, max(1, length // 2)):
            found = TU.find_all(pattern[offset * 4:(offset + length) * 4], limit=2)
            if len(found) == 1:
                return found[0] - offset * 4, f'partial:{length}/{count}@{offset}'
    return None, 'none'


def formed(img, start, size):
    """{(index of the lis, distance to the low part): address formed} in a function."""
    out = {}
    count = size // 4
    first = (start - BASE) // 4
    for i in range(count):
        x = img.words[first + i]
        if x >> 26 == 15 and (x >> 16) & 0x1F == 0:
            rd = (x >> 21) & 0x1F
            hi = x & 0xFFFF
            for k in range(1, min(16, count - i)):
                y = img.words[first + i + k]
                if y >> 26 in IMM16 and (y >> 16) & 0x1F == rd:
                    lo = y & 0xFFFF
                    if y >> 26 == 24:   # ori: not sign-extended
                        out[(i, k)] = ((hi << 16) | lo) & 0xFFFFFFFF
                    else:
                        out[(i, k)] = ((hi << 16) + (lo - 0x10000 if lo & 0x8000 else lo)) & 0xFFFFFFFF
                if y >> 26 in (14, 15) and (y >> 21) & 0x1F == rd and (y >> 16) & 0x1F != rd:
                    break
    return out


def data_map(pairs):
    """{base data address: {update address: votes}} from the exactly matched functions."""
    votes = {}
    for start, size in V1.pdata:
        hit, how = pairs.get(start, (None, ''))
        if hit is None or how != 'exact':
            continue
        a, b = formed(V1, start, size), formed(TU, hit, size)
        for key, va in a.items():
            vb = b.get(key)
            if vb is not None:
                votes.setdefault(va, {})
                votes[va][vb] = votes[va].get(vb, 0) + 1
    return votes


def match(address, pairs, votes):
    if not V1.is_code(address):
        def best(a):
            ranked = sorted(votes[a].items(), key=lambda kv: -kv[1])
            return ranked[0][0], ' '.join(f'{x:08X}x{n}' for x, n in ranked[:3])
        if address in votes:
            hit, shown = best(address)
            return hit, 'data, votes ' + shown
        near = [(address - a, a) for a in votes if 0 <= address - a < 0x400]
        if not near:
            return None, 'no code forms this address'
        d, a = min(near)
        hit, shown = best(a)
        return hit + d, f'data via {a:08X}+{d:#x}, votes ' + shown
    f = V1.func_of(address)
    if not f:
        # No .pdata (a frameless leaf): a window of code around it.
        for before, after in ((0, 24), (8, 24), (16, 16), (0, 12), (8, 8)):
            lo = address - 4 * before - BASE
            found = TU.find_all(V1.masked[lo:lo + 4 * (before + after)], limit=2)
            if len(found) == 1:
                return found[0] + 4 * before, f'window -{before}+{after} (no .pdata)'
        return None, 'none (no .pdata)'
    hit, how = pairs.get(f[0], (None, 'none'))
    if hit is None:
        hit, how = scan_function(*f)
    if hit is None:
        return None, f'function {f[0]:08X}: {how}'
    offset = address - f[0]
    if how != 'exact' and offset:
        g = TU.func_of(hit)
        same_word = V1.u32(address) == TU.u32(hit + offset) or mask(V1.u32(address)) == mask(TU.u32(hit + offset))
        if not (g and g[0] == hit and g[1] == f[1] and same_word):
            return None, f'function {f[0]:08X} -> {hit:08X} ({how}), but the offset can\'t be trusted'
        how += ', same size and instruction'
    return hit + offset, how + (f', function {f[0]:08X} -> {hit:08X}' if offset else '')


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    pairs = all_functions()
    if args[0] == '--all':
        counts = {}
        with open(args[1], 'w', newline='\n') as out:
            for start, size in V1.pdata:
                hit, how = pairs[start]
                kind = how.split(':')[0]
                counts[kind] = counts.get(kind, 0) + 1
                out.write(f'{start:08X} {hit:08X} {how} {size:X}\n' if hit else f'{start:08X} -------- {how} {size:X}\n')
        print(f'{len(V1.pdata)} functions in the base image, {len(TU.pdata)} in the update:',
              ', '.join(f'{k} {v}' for k, v in sorted(counts.items())))
        return
    addresses = [int(a, 16) for a in args]
    votes = data_map(pairs) if any(not V1.is_code(a) for a in addresses) else {}
    for address in addresses:
        hit, how = match(address, pairs, votes)
        print(f'{address:08X} -> {hit:08X}  {how}' if hit else f'{address:08X} -> ????????  {how}')


if __name__ == '__main__':
    main()
