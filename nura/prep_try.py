#!/usr/bin/env python3
# Boots slot b from the held ADNL session with extra env settings, through
# bootm prep and go. misc stays on slot a. After a drop, waits for the next
# catch window so the device stays under control.
# Usage: prep_try.py [NAME=VALUE | !COMMAND | @PROBE ...]
#   NAME=VALUE and !COMMAND run after the DTB load, @PROBE after `bootm fdt`
#   --stock-dtb loads the DTB from _aml_dtb, --no-go stops after prep,
#   --slot-a uses the stock slot a images instead
import sys
import time

sys.path.insert(0, '../pyamlboot')
import adnl  # noqa: E402
import usb.core  # noqa: E402
import usb.util  # noqa: E402
from slotb_try import catch, oem  # noqa: E402

SLOT_B = ('run bcb_cmd', 'run storage_param', 'get_avb_mode', 'run storeargs',
          'setenv slot-suffixes 1', 'setenv active_slot _b',
          'setenv boot_part boot_b', 'setenv loadaddr ${loadaddr_kernel}',
          'imgread kernel boot_b ${loadaddr}',
          'imgread dtb boot_b ${dtb_mem_addr}', 'fdt addr ${dtb_mem_addr}')


def devices():
    return {(d.bus, d.address, d.idVendor, d.idProduct)
            for d in usb.core.find(find_all=True)}


def watch(t0, before, seconds):
    seen = set()
    while time.monotonic() - t0 < seconds:
        for dev in devices() - before - seen:
            seen.add(dev)
            print(f'RESULT +{time.monotonic() - t0:5.1f}s new USB device '
                  f'{dev[2]:04x}:{dev[3]:04x}')
            if (dev[2], dev[3]) == (0x1b8e, 0xc004):
                return catch(10)
        time.sleep(0.2)
    return None


args = [a for a in sys.argv[1:] if not a.startswith('--')]
no_go = '--no-go' in sys.argv
slot_b = SLOT_B
if '--stock-dtb' in sys.argv:
    slot_b = tuple(c.replace('dtb boot_b', 'dtb _aml_dtb') for c in SLOT_B)
if '--slot-a' in sys.argv:   # stock control: every image from slot a
    slot_b = tuple(c.replace('boot_b', 'boot_a').replace('_b', '_a')
                   .replace('slot-suffixes 1', 'slot-suffixes 0')
                   for c in SLOT_B)

eps = catch(900)
if eps is None:
    sys.exit('device not caught')
eo, ei = eps
for cmd in ('set_active_slot a', 'env_get fdt_high'):
    oem(eo, ei, cmd)
extra = tuple(a[1:] if a.startswith('!') else
              f'setenv {a.replace("=", " ", 1)}' for a in args
              if not a.startswith('@'))
probes = tuple(a[1:] for a in args if a.startswith('@'))
for cmd in slot_b + extra:
    if not oem(eo, ei, cmd):
        sys.exit(f'RESULT {cmd} failed')
before = devices()
for sub in ('start ${loadaddr}', 'loados', 'ramdisk', 'fdt', 'prep', 'go'):
    t0 = time.monotonic()
    try:
        if sub == 'go' and no_go:
            sys.exit('RESULT prep passed, held in ADNL without go')
        if sub == 'go':
            eo.write('oem bootm go', adnl.USB_IO_TIMEOUT_MS)
            usb.util.dispose_resources(eo.device)
            print('RESULT go sent')
            break
        if not oem(eo, ei, f'bootm {sub}', timeout=8000):
            sys.exit(f'RESULT bootm {sub} failed')
        if sub == 'fdt':
            oem(eo, ei, 'env_get fdtaddr')
            for cmd in probes:
                oem(eo, ei, cmd)
    except usb.core.USBError:
        print(f'RESULT DROP at bootm {sub}')
        usb.util.dispose_resources(eo.device)
        break
eps = watch(t0, before, 150)
print('RESULT back in ADNL, held' if eps else 'RESULT no ADNL within 150 s')
