#!/usr/bin/env python3
# Catch the box in ADNL, flash partitions, reboot.
#   flash_parts.py part=image [part=image ...]
import sys

sys.path.insert(0, '../pyamlboot')
import adnl  # noqa: E402
import usb.util  # noqa: E402
from slotb_try import catch  # noqa: E402

parts = [a.split('=', 1) for a in sys.argv[1:]]
eps = catch(900)
if eps is None:
    sys.exit('RESULT device not caught')
eo, ei = eps
adnl.tpl_disk_initial(eo, ei, 0)
for part, img in parts:
    print(f'  flashing {part} <- {img}', flush=True)
    adnl.tpl_flash_file(eo, ei, adnl.FileImage(img), part)
print('  reboot:', adnl.reply_str(adnl.send_cmd(eo, ei, 'reboot')))
usb.util.dispose_resources(eo.device)
print('RESULT flashed')
