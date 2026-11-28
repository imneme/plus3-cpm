"""make_crates_cpm.py: writes crates.bly, Melissa's 2022 day 5 for CP/M on the +3, from Barleycorn's public
examples/crates_d05.txt (our input, 320 moves; the tops spell MERRYXMAS). The stacks and moves go in as constant
tables, as her BASIC carried them as DATA, so the .COM stands alone on the disk."""
import re
from pathlib import Path

src = (Path.home() / 'barleycorn/examples/crates_d05.txt').read_text().split('\n\n')
pic = src[0].split('\n')
labels = pic.pop()
places = [m.start() for m in re.finditer(r'\S', labels)]
stacks = [''.join(l[p] for l in reversed(pic) if p < len(l) and l[p] not in ' []') for p in places]
moves = [int(x) for m in src[1].split('\n') if m.strip() for x in re.findall(r'\d+', m)]
rows = ',\n    '.join(', '.join(str(x) for x in moves[k:k + 30]) for k in range(0, len(moves), 30))
stack_list = ', '.join(f'"{s}"' for s in stacks)
Path('crates.bly').write_text(f'''-- Crate expectations, for CP/M on the Spectrum +3: Melissa O'Neill's Advent of Code 2022, day 5 (Supply Stacks),
-- part 2, her CrateMover 9001, as a text edition by Ink-and-Paper Fern. Her ZX Spectrum BASIC drew each crate as a
-- bright letter and left yellow wherever one had been; on the +3's 64-column CP/M screen each crate is its letter,
-- and a dot stays where one has been, so the dots still show how tall each stack has ever grown. Her moves, popping
-- each run from its lowest crate up so it lands in the order it left, are hers. The stacks and moves are our own
-- (Barleycorn's examples/crates_d05.txt), lettered so the tops spell a message. The cursor moves by VT52 codes.

const STACKS = str[{stack_list}]
const MOVES = byte[
    {rows}]

var crates = grid[byte](10, 55)            -- her S$(stack, height), counted from 1
var top: int[10]                           -- her S(stack)
var src = 0
var dst = 0
var b: byte = 0                            -- her B$, the crate in the crane's hands

func at(r: int, c: int)                    -- VT52: ESC Y, then row and column, each plus 32
  print chr(27); "Y"; chr(byte(32 + r)); chr(byte(32 + c));
end

func pop_stack()                           -- her @popStack: the crate just above the top, and a dot where it was
  var x = top[src] + 1
  b = crates[src, x]
  top[src] = x
  crates[src, x] = ' '
  at(src + 1, x + 1)
  print ".";
end

func push_stack()                          -- her @pushStack: the crate on top, as its letter
  var x = top[dst] + 1
  crates[dst, x] = b
  top[dst] = x
  at(dst + 1, x + 1)
  print chr(b);
end

func main()
  print chr(27); "H"; chr(27); "J";        -- home, and clear the screen
  at(0, 0)
  print "CRATE EXPECTATIONS: Melissa's CrateMover 9001, on a +3";
  for i in 1..10 do
    at(i + 1, 0)
    print i; ":";
    dst = i
    var s = STACKS[i - 1]
    for j in 0..int(s.len) do
      b = s[j]
      push_stack()
    end
  end
  at(14, 22); print "+-----------------+";
  at(15, 22); print "| CrateMover 9001 |";
  at(16, 22); print "+-----------------+";
  var k = 0
  var turn = 0
  while k < int(MOVES.len) do
    var count = int(MOVES[k])
    src = int(MOVES[k + 1])
    dst = int(MOVES[k + 2])
    k += 3
    turn += 1
    at(12, 0)
    print "Turn "; turn; ": move "; count; " from "; src; " to "; dst; "   ";
    if src != dst then
      top[src] -= count                    -- the run's lowest crate is just above the new top,
      for c in 0..count do                 -- so taking them from there up keeps their order
        pop_stack()
        push_stack()
      end
      top[src] -= count
    end
  end
  at(18, 0)
  print "Tops code: ";
  for i in 1..10 do print chr(crates[i, top[i]]); end
  at(20, 0)
end
''')
print('crates.bly:', len(stacks), 'stacks,', len(moves) // 3, 'moves')
