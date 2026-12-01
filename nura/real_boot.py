#!/usr/bin/env python3
# Flashes slot b images from the held ADNL session, makes slot b active and
# reboots into the normal boot flow. Only observes USB afterwards: touching a
# DNL device would stop U-Boot in ADNL.
# Usage: real_boot.py [PART=FILE ...]   (PART without the _b suffix)
import subprocess
import sys
import time

sys.path.insert(0, '../pyamlboot')
import adnl  # noqa: E402
import usb.core  # noqa: E402
import usb.util  # noqa: E402
from slotb_try import catch, oem  # noqa: E402


def devices():
    return {(d.bus, d.address, d.idVendor, d.idProduct)
            for d in usb.core.find(find_all=True)}


eps = catch(10)
if eps is None:
    sys.exit('device not in ADNL')
eo, ei = eps
images = [(p.split('=', 1)[0] + '_b', adnl.FileImage(p.split('=', 1)[1]))
          for p in sys.argv[1:]]
if images:
    adnl.tpl_disk_initial(eo, ei, 0)
    for name, image in images:
        adnl.tpl_flash_file(eo, ei, image, name)
oem(eo, ei, 'set_active_slot b')
before = devices()
print('  reboot:', adnl.reply_str(adnl.send_cmd(eo, ei, 'reboot')))
usb.util.dispose_resources(eo.device)
t0 = time.monotonic()
present = {}
while time.monotonic() - t0 < 240:
    now = devices() - before
    for dev in now - present.keys():
        present[dev] = time.monotonic()
        print(f'RESULT +{time.monotonic() - t0:5.1f}s new USB device '
              f'{dev[2]:04x}:{dev[3]:04x}')
    for dev in present.keys() - now:
        print(f'  +{time.monotonic() - t0:5.1f}s gone {dev[2]:04x}:{dev[3]:04x}')
        del present[dev]
    time.sleep(0.2)
print('RESULT watched 240 s')
subprocess.run('sudo -n dmesg | grep -iE "usb 3-3|rndis|cdc_ncm|cdc_ether|'
               'renamed from usb" | grep -viE "read/64|not accepting|'
               'not responding|WARN" | tail -30; ip -br link', shell=True)
