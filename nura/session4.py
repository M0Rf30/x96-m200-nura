#!/usr/bin/env python3
# One power cycle. misc stays on slot a, so a U-Boot crash falls back to
# Android at once.
# 1. slot b as flashed (no generic ramdisk): bootm up to `ramdisk`, then
#    print the initrd range U-Boot computed
# 2. flash init_boot_b with a tiny generic ramdisk (stock layout)
# 3. slot b again: bootm fdt, prep, go, then watch for the pmOS USB gadget
import subprocess
import sys
import time

sys.path.insert(0, '../pyamlboot')
import adnl  # noqa: E402
import usb.core  # noqa: E402
import usb.util  # noqa: E402
from slotb_try import catch, oem  # noqa: E402

SLOT_B = ('run storeargs', 'setenv slot-suffixes 1', 'setenv active_slot _b',
          'setenv boot_part boot_b', 'setenv loadaddr ${loadaddr_kernel}',
          'imgread kernel boot_b ${loadaddr}',
          'imgread dtb boot_b ${dtb_mem_addr}', 'fdt addr ${dtb_mem_addr}')


def bootm(eo, ei, name, subs):
    print(f'== {name}')
    for cmd in SLOT_B:
        if not oem(eo, ei, cmd):
            sys.exit(f'RESULT {name}: {cmd} failed')
    for sub in subs:
        try:
            if not oem(eo, ei, f'bootm {sub}', timeout=8000):
                sys.exit(f'RESULT {name}: bootm {sub} failed')
        except usb.core.USBError:
            sys.exit(f'RESULT {name}: DROP at bootm {sub}')
        if sub == 'ramdisk':
            for var in ('initrd_start', 'initrd_end'):
                oem(eo, ei, f'env_get {var}')
    print(f'RESULT {name}: passed {subs[-1]}')


def devices():
    return {(d.bus, d.address, d.idVendor, d.idProduct)
            for d in usb.core.find(find_all=True)}


eps = catch(900)
if eps is None:
    sys.exit('device not caught')
eo, ei = eps
for cmd in ('set_active_slot a', 'run bcb_cmd', 'run storage_param',
            'get_avb_mode'):
    oem(eo, ei, cmd)
bootm(eo, ei, 'no_generic_ramdisk', ('start ${loadaddr}', 'loados', 'ramdisk'))

print('== flash init_boot_b')
adnl.tpl_disk_initial(eo, ei, 0)
adnl.tpl_flash_file(eo, ei, adnl.FileImage('init_boot_tiny.img'), 'init_boot_b')

bootm(eo, ei, 'tiny_generic_ramdisk',
      ('start ${loadaddr}', 'loados', 'ramdisk', 'fdt'))
oem(eo, ei, 'env_get fdtaddr')
oem(eo, ei, 'env_get bootargs')
if not oem(eo, ei, 'bootm prep', timeout=8000):
    sys.exit('RESULT bootm prep failed')

before = devices()
eo.write('oem bootm go', adnl.USB_IO_TIMEOUT_MS)
t0 = time.monotonic()
usb.util.dispose_resources(eo.device)
seen = set()
while time.monotonic() - t0 < 150:
    for dev in devices() - before - seen:
        seen.add(dev)
        print(f'RESULT +{time.monotonic() - t0:5.1f}s new USB device '
              f'bus {dev[0]} addr {dev[1]} {dev[2]:04x}:{dev[3]:04x}')
    time.sleep(0.5)
print('RESULT go: watched 150 s')
subprocess.run('sudo -n dmesg | grep -i "usb 3-3\\|rndis\\|cdc_ncm\\|cdc_ether" '
               '| tail -25', shell=True)
