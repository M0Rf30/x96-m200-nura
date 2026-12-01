#!/usr/bin/env python3
# Install Nura on slot b: boot_b/vendor_boot_b from `pmbootstrap export`,
# the pmOS subpartition image (sparse) into super, then boot slot b.
#   flash_final.py <export dir> <rootfs.simg>
import sys
import time

sys.path.insert(0, '../pyamlboot')
import adnl  # noqa: E402
import usb.core  # noqa: E402
import usb.util  # noqa: E402
from slotb_try import catch, oem  # noqa: E402

export, rootfs = sys.argv[1:3]
eps = catch(900)
if eps is None:
    sys.exit('RESULT device not caught')
eo, ei = eps
adnl.tpl_disk_initial(eo, ei, 0)
for part, img in (('boot_b', f'{export}/boot.img'),
                  ('vendor_boot_b', f'{export}/vendor_boot.img'),
                  ('super', rootfs)):
    print(f'  flashing {part} <- {img}', flush=True)
    adnl.tpl_flash_file(eo, ei, adnl.FileImage(img), part)
oem(eo, ei, 'set_active_slot b')
print('  reboot:', adnl.reply_str(adnl.send_cmd(eo, ei, 'reboot')))
usb.util.dispose_resources(eo.device)
t0 = time.monotonic()
while time.monotonic() - t0 < 180:
    time.sleep(2)
    for dev in usb.core.find(find_all=True, idVendor=0x18d1):
        print(f'RESULT gadget {dev.idVendor:04x}:{dev.idProduct:04x} '
              f'after {time.monotonic() - t0:.0f} s')
        sys.exit(0)
print('RESULT no gadget within 180 s')
