#!/usr/bin/env python3
# Mainline: dump display registers and sample pixels inside the transmitter.
# Needs smcreg.ko and vpuregs.txt; run through hdmiforce.py while it holds the mode.
import mmap, os, struct, time
D = '/sys/kernel/debug/smcreg'
def smc(a, w, v=None):
    with open(D, 'w') as f: f.write('%x %d' % (a, w) + ('' if v is None else ' %x' % v))
    return int(open(D).read(), 16)
C = 0xfe310000; T = 0xfe300000
fd = os.open('/dev/mem', os.O_RDWR | os.O_SYNC); maps = {}
def mem(a):
    p = a & ~4095
    if p not in maps: maps[p] = mmap.mmap(fd, 4096, offset=p)
    return struct.unpack_from('<I', maps[p], a & 4095)[0]
def irqs(): return sum(int(x) for l in open('/proc/interrupts') if 'meson' in l and '229' in l for x in l.split()[1:5])
a = irqs(); time.sleep(2); print('vsync/s', (irqs() - a) / 2)
print('=== mem')
for r in [0xfe0000c0 + i * 4 for i in range(9)] + [0xfe00011c, 0xfe000120, 0xfe000004, 0xfe00c06c] + [0xfe0081c0 + i * 4 for i in range(4)] + [0xfe008200 + i * 4 for i in range(6)]:
    print('[0x%08x] = 0x%08x' % (r, mem(r)))
for l in open('/home/user/vpuregs.txt'):
    r, n = l.split()[:2]; r = int(r, 16); print('[0x%08x] = 0x%X %s' % (r, mem(r), n))
print('=== core')
for r in [*range(0x0, 0x20), *range(0x100, 0x130), *range(0x200, 0x2a0), 0x2ca, 0x319, *range(0x600, 0x620), 0x6e1, 0x6ed, 0x6f7, 0x6f8, 0x900, *range(0xb40, 0xb84)]:
    if r == 0xa: continue
    print('[0x%08x] 0x%02x' % (r, smc(C + r, 8)))
print('=== top')
for r in range(0, 0x100, 4): print('[0x%08x] 0x%x' % (0x01000000 + r, smc(T + r, 32)))
print('=== pixcap')
g = smc(T + 0xc0, 32)
w = (mem(0xff006878) >> 16) + 1; h = (mem(0xff00684c) >> 16) + 1  # OSD1 output size
for x in (w * (2 * i + 1) // 16 for i in range(8)):
    smc(T + 0xc0, 32, g | 2)
    for r, v in ((0xd10, 1), (0xd11, 1), (0xd14, x & 255), (0xd15, x >> 8), (0xd16, h // 2 & 255), (0xd17, h // 2 >> 8), (0xb82, 0), (0xb81, 0)): smc(C + r, 8, v)
    time.sleep(.1)
    G, B, R = (smc(C + r, 8) | smc(C + r + 1, 8) << 8 for r in (0xd18, 0xd1a, 0xd1c))
    print('x %4d  R %3d G %3d B %3d' % (x, R >> 4, G >> 4, B >> 4))
smc(T + 0xc0, 32, g)
