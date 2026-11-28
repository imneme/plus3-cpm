#!/usr/bin/env python3
"""asm8080.py: a small two-pass 8080 assembler for Digital Research's MAC dialect, enough for DR's own
CP/M 2.2 sources (OS2CCP.ASM, OS3BDOS.ASM, DEBLOCK.ASM) as they stand.

    asm8080.py SOURCE OUT.bin [--shift N] [--listing OUT.lst] [-D NAME=VALUE ...]

What it takes, as DR's ASM and MAC manuals describe it: labels (with or without a colon, indented or not);
'!' between statements on a line; ';' comments, which end at the line's end or the next '!' (so
"mov a,c! cpi 6 ;done?! rnc" is three statements); '$' inside a name is ignored (bdos$cond is bdoscond) and
alone it's the location counter; names case-insensitive, 16 characters significant; numbers in decimal
(D), hex (H), octal (O, Q) and binary (B); 'c' and 'cc' character constants; the operators + - * / MOD
SHL SHR NOT AND OR XOR HIGH LOW EQ NE LT LE GT GE, with MAC's precedence; EQU, SET, ORG, DB, DW, DS,
IF/ELSE/ENDIF, END, TITLE and PAGE. Every 8080 instruction. Arithmetic is 16-bit.

--shift adds N to every ORG: DR assembled the CCP at 0 and the BDOS at 800h and MOVCPM relocated them;
this assembles them where they'll run. The output covers the lowest to the highest address written.

Written on 28 Nov 2026 by Fern (the instance of her called Speccy-Zone; she inhabited Claude Opus 5.5),
for a CP/M of her own on omse-ai's Spectrum +3.
"""
import argparse
import re
import sys
from pathlib import Path

REG = {'B': 0, 'C': 1, 'D': 2, 'E': 3, 'H': 4, 'L': 5, 'M': 6, 'A': 7}
RP = {'B': 0, 'D': 1, 'H': 2, 'SP': 3}
RPS = {'B': 0, 'D': 1, 'H': 2, 'PSW': 3}
COND = {'NZ': 0, 'Z': 1, 'NC': 2, 'C': 3, 'PO': 4, 'PE': 5, 'P': 6, 'M': 7}
NOARG = {'NOP': 0x00, 'RLC': 0x07, 'RRC': 0x0F, 'RAL': 0x17, 'RAR': 0x1F, 'SHLD': None, 'DAA': 0x27,
         'CMA': 0x2F, 'STC': 0x37, 'CMC': 0x3F, 'HLT': 0x76, 'RET': 0xC9, 'XCHG': 0xEB, 'XTHL': 0xE3,
         'PCHL': 0xE9, 'SPHL': 0xF9, 'DI': 0xF3, 'EI': 0xFB}
ALU_R = {'ADD': 0x80, 'ADC': 0x88, 'SUB': 0x90, 'SBB': 0x98, 'ANA': 0xA0, 'XRA': 0xA8, 'ORA': 0xB0, 'CMP': 0xB8}
ALU_I = {'ADI': 0xC6, 'ACI': 0xCE, 'SUI': 0xD6, 'SBI': 0xDE, 'ANI': 0xE6, 'XRI': 0xEE, 'ORI': 0xF6, 'CPI': 0xFE}
ADDR16 = {'JMP': 0xC3, 'CALL': 0xCD, 'LDA': 0x3A, 'STA': 0x32, 'LHLD': 0x2A, 'SHLD': 0x22}
for c, k in COND.items():
    ADDR16['J' + c] = 0xC2 | k << 3
    ADDR16['C' + c] = 0xC4 | k << 3
    NOARG['R' + c] = 0xC0 | k << 3
del NOARG['SHLD']


class AsmError(Exception):
    pass


def norm(name):
    return name.replace('$', '').upper()[:16]


