# x96 mainline bring-up: LAN shell (telnetd :2323, no auth), state dump into
# pmsg (ramoops), watchdog reset when Ethernet never comes up
( sleep 3
  ip link set eth0 up
  udhcpc -i eth0 -x hostname:nura-x96 -b -t 20 -T 3 -A 3 > /tmp/udhcpc.log 2>&1
  telnetd -p 2323 -l /bin/sh ) &
( sleep 150
  { echo "=== x96 mainline diag, uptime $(cut -d' ' -f1 /proc/uptime)"
    ip addr; cat /tmp/udhcpc.log
    echo "--- dmesg:"; dmesg | tail -400
    echo "--- pmOS init log:"; tail -c 16000 /pmOS_init.log
  } > /dev/pmsg0 2>&1
  sync
  # sysfs survives switch_root; files in this initramfs do not
  [ "$(cat /sys/class/net/eth0/operstate 2>/dev/null)" = up ] && exit 0
  # A software reboot can hang the S7D, and opening /dev/watchdog
  # reprograms it wrongly: wait for watchdog.open_timeout to reset the SoC
  echo "x96: no Ethernet, waiting for the watchdog reset" > /dev/kmsg ) &
