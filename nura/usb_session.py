#!/usr/bin/env python3
# 1. catch, read U-Boot's live (working) device-mode USB registers
# 2. flash boot_b/vendor_boot_b with the USB phy fix, boot slot b
# 3. watch the PC for the pmOS gadget; without it, catch the hook's warm
#    reboot, dump ramoops and park on slot a
import struct
import subprocess
import sys
import time

sys.path.insert(0, '../pyamlboot')
import adnl  # noqa: E402
import usb.core  # noqa: E402
import usb.util  # noqa: E402
from slotb_try import catch, dump, oem  # noqa: E402

REGS = ([0xfe358000 + o for o in (0x0, 0x4, 0x8)] +
        [0xfe358080 + o for o in range(0, 0x18, 4)] +
        [0xfe35c000 + o for o in (0xc, 0x10, 0x34, 0x38, 0x40, 0x44, 0x48,
                                  0x50, 0x54)] +
        [0xfe002040, 0xfe010330])


def reply(eo, ei, cmd):
    eo.write(cmd, adnl.USB_IO_TIMEOUT_MS)
    return adnl.reply_str(adnl.read_reply(ei))


eps = catch(900)
if eps is None:
    sys.exit('RESULT device not caught')
eo, ei = eps

# One 32-bit load per register: mread's memcpy faults on MMIO
for addr in REGS:
    r = reply(eo, ei, f'oem setexpr.l rv *{addr:#x}')
    if not r.startswith('OKAY'):
        print(f'  setexpr unusable: {r}')
        break
    print(f'  REG {addr:#x} = {reply(eo, ei, "oem env_get rv")[4:]}')

adnl.tpl_disk_initial(eo, ei, 0)
for part, img in (('boot_b', 'boot_usb.img'),
                  ('vendor_boot_b', sys.argv[1] if len(sys.argv) > 1
                   else 'vendor_boot_usb.img')):
    adnl.tpl_flash_file(eo, ei, adnl.FileImage(img), part)
oem(eo, ei, 'set_active_slot b')
print('  reboot:', adnl.reply_str(adnl.send_cmd(eo, ei, 'reboot')))
usb.util.dispose_resources(eo.device)
t0 = time.monotonic()

# Boot 1 must run through: never touch DNL here, only look for a gadget
while time.monotonic() - t0 < 45:
    time.sleep(2)
    # pmOS default gadget id (deviceinfo_usb_idVendor/idProduct)
    for dev in usb.core.find(find_all=True, idVendor=0x18d1):
        print(f'RESULT gadget {dev.idVendor:04x}:{dev.idProduct:04x} '
              f'after {time.monotonic() - t0:.0f} s')
        print(subprocess.run(['ip', '-br', 'link'], capture_output=True,
                             text=True).stdout)
        sys.exit(0)

eps = catch(240)
if eps is None:
    sys.exit('RESULT no gadget and no warm reboot into ADNL')
print(f'RESULT no gadget; caught {time.monotonic() - t0:.0f} s after reboot')
eo, ei = eps
dump(eo, ei, 'ramoops_usb')
oem(eo, ei, 'set_active_slot a')