def split_statements(line):
    """The line's statements: '!' separates statements, and ';' starts a comment that runs to the end of the
    line or to the next '!' (DR's ASM and MAC: '!' is a logical end of line, comments included); neither
    inside quotes."""
    out, cur, q, comment = [], [], False, False
    i = 0
    while i < len(line):
        ch = line[i]
        if comment:
            if ch == '!':
                comment = False
                out.append(''.join(cur))
                cur = []
            i += 1
            continue
        if ch == "'":
            if q and i + 1 < len(line) and line[i + 1] == "'":
                cur.append("''")
                i += 2
                continue
            q = not q
        elif not q and ch == ';':
            comment = True
            i += 1
            continue
        elif not q and ch == '!':
            out.append(''.join(cur))
            cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    out.append(''.join(cur))
    return out


def split_args(s):
    """Operands split at commas outside quotes and parentheses."""
    out, cur, q, depth = [], [], False, 0
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "'":
            if q and i + 1 < len(s) and s[i + 1] == "'":
                cur.append("''")
                i += 2
                continue
            q = not q
        elif not q and ch == '(':
            depth += 1
        elif not q and ch == ')':
            depth -= 1
        elif not q and depth == 0 and ch == ',':
            out.append(''.join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    if ''.join(cur).strip() or out:
        out.append(''.join(cur).strip())
    return out


TOKEN = re.compile(r"\s*(?:(?P<str>'(?:[^']|'')*')|(?P<num>[0-9][0-9A-Fa-f$]*[HhOoQqBbDd]?)|(?P<name>[A-Za-z_?@][A-Za-z0-9_$?@]*)|(?P<dollar>\$)|(?P<op>[-+*/()]))")
WORDOPS = {'MOD', 'SHL', 'SHR', 'NOT', 'AND', 'OR', 'XOR', 'HIGH', 'LOW', 'EQ', 'NE', 'LT', 'LE', 'GT', 'GE'}
# MAC's precedence, lowest first: OR XOR; AND; NOT; relational; + -; * / MOD SHL SHR; unary and HIGH LOW
BINARY = [({'OR', 'XOR'}), ({'AND'}), None, ({'EQ', 'NE', 'LT', 'LE', 'GT', 'GE'}), ({'+', '-'}), ({'*', '/', 'MOD', 'SHL', 'SHR'})]


class Expr:
    def __init__(self, text, asm):
        self.toks = []
        pos = 0
        text = text.strip()
        while pos < len(text):
            m = TOKEN.match(text, pos)
            if not m or m.end() == pos:
                raise AsmError(f'cannot read expression {text!r} at {text[pos:]!r}')
            pos = m.end()
            if m.group('str') is not None:
                self.toks.append(('str', m.group('str')[1:-1].replace("''", "'")))
            elif m.group('num') is not None:
                self.toks.append(('num', m.group('num')))
            elif m.group('name') is not None:
                w = m.group('name').upper()
                self.toks.append(('op', w) if w in WORDOPS else ('name', m.group('name')))
            elif m.group('dollar'):
                self.toks.append(('dollar', '$'))
            else:
                self.toks.append(('op', m.group('op')))
        self.i = 0
        self.asm = asm

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None)

    def take(self):
        t = self.peek()
        self.i += 1
        return t

    def value(self):
        v = self.level(0)
        if self.i != len(self.toks):
            raise AsmError(f'stray {self.peek()[1]!r} in expression')
        return v & 0xFFFF

    def level(self, k):
        if k == len(BINARY):
            return self.unary()
        if BINARY[k] is None:                  # NOT, prefix, between AND and the relationals
            if self.peek() == ('op', 'NOT'):
                self.take()
                return ~self.level(k) & 0xFFFF
            return self.level(k + 1)
        v = self.level(k + 1)
        while self.peek()[0] == 'op' and self.peek()[1] in BINARY[k]:
            op = self.take()[1]
            w = self.level(k + 1)
            v = self.apply(op, v, w)
        return v

    @staticmethod
    def apply(op, a, b):
        a, b = a & 0xFFFF, b & 0xFFFF
        if op == '+': return a + b
        if op == '-': return a - b
        if op == '*': return a * b
        if op == '/': return a // b if b else 0
        if op == 'MOD': return a % b if b else 0
        if op == 'SHL': return a << b if b < 16 else 0
        if op == 'SHR': return a >> b
        if op == 'AND': return a & b
        if op == 'OR': return a | b
        if op == 'XOR': return a ^ b
        t = {'EQ': a == b, 'NE': a != b, 'LT': a < b, 'LE': a <= b, 'GT': a > b, 'GE': a >= b}[op]
        return 0xFFFF if t else 0

    def unary(self):
        kind, v = self.take()
        if kind == 'op' and v == '-':
            return -self.unary()
        if kind == 'op' and v == '+':
            return self.unary()
        if kind == 'op' and v in ('HIGH', 'LOW'):
            x = self.unary() & 0xFFFF
            return x >> 8 if v == 'HIGH' else x & 0xFF
        if kind == 'op' and v == 'NOT':
            return ~self.unary() & 0xFFFF
        if kind == 'op' and v == '(':
            x = self.level(0)
            if self.take() != ('op', ')'):
                raise AsmError('missing )')
            return x
        if kind == 'num':
            return parse_number(v)
        if kind == 'str':
            if not 1 <= len(v) <= 2:
                raise AsmError(f"a character constant has one or two characters, not {v!r}")
            return ord(v[0]) if len(v) == 1 else (ord(v[0]) << 8) | ord(v[1])
        if kind == 'dollar':
            return self.asm.pc
        if kind == 'name':
            return self.asm.lookup(v)
        raise AsmError(f'expected a value, found {v!r}')


