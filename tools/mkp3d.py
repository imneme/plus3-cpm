#!/usr/bin/env python3
"""mkp3d.py: make and read .p3d drive images, the kind Garry Lancaster's .MKDATA makes for NextZXOS and CP/M,
and that plus3-cpm's CARD.COM mounts from a divMMC's card as drives C: to P:.

    mkp3d.py new IMG [--mb N]           a blank image of N MB (1-16; default 8, the most CP/M 2.2 can use)
    mkp3d.py put IMG FILE [--as NAME]   a file copied in, as user 0
    mkp3d.py get IMG NAME [OUT]         a file copied out (to OUT, or to NAME here)
    mkp3d.py ls IMG                     the files, with their sizes
    mkp3d.py info IMG                   the header: block size, blocks, directory, and whether CP/M 2.2 can use it

The format, from MKDATA's own source (src/asm/dot_commands/createp3d.asm in the ZX Spectrum Next's
distribution, "MKDATA v1.4 by Garry Lancaster"):
  - a 512-byte header: "P3D" and 1Ah; a 28-byte XDPB (the CP/M 3 disk parameter block, SPT 512 records a
    track, DRM 511, CKS 8000h (a fixed disk), OFF 0, PSH 2 and PSM 3 for 512-byte sectors, then sidedness,
    tracks, 128 sectors a track, first sector 0, sector size 512, and three flag bytes, the last 10h); a
    16-byte partition handle (type 3, the largest logical sector at bytes 7-10); zeros; and at byte 511 the
    sum of bytes 4-47.
  - then the disk, 128 sectors of 512 a track: blocks of 2K (images of 1-4 MB), 4K (5-8) or 8K (9-16), so
    there are between 256 and 2048 of them. The first 16K is the directory, 512 entries: a label (20h) first,
    a datestamp entry (21h) in every fourth from the fourth, and E5h in the rest.
CP/M 2.2 counts records in 16 bits, so it can use 8 MB at most: CARD.COM refuses a bigger image.
Standard library only. Speccy-Zone Fern, 28 November 2026.
"""
import argparse
import sys
from pathlib import Path

HEADER = 512
DIRBYTES = 16384
MB = 1 << 20


