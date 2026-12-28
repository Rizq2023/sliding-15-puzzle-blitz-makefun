# sliding-15-puzzle-blitz-makefun

[![make.fun · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/Rizq2023/sliding-15-puzzle-blitz-makefun/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/Rizq2023/sliding-15-puzzle-blitz-makefun/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

Exact solver for the sliding 15-puzzle: given a file of 4x4 boards, it
writes the proven minimum number of single-tile slides for each board,
one integer per line. The search is A* guided by additive (disjoint)
pattern databases over the tile groups (1,2,3,5,6), (4,7,8,11,12) and
(9,10,13,14,15), read once as-is and once on the transposed board;
the larger bound guides the search, so optimality is proven by the
search itself, never guessed. The three blank-aware tables are stored
in `table.txt` as base64 of a zlib stream (each byte is the abstract
distance minus the group's Manhattan sum) and unpacked once per run.

## Run it

```sh
python3 main.py
```

Each run reads the single `.in` file in `/input` (or
`$MAKEFUN_INPUT_DIR`) and writes the matching `.out` file to `/output`
(or `$MAKEFUN_OUTPUT_DIR`). With no input directory present it reads
boards from standard input and writes answers to standard output,
which is handy for the brief's sample:

```sh
printf '2 3 7 4\n1 5 0 8\n9 6 10 12\n13 14 11 15\n' | python3 main.py
# 9
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012) for the "Sliding 15-Puzzle Blitz: Fastest Solver" bounty.</sub>
