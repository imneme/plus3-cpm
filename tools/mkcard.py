#!/usr/bin/env python3
"""mkcard.py OUT.zip: the demos card for plus3-cpm's releases: a divMMC card image whose drive C: (/CPM/C.P3D, 8 MB)
holds the demos (demos/*.COM and *.TXT, as on the demos disk), plus3-cpm's SCREEN.COM and a README.TXT, and whose
D: (/CPM/D.P3D, 1 MB) is empty. The zip has the card twice: plus3-cpm-card.img (raw) and plus3-cpm-card.hdf (for
Fuse and Retro Virtual Machine), as mkclassics.py makes the classics card.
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
import mkfat        # noqa: E402
import mkp3d        # noqa: E402
from mkclassics import hdf      # noqa: E402

README = b"""\
This is drive C:, an 8 MB .P3D image on the
divMMC's SD card, put in by CARD.COM.

The demos are here: FERN, RIPPLE, ELVES, CRATES,
CRT, PRIMES, PASHELLO and MINISK (TYPE MINISK.TXT
first). demos/README.md in plus3-cpm says who
made each.

SCREEN 51 gives a wider font. On a machine with
the Timex modes and ULAplus, SCREEN 80 gives 80
columns, and SCREEN AMBER or GREEN colours.

D: is an empty 1 MB image. Copy things across
with PIP, as on the floppies.
"""


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'build' / 'plus3-cpm-card.zip')
    assert max(len(ln) for ln in README.split(b'\n')) <= 50      # it fits SCREEN 51 too
    c = mkp3d.Image(mkp3d.new(8))
    c.put('README.TXT', README.replace(b'\n', b'\r\n'))
    for f in sorted((ROOT / 'demos').glob('*.COM')) + sorted((ROOT / 'demos').glob('*.TXT')):
        c.put(f.name.upper(), f.read_bytes())
    c.put('SCREEN.COM', build.screen_com())
    with tempfile.TemporaryDirectory() as t:
        host = Path(t) / 'host' / 'CPM'
        host.mkdir(parents=True)
        (host / 'C.P3D').write_bytes(c.data)
        (host / 'D.P3D').write_bytes(mkp3d.new(1))
        img = Path(t) / 'card.img'
        mkfat.build(str(img), str(Path(t) / 'host'), 64, 'P3CPM', False, datetime.datetime(2026, 11, 29, 12, 0), False)
        raw = img.read_bytes()
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in (('plus3-cpm-card.img', raw), ('plus3-cpm-card.hdf', hdf(raw))):
            info = zipfile.ZipInfo(name, (2026, 11, 29, 12, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    print(f'{out}: {out.stat().st_size} bytes; C: has {len(c.files())} files, '
          f'{(c.dsm + 1 - len(c.used())) * c.bls // 1024}K free')


if __name__ == '__main__':
    main()
