"""The CP/M 2.2 disk for the Spectrum +3: what it's made of, and (on omse-ai's +3, when it's found) what it does.

    python3 -m unittest discover -s tests      from the repository's root

The first tests need only Python: DR's CCP source assembled by tools/asm8080.py must be the CCP Digital
Research shipped (the image inside dr/MOVCPM.COM), byte for byte but for its serial number. The rest boot the
disk on omse-ai's +3 (https://github.com/imneme/omse-ai, its `next` branch for now; see tests/cpmrun.py) and
use it as a person would: DIR, STAT, PIP, and ASM, LOAD and HELLO.
"""
import ctypes
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
import asm8080      # noqa: E402
import p3dsk        # noqa: E402
import build        # noqa: E402
import cpmrun       # noqa: E402


class Assembled(unittest.TestCase):
    def test_the_ccp_is_drs_shipped_ccp(self):
        _, mem = asm8080.assemble((ROOT / 'dr' / 'OS2CCP.ASM').read_text(encoding='latin-1'))
        mine = bytes(mem.get(a, 0) for a in range(0x800))
        shipped = (ROOT / 'dr' / 'MOVCPM.COM').read_bytes()[0x900:0x1100]   # the CCP, assembled at 0
        serial = mine.find(b'USER') + 4                                       # the 6-byte serial follows
        differ = [a for a in range(0x7C0) if mine[a] != shipped[a]]
        self.assertTrue(all(serial <= a < serial + 6 for a in differ), [hex(a) for a in differ])

    def test_the_bdos_puts_the_bios_at_f200h(self):
        a, _ = asm8080.assemble((ROOT / 'dr' / 'OS3BDOS.ASM').read_text(encoding='latin-1'), 0xDC00)
        self.assertEqual(a.symbols['BIOS'], 0xF200)


def poll_com():
    """Prints Wait> (BDOS 9), polls BDOS 11 until a key is down, reads it with echo (BDOS 1), and returns."""
    return bytes([0x11, 0x16, 0x01, 0x0E, 0x09, 0xCD, 0x05, 0x00,      # LD DE,msg / LD C,9 / CALL 5
                  0x0E, 0x0B, 0xCD, 0x05, 0x00, 0xB7, 0x28, 0xF8,      # loop: LD C,11 / CALL 5 / OR A / JR Z,loop
                  0x0E, 0x01, 0xCD, 0x05, 0x00, 0xC9]) + b'Wait>$'    # LD C,1 / CALL 5 / RET


def wt_com():
    """Makes and closes WT.TXT (BDOS 22, 16), then waits at the keyboard (BDOS 1) without exiting, so no warm
    boot writes anything out for it."""
    return bytes([0x11, 0x16, 0x01, 0x0E, 0x16, 0xCD, 0x05, 0x00,      # LD DE,fcb / LD C,22 / CALL 5
                  0x11, 0x16, 0x01, 0x0E, 0x10, 0xCD, 0x05, 0x00,      # LD DE,fcb / LD C,16 / CALL 5
                  0x0E, 0x01, 0xCD, 0x05, 0x00, 0xC9]) + bytes([0]) + b'WT      TXT' + bytes(24)   # fcb: 0116h


def cursor_com():
    """A program that writes a string through BDOS function 2: text placed with the ADM-3A's and VT52's cursor
    codes, ^^ home, ^X and ESC K to clear a line's tail, ^K up and ^L right."""
    code = bytes([0x21, 0x12, 0x01, 0x7E, 0xB7, 0xC8, 0xE5, 0x5F, 0x0E, 0x02, 0xCD, 0x05, 0x00, 0xE1, 0x23,
                  0xC3, 0x03, 0x01])          # LXI H,msg / loop: MOV A,M / ORA A / RZ / ... CALL 5 / ... JMP loop
    esc = b'\x1b'
    pos = lambda r, c: esc + b'=' + bytes([r + 32, c + 32])
    vt = lambda r, c: esc + b'Y' + bytes([r + 32, c + 32])
    msg = (b'\x1a' + pos(5, 10) + b'At row 5, col 10' + vt(7, 20) + b'VT52 row 7 col 20' + b'\x1e' + b'Home'
           + pos(12, 0) + b'XXXXXXXXXXXX' + pos(12, 4) + b'\x18' + pos(14, 0) + b'abcdef' + pos(14, 3) + esc + b'K'
           + pos(9, 30) + b'\x0b\x0b' + b'up2' + b'\x0c\x0c' + b'R' + pos(20, 0) + b'Done.\r\n\x00')
    return code + msg


def have_plus3():
    if cpmrun.Speccy is None:
        return False
    import speccy
    return '+3' in getattr(speccy, 'MODELS', ())


