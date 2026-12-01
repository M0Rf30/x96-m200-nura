#!/usr/bin/env python3
# Runs the steps of U-Boot's 'storeboot' one by one over ADNL and prints the
# exit status of each, to find the one that fails without a serial console.
# Usage: storeboot_steps.py SLOT [--bootm]
import sys

sys.path.insert(0, '../pyamlboot')
import adnl  # noqa: E402
import usb.core  # noqa: E402

slot = sys.argv[1]
dev = usb.core.find(idVendor=0x1b8e, idProduct=0xc004)
eo, ei = adnl.get_device_eps(dev)
print('identify', adnl.adnl_identify(eo, ei))


def oem(cmd, timeout=adnl.USB_STORAGE_TIMEOUT_MS):
    eo.write(f'oem {cmd}', adnl.USB_IO_TIMEOUT_MS)
    reply = adnl.reply_str(adnl.read_reply(ei, timeout))
    print(f'{reply[:4]:4}  {cmd}' + (f'  -> {reply[4:]}' if reply[4:] else ''))
    return reply.startswith('OKAY')


def env(name):
    eo.write(f'oem env_get {name}', adnl.USB_IO_TIMEOUT_MS)
    print(f'      {name}={adnl.reply_str(adnl.read_reply(ei))[4:]}')


oem('disk_initial 0')
oem(f'set_active_slot {slot}')
oem('run bcb_cmd')
for v in ('active_slot', 'slot-suffixes', 'boot_part', 'common_dtb_load',
          'loadaddr_kernel', 'dtb_mem_addr'):
    env(v)
oem('run storeargs')
oem('run get_os_type')
env('os_type')
oem('run storage_param')
oem('get_avb_mode')
oem('fdt addr ${dtb_mem_addr}')
oem('run common_dtb_load')
oem('fdt addr ${dtb_mem_addr}')
oem('fdt get value _aml_model / model')
env('_aml_model')
oem('setenv loadaddr ${loadaddr_kernel}')
oem('imgread kernel ${boot_part} ${loadaddr}')
env('loadaddr')
if '--bootm' in sys.argv:
    # Returns only if it fails
    try:
        oem('bootm ${loadaddr}', timeout=15000)
    except usb.core.USBError as e:
        print('bootm: no reply (kernel started?)', e)
