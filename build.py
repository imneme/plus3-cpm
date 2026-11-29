#!/usr/bin/env python3
"""build.py [OUT.dsk] [--plain] [FILE...]: build the CP/M 2.2 boot disk for the ZX Spectrum +3.

    python3 build.py                 build/plus3-cpm.dsk: the system, DR's utilities, HELLO.ASM
    python3 build.py OUT.dsk --plain the system alone
    python3 build.py OUT.dsk X.COM   the system, the utilities, and X.COM
    python3 build.py OUT.dsk --diag  a diagnostic disk: a failed disk operation prints the controller's bytes
    python3 build.py OUT.dsk --demos the demos disk for drive B: (demos/*.COM and *.TXT; see demos/README.md)
    python3 build.py --classic       with Digital Research's BDOS exactly as it is, without the patch below
    python3 build.py OUT.tap --tape  CPMBOOT.TAP, for a +3-ish machine with no floppy (a +2A, or the +3e)
    python3 build.py OUT.tap --install  CPMINST.TAP: on the +3e, puts the same program on the partition at c:

What goes in:
  - Digital Research's CCP and BDOS (dr/OS2CCP.ASM, dr/OS3BDOS.ASM) through tools/asm8080.py, at DC00h and
    E400h;
  - the console font (font/tom-thumb.bdf, through tools/font4x8.py);
  - the BIOS (src/bios.z80, F200h), its console module (src/cons.z80, page 7) and the bootstrap
    (src/boot.z80) through sjasmplus;
  - DR's utilities (dr/bin), disk/HELLO.ASM, CARD.COM (src/card.z80, with src/drv.z80) and disk/CPM.CFG,
    unless --plain.
The disk: the +3's 40 tracks of sectors 1-9, two reserved tracks, track 0 sector 1 the bootstrap (its bytes
summing to 3, so the +3's Loader runs it), the rest of tracks 0 and 1 the system (DC00h-FDFFh), then the
files. Needs Python 3 and sjasmplus (https://github.com/z00m128/sjasmplus), the Z80 assembler Barleycorn uses.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools'))
import asm8080      # noqa: E402
import font4x8      # noqa: E402
import font5        # noqa: E402
import p3dsk        # noqa: E402
import mkp3d        # noqa: E402

BUILD = ROOT / 'build'

# The one change made to DR's BDOS (dr/OS3BDOS.ASM itself is left as DR wrote it): when a disk is logged in,
# entries whose first byte is 20h or more are skipped. CP/M 3 writes those, a directory label (20h) and date
# stamps (21h, every fourth entry), on .p3d images a Spectrum Next has made or used. CP/M 2.2 would take their
# bytes for block numbers (so some free space looks used) and count them in the directory's extent (so every
# search reads all 512 entries). Without it, DR's BDOS works on those images too: build.py --classic.
BDOS_AT = '\t\tjz initial2 ;go get another item\n'
BDOS_PATCH = (BDOS_AT +
              '\t\tmvi a,1fh! cmp m ;plus3-cpm: 20h and up are CP/M 3\'s label and date stamps,\n'
              '\t\tjc initial2 ;not files (build.py --classic leaves this out)\n')
LAYOUT = {m[0]: int(m[1], 16) for m in __import__('re').findall(r'^(\w+)\s+EQU\s+0?([0-9A-Fa-f]+)h\s',
          (ROOT / 'src' / 'layout.inc').read_text(), __import__('re').M)}
CCP, BIOS, HSTBUF, SHADOW, P6ORG, CONSORG = (LAYOUT[k] for k in ('CCP', 'BIOS', 'HSTBUF', 'SHADOW', 'P6ORG', 'CONSORG'))
BDOS = CCP + 0x800
TRACKS = 17 * 512                               # the system tracks: track 0 sectors 2-9 and track 1 sectors 1-9


def assemble(src, out, sym=None):
    exe = shutil.which('sjasmplus')
    if not exe:
        sys.exit('build.py needs sjasmplus, the Z80 assembler: https://github.com/z00m128/sjasmplus')
    r = subprocess.run([exe, '--nologo', f'--raw={out}'] + ([f'--sym={sym}'] if sym else []) + [str(src)],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f'sjasmplus {src}:\n{r.stdout}{r.stderr}')
    return out.read_bytes()


def symbols(path):
    """sjasmplus's symbol file: NAME: EQU 0x0000ABCD lines."""
    out = {}
    for line in path.read_text().splitlines():
        f = line.split()
        if len(f) == 3 and f[1] == 'EQU':
            out[f[0].rstrip(':')] = int(f[2], 16)
    return out


