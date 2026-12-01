#!/usr/bin/env python3
# Flash the Ethernet debug vendor_boot_b, boot slot b, find the box on the
# LAN by MAC (telnet :2323); without it, catch the hook's warm reboot and
# dump ramoops.
import re
import socket
import subprocess
import sys
import time

sys.path.insert(0, '../pyamlboot')
import adnl  # noqa: E402
import usb.util  # noqa: E402
from slotb_try import catch, dump, oem  # noqa: E402

MAC = '90:0E:B3:A2:8E:51'
LAN = '192.168.0.0/24'


def find_box():
    out = subprocess.run(['sudo', '-n', 'nmap', '-sn', '-n', LAN],
                         capture_output=True, text=True).stdout
    m = re.search(r'scan report for (\S+)\n(?:.*\n)?MAC Address: ' + MAC,
                  out)
    return m and m.group(1)


eps = catch(900)
if eps is None:
    sys.exit('RESULT device not caught')
eo, ei = eps
adnl.tpl_disk_initial(eo, ei, 0)
adnl.tpl_flash_file(eo, ei, adnl.FileImage('vendor_boot_eth.img'),
                    'vendor_boot_b')
oem(eo, ei, 'set_active_slot b')
print('  reboot:', adnl.reply_str(adnl.send_cmd(eo, ei, 'reboot')))
usb.util.dispose_resources(eo.device)
t0 = time.monotonic()

while time.monotonic() - t0 < 58:
    ip = find_box()
    if ip:
        print(f'RESULT box at {ip} after {time.monotonic() - t0:.0f} s')
        for _ in range(10):
            try:
                socket.create_connection((ip, 2323), 2).close()
                print(f'RESULT telnet {ip} 2323 open')
                sys.exit(0)
            except OSError:
                time.sleep(2)
        sys.exit(f'RESULT box at {ip}, telnet 2323 closed')
    time.sleep(3)

eps = catch(240)
if eps is None:
    sys.exit('RESULT not on LAN and no warm reboot into ADNL')
print(f'RESULT not on LAN; caught {time.monotonic() - t0:.0f} s after reboot')
eo, ei = eps
dump(eo, ei, 'ramoops_eth')
oem(eo, ei, 'set_active_slot a')
