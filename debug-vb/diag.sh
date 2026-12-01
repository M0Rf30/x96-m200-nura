# x96 debug: shell on the LAN (eth0 DHCP + telnetd :2323, no auth)
( sleep 3
  ifconfig eth0 up
  udhcpc -i eth0 -s /usr/share/udhcpc/default.script -x hostname:nura-x96 -b -t 10 -T 3 -A 3 > /tmp/udhcpc.log 2>&1
  telnetd -p 2323 -l /bin/sh ) &
# dump state into pmsg (ramoops); warm-reboot unless reachable over LAN/USB
( sleep 60
  { echo "=== x96 diag, uptime $(cut -d' ' -f1 /proc/uptime)"
    echo "--- eth: $(cat /tmp/eth_ip 2>&1)"; ifconfig eth0; cat /tmp/udhcpc.log
    echo "--- udc state: $(cat /sys/class/udc/*/state 2>&1)"
    echo "--- net/usb dmesg:"
    dmesg | grep -iE 'eth|dwmac|stmmac|link|usb|udc|crg|gadget|phy' | tail -120
    echo "--- pmOS init log:"; tail -c 20000 /pmOS_init.log
  } > /dev/pmsg0 2>&1
  sync
  # watchdog: warm-reboot (back to the ADNL catch) as soon as neither the
  # LAN nor a configured USB gadget is up, not just at the first check
  # (an idle gadget the host autosuspended is still reachable)
  while [ -s /tmp/eth_ip ] ||
        case "$(cat /sys/class/udc/*/state 2>/dev/null)" in configured|suspended) true ;; *) false ;; esac; do
    sleep 20
  done
  echo "x96: watchdog reboot, udc $(cat /sys/class/udc/*/state 2>&1)" > /dev/kmsg
  echo b > /proc/sysrq-trigger ) &
# sample the UDC controller state while the host retries
( for s in 1 1 1 1 2 4 10 30; do sleep $s
    echo "x96 udc: $(cat /sys/devices/platform/soc/fe350000.crgudc/udc_debug 2>&1)" > /dev/kmsg
  done ) &
# root shell on the ACM gadget
( while [ ! -e /dev/ttyGS0 ]; do sleep 0.5; done
  while true; do /sbin/getty -n -l /bin/sh ttyGS0 115200 vt100; sleep 1; done ) &
