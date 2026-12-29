#!/bin/sh
# USB host state on mainline. Run as root on the box.
uname -r; cut -d. -f1 /proc/uptime
dmesg | grep -iE "xhci|usb [0-9]|hub [0-9]|s7d-usb2|34[08]000|sd [0-9]|input:" | cut -c1-150 | tail -40
for d in /sys/bus/usb/devices/*; do [ -f $d/idVendor ] && echo "${d##*/} $(cat $d/idVendor):$(cat $d/idProduct) $(cat $d/speed)M $(cat $d/product 2>/dev/null)"; done
grep xhci /proc/interrupts; grep -iE "usb|vbus" /sys/kernel/debug/gpio /sys/kernel/debug/pm_genpd/pm_genpd_summary; cat /sys/kernel/debug/devices_deferred
python3 - <<'P'
import mmap, os, struct
fd = os.open('/dev/mem', os.O_RDWR | os.O_SYNC)
rd = lambda b, o: struct.unpack_from('<I', mmap.mmap(fd, 0x4000, offset=b), o)[0]
print('U2P r0-r1', *('%08x' % rd(0xfe348000, o) for o in (0, 4)), 'cfg', *('%x=%08x' % (o, rd(0xfe34c000, o)) for o in (0xc, 0x10, 0x38, 0x40, 0x50, 0x54)))
print('xhci', *('%x=%08x' % (o, rd(0xfe340000, o)) for o in (0x20b0, 0x20fc, 0x2110)))
P
dmesg | grep -cE "WARNING|BUG|Oops"
