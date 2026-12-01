#!/usr/bin/env python3
# Catches the next boot in ADNL and dumps the ramoops region, where the
# previous kernel kept its console log. Keeps the device in ADNL.
import re
import sys

sys.path.insert(0, '../pyamlboot')
import adnl  # noqa: E402
from slotb_try import catch  # noqa: E402

BASE, SIZE = 0x7400000, 0x200000

eps = catch(900)
if eps is None:
    sys.exit('device not caught')
with open('ramoops.bin', 'wb') as out:
    adnl.tpl_mread(*eps, 'mem', hex(BASE), SIZE, out)
data = open('ramoops.bin', 'rb').read()
for m in re.finditer(b'DBGC', data):
    print(f'persistent_ram header at {BASE + m.start():#x}')
text = re.findall(rb'[\x20-\x7e\n\t]{24,}', data)
print(f'{len(text)} text runs, {sum(map(len, text))} bytes')
with open('ramoops.txt', 'wb') as out:
    out.write(b'\n'.join(text))