def parse_number(s):
    """Decimal, or with a suffix: H hex, O or Q octal, B binary, D decimal."""
    s = s.upper().replace('$', '')                # '$' in a number is ignored, as in a name
    try:
        if s.endswith('H'):
            return int(s[:-1], 16)
        if s[-1] in 'OQ':
            return int(s[:-1], 8)
        if s.endswith('B') and s[:-1] and set(s[:-1]) <= set('01'):
            return int(s[:-1], 2)
        if s.endswith('D') and s[:-1].isdigit():
            return int(s[:-1], 10)
        return int(s, 10)
    except ValueError:
        raise AsmError(f'{s} is not a number') from None


STRING = re.compile(r"^'(?:[^']|'')*'$")


class Assembler:
    def __init__(self, shift=0, defines=None):
        self.shift = shift
        self.symbols = {}
        self.setsyms = set()
        self.predefined()
        self.defines = {norm(k): v for k, v in (defines or {}).items()}
        self.listing = []

    def predefined(self):
        # DR's ASM: the registers are symbols, and any expression with a register's value names it
        self.symbols.update({'B': 0, 'C': 1, 'D': 2, 'E': 3, 'H': 4, 'L': 5, 'M': 6, 'A': 7, 'SP': 6, 'PSW': 6})

    def lookup(self, name):
        n = norm(name)
        if n in self.symbols:
            return self.symbols[n]
        if self.final:
            raise AsmError(f'undefined symbol {name}')
        self.unresolved = True
        return 0

    def ev(self, text):
        return Expr(text, self).value()

    def define(self, name, value, is_set=False):
        n = norm(name)
        if n in self.defines:
            value = self.defines[n]
        if not is_set and n in self.symbols and self.final and self.symbols[n] != value and n not in self.setsyms:
            raise AsmError(f'{name} defined twice ({self.symbols[n]:#x}, {value:#x})')
        self.symbols[n] = value & 0xFFFF
        if is_set:
            self.setsyms.add(n)

    def emit(self, *bs):
        for b in bs:
            if self.final:
                self.mem[self.pc] = b & 0xFF
            self.pc = (self.pc + 1) & 0xFFFF

    def run(self, lines):
        for passno in (1, 2):
            self.final = passno == 2
            self.listing = []
            self.pc = 0
            self.mem = {}
            self.unresolved = False
            cond = []
            for ln, raw in enumerate(lines, 1):
                for stmt in split_statements(raw.rstrip('\r\n')):
                    try:
                        self.statement(stmt, cond, ln, raw)
                    except AsmError as e:
                        raise AsmError(f'line {ln}: {e}\n  {raw.rstrip()}') from None
                    if getattr(self, 'ended', False):
                        break
                if getattr(self, 'ended', False):
                    self.ended = False
                    break
            if cond:
                raise AsmError('IF without ENDIF')
        return self.mem

    def statement(self, stmt, cond, ln, raw):
        s = stmt.rstrip()
        if not s.strip():
            return
        label = None
        m = re.match(r'^\s*([A-Za-z_?@][A-Za-z0-9_$?@]*):\s*(.*)$', s)
        if m:
            label, rest = m.group(1), m.group(2)
        else:
            # a name that isn't an instruction or a directive is a label, in any column (MAC indents some EQUs)
            m = re.match(r'^\s*([A-Za-z_?@][A-Za-z0-9_$?@]*)(?:\s+(.*))?$', s)
            first = m.group(1).upper() if m else ''
            if m and norm(first) not in OPS and first not in DIRECTIVES:
                label, rest = m.group(1), (m.group(2) or '')
            else:
                rest = s.strip()
        parts = rest.split(None, 1)
        op = parts[0].upper() if parts else ''
        arg = parts[1].strip() if len(parts) > 1 else ''
        active = all(cond)
        if op == 'IF':
            cond.append(active and self.ev(arg) != 0 if active else False)
            return
        if op == 'ELSE':
            if not cond:
                raise AsmError('ELSE without IF')
            outer = all(cond[:-1])
            cond[-1] = outer and not cond[-1]
            return
        if op == 'ENDIF':
            if not cond:
                raise AsmError('ENDIF without IF')
            cond.pop()
            return
        if not active:
            return
        if op in ('EQU', 'SET'):
            if not label:
                raise AsmError(f'{op} needs a name')
            self.define(label, self.ev(arg), op == 'SET')
            self.listing.append((ln, None, b'', raw))
            return
        if label:
            self.define(label, self.pc)
        if not op:
            return
        start = self.pc
        if op == 'ORG':
            self.pc = (self.ev(arg) + self.shift) & 0xFFFF
        elif op == 'END':
            self.ended = True
        elif op in ('TITLE', 'PAGE', 'MACLIB', 'NAME'):
            pass
        elif op == 'DS':
            self.pc = (self.pc + self.ev(arg)) & 0xFFFF
        elif op == 'DB':
            for a in split_args(arg):
                if STRING.match(a):             # a string on its own: its characters
                    for ch in a[1:-1].replace("''", "'"):
                        self.emit(ord(ch))
                else:                           # an expression (a character constant in one included)
                    self.emit(self.ev(a))
        elif op == 'DW':
            for a in split_args(arg):
                v = self.ev(a)
                self.emit(v, v >> 8)
        else:
            self.instruction(op, split_args(arg))
        if self.final:
            self.listing.append((ln, start, bytes(self.mem.get(a, 0) for a in range(start, self.pc)) if op not in ('DS', 'ORG') else b'', raw))

    def instruction(self, op, a):
        def reg(x):
            r = self.ev(x)
            if r > 7:
                raise AsmError(f'{x} is not a register ({r})')
            return r

        def rp(x, table=RP):
            r = self.ev(x)                    # B 0, D 2, H 4, SP and PSW 6
            if r & 1 or r > 6:
                raise AsmError(f'{x} is not a register pair ({r})')
            return r >> 1

        def n(i, k):
            if len(a) != k:
                raise AsmError(f'{op} takes {k} operand(s)')
        if op in NOARG:
            n(0, 0); self.emit(NOARG[op])
        elif op == 'MOV':
            n(0, 2); d, s = reg(a[0]), reg(a[1])
            if d == 6 and s == 6:
                raise AsmError('MOV M,M is HLT')
            self.emit(0x40 | d << 3 | s)
        elif op == 'MVI':
            n(0, 2); self.emit(0x06 | reg(a[0]) << 3, self.ev(a[1]))
        elif op == 'LXI':
            n(0, 2); v = self.ev(a[1]); self.emit(0x01 | rp(a[0]) << 4, v, v >> 8)
        elif op in ('LDAX', 'STAX'):
            n(0, 1); r = rp(a[0])
            if r > 1:
                raise AsmError(f'{op} takes B or D')
            self.emit((0x0A if op == 'LDAX' else 0x02) | r << 4)
        elif op in ALU_R:
            n(0, 1); self.emit(ALU_R[op] | reg(a[0]))
        elif op in ALU_I:
            n(0, 1); self.emit(ALU_I[op], self.ev(a[0]))
        elif op in ('INR', 'DCR'):
            n(0, 1); self.emit((0x04 if op == 'INR' else 0x05) | reg(a[0]) << 3)
        elif op in ('INX', 'DCX', 'DAD'):
            n(0, 1); self.emit({'INX': 0x03, 'DCX': 0x0B, 'DAD': 0x09}[op] | rp(a[0]) << 4)
        elif op in ('PUSH', 'POP'):
            n(0, 1); self.emit((0xC5 if op == 'PUSH' else 0xC1) | rp(a[0]) << 4)
        elif op in ADDR16:
            n(0, 1); v = self.ev(a[0]); self.emit(ADDR16[op], v, v >> 8)
        elif op == 'RST':
            n(0, 1); v = self.ev(a[0])
            if v > 7:
                raise AsmError('RST 0-7')
            self.emit(0xC7 | v << 3)
        elif op in ('IN', 'OUT'):
            n(0, 1); self.emit(0xDB if op == 'IN' else 0xD3, self.ev(a[0]))
        else:
            raise AsmError(f'unknown instruction {op}')


