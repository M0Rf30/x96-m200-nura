#!/bin/bash
# From vendor Nura over USB: install the staged modules, Bluetooth firmware and
# Image, kexec into mainline, then find it on Wi-Fi. The watchdog returns the
# box to vendor Nura after 600 s if nothing opens /dev/watchdog.
T=$HOME/M0Rf30/x96-m200
O="-o ConnectTimeout=5 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=error"
export SSHPASS=147147
V=172.16.42.1; W=${W:-192.168.1.105}; S=$HOME/.cache/x96-stage
rm -rf $S; mkdir -p $S/lib/firmware/rtl_bt
F=$HOME/M0Rf30/postmarketos-vendor-x96-m200
cp $F/rtl8733bs_8723fs_fw $S/lib/firmware/rtl_bt/rtl8733bs_fw.bin
cp $F/rtl8733bs_8723fs_config $S/lib/firmware/rtl_bt/rtl8733bs_config.bin
cp -r $T/wifi/mods/lib/modules $S/lib/
tar -C $S/lib -cf $S/stage.tar firmware modules
sshpass -e scp $O $S/stage.tar $T/mainline/linux-7.2.14/arch/arm64/boot/Image user@$V:/home/user/ml/ || exit 1
sshpass -e ssh $O user@$V 'echo 147147 | sudo -S -p "" sh -c "rm -rf /usr/lib/modules/7.2.14; tar -C /usr/lib -xf /home/user/ml/stage.tar --no-same-owner && rm /home/user/ml/stage.tar && depmod 7.2.14 && grep 8733 /usr/lib/modules/7.2.14/modules.alias; ls /usr/lib/firmware/rtl_bt; sync"' || exit 1
rm -rf $S
cd $HOME/M0Rf30/x96-m200-nura/mainline
KERNEL=$T/mainline/linux-7.2.14 BOX=$V INITRD=rd_plain DEADLINE=25 CMDLINE_EXTRA="${X:-} watchdog.open_timeout=600 pmos_boot_uuid=8877ac0c-1f33-40f7-b80d-be8fbae7098f pmos_root_uuid=40d3a732-0036-4e2a-9d07-c83c557a6812 pmos_rootfsopts=defaults" sh ./ml_try.sh bt 2>&1 | tail -1
for n in $(seq 1 45); do
	[ "$(timeout 6 sshpass -e ssh $O user@$W uname -r 2>/dev/null)" = 7.2.14 ] && { echo "mainline on Wi-Fi at $W"; exit 0; }
	sleep 1
done
echo "mainline not found on Wi-Fi"; exit 1
