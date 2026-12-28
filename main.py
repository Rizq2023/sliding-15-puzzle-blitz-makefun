#!/usr/bin/env python3
"""Exact fastest solver for the sliding 15-puzzle.

Method: A* search guided by additive (disjoint) pattern databases.
The fifteen tiles are split into three groups of five --
(1,2,3,5,6), (4,7,8,11,12) and (9,10,13,14,15).  For each group a
precomputed table holds, for every arrangement of the group's tiles
plus the blank, the fewest moves of group tiles needed to bring them
home (blank moves through other tiles cost nothing in the abstract
space).  The stored byte is that distance minus the group's Manhattan
sum, so the table deflates well; the group value is recovered by
adding the Manhattan sum back.  The three group values add up to an
admissible, consistent heuristic.  The same tables are read a second
time on the transposed board (mirror reading) and the larger of the
two sums guides the search, so every answer is the proven minimum.

Tables live in table.txt as base64 of one zlib stream holding the
three tables back to back, each in partial-permutation rank order.
"""

import base64
import heapq
import os
import sys
import zlib

# Neighbour cells for each blank position.
NEIGHBOURS = []
for _i in range(16):
    _r, _c = divmod(_i, 4)
    _ns = []
    if _r > 0:
        _ns.append(_i - 4)
    if _r < 3:
        _ns.append(_i + 4)
    if _c > 0:
        _ns.append(_i - 1)
    if _c < 3:
        _ns.append(_i + 1)
    NEIGHBOURS.append(tuple(_ns))

# Transpose maps: cell (r, c) -> (c, r), and the tile whose goal cell
# is the transpose of another tile's goal cell.
TRANSPOSE_CELL = tuple((i & 3) * 4 + (i >> 2) for i in range(16))
TRANSPOSE_TILE = [0] * 16
for _t in range(1, 16):
    TRANSPOSE_TILE[_t] = TRANSPOSE_CELL[_t - 1] + 1

# Manhattan distance of each tile from each cell.
MANHATTAN = [[0] * 16 for _ in range(16)]
for _t in range(1, 16):
    _g = _t - 1
    for _cell in range(16):
        MANHATTAN[_t][_cell] = abs(_cell // 4 - _g // 4) + abs(_cell % 4 - _g % 4)

GOAL_STATE = 0
for _cell in range(15):
    GOAL_STATE |= (_cell + 1) << (4 * _cell)

GROUPS = ((1, 2, 3, 5, 6), (4, 7, 8, 11, 12), (9, 10, 13, 14, 15))
TABLE_SIZE = 5765760  # P(16, 6): five tiles plus the blank


def load_tables():
    # table.txt is one long base64 line; strip any whitespace so the
    # file also survives editors that re-wrap it.
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "table.txt"), "rb") as fh:
        packed = base64.b64decode(b"".join(fh.read().split()))
    raw = zlib.decompress(packed)
    return [raw[i * TABLE_SIZE:(i + 1) * TABLE_SIZE] for i in range(3)]