def system(diag=False, classic=False):
    """The system tracks' contents (DC00h-FDFFh), the bootstrap, and the BIOS's size. diag: a BIOS that prints
    the controller's command and result bytes when a disk operation fails."""
    BUILD.mkdir(exist_ok=True)
    (BUILD / 'opts.inc').write_text(f'DIAG\tEQU\t{1 if diag else 0}\n')
    _, ccp = asm8080.assemble((ROOT / 'dr' / 'OS2CCP.ASM').read_text(encoding='latin-1'), CCP)
    src = (ROOT / 'dr' / 'OS3BDOS.ASM').read_text(encoding='latin-1')
    if not classic:
        if src.count(BDOS_AT) != 1:
            sys.exit('dr/OS3BDOS.ASM is not the file the BDOS patch was made for')
        src = src.replace(BDOS_AT, BDOS_PATCH)
    _, bdos = asm8080.assemble(src, CCP)
    g = font4x8.glyphs((ROOT / 'font' / 'tom-thumb.bdf').read_text(encoding='latin-1'))
    with open(BUILD / 'font.inc', 'w') as f:
        f.write('; Tom Thumb (Brian Swetland, Robey Pointer; MIT / CC0 / CC-BY 3.0) in 4x8 cells: tools/font4x8.py\n'
                '; two rows a byte, the even row in the high nibble\nFONT:\n')
        for c in range(32, 128):
            r = g[c]
            f.write('\tDEFB\t' + ','.join(f'0{r[k] << 4 | r[k + 1]:02X}h' for k in range(0, 8, 2)) + '\n')
    cons = console(64)
    sys6 = assemble(ROOT / 'src' / 'sys6.z80', BUILD / 'sys6.bin')
    bios = assemble(ROOT / 'src' / 'bios.z80', BUILD / 'bios.bin', BUILD / 'bios.sym')
    (BUILD / 'lens.inc').write_text(f'RESLEN\tEQU\t{len(bios)}\nP6LEN\tEQU\t{len(sys6)}\nCONSLEN\tEQU\t{len(cons)}\n')
    boot = assemble(ROOT / 'src' / 'boot.z80', BUILD / 'boot.bin')
    sym = symbols(BUILD / 'bios.sym')
    if sym['POOL'] != BIOS + len(bios):
        sys.exit('the resident BIOS must end at POOL (its last label)')
    pool = sym['DATA'] - sym['POOL']
    if pool < 0:
        sys.exit(f'the resident BIOS runs into its data by {-pool} bytes')
    if P6ORG + len(sys6) > 0xC000:
        sys.exit(f'sys6 runs past page 6 by {P6ORG + len(sys6) - 0xC000}')
    if CONSORG + len(cons) > 0x8000:
        sys.exit(f'cons runs past page 7 by {CONSORG + len(cons) - 0x8000}')
    if len(boot) > 512:
        sys.exit(f'the bootstrap is {len(boot)} bytes, over a sector')
    if max(ccp) >= BDOS or max(bdos) >= BIOS:
        sys.exit('the CCP or BDOS has outgrown its place')
    image = bytearray(BIOS - CCP)
    for a, v in list(ccp.items()) + list(bdos.items()):
        image[a - CCP] = v
    image += bios + sys6 + cons
    if len(image) > TRACKS or SHADOW + len(image) > P6ORG:
        sys.exit(f'the system is {len(image)} bytes: over the system tracks\' {TRACKS} by {len(image) - TRACKS}')
    global SPARE, POOLSIZE
    SPARE, POOLSIZE = TRACKS - len(image), pool
    image += bytes(TRACKS - len(image))
    return bytes(image), boot, len(bios)


# the consoles cons.z80 makes: columns, the cell's pixels, column 0's pixel, the Timex hi-res screen, its font's
# place (0: in the module)
CONSOLES = {64: (4, 0, 0, 0), 51: (5, 0, 0, 0), 80: (6, 16, 1, 0x5800)}