@unittest.skipUnless(have_plus3(), "needs omse-ai with its +3 (set OMSE_AI to a checkout of its next branch)")
class OnAPlus3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cursor = Path(build.BUILD) / 'CURSOR.COM'
        cursor.parent.mkdir(exist_ok=True)
        cursor.write_bytes(cursor_com())
        poll = Path(build.BUILD) / 'POLL.COM'
        poll.write_bytes(poll_com())
        wt = Path(build.BUILD) / 'WT.COM'
        wt.write_bytes(wt_com())
        d, _ = build.disk([cursor, poll, wt])
        cls.free = d.free_k()
        cls.zx = cpmrun.boot(d.to_edsk())

    def until(self, tail, most=800):
        for _ in range(most):
            self.zx.run(25)
            if cpmrun.screen(self.zx).rstrip().endswith(tail):
                return
        self.fail(f'never got to {tail!r}:\n{cpmrun.screen(self.zx)}')

    def run_command(self, text):
        cpmrun.type_line(self.zx, text)
        self.until('A>#')
        return cpmrun.screen(self.zx)

    def test_1_boots_to_a_prompt(self):
        s = cpmrun.screen(self.zx)
        self.assertIn('CP/M 2.2', s)
        self.assertTrue(s.rstrip().endswith('A>#'), s)

    def test_2_dir_and_stat(self):
        s = self.run_command('dir')
        for name in ('ASM      COM', 'PIP      COM', 'HELLO    ASM'):
            self.assertIn(name, s)
        self.assertIn(f'A: R/W, Space: {self.free}k', self.run_command('stat'))      # as p3dsk counts it

    def test_3_assemble_load_and_run(self):
        self.run_command('asm hello')
        self.run_command('load hello')
        self.assertIn('Hello from CP/M on the Spectrum +3!', self.run_command('hello'))

    def test_5_cursor_codes(self):
        cpmrun.type_line(self.zx, 'cursor')
        self.until('A>#')
        rows = cpmrun.screen(self.zx).split('\n')
        self.assertEqual(rows[0], 'Home')
        self.assertEqual(rows[5], ' ' * 10 + 'At row 5, col 10')
        self.assertEqual(rows[7], ' ' * 20 + 'VT52 row 7up2l R0')
        self.assertEqual(rows[12], 'XXXX')
        self.assertEqual(rows[14], 'abc')
        self.assertEqual(rows[20], 'Done.')

    def test_6_keys_overlapping_at_speed(self):
        """Melissa, typing at speed in Fuse, lost keys: each key went down before the last came up."""
        zx = self.zx
        prev = None
        for ch in 'dir':
            zx.press(ch.upper())
            zx.run(2)
            if prev:
                zx.release(prev)
            zx.run(2)
            prev = ch.upper()
        zx.release(prev)
        zx.run(2)
        zx.tap('ENTER')
        self.until('A>#')
        self.assertIn('A>dir\nA: ', cpmrun.screen(zx))       # typed whole, and run

    def test_7_the_cursor_shows_while_a_program_polls(self):
        """A program that polls with CONST (as BBC BASIC does at its prompt) instead of waiting in CONIN still
        gets a cursor, once it has polled a while with nothing printed."""
        cpmrun.type_line(self.zx, 'poll')
        for _ in range(200):
            self.zx.run(5)
            if cpmrun.screen(self.zx).rstrip().endswith('Wait>#'):
                break
        self.assertTrue(cpmrun.screen(self.zx).rstrip().endswith('Wait>#'), cpmrun.screen(self.zx)[-80:])
        cpmrun.type_line(self.zx, 'x', enter=False)
        self.until('A>#')
        self.assertIn('Wait>x', cpmrun.screen(self.zx))

    def test_8_a_directory_write_goes_to_the_disk_at_once(self):
        """DR's deblocking writes a directory sector through at once (in case the disk changes or the power goes),
        not when the host buffer next moves: WT makes and closes a file and then waits, without a warm boot."""
        cpmrun.type_line(self.zx, 'wt')
        self.zx.run(400)
        names = list(p3dsk.Disk.from_bytes(self.zx.disk_bytes()).files())
        self.assertIn('WT.TXT', names)
        cpmrun.type_line(self.zx, 'x', enter=False)
        self.until('A>#')

    def test_4_pip_copies(self):
        self.run_command('pip copy.com=hello.com')
        self.assertIn('Hello from CP/M on the Spectrum +3!', self.run_command('copy'))


def colours_com():
    """PASTA/80's runtime sets colours with ESC T n and ESC S n: a mono screen must swallow them whole."""
    code = bytes([0x21, 0x12, 0x01, 0x7E, 0xB7, 0xC8, 0xE5, 0x5F, 0x0E, 0x02, 0xCD, 0x05, 0x00, 0xE1, 0x23,
                  0xC3, 0x03, 0x01])
    return code + b'\x1bT7\x1bS1Clean\x1bT2 text\r\n\x00'


