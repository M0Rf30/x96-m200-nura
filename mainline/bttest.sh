#!/bin/sh
# Bluetooth setup and a scan on mainline. Run as root on the box.
uname -r; cut -d. -f1 /proc/uptime
dmesg | grep -E "hci0" | cut -c1-140
which btmgmt >/dev/null || apk add -q bluez bluez-btmgmt 2>&1 | tail -3
rc-service bluetooth start 2>/dev/null || systemctl start bluetooth; sleep 2
timeout 10 btmgmt info </dev/null
timeout 10 btmgmt power on </dev/null
echo "== scan"; timeout 20 btmgmt find </dev/null > /tmp/find.log 2>&1
grep -c dev_found /tmp/find.log; grep -E "dev_found|^name" /tmp/find.log | sort -u | head -16
echo "== after"; dmesg | grep -E "hci0|WARNING|BUG|Oops" | tail -4 | cut -c1-140; nmcli -t d | grep ^wlan0
