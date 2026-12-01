#!/usr/bin/env python3
# 1. catch a cold boot, dump ramoops (whatever survived)
# 2. install a two-stage U-Boot catch window (the first adnl call never
#    enumerates after a warm reset, the second one does)
# 3. flash the debug vendor_boot_b, boot slot b; the initramfs hook writes
#    USB state to pmsg and warm-reboots after 60 s
# 4. catch that reboot, dump and decode ramoops, park on slot a
import struct
import sys
import time

sys.path.insert(0, '../pyamlboot')
import adnl  # noqa: E402
import usb.util  # noqa: E402
from slotb_try import catch, oem  # noqa: E402

RAMOOPS, RAMOOPS_SIZE = 0x7400000, 0x200000
ENV_ADDR = 0x8000000
STOCK_PREBOOT = ('run bcb_cmd; run upgrade_check;run init_display;'
                 'run storeargs;run upgrade_key;bcb uboot-command;'
                 'run switch_bootmode;')
# Amlogic's defenv_reserv (after A/B rollbacks) wipes these: set them again
CATCH_ENV = (f'preboot_stock={STOCK_PREBOOT}\n'
             'adnl_prime=adnl 1000 3000\n'
             'adnl_catch=adnl 6000 3000\n'
             'preboot=run adnl_prime || run adnl_catch || run preboot_stock\n')


def dump(eo, ei, name):
    with open(f'{name}.bin', 'wb') as out:
        adnl.tpl_mread(eo, ei, 'mem', hex(RAMOOPS), RAMOOPS_SIZE, out)
    data = open(f'{name}.bin', 'rb').read()
    offs = [o for o in range(0, len(data) - 12, 4)
            if data[o:o + 4] == b'DBGC']
    texts = []
    for i, o in enumerate(offs):
        start, size = struct.unpack_from('<II', data, o + 4)
        cap = (offs[i + 1] if i + 1 < len(offs) else len(data)) - o - 12
        buf = data[o + 12:o + 12 + cap]
        if size > cap or start > cap:
            print(f'  zone {RAMOOPS + o:#x}: bad start/size {start}/{size}')
            continue
        text = buf[:size] if size < cap else buf[start:] + buf[:start]
        print(f'  zone {RAMOOPS + o:#x}: cap {cap:#x} used {size:#x}')
        texts.append(f'===== zone {RAMOOPS + o:#x}\n'.encode() + text)
    with open(f'{name}.txt', 'wb') as out:
        out.write(b'\n'.join(texts))
    print(f'RESULT {name}: {len(offs)} zones, text in {name}.txt')


eps = catch(900)
if eps is None:
    sys.exit('RESULT device not caught')
eo, ei = eps
if '--no-cold-dump' not in sys.argv:
    dump(eo, ei, 'ramoops_cold')

eo.write('oem env_get preboot', adnl.USB_IO_TIMEOUT_MS)
preboot = adnl.reply_str(adnl.read_reply(ei))[4:]
if preboot not in (STOCK_PREBOOT, CATCH_ENV.splitlines()[-1][8:]):
    sys.exit(f'RESULT unexpected preboot, not touching it: {preboot}')
with open('catch_env.txt', 'w') as f:
    f.write(CATCH_ENV)
adnl.tpl_mwrite(eo, ei, adnl.FileImage('catch_env.txt'), 'mem', hex(ENV_ADDR))
for cmd in (f'env import -t {ENV_ADDR:#x} {len(CATCH_ENV):#x}', 'saveenv',
            'env_get preboot', 'env_get adnl_prime', 'env_get adnl_catch'):
    oem(eo, ei, cmd)

adnl.tpl_disk_initial(eo, ei, 0)
adnl.tpl_flash_file(eo, ei, adnl.FileImage('vendor_boot_dbg.img'),
                    'vendor_boot_b')
oem(eo, ei, 'set_active_slot b')
print('  reboot:', adnl.reply_str(adnl.send_cmd(eo, ei, 'reboot')))
usb.util.dispose_resources(eo.device)
t0 = time.monotonic()
# Boot 1 must run through: leave its catch windows alone
time.sleep(40)
eps = catch(240)
if eps is None:
    sys.exit(f'RESULT no warm reboot into ADNL within '
             f'{time.monotonic() - t0:.0f} s: kernel never ran the hook?')
print(f'RESULT caught {time.monotonic() - t0:.0f} s after reboot')
eo, ei = eps
dump(eo, ei, 'ramoops_warm')
oem(eo, ei, 'set_active_slot a')
