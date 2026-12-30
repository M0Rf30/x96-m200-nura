#!/usr/bin/env python3
# Forces HDMI on (vendor or mainline kernel) without a screen and sets 1080p60.
# Run as root on the box: hdmiforce.py [seconds to hold]
import ctypes as C, fcntl, glob, mmap, os, struct, subprocess, sys, time

def edid():
    e = bytearray(128)
    e[0:8] = b'\x00' + b'\xff' * 6 + b'\x00'
    e[8:20] = bytes([0x0d, 0xad, 1, 0, 1, 0, 0, 0, 1, 30, 1, 3])
    e[20:25] = bytes([0x80, 52, 29, 120, 0x0a])
    e[25:35] = bytes([0xee, 0x91, 0xa3, 0x54, 0x4c, 0x99, 0x26, 0x0f, 0x50, 0x54])
    e[38:54] = b'\x01' * 16
    # 1920x1080@60, 148.5 MHz, +h +v
    e[54:72] = bytes([0x02, 0x3a, 0x80, 0x18, 0x71, 0x38, 0x2d, 0x40, 0x58, 0x2c, 0x45, 0, 0x09, 0x25, 0x21, 0, 0, 0x1e])
    e[72:90] = b'\0\0\0\xfc\0FAKE1080P\n   '
    e[90:108] = bytes([0, 0, 0, 0xfd, 0, 50, 75, 30, 83, 17, 0, 10]) + b'      '
    e[108:126] = b'\0\0\0\x10' + bytes(14)
    e[126] = 1
    e[127] = -sum(e[:127]) & 255
    x = bytearray(128)
    # CTA-861 rev 3: video block VIC 16, HDMI VSDB; RGB full/YCC supported
    blk = bytes([0x41, 16, 0x65, 0x03, 0x0c, 0, 0x10, 0])
    x[0:4] = bytes([2, 3, 4 + len(blk), 0x30]); x[4:4 + len(blk)] = blk
    x[127] = -sum(x[:127]) & 255
    return bytes(e + x)

conn = glob.glob('/sys/class/drm/card*-HDMI-A-*')[0]
card = os.path.basename(conn).split('-')[0]
name = os.path.basename(conn).split('-', 1)[1]
dbg = '/sys/kernel/debug/dri/%s/%s/edid_override' % (card[4:], name)
open(dbg, 'wb').write(edid())
open(conn + '/status', 'w').write('on')
time.sleep(1)
fd = os.open('/dev/dri/' + card, os.O_RDWR)
IOWR = lambda nr, sz: 3 << 30 | sz << 16 | ord('d') << 8 | nr
def io(nr, fmt, *v, rw=IOWR):
    b = bytearray(struct.pack(fmt, *v)); fcntl.ioctl(fd, rw(nr, len(b)), b); return struct.unpack(fmt, b)
try: fcntl.ioctl(fd, ord('d') << 8 | 0x1e)
except OSError as e: print('set master', e)
R = '=QQQQIIIIIIII'
r = io(0xa0, R, *[0] * 12)
crtcs, conns, encs = ((C.c_uint32 * max(n, 1))() for n in (r[5], r[6], r[7]))
io(0xa0, R, 0, C.addressof(crtcs), C.addressof(conns), C.addressof(encs), 0, r[5], r[6], r[7], 0, 0, 0, 0)
G = '=QQQQIIIIIIIIIIII'
for cid in conns:
    g = io(0xa7, G, *[0] * 7, 0, cid, *[0] * 7) if False else io(0xa7, G, 0, 0, 0, 0, 0, 0, 0, 0, cid, 0, 0, 0, 0, 0, 0, 0)
    # fields: enc_ptr modes_ptr props_ptr vals_ptr nmodes nprops nencs enc_id conn_id type ...
    if g[9] != 11: continue
    ms = C.create_string_buffer(68 * g[4]); es = (C.c_uint32 * g[6])(); ps = (C.c_uint32 * g[5])(); vs = (C.c_uint64 * g[5])()
    g = io(0xa7, G, C.addressof(es), C.addressof(ms), C.addressof(ps), C.addressof(vs), g[4], g[5], g[6], 0, cid, 0, 0, 0, 0, 0, 0, 0)
    modes = [ms.raw[i * 68:i * 68 + 68] for i in range(g[4])]
    m = next((m for m in modes if struct.unpack('=I10H', m[:24])[1:2] == (1920,) and struct.unpack('=I10H', m[:24])[6] == 1080), modes[0])
    if 'amlogic' in os.uname().release and b'1920x1080' in m[36:]: m = m[:36] + b'1080p60hz'.ljust(32, b'\0')
    T = {'480p': (27000, 720, 736, 798, 858, 0, 480, 489, 495, 525, 0, 60, 10), '720p': (74250, 1280, 1390, 1430, 1650, 0, 720, 725, 730, 750, 0, 60, 5),
         '1200p': (154000, 1920, 1968, 2000, 2080, 0, 1200, 1203, 1209, 1235, 0, 60, 9), '2160p30': (297000, 3840, 4016, 4104, 4400, 0, 2160, 2168, 2178, 2250, 0, 30, 5)}
    if os.environ.get('MODE') in T: m = struct.pack('=I10HIII32s', *T[os.environ['MODE']], 0x40, os.environ['MODE'].encode())
    print('mode', struct.unpack('=I10H', m[:24]), 'encoders', list(es))
    e = io(0xa6, '=IIIII', es[0], 0, 0, 0, 0)
    crtc = next(c for i, c in enumerate(crtcs) if e[3] >> i & 1)
    w, h = struct.unpack('=I10H', m[:24])[1], struct.unpack('=I10H', m[:24])[6]
    d = io(0xb2, '=IIIIIIQ', h, w, 32, 0, 0, 0, 0)
    fb = io(0xae, '=IIIIIII', 0, w, h, d[5], 32, 24, d[4])
    off = io(0xb3, '=IIQ', d[4], 0, 0)[2]
    mm = mmap.mmap(fd, d[6], offset=off)
    bars = b''.join(struct.pack('<I', c) * (w // 8) for c in (0xffffffff, 0xffffff00, 0xff00ffff, 0xff00ff00, 0xffff00ff, 0xffff0000, 0xff0000ff, 0xff000000))
    for y in range(h): mm[y * d[5]:y * d[5] + len(bars)] = bars
    cs = (C.c_uint32 * 1)(cid)
    io(0xa2, '=QIIIIIII68s', C.addressof(cs), 1, crtc, fb[0], 0, 0, 0, 1, m)
    print('modeset ok: crtc', crtc, 'connector', cid, 'fb', fb[0])
    time.sleep(2)
    print('enabled', open(conn + '/enabled').read().strip())
    hold = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    if len(sys.argv) > 2: subprocess.run(sys.argv[2:])
    time.sleep(hold)