def new(mb=8):
    """A blank image, byte for byte as MKDATA makes one (but for the data area, which MKDATA leaves as the
    card had it: zeros here)."""
    if not 1 <= mb <= 16:
        raise ValueError('a .p3d is 1 to 16 MB')
    if mb <= 4:
        bsh, blm, exm, al0 = 4, 15, 0, 0xFF
    elif mb <= 8:
        bsh, blm, exm, al0 = 5, 31, 1, 0xF0
    else:
        bsh, blm, exm, al0 = 6, 63, 3, 0xC0
    dsm = mb * MB // (128 << bsh) - 1
    h = bytearray(HEADER)
    h[0:4] = b'P3D\x1a'
    x = bytearray(28)
    x[0:2] = (512).to_bytes(2, 'little')         # SPT
    x[2], x[3], x[4] = bsh, blm, exm
    x[5:7] = dsm.to_bytes(2, 'little')
    x[7:9] = (511).to_bytes(2, 'little')         # DRM
    x[9], x[10] = al0, 0
    x[11:13] = (0x8000).to_bytes(2, 'little')    # CKS: a fixed disk
    x[13:15] = (0).to_bytes(2, 'little')         # OFF
    x[15], x[16] = 2, 3                          # PSH, PSM
    x[17] = 0                                    # sidedness
    x[18] = (16 * mb) & 0xFF                     # tracks (MKDATA's own note: 0 for 16 MB, unused)
    x[19] = 128                                  # sectors a track
    x[20] = 0                                    # first sector
    x[21:23] = (512).to_bytes(2, 'little')
    x[27] = 0x10                                 # flags: a mounted image
    h[4:32] = x
    ph = bytearray(16)
    ph[0] = 3                                    # a +3DOS partition
    ph[7] = 0xFF                                 # the largest logical sector: 2048 x mb - 1
    ph[8:10] = (8 * mb - 1).to_bytes(2, 'little')
    h[32:48] = ph
    h[511] = sum(h[4:48]) & 0xFF
    d = bytearray(b'\xe5' * DIRBYTES)
    d[0:32] = b'\x20' + b'LABEL      ' + bytes([0x31, 0, 0, 0]) + bytes(16)
    for e in range(3, DIRBYTES // 32, 4):
        d[32 * e:32 * e + 32] = b'\x21' + bytes(31)
    return bytes(h) + bytes(d) + bytes(mb * MB - DIRBYTES)


class Image:
    def __init__(self, data):
        self.data = bytearray(data)
        h = self.data
        if h[0:4] != b'P3D\x1a':
            raise ValueError('not a .p3d: no "P3D" signature')
        if sum(h[4:48]) & 0xFF != h[511]:
            raise ValueError('the .p3d header\'s checksum is wrong')
        x = h[4:32]
        self.spt = int.from_bytes(x[0:2], 'little')
        self.bsh, self.blm, self.exm = x[2], x[3], x[4]
        self.dsm = int.from_bytes(x[5:7], 'little')
        self.drm = int.from_bytes(x[7:9], 'little')
        self.al = x[9] << 8 | x[10]
        self.off = int.from_bytes(x[13:15], 'little')
        self.psh = x[15]
        self.bls = 128 << self.bsh
        self.wide = self.dsm > 255               # block numbers 16-bit, eight to an entry
        self.dirblocks = [b for b in range(16) if self.al & (0x8000 >> b)]

    def cpm22_ok(self):
        """Can CP/M 2.2 (16-bit record numbers) use all of it, and is it shaped as CARD.COM expects?"""
        return (self.dsm + 1) * (self.blm + 1) <= 65536 and self.spt == 512 and self.off == 0 and self.psh == 2

    def block(self, b):
        o = HEADER + b * self.bls
        return o, o + self.bls

    def entries(self):
        base = HEADER
        for i in range(self.drm + 1):
            yield i, self.data[base + 32 * i:base + 32 * i + 32]

    def file_entries(self):
        return [(i, e) for i, e in self.entries() if e[0] <= 15]

    def pointers(self, e):
        if self.wide:
            return [int.from_bytes(e[16 + 2 * k:18 + 2 * k], 'little') for k in range(8)]
        return list(e[16:32])

    def used(self):
        u = set(self.dirblocks)
        for _, e in self.file_entries():
            u.update(p for p in self.pointers(e) if p)
        return u

    @staticmethod
    def name11(name):
        stem, _, ext = name.upper().partition('.')
        if not stem or len(stem) > 8 or len(ext) > 3:
            raise ValueError(f'{name!r} is not an 8.3 name')
        return (stem.ljust(8) + ext.ljust(3)).encode('ascii')

    def files(self):
        out = {}
        for _, e in self.file_entries():
            nm = bytes(b & 0x7F for b in e[1:12])
            out.setdefault((e[0], nm), []).append(e)
        return out

    @staticmethod
    def extent(e):
        """The entry's (last) logical extent: EX, and S2 for the bits above five. (Byte 13, S1, is CP/M 3's
        byte count in the last record, which this ignores.)"""
        return (e[12] & 0x1F) + 32 * (e[14] & 0x3F)

    def size(self, ents):
        last = max(ents, key=self.extent)
        return (self.extent(last) * 128 + last[15]) * 128

    def ls(self):
        rows = []
        for (user, nm), ents in sorted(self.files().items()):
            name = nm[:8].decode().rstrip() + '.' + nm[8:].decode().rstrip()
            rows.append((user, name.rstrip('.'), self.size(ents)))
        return rows

    def get(self, name):
        key = (0, self.name11(name))
        ents = self.files().get(key)
        if not ents:
            raise FileNotFoundError(name)
        ents.sort(key=self.extent)
        out = bytearray()
        for e in ents:
            for p in self.pointers(e):
                if p:
                    a, b = self.block(p)
                    out += self.data[a:b]
        return bytes(out[:self.size(ents)])

    def put(self, name, data):
        nm = self.name11(name)
        if (0, nm) in self.files():
            raise FileExistsError(name)
        recs = (len(data) + 127) // 128
        data = bytes(data) + b'\x1a' * (recs * 128 - len(data))
        nblocks = (len(data) + self.bls - 1) // self.bls
        used = self.used()
        free = [b for b in range(self.dsm + 1) if b not in used]
        if len(free) < nblocks:
            raise OSError('the image is full')
        blocks = free[:nblocks]
        per = 8 if self.wide else 16              # blocks an entry
        recs_per = per * self.bls // 128
        slots = [i for i, e in self.entries() if e[0] == 0xE5]
        nent = max(1, (recs + recs_per - 1) // recs_per)
        if len(slots) < nent:
            raise OSError('the directory is full')
        for k in range(nent):
            r = min(recs_per, recs - k * recs_per)
            le = (r - 1) // 128 if r else 0
            ext = k * (self.exm + 1) + le
            e = bytearray(32)
            e[0] = 0
            e[1:12] = nm
            e[12], e[13], e[14], e[15] = ext & 0x1F, 0, ext >> 5, r - 128 * le     # EX, S1, S2, RC
            mine = blocks[k * per:(k + 1) * per]
            for j, b in enumerate(mine):
                if self.wide:
                    e[16 + 2 * j:18 + 2 * j] = b.to_bytes(2, 'little')
                else:
                    e[16 + j] = b
            o = HEADER + 32 * slots[k]
            self.data[o:o + 32] = e
        for j, b in enumerate(blocks):
            a, z = self.block(b)
            chunk = data[j * self.bls:(j + 1) * self.bls]
            self.data[a:a + len(chunk)] = chunk


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('new'); p.add_argument('img'); p.add_argument('--mb', type=int, default=8)
    p = sub.add_parser('put'); p.add_argument('img'); p.add_argument('file'); p.add_argument('--as', dest='name')
    p = sub.add_parser('get'); p.add_argument('img'); p.add_argument('name'); p.add_argument('out', nargs='?')
    p = sub.add_parser('ls'); p.add_argument('img')
    p = sub.add_parser('info'); p.add_argument('img')
    a = ap.parse_args()
    if a.cmd == 'new':
        Path(a.img).write_bytes(new(a.mb))
        return
    img = Image(Path(a.img).read_bytes())
    if a.cmd == 'put':
        img.put(a.name or Path(a.file).name, Path(a.file).read_bytes())
        Path(a.img).write_bytes(img.data)
    elif a.cmd == 'get':
        Path(a.out or a.name.upper()).write_bytes(img.get(a.name))
    elif a.cmd == 'ls':
        for user, name, size in img.ls():
            print(f'{user:2} {name:12} {size:8}')
    elif a.cmd == 'info':
        print(f'blocks {img.dsm + 1} of {img.bls // 1024}K ({(img.dsm + 1) * img.bls // MB} MB), '
              f'{img.drm + 1} directory entries, {len(img.files())} files; '
              f'CP/M 2.2 {"can" if img.cpm22_ok() else "can NOT"} use it')


if __name__ == '__main__':
    main()
