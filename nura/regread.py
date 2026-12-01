# Read MMIO through U-Boot's 'itest.l *ADDR -lt VAL' (one 32-bit load per
# query, oem OKAY/FAIL is the answer): binary search, then -eq check.
import sys
sys.path.insert(0, '../pyamlboot')
import adnl
from slotb_try import catch

def ok(eo, ei, cmd):
    eo.write(f'oem {cmd}', adnl.USB_IO_TIMEOUT_MS)
    return adnl.reply_str(adnl.read_reply(ei)).startswith('OKAY')

def rd(eo, ei, addr):
    lo, hi = 0, 1 << 32
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ok(eo, ei, f'itest.l *{addr:#x} -lt {mid:#x}'):
            hi = mid
        else:
            lo = mid
    assert ok(eo, ei, f'itest.l *{addr:#x} -eq {lo:#x}'), hex(addr)
    return lo

REGS = {'u2p_r0': 0xfe358000, 'u2p_r1': 0xfe358004, 'u2p_r2': 0xfe358008,
        **{f'glue_r{i}': 0xfe358080 + 4 * i for i in range(6)},
        **{f'cfg+{o:02x}': 0xfe35c000 + o for o in (0xc, 0x10, 0x34, 0x38, 0x40, 0x44, 0x48, 0x50, 0x54)},
        'rst_lvl0': 0xfe002040, 'rst_lvl1': 0xfe002044, 'trim': 0xfe010330}
if __name__ == '__main__':
    eps = catch(5)
    if not eps:
        sys.exit('NOT in ADNL')
    if not ok(*eps, 'itest.l 1 -lt 2') or ok(*eps, 'itest.l 2 -lt 1'):
        sys.exit('itest oracle unusable')
    for name, addr in REGS.items():
        print(f'{name:9} {addr:#x} = {rd(*eps, addr):#010x}', flush=True)
