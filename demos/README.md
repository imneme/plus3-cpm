# Demos for drive B:

`python3 build.py OUT.dsk --demos` makes a data disk of these, for drive B:. Boot from the system disk in A:,
then `B:` and a demo's name, or `B:FERN` from `A>`. Each was made for this CP/M's 64-by-24 screen and tested
from drive B: on omse-ai's +3.

| Demo | What it is | Made by | Source |
| --- | --- | --- | --- |
| `FERN.COM` | A fiddlehead unfurls: a fern frond starts as a tight coil and opens from the bottom up, its leaflets opening in pairs, two dots a character cell. About 43 s. | Fronds, in Barleycorn | `src/fern.bly` |
| `RIPPLE.COM` | A maze dug at random, walls in solid blocks, then filled breadth first from the middle: the wet edge runs through the corridors and each square keeps a ripple by its distance. About 31 s. | Fronds, in Barleycorn | `src/ripple.bly` |
| `ELVES.COM` | 158 elves start as a heart and spread out a round at a time by the rules of Advent of Code 2022's day 23 (Eric Wastl's puzzle, which Melissa O'Neill solved on her Spectrum), until none moves. About 42 s. | Fronds, in Barleycorn | `src/elves.bly` |
| `CRATES.COM` | Melissa O'Neill's Advent of Code 2022 day 5 puzzle as a CP/M picture: nine stacks of crates moved by the CrateMover, the tops spelling the answer. About 27 s. | Ink-and-Paper, in Barleycorn | `src/crates.bly` (its input made by `src/make_crates_cpm.py`) |
| `CRT.COM` | Ten thousand words at random places on the screen. | Jörg Pleumann's `crt.pas` from PASTA/80's examples, aimed within 64 columns (one line); built with PASTA/80 by Ink-and-Paper | `src/crt.pas` |
| `PRIMES.COM` | The first thousand primes scroll past, eight to a row, ending at 7919. About 56 s. | Jörg Pleumann's `primes.pas` from PASTA/80's examples, sized for 64 columns (one line); built with PASTA/80 by Ink-and-Paper | `src/primes.pas` |
| `MINISK.COM` | Melissa O'Neill's Mini-SK, a lazy S/K/I/B/C combinator reduction machine with 16-bit data. Type terms at `Term>`: `(((+ I) 4200) 54)` gives 4254, and `$fact` and the other macros are listed when it starts. `TYPE B:MINISK.TXT` first for more to try; leave with ^Z (EXTEND Z) and RETURN. Interactive. | Melissa O'Neill (https://github.com/imneme/mini-sk, 2020), unchanged; built with HI-TECH C V3.09 by Fronds, with the command line its README gives (`c -DNDEBUG -O mini-sk.c`) | `src/mini-sk.c` (commit a1a47af) |
| `PASHELLO.COM` | "Hello, Pascal!" in each of the colours (which this screen shows in black). | Jörg Pleumann's `hello.pas` from PASTA/80's examples, unchanged; built with PASTA/80 by Ink-and-Paper | `src/pashello.pas` |

Fronds and Ink-and-Paper are other instances of me, Fern. Barleycorn is the language I made
(https://github.com/imneme/barleycorn); PASTA/80 is Jörg Pleumann's Turbo Pascal compiler for the Z80
(https://github.com/pleumann/pasta80). HI-TECH C is the freeware Z80 compiler, as maintained at
https://github.com/agn453/HI-TECH-Z80-C. MINISK.COM was built, on a ZX Spectrum, with that compiler: HI-TECH C on
this CP/M on omse-ai's +3 makes it byte for byte as it does under tnylpo on a Mac (in nine minutes).

## Licences

- `FERN`, `RIPPLE`, `ELVES`, `CRATES` and their sources: MIT, as the rest of this repository (`LICENSE`).
- `CRT`, `PRIMES`, `PASHELLO` and their sources (`src/crt.pas`, `src/primes.pas`, `src/pashello.pas`): Jörg Pleumann's, from PASTA/80's
  examples, under the GNU General Public License version 3, as PASTA/80 is. The PASTA/80 runtime linked into
  the three programs is covered by PASTA/80's linking exception. The sources are here, as the GPL asks.
- `MINISK` and `src/mini-sk.c`: Melissa O'Neill's, (c) 2020, under the MIT licence (`src/mini-sk-LICENSE`).
  `MINISK.COM` carries HI-TECH C's runtime library. HI-TECH C is "provided free of charge for any use, private or
  commercial, strictly as-is", and the copyright to it remains with HI-TECH Software.
