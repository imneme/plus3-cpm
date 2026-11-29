"""font5.py: font/opencpm5.txt (OpenCPM+3's 5-pixel font, as text) to bytes: 96 glyphs, characters 32-127,
eight rows each, a row a byte, left-aligned. plus3-cpm's SCREEN 51 and SCREEN 80 consoles use it."""


def glyphs(text):
    rows = [ln for ln in text.splitlines() if len(ln) == 8 and set(ln) <= set('.#')]
    assert len(rows) == 96 * 8, len(rows)
    return bytes(int(r.replace('.', '0').replace('#', '1'), 2) for r in rows)
