#!/bin/sh
# Load the RTL8733BS driver on mainline and scan. Run as root on the box.
uname -r; cut -d. -f1 /proc/uptime
dmesg -C
if [ -d /sys/module/8733bs ]; then
	timeout 20 rmmod 8733bs; echo "rmmod $?"
	dmesg | grep -E "WARNING|BUG|Oops"; dmesg -C
fi
modprobe cfg80211
insmod /home/user/ml/8733bs.ko; echo "insmod $?"
sleep 6
lsmod | grep -E "8733|cfg80211"
ip -br l | grep -E "wlan|p2p"
nmcli -t d
W=$(ls /sys/class/net | grep -m1 wlan)
ip link set "$W" up; sleep 6
nmcli -f SSID,CHAN,SIGNAL,SECURITY d wifi list ifname "$W" --rescan yes
cat /sys/kernel/debug/mmc2/ios | grep -E "clock|width|timing"
echo "== dmesg"; dmesg | grep -vE "avahi" | tail -45 | cut -c1-160
echo "== problems"; dmesg | grep -cE "WARNING|BUG|Oops|Call trace"
