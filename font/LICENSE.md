# Tom Thumb

`tom-thumb.bdf` is Tom Thumb, a 3-by-5-pixel font in 4-by-6 cells: Brian Swetland's font as modified by Robey
Pointer, from https://robey.lag.net/2010/01/23/tiny-monospace-font.html (the BDF itself declares its copyright
as "MIT").

From that page: Brian's font was licensed under the MIT license, and Robey released his modifications on the
same terms; and, as a 2015 update there says, Brian has authorized his font to be released under the CC0 or
CC-BY 3.0 license, so the font may also be used under either of those.

`tools/font4x8.py` places each glyph in a 4-by-8 cell for the BIOS's 64-column screen.

# OpenCPM+3's 5-pixel font

`opencpm5.txt` is the 5-pixel font of OpenCPM+3, Damien Guard's CP/M 3.1 for the +3
(https://github.com/damieng-zx/opencpm-plus3, `src/bios/font51.bin`, at commit 3f4f003), written out as text
(`#` for ink) for characters 32 to 127. `tools/font5.py` reads it. plus3-cpm's SCREEN 51 and SCREEN 80
consoles use it. It comes under OpenCPM+3's licence:

MIT License

Copyright (c) 2026 OpenCPM+3 contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
