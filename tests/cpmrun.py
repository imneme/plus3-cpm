"""cpmrun.py: run this CP/M on omse-ai's Spectrum +3 (https://github.com/imneme/omse-ai): boot it, read its
64-column screen, type at it.

    boot(disk_bytes) -> zx            the +3, the disk in A:, the Loader chosen, run until CP/M is up
    screen(zx) -> str                 the console's 24 rows (of 64, 51 or 80: whichever SCREEN.COM chose), read off
                                      the screen with the font's own glyphs
    type_line(zx, text)               each character pressed as the BIOS's keymap has it, then ENTER

omse-ai is found at $OMSE_AI, or beside this repository (../omse-ai); its ROMs at $OMSE_AI_ROMS or its roms/.
"""
import ctypes
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OMSE_AI = Path(os.environ.get('OMSE_AI', ROOT.parent / 'omse-ai')).expanduser()
sys.path.insert(0, str(OMSE_AI))
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT))
os.environ.setdefault('OMSE_AI_ROMS', str(OMSE_AI / 'roms'))
try:
    from speccy import Speccy                 # noqa: E402
except ImportError:
    Speccy = None
import font4x8                                # noqa: E402
import font5                                  # noqa: E402
import build                                  # noqa: E402

GLYPHS = font4x8.glyphs((ROOT / 'font' / 'tom-thumb.bdf').read_text(encoding='latin-1'))
BY_SHAPE = {tuple(v): chr(k) for k, v in GLYPHS.items()}
BY_SHAPE[tuple([0x0F] * 8)] = '#'            # the cursor over a space reads as a block

ROWS = ['CS z x c v', 'a s d f g', 'q w e r t', '1 2 3 4 5', '0 9 8 7 6', 'p o i u y', 'ENTER l k j h', 'SPACE SS m n b']
SYM = {':': 'z', '`': 'x', '?': 'c', '/': 'v', '~': 'a', '|': 's', '\\': 'd', '{': 'f', '}': 'g', '<': 'r', '>': 't',
       '!': '1', '@': '2', '#': '3', '$': '4', '%': '5', '_': '0', ')': '9', '(': '8', "'": '7', '&': '6',
       '"': 'p', ';': 'o', ']': 'u', '[': 'y', '=': 'l', '+': 'k', '-': 'j', '^': 'h', '.': 'm', ',': 'n', '*': 'b'}


GLYPHS5 = font5.glyphs((ROOT / 'font' / 'opencpm5.txt').read_text())


def _shapes(pitch):
    out = {}
    for c in range(96):
        out.setdefault(tuple(GLYPHS5[8 * c + k] >> (8 - pitch) for k in range(8)), chr(32 + c))
    out[tuple([(1 << pitch) - 1] * 8)] = '#'  # the cursor over a space
    return out


SHAPES = {5: _shapes(5), 6: _shapes(6)}
_consw = []


def columns(zx):
    """The console's columns: the BIOS's CONSW (0 until SCREEN.COM changes it: the system's 64), in page 3, which is
    at C000h in run mode and screen mode alike."""
    if not _consw:
        _consw.append(build.symbols(build.BUILD / 'bios.sym')['CONSW'])
    v = zx.peek(_consw[0])
    return v if v in (51, 80) else 64     # (anything else: 0, or not our CP/M running at all)


def screen(zx):
    cols = columns(zx)
    if cols != 64:
        return screen_wide(zx, cols)
    scr = ctypes.string_at(zx.lib.zx_bank(zx.z, 7), 6144)
    out = []
    for row in range(24):
        line = []
        for col in range(64):
            nibs = []
            for k in range(8):
                a = ((row & 0x18) << 8) | (k << 8) | ((row & 7) << 5) | (col >> 1)
                b = scr[a]
                nibs.append(b >> 4 if col % 2 == 0 else b & 0x0F)
            line.append(BY_SHAPE.get(tuple(nibs), '?'))
        out.append(''.join(line).rstrip())
    while out and not out[-1]:
        out.pop()
    return '\n'.join(out)


def screen_wide(zx, cols):
    """SCREEN 51's console (5-pixel cells on page 7's screen) or SCREEN 80's (6-pixel cells from pixel 16 on the
    Timex hi-res screen in page 5, each line's bytes alternating between 4000h's file and 6000h's)."""
    pitch, xorg, hires = (6, 16, True) if cols == 80 else (5, 0, False)
    bank = ctypes.string_at(zx.lib.zx_bank(zx.z, 5 if hires else 7), 16384)
    width = 512 if hires else 256
    out = []
    for row in range(24):
        lines = []
        for k in range(8):
            y = row * 8 + k
            a = ((y & 0xC0) << 5) | ((y & 7) << 8) | ((y & 0x38) << 2)
            if hires:
                data = bytes(bank[(b & 1) * 0x2000 + a + (b >> 1)] for b in range(64))
            else:
                data = bank[a:a + 32]
            lines.append(int.from_bytes(data, 'big'))
        text = []
        for col in range(cols):
            shift = width - (xorg + col * pitch) - pitch
            cell = tuple((ln >> shift) & ((1 << pitch) - 1) for ln in lines)
            text.append(SHAPES[pitch].get(cell, '?'))
        out.append(''.join(text).rstrip())
    while out and not out[-1]:
        out.pop()
    return '\n'.join(out)


def key_for(ch):
    """omse-ai's key names for one character, as this BIOS decodes them."""
    if ch == '\r':
        return ['ENTER']
    if 1 <= ord(ch) <= 26:                     # a control code: EXTEND (both shifts) and the letter
        return ['CAPS', 'SYMBOL', chr(ord(ch) + 64)]
    if ch == ' ':
        return ['SPACE']
    if ch.isalpha():
        return ['CAPS', ch.upper()] if ch.isupper() else [ch.upper()]
    if ch.isdigit():
        return [ch]
    if ch in SYM:
        k = SYM[ch]
        return ['SYMBOL', k.upper() if k.isalpha() else k]
    raise ValueError(f'no key for {ch!r}')


def type_line(zx, text, enter=True):
    for ch in text + ('\r' if enter else ''):
        keys = key_for(ch)
        if len(keys) > 1:                      # the shifts first, as fingers do
            zx.press(*keys[:-1])
            zx.run(1)
        zx.press(*keys)
        zx.run(3)
        zx.release(*keys)
        zx.run(3)


def boot(disk, frames=600, b=None, card=None, kind='sdhc'):
    """A +3 with `disk` in A: (and with b, a second drive with that disk in B:), the Loader run. card: an SD
    card image (a path, written to) in a divMMC with its automap off (the EEPROM jumper set for writing), as
    plus3-cpm needs; kind is the card's (sdhc, sdsc, sdv1 or mmc)."""
    zx = Speccy(model='+3', boot_frames=0)
    if card is not None:
        zx.fit_divmmc(None, card=card, writable=True, write_protect=False, kind=kind, boot_frames=0)
    if b is not None:
        zx.fit_fdd(drives=2)
        zx.insert_disk(b, drive='b')
    zx.insert_disk(disk)
    zx.run(200)
    zx.tap('ENTER')                            # the Loader
    zx.run(frames)
    return zx
