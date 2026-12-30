#!/bin/sh
# Vendor kernel: fake an HDMI screen, set 1080p60 and dump the display registers
# to /home/user/hdmiref.txt. Run as root, with hdmiforce.py next to it.
cd /home/user; H=/sys/class/amhdmitx/amhdmitx0
python3 -c "
import re
s=open('hdmiforce.py').read(); ns={}
exec(s[s.index('def edid'):s.index('conn = ')],ns)
open('/tmp/edid.txt','w').write(ns['edid']().hex())"
dmesg -C; echo hpd_lock1 > $H/debug
echo "load $(cat /tmp/edid.txt)" > $H/edid
sleep 1
dmesg | grep hdmitx: | tail -25
echo "hpd=$(cat $H/hpd_state)"
cat > /tmp/dump.sh <<'E'
H=/sys/class/amhdmitx/amhdmitx0
echo "sw test_attrrgb" > $H/debug; echo "sw disp_mode1080p60hz" > $H/debug; sleep 1; echo 1 > $H/phy; sleep 1
exec > /home/user/hdmiref.txt
grep vsync /proc/interrupts; sleep 1; grep vsync /proc/interrupts
for f in hdmitx_basic_config hdmi_clkmsr hdmi_phy_pll_reg hdmi_pkt hdmi_reg bus_reg hdmi_vpfdet cts_enc_clk; do echo "=== $f"; timeout 5 cat /sys/kernel/debug/amhdmitx/$f; done
dmesg -C
for x in 100 360 600 840 1080 1320 1560 1800; do echo "hw pix_capture.$x.500" > $H/debug; done
echo "=== pixcap"; dmesg | grep pix
echo "=== vpu"; while read a n; do echo $a > /sys/kernel/debug/aml_reg/paddr; echo "$(cat /sys/kernel/debug/aml_reg/paddr) $n"; done < /home/user/vpuregs.txt
E
dmesg -C; timeout 40 python3 hdmiforce.py 1 sh /tmp/dump.sh
echo "status $(cat $H/hdmitx_cur_status) ready $(cat $H/ready) mode $(cat /sys/class/display/mode)"
dmesg | grep -v eth0 | cut -c1-170 | head -60; wc /home/user/hdmiref.txt; chmod 644 hdmiref.txt