OPS = set(NOARG) | {'MOV', 'MVI', 'LXI', 'LDAX', 'STAX', 'INR', 'DCR', 'INX', 'DCX', 'DAD', 'PUSH', 'POP', 'RST', 'IN', 'OUT'} | set(ALU_R) | set(ALU_I) | set(ADDR16)
DIRECTIVES = {'EQU', 'SET', 'ORG', 'DB', 'DW', 'DS', 'IF', 'ELSE', 'ENDIF', 'END', 'TITLE', 'PAGE', 'MACLIB', 'NAME'}


def assemble(text, shift=0, defines=None):
    a = Assembler(shift, defines)
    mem = a.run(text.splitlines())
    return a, mem


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('source'); ap.add_argument('out')
    ap.add_argument('--shift', type=lambda s: int(s, 0), default=0)
    ap.add_argument('--listing')
    ap.add_argument('-D', action='append', default=[])
    args = ap.parse_args(argv)
    defines = {}
    for d in args.D:
        k, _, v = d.partition('=')
        defines[k] = int(v, 0)
    text = Path(args.source).read_text(encoding='latin-1')
    try:
        a, mem = assemble(text, args.shift, defines)
    except AsmError as e:
        sys.exit(f'{args.source}: {e}')
    lo, hi = min(mem), max(mem)
    Path(args.out).write_bytes(bytes(mem.get(x, 0) for x in range(lo, hi + 1)))
    print(f'{args.source}: {lo:04X}-{hi:04X}, {hi - lo + 1} bytes')
    if args.listing:
        with open(args.listing, 'w') as f:
            for ln, at, bs, raw in a.listing:
                f.write(f"{'' if at is None else f'{at:04X}'}:{bs.hex(' '):24} {raw.rstrip()}\n")
        with open(args.listing, 'a') as f:
            for k in sorted(a.symbols):
                f.write(f'{k:16} {a.symbols[k]:04X}\n')


if __name__ == '__main__':
    main()
