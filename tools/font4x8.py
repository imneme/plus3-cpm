#!/usr/bin/env python3
"""font4x8.py: the CP/M console's font, 4x8 cells for 64 columns on the Spectrum's screen.

The glyphs are Tom Thumb, Brian Swetland's 3x5 font as modified by Robey Pointer
(https://robey.lag.net/2010/01/23/tiny-monospace-font.html; MIT, and since 2015 also CC0 or CC-BY 3.0),
read from its BDF: each 4x6 cell placed at rows 1-6 of a 4x8 one, the glyph in columns 0-2 and column 3 the
space between characters. 7Fh is a solid cell (the cursor).

    font4x8.py BDF OUT.inc      the table for the BIOS: 96 glyphs x 8 rows, each row's nibble in both halves

glyphs(bdf) gives {code: [8 row nibbles]} for anything else that wants them (the tests' screen reader).
"""
import sys
from pathlib import Path


def glyphs(bdf_text):
    ascent = 5
    out = {}
    lines = bdf_text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].startswith('STARTCHAR'):
            code = w = h = xo = yo = None
            rows = []
            i += 1
            while not lines[i].startswith('ENDCHAR'):
                f = lines[i].split()
                if f[0] == 'ENCODING':
                    code = int(f[1])
                elif f[0] == 'BBX':
                    w, h, xo, yo = map(int, f[1:5])
                elif f[0] == 'BITMAP':
                    i += 1
                    while not lines[i].startswith('ENDCHAR'):
                        rows.append(int(lines[i], 16))
                        i += 1
                    break
                i += 1
            if code is not None and 32 <= code < 127:
                cell = [0] * 8
                for k, bits in enumerate(rows):
                    y = yo + h - 1 - k                        # this row's height above the baseline
                    r = (ascent - 1) - y + 1                  # its row in the 8-row cell
                    pix = (bits >> (8 - w)) & ((1 << w) - 1)  # BDF rows are left-aligned in bytes
                    nib = (pix << (4 - w - xo)) & 0x0E        # columns 0-2; column 3 stays clear
                    if 0 <= r < 8:
                        cell[r] = nib
                out[code] = cell
        i += 1
    for c in range(32, 127):
        out.setdefault(c, [0] * 8)
    out[0x7F] = [0x0F] * 8
    return out


def main():
    g = glyphs(Path(sys.argv[1]).read_text(encoding='latin-1'))
    with open(sys.argv[2], 'w') as f:
        f.write('; the console font: Tom Thumb (Brian Swetland, Robey Pointer; MIT / CC0 / CC-BY 3.0) in 4x8 cells\n')
        f.write('; 96 glyphs from 20h, 8 rows each, the row nibble in both halves of its byte\n')
        f.write('font:\n')
        for c in range(32, 128):
            rows = ','.join(f'0{n * 0x11:02X}h' for n in g[c])
            f.write(f'\tDEFB\t{rows}\t; {chr(c) if c < 127 else "block"}\n')


if __name__ == '__main__':
    main()
