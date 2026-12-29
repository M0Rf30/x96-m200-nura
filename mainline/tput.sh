#!/bin/bash
# Copy 200 MiB of random data to and from the box at $1 over SSH, timing it
# and comparing checksums. /dev/shm on both ends keeps the eMMC out of it.
O="-o ConnectTimeout=8 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=error -c aes128-gcm@openssh.com"
export SSHPASS=147147
f=/dev/shm/tput.bin; trap 'rm -f $f $f.back' EXIT
box() { sshpass -e ssh $O user@$H "$@"; }
H=$1
head -c 200M /dev/urandom > $f
want=$(sha256sum < $f)
rate() { echo "$1: $(( 209715200 * 8 * 1000 / ($(date +%s%N) - t0) )) Mbit/s"; }
t0=$(date +%s%N); box "cat > $f" < $f; rate "PC -> box"
[ "$(box "sha256sum < $f")" = "$want" ] && echo intact || echo CORRUPT
t0=$(date +%s%N); box "cat $f" > $f.back; rate "box -> PC"
[ "$(sha256sum < $f.back)" = "$want" ] && echo intact || echo CORRUPT
box "rm $f; ip -s link show wlan0 | tail -4; echo 147147 | sudo -S -p '' sh -c 'dmesg | grep -cE \"WARNING|BUG|Oops\"; nmcli -t d | grep ^wlan0'; cat /proc/loadavg"
