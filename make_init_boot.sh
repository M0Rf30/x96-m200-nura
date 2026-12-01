#!/bin/sh
# The Amlogic U-Boot needs a generic ramdisk in init_boot_x, or it refuses
# to boot the slot. pmOS ships its initramfs as the vendor ramdisk, so
# init_boot only carries an empty cpio (TRAILER!!! only, 512 B).
#   make_init_boot.sh [out.img]   then flash it to init_boot_b
set -eu
out=${1:-init_boot_tiny.img}
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
cpio -o -H newc < /dev/null > "$tmp" 2>/dev/null
mkbootimg --header_version 4 --ramdisk "$tmp" --output "$out"
