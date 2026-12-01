#!/usr/bin/env python3
# Driverless shell over the pmOS ACM gadget (getty on ttyGS0 -> /bin/sh).
# The host kernel lacks cdc_acm/cdc_ncm, so talk to the CDC data
# interface's bulk endpoints through libusb.
#   acm.py 'cmd' ['cmd' ...]   run each command, print output + exit status
import re
import sys
import time

import usb.core
import usb.util

END = re.compile(rb'__X96_(\d+)__')
SET_CONTROL_LINE_STATE = 0x22


class Acm:
    def __init__(self, wait=30):
        t0 = time.monotonic()
        while (dev := usb.core.find(idVendor=0x18d1)) is None:
            if time.monotonic() - t0 > wait:
                raise SystemExit('no 18d1 gadget')
            time.sleep(1)
        cfg = dev.get_active_configuration()
        ctrl = usb.util.find_descriptor(cfg, bInterfaceClass=0x02)
        data = usb.util.find_descriptor(cfg, bInterfaceClass=0x0a)
        usb.util.claim_interface(dev, data)
        # DTR | RTS: the gadget side sees the port as opened
        dev.ctrl_transfer(0x21, SET_CONTROL_LINE_STATE, 0x3,
                          ctrl.bInterfaceNumber)
        self.dev = dev
        self.ep_in = usb.util.find_descriptor(
            data, custom_match=lambda e: usb.util.endpoint_direction(
                e.bEndpointAddress) == usb.util.ENDPOINT_IN)
        self.ep_out = usb.util.find_descriptor(
            data, custom_match=lambda e: usb.util.endpoint_direction(
                e.bEndpointAddress) == usb.util.ENDPOINT_OUT)
        self.drain()

    def read(self, timeout_ms):
        try:
            return bytes(self.ep_in.read(4096, timeout_ms))
        except usb.core.USBTimeoutError:
            return b''

    def drain(self):
        while self.read(300):
            pass

    def run(self, cmd, timeout=60):
        # The echoed command line shows `$?` literally, so only the
        # executed echo matches END.
        self.ep_out.write(f'{cmd}; echo __X96_$?__\n'.encode())
        buf = b''
        t0 = time.monotonic()
        while not (m := END.search(buf)):
            if time.monotonic() - t0 > timeout:
                return None, buf.decode(errors='replace')
            buf += self.read(500)
        out = buf[:m.start()].replace(b'\r\n', b'\n')
        out = out.split(b'\n', 1)[1] if b'\n' in out else b''
        return int(m.group(1)), out.decode(errors='replace')


if __name__ == '__main__':
    acm = Acm()
    for cmd in sys.argv[1:]:
        rc, out = acm.run(cmd)
        print(f'$ {cmd}  [rc={rc}]\n{out}', end='' if out.endswith('\n')
              else '\n')
