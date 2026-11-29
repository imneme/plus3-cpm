"""Classic CP/M software on plus3-cpm, from a card drive: HI-TECH C V3.09 compiles and runs C, and BBC BASIC (Z80)
passes its own test suite. Neither is kept in this repository: tests/classics.py fetches them from where they live,
pinned by commit and SHA-256, and these tests skip, saying why, when that can't be done (offline, say).

    python3 -m unittest tests.test_classics
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
import build        # noqa: E402
import classics     # noqa: E402
import cpmrun       # noqa: E402
import mkp3d        # noqa: E402
from test_cpm import card, have_plus3   # noqa: E402

try:
    KITS = {**classics.hitech(), **classics.bbcbasic()}
    WHY = None
except classics.Unavailable as e:
    KITS, WHY = None, str(e)


@unittest.skipUnless(have_plus3(), "needs omse-ai with its +3 (set OMSE_AI to a checkout of its next branch)")
@unittest.skipIf(KITS is None, f'the classics could not be fetched: {WHY}')
class Classics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        img = mkp3d.Image(mkp3d.new(8))
        for name, data in sorted(KITS.items()):
            img.put(name, data)
        for f in sorted((ROOT / 'tests' / 'c').glob('*.C')):
            img.put(f.name, f.read_bytes())
        cls.img = card(cls.tmp.name, {'CPM/C.P3D': bytes(img.data)})
        d, _ = build.disk()
        cls.zx = cpmrun.boot(d.to_edsk(), frames=900, card=str(cls.img))
        cls.wait_for(cls, 'C:', command='c:', prompt='C>#')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def wait_for(self, text, command=None, prompt='C>#', most=20000):
        """Type command, then run until the screen ends with prompt (checked every 50 frames: 1 s)."""
        if command is not None:
            cpmrun.type_line(self.zx, command)
        for _ in range(most):
            self.zx.run(50)
            s = cpmrun.screen(self.zx)
            if s.rstrip().endswith(prompt):
                return s
        raise AssertionError(f'never got to {prompt!r} after {command!r}:\n{cpmrun.screen(self.zx)}')

    def test_bbc_basic_passes_its_own_suite(self):
        s = self.wait_for('', 'bbcbasic alltests', prompt='>#')       # the cursor shows: it polls (f8a2461)
        for what in ('Array', 'Byref', 'Error', 'EXIT', 'File', '32-bit integer', 'FOR...NEXT', 'String slicing'):
            self.assertIn(f'{what} tests completed.', s)
        self.wait_for('', '*bye')

    def test_hitech_c_compiles_and_runs(self):
        self.wait_for('', 'c hello.c')
        self.assertIn('Hello from HI-TECH C, on plus3-cpm!', self.wait_for('', 'hello'))
        self.wait_for('', 'c -o sieve.c')
        self.assertIn('1899 primes', self.wait_for('', 'sieve'))       # BYTE, September 1981


if __name__ == '__main__':
    unittest.main()
