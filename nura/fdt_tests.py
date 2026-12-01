#!/usr/bin/env python3
# Runs bootm state by state for slot b with several device trees, catching
# the device again after each reset. Leaves the device in ADNL.
import importlib.util
import subprocess
import sys
import time

import usb.core
import usb.util

spec = importlib.util.spec_from_file_location('st', 'slotb_try.py')
st = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st)
adnl = st.adnl

PREP = ('set_active_slot b', 'run bcb_cmd', 'run storeargs',
        'run storage_param', 'get_avb_mode')
KERNEL = ('setenv loadaddr ${loadaddr_kernel}',
          'imgread kernel ${boot_part} ${loadaddr}')
OURS = ('setenv fdt_high', 'run common_dtb_load', 'fdt addr ${dtb_mem_addr}')
TESTS = {
    'stock_rsv': ('setenv fdt_high', 'imgread dtb _aml_dtb ${dtb_mem_addr}',
                  'fdt addr ${dtb_mem_addr}'),
    'ours_no_reloc': ('setenv fdt_high 0xffffffff', 'run common_dtb_load',
                      'fdt addr ${dtb_mem_addr}'),
    'ours_no_bl30log': OURS + ('fdt rm /reserved-memory/linux,bl30log',),
    'ours_no_new_rsv': OURS + ('fdt rm /reserved-memory/linux,bl30log',
                               'fdt rm /reserved-memory/linux,dmc_monitor',
                               'fdt rm /reserved-memory/linux,log'),
    'ours': OURS,
}


def wait_gone():
    while usb.core.find(idVendor=st.VID, idProduct=st.PID) is not None:
        time.sleep(0.05)


def setup(eo, ei):
    st.oem(eo, ei, 'setenv adnl_catch adnl 6000 3000')
    st.oem(eo, ei, 'saveenv')
    with open('log_4e00000.bin', 'wb') as out:
        adnl.tpl_mread(eo, ei, 'mem', '0x4e00000', 0x10000, out)
    text = subprocess.run(['strings', '-n', '8', 'log_4e00000.bin'],
                          capture_output=True, text=True).stdout.splitlines()
    print(f'  0x4e00000: {len(text)} strings, first: {text[:5]}')


def run(name, dtb_cmds):
    print(f'== {name}')
    eps = st.catch(120)
    if eps is None:
        sys.exit('device not caught')
    eo, ei = eps
    for cmd in PREP + dtb_cmds + KERNEL:
        st.oem(eo, ei, cmd)
    for sub in ('start ${loadaddr}', 'loados', 'ramdisk', 'fdt', 'prep'):
        t = time.monotonic()
        try:
            if not st.oem(eo, ei, f'bootm {sub}', timeout=8000):
                break
        except usb.core.USBError:
            print(f'  DROP at bootm {sub} after {time.monotonic() - t:.1f}s')
            usb.util.dispose_resources(eo.device)
            wait_gone()
            return
    # Start the next test from a fresh boot
    st.oem(eo, ei, 'setenv fdt_high')
    adnl.send_cmd(eo, ei, 'reboot')
    usb.util.dispose_resources(eo.device)
    wait_gone()


eps = st.catch(10)
if eps is None:
    sys.exit('device not in ADNL')
setup(*eps)
eo, ei = eps
adnl.send_cmd(eo, ei, 'reboot')
usb.util.dispose_resources(eo.device)
wait_gone()
for name in sys.argv[1:] or TESTS:
    run(name, TESTS[name])
eps = st.catch(120)
print('parked in ADNL' if eps else 'NOT caught at the end')