def console(cols):
    """cons.z80 as the console with this many columns (64 the system's own; 51 and 80 SCREEN.COM's)."""
    pitch, xorg, hires, fontat = CONSOLES[cols]
    (BUILD / 'cons.inc').write_text(f'COLS\tEQU\t{cols}\nPITCH\tEQU\t{pitch}\nXORG\tEQU\t{xorg}\n'
                                    f'HIRES\tEQU\t{hires}\nFONTAT\tEQU\t{fontat}\n')
    g = font5.glyphs((ROOT / 'font' / 'opencpm5.txt').read_text())
    (BUILD / 'font5.bin').write_bytes(g)
    with open(BUILD / 'font5.inc', 'w') as f:
        f.write("; OpenCPM+3's 5-pixel font (MIT; font/LICENSE.md), from font/opencpm5.txt: a row a byte\nFONT:\n")
        for c in range(96):
            f.write('\tDEFB\t' + ','.join(f'0{b:02X}h' for b in g[8 * c:8 * c + 8]) + '\n')
    out = BUILD / ('cons.bin' if cols == 64 else f'cons{cols}.bin')
    b = assemble(ROOT / 'src' / 'cons.z80', out)
    top = 0x6000 if hires else 0x8000           # page 5's free space past the font ends where the second file starts
    if CONSORG + len(b) > top:
        sys.exit(f'the {cols}-column console is {CONSORG + len(b) - top} bytes too big')
    return b


def screen_com():
    """SCREEN.COM, carrying the 64-, 51- and 80-column consoles (src/screen.z80)."""
    BUILD.mkdir(exist_ok=True)
    console(51)
    console(80)
    console(64)                                 # cons.bin: the system's own, as the disk carries it
    return assemble(ROOT / 'src' / 'screen.z80', BUILD / 'SCREEN.COM')


def card_com():
    """CARD.COM, carrying the card driver (src/drv.z80) it puts in page 4."""
    BUILD.mkdir(exist_ok=True)
    assemble(ROOT / 'src' / 'drv.z80', BUILD / 'drv.bin')
    return assemble(ROOT / 'src' / 'card.z80', BUILD / 'CARD.COM')


def disk(files=(), plain=False, diag=False, cfg=None, classic=False):
    """cfg: CPM.CFG's bytes, instead of disk/CPM.CFG."""
    image, boot, nbios = system(diag, classic)
    d = p3dsk.Disk.plus3(reserved=2)
    d.set_boot(boot[16:])                       # set_boot writes the disk specification itself
    for k, (c, r) in enumerate([(0, r) for r in range(2, 10)] + [(1, r) for r in range(1, 10)]):
        d.find(c, 0, r).data[:] = image[512 * k:512 * (k + 1)]
    extra = [] if plain else sorted((ROOT / 'dr' / 'bin').glob('*.COM')) + [ROOT / 'disk' / 'HELLO.ASM']
    if not plain:
        card_com()
        extra.append(BUILD / 'CARD.COM')
        screen_com()
        extra.append(BUILD / 'SCREEN.COM')
        d.put('CPM.CFG', cfg if cfg is not None else (ROOT / 'disk' / 'CPM.CFG').read_bytes(), header=False)
    for f in extra + [Path(f) for f in files]:
        d.put(f.name.upper(), f.read_bytes(), header=False)
    return d, nbios


def ramdisk_image(files):
    """Drive A:'s image for the tape (ramdisk.z80's geometry: 16 blocks of 1K, block 0 the directory)."""
    x = bytearray(28)
    x[0:2] = (128).to_bytes(2, 'little')
    x[2], x[3], x[4] = 3, 7, 0
    x[5:7] = (15).to_bytes(2, 'little')
    x[7:9] = (31).to_bytes(2, 'little')
    x[9], x[15], x[16] = 0x80, 2, 3
    h = bytearray(512)
    h[0:4] = b'P3D\x1a'
    h[4:32] = x
    h[511] = sum(h[4:48]) & 0xFF
    img = mkp3d.Image(bytes(h) + b'\xe5' * 16384)
    for name, data in files:
        img.put(name, data)
    return bytes(img.data[512:])


def tap_block(flag, data):
    b = bytes([flag]) + data
    c = 0
    for v in b:
        c ^= v
    b += bytes([c])
    return len(b).to_bytes(2, 'little') + b


def num(n):
    """A number in a BASIC line: its digits, then 0Eh and its five-byte form."""
    return str(n).encode() + bytes([0x0E, 0, 0, n & 0xFF, n >> 8, 0])


