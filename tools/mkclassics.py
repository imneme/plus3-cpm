#!/usr/bin/env python3
"""mkclassics.py OUT.zip: a divMMC card image with classic CP/M software on drive C:, for plus3-cpm's releases.

C: (/CPM/C.P3D, 8 MB) holds HI-TECH C V3.09 (C.COM and its passes, headers and libraries) and R.T. Russell's
BBC BASIC (Z80) with its own test programs, each beside its licence (HITECH.TXT, BBCBASIC.TXT), a README.TXT, and
two C programs to start with (HELLO.C, and SIEVE.C, BYTE's Sieve), and plus3-cpm's SCREEN.COM, for a machine
with no floppy, whose A: has no room for it. D: (/CPM/D.P3D, 1 MB) is empty, for work.
The zip has the card twice: plus3-cpm-classics.img (raw) and plus3-cpm-classics.hdf (for Fuse and Retro Virtual
Machine). The software is fetched from where it lives, pinned by commit and SHA-256 (tests/classics.py); none
of it is kept in this repository.
"""
import datetime
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))
import build        # noqa: E402
import classics     # noqa: E402
import mkfat        # noqa: E402
import mkp3d        # noqa: E402

README = b"""\
This is drive C: of plus3-cpm's classics card: classic CP/M software, as its
authors released it, on a +3's CP/M.

HI-TECH C V3.09 (V3.09-21, agn453/HI-TECH-Z80-C on GitHub). Work on this drive
(type C: first) and the compiler finds its passes here:
    C HELLO.C           compile and link HELLO.COM, then type HELLO
    C -O SIEVE.C        BYTE's Sieve, optimised: SIEVE prints 1899 primes
    C -V ...            shows each pass as it runs
Its manual is in the doc folder of agn453's repository. The parser (P1) keeps
every global name in memory, so a very big program is best split into several
.C files, compiled with -C and linked together. Typing a pass yourself, mind
that the CCP turns the command line to capitals: LINQ's psect names are
lower case, so let C.COM run LINQ for you.

BBC BASIC (Z80) v5 (rtrussell/BBCZ80 on GitHub): type BBCBASIC. Its own test
programs are here too: BBCBASIC ALLTESTS runs them all. *BYE goes back to CP/M.

Their terms are beside them, in HITECH.TXT and BBCBASIC.TXT. HI-TECH C's
copyright remains with HI-TECH Software; BBC BASIC (Z80) is (c) Richard T.
Russell, under the zlib licence. Neither is part of plus3-cpm; they are here so
that a +3 has them to hand.

SCREEN.COM is plus3-cpm's (it's on the system disk too): SCREEN 51 for 51
columns in a wider font, and on a machine with the Timex modes and ULAplus,
SCREEN 80 for 80 columns and SCREEN AMBER or GREEN for colours.

D: is empty, for your own work.
"""


def hdf(raw):
    """The card behind a 128-byte HDF header ("RS-IDE", revision 1.1, data at 80h, and a geometry whose product
    is the card's sectors, as libspectrum, and so Fuse, reads it)."""
    n = len(raw) // 512
    heads, secs = 16, 32
    cyl = n // (heads * secs)
    assert cyl * heads * secs == n and n % 1024 == 0
    ident = bytearray(0x6A)
    for word, val in ((1, cyl), (3, heads), (6, secs)):
        ident[2 * word:2 * word + 2] = val.to_bytes(2, 'little')
    return b'RS-IDE' + bytes([0x1A, 0x11, 0x00, 0x80, 0x00]) + bytes(11) + bytes(ident) + raw


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'build' / 'plus3-cpm-classics.zip')
    c = mkp3d.Image(mkp3d.new(8))
    c.put('README.TXT', README.replace(b'\n', b'\r\n'))
    for name, text in classics.licences().items():
        c.put(name, text.encode('latin-1'))
    for name, data in sorted({**classics.hitech(), **classics.bbcbasic()}.items()):
        c.put(name, data)
    for f in sorted((ROOT / 'tests' / 'c').glob('*.C')):
        c.put(f.name, f.read_bytes())
    c.put('SCREEN.COM', build.screen_com())
    with tempfile.TemporaryDirectory() as t:
        host = Path(t) / 'host' / 'CPM'
        host.mkdir(parents=True)
        (host / 'C.P3D').write_bytes(c.data)
        (host / 'D.P3D').write_bytes(mkp3d.new(1))
        img = Path(t) / 'card.img'
        mkfat.build(str(img), str(Path(t) / 'host'), 64, 'CLASSICS', False, datetime.datetime(2026, 11, 28, 12, 0),
                    False)
        raw = img.read_bytes()
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in (('plus3-cpm-classics.img', raw), ('plus3-cpm-classics.hdf', hdf(raw))):
            info = zipfile.ZipInfo(name, (2026, 11, 28, 12, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    print(f'{out}: {out.stat().st_size} bytes; C: has {len(c.files())} files, '
          f'{(c.dsm + 1 - len(c.used())) * c.bls // 1024}K free')


if __name__ == '__main__':
    main()