@unittest.skipUnless(have_plus3(), "needs omse-ai with its +3 (set OMSE_AI to a checkout of its next branch)")
class TwoDrives(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        colours = Path(build.BUILD) / 'COLOURS.COM'
        colours.parent.mkdir(exist_ok=True)
        colours.write_bytes(colours_com())
        a, _ = build.disk()
        b, _ = build.disk([colours], plain=True)
        cls.zx = cpmrun.boot(a.to_edsk(), b=b.to_edsk())

    def run_command(self, text, prompt='>#'):
        cpmrun.type_line(self.zx, text)
        for _ in range(800):
            self.zx.run(25)
            if cpmrun.screen(self.zx).rstrip().endswith(prompt):
                return cpmrun.screen(self.zx)
        self.fail(cpmrun.screen(self.zx))

    def test_1_b_has_its_own_files(self):
        s = self.run_command('dir b:')
        self.assertIn('B: COLOURS  COM', s)

    def test_2_copy_to_b_and_build_there(self):
        self.run_command('pip b:=a:hello.asm')
        self.run_command('b:', 'B>#')
        self.run_command('a:asm hello', 'B>#')
        self.run_command('a:load hello', 'B>#')
        self.assertIn('Hello from CP/M on the Spectrum +3!', self.run_command('hello', 'B>#'))
        self.assertIn('COLOURS', self.run_command('dir', 'B>#'))

    def test_4_mini_sk_from_b(self):
        """Melissa's Mini-SK (demos/MINISK.COM, HI-TECH C's runtime): a term in, its value out, ^Z back."""
        demos, _ = build.disk([str(ROOT / 'demos' / 'MINISK.COM')], plain=True)
        zx = cpmrun.boot(build.disk()[0].to_edsk(), b=demos.to_edsk())
        for text, prompt in (('b:minisk', 'Term> #'), ('(((+ I) 4200) 54)', 'Term> #')):
            cpmrun.type_line(zx, text)
            for _ in range(2000):
                zx.run(25)
                if cpmrun.screen(zx).rstrip().endswith(prompt):
                    break
        self.assertIn('4254', cpmrun.screen(zx))
        cpmrun.type_line(zx, '\x1a')
        for _ in range(400):
            zx.run(25)
            if cpmrun.screen(zx).rstrip().endswith('A>#'):
                break
        self.assertTrue(cpmrun.screen(zx).rstrip().endswith('A>#'), cpmrun.screen(zx)[-200:])

    def test_3_colour_codes_swallowed(self):
        s = self.run_command('b:colours')
        self.assertIn('Clean text', s)


@unittest.skipUnless(have_plus3(), "needs omse-ai with its +3 (set OMSE_AI to a checkout of its next branch)")
class PlusThreeDOSReadsIt(unittest.TestCase):
    def test_cat_from_plus3_basic(self):
        """The bootstrap sector's disk specification says two reserved tracks, and +3DOS follows it."""
        d, _ = build.disk()
        zx = cpmrun.Speccy(model='+3', boot_frames=0)
        zx.insert_disk(d.to_edsk())
        zx.run(200)
        zx.tap('DOWN')                          # +3 BASIC
        zx.run(10)
        zx.tap('ENTER')
        zx.run(80)
        zx.type('cat', verify=False)
        zx.tap('ENTER')
        zx.run(500)
        s = ' '.join(zx.screen_text().split())
        self.assertIn('PIP .COM 8K', s)
        self.assertIn(f'{d.free_k()}K free', s)


import datetime        # noqa: E402
import tempfile        # noqa: E402
import mkfat           # noqa: E402
import mkp3d           # noqa: E402

STAMP = datetime.datetime(2026, 11, 28, 12, 0)
HELLO_TXT = b'Hello from the card: a .P3D on a FAT card, through the divMMC.\r\n'
BIG = bytes((i * 7919 + (i >> 9) * 31) & 0xFF for i in range(100000))   # tracks 0-2, records past 255


def p3d(mb=8, files=()):
    img = mkp3d.Image(mkp3d.new(mb))
    for name, data in files:
        img.put(name, data)
    return img


def card(where, images, fat32=False, size_mb=40, pieces=None, shared=None):
    """An SD card image at where/card.img: images maps a path on the card ('CPM/C.P3D') to a .p3d's bytes;
    pieces maps one of those paths to the clusters it's to be split at (mkfat put --at), the rest whole."""
    host = Path(where) / 'host'
    for path, data in images.items():
        if pieces and path in pieces:
            (host / path).parent.mkdir(parents=True, exist_ok=True)
            continue
        f = host / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
    host.mkdir(parents=True, exist_ok=True)
    img = Path(where) / 'card.img'
    if shared:                                  # Garry Lancaster's shared layout (the PYNQ's card): partition 1
        mkfat.build(str(img), str(host), size_mb, 'P3CPM', fat32, STAMP, False, part_start=shared)
        with open(img, 'r+b') as f:             # type 7Fh from LBA 1 for the +3e, partition 2 the FAT
            mbr = bytearray(f.read(512))
            fat_entry = mbr[446:462]
            mbr[446:462] = bytes([0, 0, 0, 0, 0x7F, 0, 0, 0]) + (1).to_bytes(4, 'little') + (shared - 1).to_bytes(4, 'little')
            mbr[462:478] = fat_entry
            f.seek(0)
            f.write(mbr)
    else:
        mkfat.build(str(img), str(host), size_mb, 'P3CPM', fat32, STAMP, False)
    for path, n in (pieces or {}).items():
        f = Path(where) / 'loose' / Path(path).name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(images[path])
        vol = mkfat.Volume(str(img))
        need = -(-len(images[path]) // vol.cb)
        per = -(-need // n)
        top = vol.count + 1                     # the last cluster; the volume's end is free
        at = [top - (n - k) * (per + 8) + 1 for k in range(n)]
        mkfat.put(str(img), str(f), '/' + str(Path(path).parent), at=at)
    return img


def boot_with(images, cfg=None, kind='sdhc', fat32=False, pieces=None, frames=900):
    """A machine booted with a card holding images (and CPM.CFG = cfg, if given); its tmp dir kept on it."""
    t = tempfile.TemporaryDirectory()
    img = card(t.name, images, fat32=fat32, pieces=pieces) if images is not None else None
    d, _ = build.disk(cfg=cfg)
    zx = cpmrun.boot(d.to_edsk(), frames=frames, card=str(img) if img else None, kind=kind)
    zx._tmp, zx._img = t, img
    return zx


def command(zx, text, prompt='>#', most=1600):
    cpmrun.type_line(zx, text)
    for _ in range(most):
        zx.run(25)
        if cpmrun.screen(zx).rstrip().endswith(prompt):
            return cpmrun.screen(zx)
    raise AssertionError(cpmrun.screen(zx))


def mkfat_read(img, path):
    """A file's bytes off a FAT card image, through mkfat's own reader (not CP/M's)."""
    vol = mkfat.Volume(str(img))
    return vol.read_file(vol.lookup(path))


@unittest.skipUnless(have_plus3(), "needs omse-ai with its +3 (set OMSE_AI to a checkout of its next branch)")
class OnACard(unittest.TestCase):
    """A divMMC (automap off) with a FAT16 card: CARD.COM, run by the cold boot, puts in C: from the default
    /CPM/C.P3D; CP/M reads and writes it."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.img = card(cls.tmp.name, {'CPM/C.P3D': p3d(8, [('HELLO.TXT', HELLO_TXT), ('BIG.BIN', BIG)]).data})
        d, _ = build.disk()
        cls.zx = cpmrun.boot(d.to_edsk(), frames=900, card=str(cls.img))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_command(self, text, prompt='>#'):
        cpmrun.type_line(self.zx, text)
        for _ in range(1600):
            self.zx.run(25)
            if cpmrun.screen(self.zx).rstrip().endswith(prompt):
                return cpmrun.screen(self.zx)
        self.fail(cpmrun.screen(self.zx))

    def test_1_the_cold_boot_puts_c_in(self):
        self.assertIn('C: /CPM/C.P3D, 8 MB', cpmrun.screen(self.zx))

    def test_2_dir_type_stat(self):
        self.assertIn('HELLO    TXT', self.run_command('dir c:'))
        self.assertIn(HELLO_TXT.decode().strip(), self.run_command('type c:hello.txt'))
        free = (8192 - 16 - 4 - 100)            # the directory's 16K, HELLO.TXT's 4K block, BIG.BIN's 25
        self.assertIn(f'Bytes Remaining On C: {free}k', self.run_command('stat c:'))

    def test_3_build_and_run_on_c(self):
        self.run_command('pip c:=a:hello.asm')
        self.run_command('c:', 'C>#')
        self.run_command('a:asm hello', 'C>#')
        self.run_command('a:load hello', 'C>#')
        self.assertIn('Hello from CP/M on the Spectrum +3!', self.run_command('hello', 'C>#'))
        self.run_command('a:', 'A>#')

    def test_4_what_cp_m_wrote_reads_back_off_the_card(self):
        """mkfat finds the .p3d on the card image, mkp3d reads CP/M's files out of it: two other readers."""
        self.run_command('pip c:copy.asm=a:hello.asm')
        data = mkfat_read(self.img, '/CPM/C.P3D')
        img = mkp3d.Image(data)
        mine = (ROOT / 'disk' / 'HELLO.ASM').read_bytes()
        got = img.get('COPY.ASM')
        self.assertEqual(got[:len(mine)], mine)
        self.assertTrue(all(b == 0x1A for b in got[len(mine):]))

    def test_5_a_file_across_tracks(self):
        """100K, written by mkp3d, copied by PIP: three of the image's 64K tracks, records past 255."""
        self.run_command('pip c:big2.bin=c:big.bin')
        img = mkp3d.Image(mkfat_read(self.img, '/CPM/C.P3D'))
        self.assertEqual(img.get('BIG2.BIN')[:len(BIG)], BIG)


def plus3dos(text):
    """A file as +3 BASIC's SAVE "CPM.CFG" CODE writes it: a 128-byte PLUS3DOS header with the file's length
    (header included) at bytes 11-14 and its checksum at 127, then the text, then the record's slack."""
    h = bytearray(128)
    h[0:8] = b'PLUS3DOS'
    h[8], h[9], h[10] = 0x1A, 1, 0
    h[11:15] = (128 + len(text)).to_bytes(4, 'little')
    h[15] = 3                                   # CODE
    h[16:18] = len(text).to_bytes(2, 'little')
    h[18:20] = (32768).to_bytes(2, 'little')
    h[127] = sum(h[:127]) & 0xFF
    body = bytes(h) + text
    return body + b'Q' * (-len(body) % 128)     # not ^Z: the header's length must be what stops it


@unittest.skipUnless(have_plus3(), "needs omse-ai with its +3 (set OMSE_AI to a checkout of its next branch)")
class CardShapes(unittest.TestCase):
    def test_fat32(self):
        zx = boot_with({'CPM/C.P3D': p3d(4, [('HELLO.TXT', HELLO_TXT)]).data}, fat32=True)
        self.assertIn('C: /CPM/C.P3D, 4 MB', cpmrun.screen(zx))
        self.assertIn(HELLO_TXT.decode().strip(), command(zx, 'type c:hello.txt'))

    def test_a_fragmented_image(self):
        """A .p3d in three pieces on the card (as a Mac's copy can leave it, Melissa found on the PYNQ): CARD
        follows its clusters, and PIP reads a 400K file across the breaks and writes a copy across them."""
        data = bytes((i * 131 + (i >> 8)) & 0xFF for i in range(400000))
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        img = card(t.name, {'CPM/C.P3D': p3d(1, [('BIG.BIN', data)]).data}, pieces={'CPM/C.P3D': 3})
        d, _ = build.disk()
        zx = cpmrun.boot(d.to_edsk(), frames=900, card=str(img))
        self.assertIn('C: /CPM/C.P3D, 1 MB', cpmrun.screen(zx))
        command(zx, 'pip c:copy.bin=c:big.bin', most=4000)
        got = mkp3d.Image(mkfat_read(img, '/CPM/C.P3D')).get('COPY.BIN')
        self.assertEqual(got[:len(data)], data)

    def test_a_shared_card(self):
        """The PYNQ's card: an MBR whose partition 1 is the +3e's (type 7Fh) and partition 2 the FAT."""
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        img = card(t.name, {'CPM/C.P3D': p3d(1, [('HELLO.TXT', HELLO_TXT)]).data}, shared=8192)
        d, _ = build.disk()
        zx = cpmrun.boot(d.to_edsk(), frames=900, card=str(img))
        self.assertIn('C: /CPM/C.P3D, 1 MB', cpmrun.screen(zx))
        self.assertIn(HELLO_TXT.decode().strip(), command(zx, 'type c:hello.txt'))

    def test_card_kinds_read_and_write(self):
        """SD 2.0 standard capacity, SD 1.x and an MMC are addressed by byte, not sector."""
        for kind in ('sdsc', 'sdv1', 'mmc'):
            with self.subTest(kind=kind):
                zx = boot_with({'CPM/C.P3D': p3d(1, [('HELLO.TXT', HELLO_TXT)]).data}, kind=kind)
                self.assertIn('C: /CPM/C.P3D, 1 MB', cpmrun.screen(zx))
                command(zx, 'pip c:copy.txt=c:hello.txt')
                self.assertIn(HELLO_TXT.decode().strip(), command(zx, 'type c:copy.txt'))
                got = mkp3d.Image(mkfat_read(zx._img, '/CPM/C.P3D')).get('COPY.TXT')
                self.assertEqual(got[:len(HELLO_TXT)], HELLO_TXT)

    def test_cpm_cfg_and_what_it_refuses(self):
        cfg = (b'; drives for the test\r\n'
               b'D: /cpm/sub/work.p3d   ; a folder down, and lower case\r\n'
               b'E: /CPM/NONE.P3D\r\n'
               b'F: /CPM/BIG.P3D\r\n'
               b'G: /CPM/BITS.P3D\r\n'
               b'H: /CPM/JUNK.P3D\r\n'
               b'I: /CPM/SUB/WORK.P3D\r\n'
               b'B: /CPM/FLOPPY.P3D\r\n'
               b'Z: /CPM/ZED.P3D\r\n'
               b'J: /CPM/TOOLONGNAME.P3D\r\n\x1a')
        zx = boot_with({'CPM/SUB/WORK.P3D': p3d(2, [('HELLO.TXT', HELLO_TXT)]).data,
                        'CPM/BIG.P3D': mkp3d.new(16),
                        'CPM/BITS.P3D': p3d(1).data,
                        'CPM/JUNK.P3D': bytes(range(256)) * 4096}, cfg=cfg, pieces={'CPM/BITS.P3D': 2})
        s = cpmrun.screen(zx)
        for line in ('D: /cpm/sub/work.p3d, 2 MB',
                     'E: /CPM/NONE.P3D: not on the card.',
                     'F: /CPM/BIG.P3D: over 8 MB',
                     'G: /CPM/BITS.P3D, 1 MB',
                     'H: /CPM/JUNK.P3D: not a .P3D',
                     'I: /CPM/SUB/WORK.P3D: already a drive.',
                     'J: /CPM/TOOLONGNAME.P3D: not an 8.3 path.',
                     "CPM.CFG: A: and B: are the floppies",
                     "CPM.CFG: a line that isn't a drive letter and a path."):
            self.assertIn(line, s)
        self.assertIn(HELLO_TXT.decode().strip(), command(zx, 'type d:hello.txt'))
        self.assertIn('Bdos Err On E: Select', command(zx, 'dir e:', '#', most=200))

    def test_cpm_cfg_saved_from_basic(self):
        zx = boot_with({'CPM/WORK.P3D': p3d(1, [('HELLO.TXT', HELLO_TXT)]).data},
                       cfg=plus3dos(b'D: /CPM/WORK.P3D\r\n'))
        s = cpmrun.screen(zx)
        self.assertIn('D: /CPM/WORK.P3D, 1 MB', s)
        self.assertNotIn('CPM.CFG:', s)

    def test_no_card(self):
        """No divMMC: the cold boot's CARD says nothing; run by hand, it says there's no card."""
        zx = boot_with(None)
        self.assertNotIn('CARD', cpmrun.screen(zx))
        self.assertIn('CARD: no card', command(zx, 'card'))

    def test_a_card_with_no_drives_says_so_at_the_cold_boot(self):
        """Melissa, on the PYNQ: "there wasn't any evidence CARD.COM had run". Only "no card" is quiet now."""
        zx = boot_with({})
        self.assertIn('CARD: no drives on the card', cpmrun.screen(zx))

    def test_run_again_by_hand(self):
        zx = boot_with({'CPM/C.P3D': p3d(1, [('HELLO.TXT', HELLO_TXT)]).data})
        command(zx, 'c:', 'C>#')
        s = command(zx, 'a:card', 'C>#')
        self.assertEqual(s.count('C: /CPM/C.P3D, 1 MB'), 2)
        self.assertIn('C: HELLO    TXT', command(zx, 'dir', 'C>#'))


def stamped_p3d():
    """An 8 MB .p3d as a Next leaves it after CP/M 3 has used it: its date-stamp entries (21h) full of times,
    here four of them holding words that also read as free blocks 100-131, and a file past them."""
    img = p3d(8)
    for k, e in enumerate((3, 7, 11, 15)):
        o = mkp3d.HEADER + 32 * e
        for j in range(8):
            img.data[o + 16 + 2 * j:o + 18 + 2 * j] = (100 + 8 * k + j).to_bytes(2, 'little')
    for e in range(0, 40):                      # the file's entry after them: fill the slots before it
        o = mkp3d.HEADER + 32 * e
        if img.data[o] == 0xE5:
            img.data[o] = 0x10                  # user 16: not a file CP/M 2.2 shows (and not 20h or more)
    img.put('HELLO.TXT', HELLO_TXT)
    return img


@unittest.skipUnless(have_plus3(), "needs omse-ai with its +3 (set OMSE_AI to a checkout of its next branch)")
class TheBdosPatch(unittest.TestCase):
    """build.py's one change to DR's BDOS: CP/M 3's label and date-stamp entries skipped at login."""
    def boot(self, classic):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        img = card(t.name, {'CPM/C.P3D': stamped_p3d().data})
        d, _ = build.disk(classic=classic)
        return cpmrun.boot(d.to_edsk(), frames=900, card=str(img))

    def test_patched_free_space_is_true(self):
        zx = self.boot(classic=False)
        self.assertIn(HELLO_TXT.decode().strip(), command(zx, 'type c:hello.txt'))
        self.assertIn('Bytes Remaining On C: 8172k', command(zx, 'stat c:'))      # 8192 - 16 - 4

    def test_classic_works_but_stamps_look_used(self):
        zx = self.boot(classic=True)
        self.assertIn(HELLO_TXT.decode().strip(), command(zx, 'type c:hello.txt'))
        self.assertIn('Bytes Remaining On C: 8044k', command(zx, 'stat c:'))      # and 32 blocks of 4K less


@unittest.skipUnless(have_plus3(), "needs omse-ai with its +3 (set OMSE_AI to a checkout of its next branch)")
class CpmCfgFromBasic(unittest.TestCase):
    def test_plus3_basic_writes_it_and_card_reads_it(self):
        """+3 BASIC erases CPM.CFG and SAVEs a new one as CODE (with +3DOS's header); after a reset into CP/M,
        CARD reads it and puts in the drive it names."""
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        img = card(t.name, {'CPM/WORK.P3D': p3d(1, [('HELLO.TXT', HELLO_TXT)]).data})
        d, _ = build.disk()
        zx = cpmrun.Speccy(model='+3', boot_frames=0)
        zx.fit_divmmc(None, card=str(img), writable=True, write_protect=False, boot_frames=0)
        zx.insert_disk(d.to_edsk())
        zx.run(200)
        zx.tap('DOWN')                          # +3 BASIC
        zx.run(10)
        zx.tap('ENTER')
        zx.run(80)
        for line, frames in (('erase "cpm.cfg"', 400),
                             ('10 let a$="D: /CPM/WORK.P3D"+chr$ 13+chr$ 10: for i=1 to len a$: '
                              'poke 32767+i,code a$(i): next i: save "cpm.cfg" code 32768,len a$', 50),
                             ('run', 600)):
            zx.type(line, raw=True, verify=False)
            zx.tap('ENTER')
            zx.run(frames)
        self.assertIn('0 OK, 10:', ' '.join(zx.screen_text().split()))
        zx.lib.zx_reset(zx.z)                   # the menu again, then the Loader
        zx.run(200)
        zx.tap('ENTER')
        zx.run(900)
        self.assertIn('D: /CPM/WORK.P3D, 1 MB', cpmrun.screen(zx))
        self.assertIn(HELLO_TXT.decode().strip(), command(zx, 'type d:hello.txt'))



@unittest.skipUnless(have_plus3(), "needs omse-ai with its +3 (set OMSE_AI to a checkout of its next branch)")
class Screens(unittest.TestCase):
    """SCREEN.COM on a +3: 51 columns in OpenCPM+3's 5-pixel font on the usual screen, 80 on the Timex hi-res
    screen (omse-ai's Timex modes on: a +3 never had them, a Next does), back to the system's 64, and colours
    through ULAplus (on too)."""
    @classmethod
    def setUpClass(cls):
        d, _ = build.disk()
        cls.zx = cpmrun.boot(d.to_edsk())
        cls.zx.timex()
        cls.zx.ulaplus()

    def palette(self):
        p = self.zx.ulaplus_palette(frame=False)
        return self.zx.ulaplus_state[0], p[0], p[15], p[24], p[31]

    def test_1_fifty_one_columns(self):
        zx = self.zx
        s = command(zx, 'screen 51')
        self.assertEqual(cpmrun.columns(zx), 51)
        self.assertEqual(s.strip(), 'A>#')                  # cleared, and the warm boot's prompt
        self.assertIn('SCREEN   COM', command(zx, 'dir'))
        rows = command(zx, 'x' * 60).splitlines()           # the CCP's echo wraps at 51, then its "?"
        i = rows.index('A>' + 'x' * 49)
        self.assertEqual(rows[i + 1], 'x' * 11)
        self.assertEqual(rows[i + 2], 'X' * 51)
        self.assertEqual(rows[i + 3], 'X' * 9 + '?')
        self.assertEqual(zx.timex_port, 0)
        self.assertTrue(zx.lib.zx_paging(zx.z) & 8)        # page 7's screen still

    def test_2_eighty_columns_on_the_hi_res_screen(self):
        zx = self.zx
        command(zx, 'screen 80')
        self.assertEqual(cpmrun.columns(zx), 80)
        self.assertEqual(zx.timex_port, 6)                   # hi-res, black ink
        self.assertFalse(zx.lib.zx_paging(zx.z) & 8)       # page 5's screen
        rows = command(zx, 'y' * 85).splitlines()
        i = rows.index('A>' + 'y' * 78)
        self.assertEqual(rows[i + 1], 'y' * 7)
        self.assertEqual(rows[i + 2], 'Y' * 80)
        self.assertEqual(rows[i + 3], 'Y' * 5 + '?')
        s = command(zx, 'stat')
        self.assertIn('A: R/W, Space:', s)
        # and what the Timex hi-res screen shows: the prompt's A, at pixel 16, in bright black on bright white
        top = s.splitlines().index('A>#') if 'A>#' in s.splitlines() else None
        self.assertIsNotNone(top)
        zx.run(2)
        data, w, _ = zx.indices(border=False, wide=True)
        glyph = cpmrun.GLYPHS5[8 * (ord('A') - 32):8 * (ord('A') - 31)]
        for k in range(8):
            y = top * 8 + k
            want = [8 if (glyph[k] >> (7 - b)) & 1 else 15 for b in range(6)]
            self.assertEqual(list(data[y * w + 16:y * w + 22]), want, f'row {k}')

    def test_3_back_to_sixty_four(self):
        zx = self.zx
        s = command(zx, 'screen 64')
        self.assertEqual(cpmrun.columns(zx), 64)
        self.assertEqual(s.strip(), 'A>#')
        self.assertEqual(zx.timex_port, 0)
        self.assertTrue(zx.lib.zx_paging(zx.z) & 8)
        self.assertIn('SCREEN   COM', command(zx, 'dir'))

    def test_4_it_says_how(self):
        s = command(self.zx, 'screen')
        self.assertIn('SCREEN 80: 80 columns', s)
        self.assertIn('SCREEN AMBER, GREEN', s)
        said = s.splitlines()[s.splitlines().index('A>screen') + 1:]
        self.assertTrue(all(len(r) <= 51 for r in said), s)           # fits SCREEN 51
        self.assertIn('Now 64.', s)
        self.assertIn('SCREEN 51: 51 columns', command(self.zx, 'screen 72'))
        self.assertIn('SCREEN 51: 51 columns', command(self.zx, 'screen 80 blue'))
        self.assertEqual(cpmrun.columns(self.zx), 64)            # nothing changed by either

    def test_5_colours_through_ulaplus(self):
        zx = self.zx
        self.assertEqual(self.palette()[0], False)
        s = command(zx, 'screen amber')
        self.assertEqual(self.palette(), (True, 0xBC, 0x00, 0xBC, 0x00))   # the ink's entries, the paper's
        self.assertEqual(cpmrun.columns(zx), 64)                  # (colours alone: the screen as it was)
        zx.run(2)
        data, w, _ = zx.indices(border=False)
        self.assertEqual(data[0], 16 + 15)                        # paper: group 0's 8 + 7
        self.assertIn(16 + 0, data)                               # and ink, somewhere in the text
        command(zx, 'screen 80 g')
        self.assertEqual(cpmrun.columns(zx), 80)
        self.assertEqual(self.palette(), (True, 0xE4, 0x00, 0xE4, 0x00))
        zx.run(2)
        data, w, _ = zx.indices(border=False, wide=True)
        self.assertEqual(data[0], 16 + 31)                        # hi-res's paper: group 1's paper half
        self.assertIn(16 + 24, data)
        command(zx, 'screen white 64')
        self.assertEqual(self.palette()[0], False)
        self.assertEqual(cpmrun.columns(zx), 64)


class TheDemosCard(unittest.TestCase):
    """tools/mkcard.py's card, as released: CARD puts its drives in, and its README reads whole at 51 columns."""
    def test_it_mounts_and_its_readme_fits_51_columns(self):
        sys.path.insert(0, str(Path(build.ROOT) / 'tools'))
        import mkcard
        import zipfile
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        z = Path(t.name) / 'card.zip'
        sys.argv, argv = ['mkcard.py', str(z)], sys.argv
        try:
            mkcard.main()
        finally:
            sys.argv = argv
        img = Path(t.name) / 'card.img'
        img.write_bytes(zipfile.ZipFile(z).read('plus3-cpm-card.img'))
        d, _ = build.disk()
        zx = cpmrun.boot(d.to_edsk(), frames=900, card=str(img))
        s = cpmrun.screen(zx)
        self.assertIn('C: /CPM/C.P3D, 8 MB', s)
        self.assertIn('D: /CPM/D.P3D, 1 MB', s)
        for name in ('MINISK   COM', 'SCREEN   COM', 'ELVES    COM'):
            self.assertIn(name, command(zx, 'dir c:'))
        command(zx, 'screen 51')
        s = command(zx, 'type c:readme.txt')
        for line in mkcard.README.decode().splitlines():
            if line:
                self.assertIn(line, s.splitlines())


class FromTape(unittest.TestCase):
    """A +2A: no floppy controller at all. CPMBOOT.TAP (build.py --tape) loads from the menu's Loader; A: is the
    RAM disk it brings (CARD.COM, CPM.CFG, PIP.COM), and CARD puts in the card's drives, here from a card shared
    with the +3e (its partition, type 7Fh, first)."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        img = card(cls.tmp.name, {'CPM/C.P3D': p3d(1, [('HELLO.TXT', HELLO_TXT),
                                                        ('SCREEN.COM', build.screen_com())]).data}, shared=8192)
        cls.zx = zx = cpmrun.Speccy(model='+2a', boot_frames=0)
        zx.timex()                              # (for test_4: a +2A never had them; a Next does)
        zx.fit_divmmc(None, card=str(img), writable=True, write_protect=False, boot_frames=0)
        zx.insert_tape(build.tape())
        zx.run(200)
        zx.tap('ENTER')                         # the Loader: LOAD "" from tape
        for _ in range(200):
            zx.run(25)
            if cpmrun.screen(zx).rstrip().endswith('A>#'):
                break

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_1_boots_with_the_card(self):
        s = cpmrun.screen(self.zx)
        self.assertIn('CP/M 2.2 (58K)', s)
        self.assertIn('C: /CPM/C.P3D, 1 MB', s)

    def test_2_a_is_the_ram_disk(self):
        s = command(self.zx, 'dir a:')
        for name in ('CARD     COM', 'CPM      CFG', 'PIP      COM'):
            self.assertIn(name, s)

    def test_3_pip_between_the_ram_disk_and_the_card(self):
        command(self.zx, 'pip a:hi.txt=c:hello.txt')
        self.assertIn(HELLO_TXT.decode().strip(), command(self.zx, 'type a:hi.txt'))
        command(self.zx, 'pip c:=a:card.com')
        self.assertIn('CARD     COM', command(self.zx, 'dir c:'))
        self.assertIn('B: Select', command(self.zx, 'dir b:', '#', most=200))

    def test_4_screen_80_moves_the_ram_disk_and_back(self):
        zx = self.zx
        command(zx, '')                                 # (test_3's Bdos Err waits for a key)
        command(zx, 'c:screen 80')
        self.assertEqual(cpmrun.columns(zx), 80)
        page7 = ctypes.string_at(zx.lib.zx_bank(zx.z, 7), 16384)
        self.assertIn(b'CARD    COM', page7[:1024])     # A:'s directory, now in page 7
        for name in ('CARD     COM', 'CPM      CFG', 'PIP      COM'):
            self.assertIn(name, command(zx, 'dir a:'))
        command(zx, 'era a:hi.txt')                     # (test_3's: the 16K disk is full with it)
        command(zx, 'pip a:hires.txt=c:hello.txt')      # written to the disk where it is now
        command(zx, 'c:screen 64')
        self.assertEqual(cpmrun.columns(zx), 64)
        page5 = ctypes.string_at(zx.lib.zx_bank(zx.z, 5), 16384)
        self.assertIn(b'HIRES   TXT', page5[:1024])     # and back in page 5, with what was written
        self.assertIn(HELLO_TXT.decode().strip(), command(zx, 'type a:hires.txt'))



@unittest.skipUnless(have_plus3() and os.environ.get('OMSE_AI_P3E'),
                     "needs omse-ai and Garry Lancaster's +3e ROMs (set OMSE_AI_P3E to their folder)")
class FromPartition(unittest.TestCase):
    """The +3e (its ROMs on omse-ai's +2A, the divMMC's automap off): a +3DOS partition at c:, CPMINST.TAP puts
    the program there, and LOAD "c:cpm" starts CP/M with no tape."""
    def test_install_then_load_from_the_partition(self):
        sys.path.insert(0, str(cpmrun.OMSE_AI / 'tests'))
        import test_plus2a as T
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        blank = Path(t.name) / 'blank.img'
        blank.write_bytes(bytes(32 * 1048576))
        zx = cpmrun.Speccy(model='+2a', roms_plus2a=T.p3e_roms(), boot_frames=0)
        zx.fit_divmmc(None, card=str(blank), writable=True, write_protect=False, boot_frames=0)
        zx.run(300)
        T.quiet(zx)
        zx.hold('DOWN', 3); zx.run(10); zx.hold('ENTER', 3); zx.run(40)    # +3 BASIC
        for ln in ('FORMAT TO 0,15', 'Y', 'NEW DATA "cpm",1', 'MOVE "c:" IN "cpm"', 'LOAD "t:"'):
            T.say(zx, ln)
            T.quiet(zx)
        zx.insert_tape(build.tape(install=True))
        T.say(zx, 'LOAD ""')
        T.quiet(zx)
        zx.run(300)
        self.assertIn('Now LOAD "c:cpm" starts CP/M', ' '.join(zx.screen_text().split()))
        T.say(zx, 'LOAD "c:cpm"')
        for _ in range(80):
            zx.run(25)
            if cpmrun.screen(zx).rstrip().endswith('A>#'):
                break
        self.assertIn('CP/M 2.2 (58K)', cpmrun.screen(zx))


if __name__ == '__main__':
    unittest.main()
