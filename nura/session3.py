#!/usr/bin/env python3
# One power cycle, several bootm tests in a single U-Boot session.
# misc stays on slot a, so a U-Boot crash falls back to Android at once.
# 1. stock DTB from _aml_dtb up to `bootm fdt`
# 2. our DTB minus the reserved-memory nodes stock lacks, up to `bootm fdt`
# 3. if 2 passes: bootm prep + go, then watch for the pmOS USB gadget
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
          'imgread kernel boot_b ${loadaddr}')
STOCK = ('imgread dtb _aml_dtb ${dtb_mem_addr}', 'fdt addr ${dtb_mem_addr}')
TRIM = ('imgread dtb boot_b ${dtb_mem_addr}', 'fdt addr ${dtb_mem_addr}',
        'fdt rm /reserved-memory/linux,bl30log',
        'fdt rm /reserved-memory/linux,dmc_monitor',
        'fdt rm /reserved-memory/linux,log')


def stage(eo, ei, name, dtb_cmds):
    print(f'== {name}')
    for cmd in SLOT_B + dtb_cmds:
        if not oem(eo, ei, cmd):
            return False
    for sub in ('start ${loadaddr}', 'loados', 'ramdisk', 'fdt'):
        try:
            if not oem(eo, ei, f'bootm {sub}', timeout=8000):
                return False
        except usb.core.USBError:
            print(f'RESULT {name}: DROP at bootm {sub}')
            sys.exit(1)
    for var in ('fdtaddr', 'initrd_start', 'initrd_end'):
        oem(eo, ei, f'env_get {var}')
    print(f'RESULT {name}: bootm fdt passed')
    return True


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
stage(eo, ei, 'stock_dtb', STOCK)
if not stage(eo, ei, 'ours_trimmed', TRIM):
    sys.exit('ours_trimmed failed without a crash, stopping here')
oem(eo, ei, 'env_get bootargs')
if not oem(eo, ei, 'bootm prep', timeout=8000):
    sys.exit('bootm prep failed')

before = devices()
eo.write('oem bootm go', adnl.USB_IO_TIMEOUT_MS)
t0 = time.monotonic()
usb.util.dispose_resources(eo.device)
seen = set()
while time.monotonic() - t0 < 150:
    for dev in devices() - before - seen:
        seen.add(dev)
        print(f'  +{time.monotonic() - t0:5.1f}s new USB device '
              f'bus {dev[0]} addr {dev[1]} {dev[2]:04x}:{dev[3]:04x}')
    time.sleep(0.5)
print('RESULT go: watched 150 s')
subprocess.run('sudo -n dmesg | grep -i "usb 3-3\\|rndis\\|cdc_ncm\\|cdc_ether" '
               '| tail -25', shell=True)