def build_rank_helpers():
    """Split-rank table for the first three positions, plus popcount
    tables CB[p][u] = number of set bits of u below bit p."""
    first_three = [0] * 4096
    for p0 in range(16):
        for p1 in range(16):
            c1 = p1 - (1 if p0 < p1 else 0)
            used = (1 << p0) | (1 << p1)
            base = p0 * 360360 + c1 * 24024
            for p2 in range(16):
                below = (used & ((1 << p2) - 1)).bit_count()
                first_three[(p0 << 8) | (p1 << 4) | p2] = base + (p2 - below) * 1716
    increment = bytes((i + 1) % 256 for i in range(256))
    cb = [b"\x00" * 65536]
    pattern = b"\x00"
    for _ in range(1, 16):
        pattern = pattern + pattern.translate(increment)
        cb.append(pattern * (65536 // len(pattern)))
    return first_three, cb


class Solver:
    """A* over board states packed into a 64-bit integer (one nibble
    per cell).  Node payload is a 46-byte array:
    tile positions (16) | transposed positions (16) | group values (6)
    | group Manhattan sums (6) | reading sums (2).
    Groups 0-2 are the plain reading, groups 3-5 the mirror reading.
    The open list is bucketed by (f, -g) so equal-f nodes expand
    deepest first."""

    def __init__(self, tables):
        self.first_three, self.cb = build_rank_helpers()
        # For each tile, the two groups it belongs to (one per reading),
        # as (group index, position base, absolute tile indexes, table).
        per_tile = [[] for _ in range(16)]
        self.group_info = []
        for reading in range(2):
            mirror = reading == 1
            base = 16 if mirror else 0
            for tiles, table in zip(GROUPS, tables):
                gi = len(self.group_info)
                self.group_info.append((tiles, table, mirror, reading))
                absolute = tuple(base + t for t in tiles)
                source = [TRANSPOSE_TILE[t] for t in tiles] if mirror else list(tiles)
                for t in source:
                    per_tile[t].append((gi, base, absolute, table))
        self.affected = [None] * 16
        for t in range(1, 16):
            first, second = per_tile[t]
            self.affected[t] = first + second
        # Manhattan change when a tile slides into the blank, per
        # (blank, neighbour cell, tile).
        self.neighbour_moves = []
        for blank in range(16):
            moves = []
            for cell in NEIGHBOURS[blank]:
                change = tuple(MANHATTAN[t][blank] - MANHATTAN[t][cell]
                               for t in range(16))
                moves.append((cell, change))
            self.neighbour_moves.append(tuple(moves))

    def group_value(self, data, gi):
        tiles, table, mirror, _reading = self.group_info[gi]
        base = 16 if mirror else 0
        if mirror:
            manh = sum(MANHATTAN[TRANSPOSE_TILE[t]][data[TRANSPOSE_TILE[t]]]
                       for t in tiles)
        else:
            manh = sum(MANHATTAN[t][data[t]] for t in tiles)
        p0 = data[base + tiles[0]]
        p1 = data[base + tiles[1]]
        p2 = data[base + tiles[2]]
        p3 = data[base + tiles[3]]
        p4 = data[base + tiles[4]]
        p5 = data[base]
        cb = self.cb
        used = (1 << p0) | (1 << p1) | (1 << p2)
        rank = self.first_three[(p0 << 8) | (p1 << 4) | p2] \
            + (p3 - cb[p3][used]) * 132
        used |= 1 << p3
        rank += (p4 - cb[p4][used]) * 11
        used |= 1 << p4
        rank += p5 - cb[p5][used]
        return table[rank] + manh, manh

    def solve(self, board):
        affected = self.affected
        neighbour_moves = self.neighbour_moves
        first_three = self.first_three
        cb = self.cb
        state = 0
        data = bytearray(46)
        for cell, tile in enumerate(board):
            state |= tile << (4 * cell)
            data[tile] = cell
        blank = data[0]
        for t in range(16):
            data[16 + t] = TRANSPOSE_CELL[data[TRANSPOSE_TILE[t]]] if t \
                else TRANSPOSE_CELL[blank]
        sums = [0, 0]
        for gi in range(6):
            value, manh = self.group_value(data, gi)
            data[32 + gi] = value
            data[38 + gi] = manh
            sums[self.group_info[gi][3]] += value
        data[44] = sums[0]
        data[45] = sums[1]
        h = sums[0] if sums[0] > sums[1] else sums[1]
        # Bucket key packs f in the high bits and (63 - g) low, so the
        # smallest key is the lowest f and, within it, the deepest g.
        buckets = {(h << 6) | 63: [(state, blank, -1, data)]}
        bucket_heap = [(h << 6) | 63]
        best_g = {state: 0}
        while True:
            key = heapq.heappop(bucket_heap)
            bucket = buckets.pop(key)
            g = 63 - (key & 63)
            while bucket:
                state, blank, prev_blank, data = bucket.pop()
                if g > best_g[state]:
                    continue
                if state == GOAL_STATE:
                    return g
                ng = g + 1
                for cell, change_by_tile in neighbour_moves[blank]:
                    if cell == prev_blank:
                        continue
                    tile = (state >> (4 * cell)) & 15
                    nstate = state ^ (tile << (4 * blank)) ^ (tile << (4 * cell))
                    try:
                        if ng >= best_g[nstate]:
                            continue
                    except KeyError:
                        pass
                    best_g[nstate] = ng
                    nd = bytearray(data)
                    nd[tile] = blank
                    nd[0] = cell
                    nd[16 + TRANSPOSE_TILE[tile]] = TRANSPOSE_CELL[blank]
                    nd[16] = TRANSPOSE_CELL[cell]
                    dm = change_by_tile[tile]
                    gi, base, tiles, table, gi1, base1, tiles1, table1 = \
                        affected[tile]
                    # Refresh the moved tile's group in the plain reading.
                    p0 = nd[tiles[0]]; p1 = nd[tiles[1]]; p2 = nd[tiles[2]]
                    p3 = nd[tiles[3]]; p4 = nd[tiles[4]]; p5 = nd[base]
                    used = (1 << p0) | (1 << p1) | (1 << p2)
                    rank = first_three[(p0 << 8) | (p1 << 4) | p2] \
                        + (p3 - cb[p3][used]) * 132
                    used |= 1 << p3
                    rank += (p4 - cb[p4][used]) * 11
                    used |= 1 << p4
                    rank += p5 - cb[p5][used]
                    nm = nd[38 + gi] + dm
                    nv = table[rank] + nm
                    nd[44] += nv - nd[32 + gi]
                    nd[32 + gi] = nv
                    nd[38 + gi] = nm
                    # Refresh the moved tile's group in the mirror reading.
                    p0 = nd[tiles1[0]]; p1 = nd[tiles1[1]]; p2 = nd[tiles1[2]]
                    p3 = nd[tiles1[3]]; p4 = nd[tiles1[4]]; p5 = nd[base1]
                    used = (1 << p0) | (1 << p1) | (1 << p2)
                    rank = first_three[(p0 << 8) | (p1 << 4) | p2] \
                        + (p3 - cb[p3][used]) * 132
                    used |= 1 << p3
                    rank += (p4 - cb[p4][used]) * 11
                    used |= 1 << p4
                    rank += p5 - cb[p5][used]
                    nm = nd[38 + gi1] + dm
                    nv = table1[rank] + nm
                    nd[45] += nv - nd[32 + gi1]
                    nd[32 + gi1] = nv
                    nd[38 + gi1] = nm
                    h = nd[44] if nd[44] > nd[45] else nd[45]
                    key = ((ng + h) << 6) | (63 - ng)
                    existing = buckets.get(key)
                    if existing is None:
                        buckets[key] = [(nstate, cell, blank, nd)]
                        heapq.heappush(bucket_heap, key)
                    else:
                        existing.append((nstate, cell, blank, nd))


def solve_text(text, solver):
    numbers = [int(word) for word in text.split()]
    answers = []
    for start in range(0, len(numbers) - 15, 16):
        answers.append(str(solver.solve(numbers[start:start + 16])))
    return "\n".join(answers) + ("\n" if answers else "")


def main():
    solver = Solver(load_tables())
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    names = []
    if os.path.isdir(input_dir):
        names = sorted(name for name in os.listdir(input_dir)
                       if name.endswith(".in"))
    if names:
        os.makedirs(output_dir, exist_ok=True)
        for name in names:
            with open(os.path.join(input_dir, name), "r",
                      encoding="utf-8") as fh:
                result = solve_text(fh.read(), solver)
            out_name = name[:-3] + ".out"
            with open(os.path.join(output_dir, out_name), "w",
                      encoding="utf-8", newline="\n") as fh:
                fh.write(result)
    else:
        sys.stdout.write(solve_text(sys.stdin.read(), solver))


if __name__ == "__main__":
    main()
