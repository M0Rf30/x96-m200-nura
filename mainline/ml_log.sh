#!/bin/sh
# Print the console log the last mainline boot left in RAM. Run it once the
# box is back on vendor Nura after a watchdog reset (a power cycle erases
# it). Mainline keeps its ramoops console in the vendor's ramoops dmesg zone,
# 0x30000 bytes at 0x7400000, which the vendor kernel only writes on panic.
# Needs memprobe.ko (memprobe/) on the box as /home/user/memprobe.ko.
# Usage: ml_log.sh [raw dump file]   Environment: BOX, PW as for ml_try.sh
BOX=${BOX:-192.168.0.19}
PW=${PW:-147147}
out=${1:-$(mktemp)}
sshpass -p "$PW" ssh -o ConnectTimeout=4 -o StrictHostKeyChecking=no \
	-o UserKnownHostsFile=/dev/null -o LogLevel=error "user@$BOX" \
	"echo $PW | sudo -S -p '' sh -c 'insmod /home/user/memprobe.ko phys=0x7400000 size=0x30000 && cat /sys/kernel/debug/memprobe/7400000; rmmod memprobe'" \
	> "$out" || exit 1
# The vendor kernel resets the zone header at boot, and an older, longer log
# may remain past the end: keep the kernel log lines only.
strings -n 8 "$out" | grep -E '^\[ *[0-9]+\.[0-9]+\]'
