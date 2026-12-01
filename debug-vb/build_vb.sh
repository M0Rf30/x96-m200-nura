#!/bin/sh
# Rebuild a debug vendor_boot: pmOS initramfs + overlay /init carrying
# diag.sh (after setup_log) and dinfo.sh (after source_deviceinfo).
#   [IGNORE_UNUSED=''] build_vb.sh <out.img> [dtb]
set -eu
cd "$(dirname "$0")"
out=$1
dtb=${2:-vb/dtb.usb}
ignore=${IGNORE_UNUSED-clk_ignore_unused pd_ignore_unused}
awk -v A="$(cat diag.sh)" -v B="$(cat dinfo.sh)" '{print}
	/^\. \/usr\/share\/misc\/source_deviceinfo$/{print B}
	/^setup_log$/{print A}' initfs/init > dbgfs/init
# stage 2 re-sources init_functions*.sh: re-apply the function overrides
awk -v B="$(cat dinfo.sh)" '{print} /^\. \/init_functions_2nd\.sh$/{print B}' \
	initfs/init_2nd.sh > dbgfs/init_2nd.sh
chmod 755 dbgfs/init dbgfs/init_2nd.sh
sh -n dbgfs/init
sh -n dbgfs/init_2nd.sh
grep -q '^debug_shell()' dbgfs/init_2nd.sh
(cd dbgfs && printf 'init\ninit_2nd.sh\nusr/share/udhcpc\nusr/share/udhcpc/default.script\n' |
	cpio -o -H newc -R 0:0 2>/dev/null) | zstd -q -19 > init_overlay.cpio.zst
cp "${RAMDISK:-vb/vendor_ramdisk00}" vendor_ramdisk_dbg
printf '\0\0\0' >> vendor_ramdisk_dbg
cat init_overlay.cpio.zst >> vendor_ramdisk_dbg
mkbootimg --header_version 4 --pagesize 0x00000800 --base 0x00000000 \
	--kernel_offset 0x02080000 --ramdisk_offset 0x01000000 \
	--tags_offset 0x00000100 --dtb_offset 0x0000000001f00000 \
	--vendor_cmdline "plymouth.ignore-serial-consoles console=ttyS0,921600 earlycon=aml_uart,0xfe07a000 otg_device=1 loglevel=8 ignore_loglevel $ignore pmos_boot_uuid=559f9fa3-cd2c-417a-8940-b119204b3aa5 pmos_root_uuid=e4a9e0e2-72a9-4fc5-a6ef-9ec2bb0acd7b pmos_rootfsopts=defaults" \
	--board '' --dtb "$dtb" --vendor_bootconfig vb/bootconfig \
	--ramdisk_type 1 --ramdisk_name '' \
	--vendor_ramdisk_fragment vendor_ramdisk_dbg --vendor_boot "$out"
