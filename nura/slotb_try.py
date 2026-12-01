#!/usr/bin/env python3
# Boots slot b with a mix of images and measures how long until the device
# comes back to the ADNL catch window of the next boot.
# Usage: bisect.py [PART=FILE ...]   (PART without the _b suffix)
import struct
import sys
import time

sys.path.insert(0, '../pyamlboot')
import adnl  # noqa: E402
import usb.core  # noqa: E402
import usb.util  # noqa: E402

VID, PID = 0x1b8e, 0xc004


def catch(timeout):
    '''Grabs the device in the ADNL window of a boot. Returns eps or None.'''
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        dev = usb.core.find(idVendor=VID, idProduct=PID)
        if dev is not None:
            try:
                eo, ei = adnl.get_device_eps(dev)
                if adnl.adnl_identify(eo, ei).stage == adnl.Stage.TPL:
                    return eo, ei
            except usb.core.USBError:
                pass
            usb.util.dispose_resources(dev)
        time.sleep(0.1)
    return None


def oem(eo, ei, cmd, timeout=adnl.USB_STORAGE_TIMEOUT_MS):
    assert ';' not in cmd   # the oem handler cuts the command there
    eo.write(f'oem {cmd}', adnl.USB_IO_TIMEOUT_MS)
    reply = adnl.reply_str(adnl.read_reply(ei, timeout))
    print(f'  {reply[:4]:4} {cmd}' + (f' -> {reply[4:]}' if reply[4:] else ''))
    return reply.startswith('OKAY')


RAMOOPS, RAMOOPS_SIZE = 0x7400000, 0x200000


def dump(eo, ei, name):
    '''Reads the ramoops region into NAME.bin, the decoded zones to NAME.txt.'''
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
            continue
        text = buf[:size] if size < cap else buf[start:] + buf[:start]
        texts.append(f'===== zone {RAMOOPS + o:#x}\n'.encode() + text)
    with open(f'{name}.txt', 'wb') as out:
        out.write(b'\n'.join(texts))
    print(f'RESULT {name}: {len(offs)} zones, text in {name}.txt')


def main():
    images = [(p.split('=', 1)[0] + '_b', adnl.FileImage(p.split('=', 1)[1]))
              for p in sys.argv[1:]]
    eps = catch(5)
    if eps is None:
        sys.exit('device not in ADNL')
    eo, ei = eps
    adnl.tpl_disk_initial(eo, ei, 0)
    for name, image in images:
        adnl.tpl_flash_file(eo, ei, image, name)

    for cmd in ('set_active_slot b', 'run bcb_cmd', 'run storeargs',
                'run storage_param', 'get_avb_mode',
                'run common_dtb_load', 'fdt addr ${dtb_mem_addr}',
                'setenv loadaddr ${loadaddr_kernel}',
                'imgread kernel ${boot_part} ${loadaddr}'):
        oem(eo, ei, cmd)

    eo.write('oem bootm ${loadaddr}', adnl.USB_IO_TIMEOUT_MS)
    t0 = time.monotonic()
    try:
        print('  bootm returned:',
              adnl.reply_str(adnl.read_reply(ei, 3000)))
        return
    except usb.core.USBError:
        pass
    usb.util.dispose_resources(eo.device)
    # Until the device is gone
    while usb.core.find(idVendor=VID, idProduct=PID) is not None:
        time.sleep(0.05)
    t_gone = time.monotonic() - t0
    eps = catch(90)
    t_back = time.monotonic() - t0
    if eps is None:
        print(f'RESULT gone after {t_gone:.1f}s, not back in 90s: '
              'kernel running?')
    else:
        print(f'RESULT gone after {t_gone:.1f}s, back in ADNL after '
              f'{t_back:.1f}s')


if __name__ == '__main__':
    main()
