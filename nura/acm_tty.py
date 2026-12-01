#!/usr/bin/env python3
# Shell over /dev/ttyACM0 (pmOS getty -> /bin/sh). acm_tty.py 'cmd' ...
import os, re, select, sys, termios, time, tty
END = re.compile(rb'__X96_(\d+)__')
fd = os.open('/dev/ttyACM0', os.O_RDWR | os.O_NOCTTY)
tty.setraw(fd)

def read(t):
    buf = b''
    while select.select([fd], [], [], t)[0]:
        buf += os.read(fd, 4096)
        t = 0.3
    return buf

os.write(fd, b'\n'); read(2)
for cmd in sys.argv[1:]:
    os.write(fd, f'{cmd}; echo __X96_$?__\n'.encode())
    buf, t0 = b'', time.monotonic()
    while not (m := END.search(buf)) and time.monotonic() - t0 < 60:
        buf += read(1)
    out = buf[:m.start()] if m else buf
    out = out.replace(b'\r\n', b'\n').split(b'\n', 1)[-1]
    print(f'$ {cmd}  [rc={m and m.group(1).decode()}]\n{out.decode(errors="replace")}')
