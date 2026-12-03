#!/bin/sh
# Boot the mainline kernel on a box running vendor Nura (linux-amlogic-s7d
# r8 or newer) with kexec, keeping the vendor watchdog running, and report
# how long until vendor Nura is back. Mainline never feeds the watchdog
# from userspace, so after watchdog.open_timeout the SoC resets into the
# active slot; read what mainline logged with ml_log.sh.
#
# Usage: ml_try.sh NAME [NODE_PATH_TO_DISABLE ...]
#   The DTB is copied as NAME.dtb with the given nodes disabled, to bisect.
# Environment:
#   KERNEL         mainline tree with Image and the DTB built ($HOME/linux)
#   BOX, PW        vendor Nura address and password (192.168.0.19, 147147)
#   DTB            DTB to start from (the x96-m200 one of KERNEL)
#   INITRD         initramfs in /home/user/ml on the box (mini.cpio.gz)
#   CMDLINE_EXTRA  appended to the kernel command line
#   DEADLINE       seconds to wait for vendor Nura (330)
#   TELNET         if set, also report a telnet server on BOX:2323
# Copy KERNEL's arch/arm64/boot/Image to /home/user/ml/Image first.
name=$1; shift
KERNEL=${KERNEL:-$HOME/linux}
BOX=${BOX:-192.168.0.19}
PW=${PW:-147147}
dtb=${DTB:-$KERNEL/arch/arm64/boot/dts/amlogic/amlogic-s7d-s905a-x96-m200.dtb}
B="sshpass -p $PW ssh -o ConnectTimeout=4 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=error user@$BOX"
CL="console=ttyAML0,921600 loglevel=8 panic=5 watchdog.open_timeout=240 clk_ignore_unused pd_ignore_unused hung_task_panic=1 ${CMDLINE_EXTRA:-}"
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT

cp "$dtb" "$tmp"
for n in "$@"; do
	fdtput -t s "$tmp" "$n" status disabled || exit 1
done
$B "mkdir -p /home/user/ml && cat > /home/user/ml/$name.dtb" < "$tmp" || exit 1
$B "echo $PW | sudo -S -p '' sh -c 'cd /home/user/ml && kexec -l Image --dtb=$name.dtb --initrd=${INITRD:-mini.cpio.gz} --command-line=\"$CL\" && echo 1 > /sys/module/amlogic_watchdog/parameters/keep_on_kexec && sync'" || exit 1
# kexec -e must run in the foreground of the SSH session
timeout 8 $B "echo $PW | sudo -S -p '' kexec -e"
t0=$(date +%s)
sleep 20
while [ $(( $(date +%s) - t0 )) -lt "${DEADLINE:-330}" ]; do
	if [ -n "${TELNET:-}" ] && nc -z -w2 "$BOX" 2323; then
		echo "$name: telnet at $(( $(date +%s) - t0 ))s"; exit 0
	fi
	if $B true 2>/dev/null; then
		echo "$name: vendor Nura back at $(( $(date +%s) - t0 ))s"; exit 0
	fi
	sleep 3
done
echo "$name: not back after ${DEADLINE:-330}s"
exit 2
