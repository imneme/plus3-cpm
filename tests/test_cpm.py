"""The CP/M 2.2 disk for the Spectrum +3: what it's made of, and (on omse-ai's +3, when it's found) what it does.

    python3 -m unittest discover -s tests      from the repository's root

The first tests need only Python: DR's CCP source assembled by tools/asm8080.py must be the CCP Digital
Research shipped (the image inside dr/MOVCPM.COM), byte for byte but for its serial number. The rest boot the
disk on omse-ai's +3 (https://github.com/imneme/omse-ai, its `next` branch for now; see tests/cpmrun.py) and
use it as a person would: DIR, STAT, PIP, and ASM, LOAD and HELLO.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
import asm8080      # noqa: E402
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
        d, _ = build.disk([cursor])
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
        self.assertIn('A>dir\nA: ASM', cpmrun.screen(zx))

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


if __name__ == '__main__':
    unittest.main()
