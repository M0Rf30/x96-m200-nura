import struct, sys, io
sys.path.insert(0, '../pyamlboot')
import adnl
from slotb_try import catch
eps = catch(5)
if not eps:
    sys.exit('NOT in ADNL')
eo, ei = eps
for name, base, n in (('u2p 0xfe358000', 0xfe358000, 0x10), ('glue 0xfe358080', 0xfe358080, 0x20),
                      ('phycfg 0xfe35c000', 0xfe35c000, 0x60), ('reset 0xfe002000', 0xfe002000, 0x50),
                      ('trim 0xfe010330', 0xfe010330, 0x4)):
    buf = io.BytesIO()
    adnl.tpl_mread(eo, ei, 'mem', hex(base), n, buf)
    w = struct.unpack(f'<{n // 4}I', buf.getvalue()[:n])
    print(name + ':', ' '.join(f'+{4 * i:02x}={v:08x}' for i, v in enumerate(w)))