def line(n, body):
    return n.to_bytes(2, 'big') + len(body).to_bytes(2, 'little') + body


def tape(install=False):
    """CPMBOOT.TAP: for a +3-ish machine with no floppy. BASIC (10 CLEAR 32767: LOAD ""CODE: RANDOMIZE USR 32768)
    and one CODE block at 8000h: tapeboot.z80, the system tracks' image, ramdisk.z80, and drive A:'s 16K image
    (CARD.COM, CPM.CFG and PIP.COM)."""
    image, _, _ = system()
    rd = assemble(ROOT / 'src' / 'ramdisk.z80', BUILD / 'ramdisk.bin')
    stub = assemble(ROOT / 'src' / 'tapeboot.z80', BUILD / 'tapeboot.bin')
    card_com()
    a = ramdisk_image([('CARD.COM', (BUILD / 'CARD.COM').read_bytes()),
                       ('CPM.CFG', (ROOT / 'disk' / 'CPM.CFG').read_bytes()),
                       ('PIP.COM', (ROOT / 'dr' / 'bin' / 'PIP.COM').read_bytes())])
    if len(stub) > 0x100 or len(rd) > 0x100:
        sys.exit('the tape booter or the RAM-disk handler is over 256 bytes')
    code = stub.ljust(0x100, b'\0') + image + rd.ljust(0x100, b'\0') + a
    assert len(code) == 0x6400
    body = bytes([0xFD]) + num(32767) + b':' + bytes([0xEF]) + b'""' + bytes([0xAF]) + b':' + bytes([0xF9, 0xC0]) \
        + num(32768) + b'\r'
    if install:                                  # the +3e: the program onto the partition at c:, and a loader
        boot = (bytes([0xFD]) + num(32767) + b':' + bytes([0xEF]) + b'"c:cpmsys"' + bytes([0xAF]) + num(32768)
                + b':' + bytes([0xF9, 0xC0]) + num(32768) + b'\r')
        inst = (bytes([0xFD]) + num(32767) + b':' + bytes([0xEF]) + b'""' + bytes([0xAF]) + num(32768) + b':'
                + bytes([0xF8]) + b'"c:cpmsys"' + bytes([0xAF]) + num(32768) + b',' + num(25600) + b':'
                + bytes([0xF8]) + b'"c:cpm"' + bytes([0xCA]) + num(10) + b':'
                + bytes([0xF8]) + b'"c:disk"' + bytes([0xCA]) + num(10) + b':'
                + bytes([0xF5]) + b'"Now LOAD ""c:cpm"" starts CP/M"\r')
        basic = line(10, boot) + line(30, inst)
        start = 30
    else:
        basic = line(10, body)
        start = 10
    head = lambda kind, name, n, p1, p2: bytes([kind]) + name.ljust(10).encode() + n.to_bytes(2, 'little') \
        + p1.to_bytes(2, 'little') + p2.to_bytes(2, 'little')
    return (tap_block(0, head(0, 'CPM', len(basic), start, len(basic))) + tap_block(0xFF, basic)
            + tap_block(0, head(3, 'CPMSYS', len(code), 0x8000, 0x8000)) + tap_block(0xFF, code))


def main():
    args = sys.argv[1:]
    plain, diag, demos, classic = '--plain' in args, '--diag' in args, '--demos' in args, '--classic' in args
    if '--tape' in args or '--install' in args:
        inst = '--install' in args
        rest = [a for a in args if a not in ('--tape', '--install')]
        out = Path(rest[0] if rest else BUILD / ('CPMINST.TAP' if inst else 'CPMBOOT.TAP'))
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(tape(install=inst))
        print(f'{out}: {out.stat().st_size} bytes')
        return
    args = [a for a in args if a not in ('--plain', '--diag', '--demos', '--classic')]
    if demos:
        plain = True
        args = args[:1] + [str(p) for p in sorted((ROOT / 'demos').glob('*.COM')) + sorted((ROOT / 'demos').glob('*.TXT'))] + args[1:]
    out = Path(args[0]) if args else BUILD / 'plus3-cpm.dsk'
    d, nbios = disk(args[1:], plain, diag, classic=classic)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(d.to_edsk())
    print(f'{out}: BIOS {nbios} bytes resident; system tracks {SPARE} bytes to spare; card pool {POOLSIZE} bytes; '
          f'{d.free_k()}K free; {len(d.files())} files')


if __name__ == '__main__':
    main()
