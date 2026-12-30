# Nura on the X96 M200 (S905A, S905X5M)

Tools used to port [Nura](https://nura.eco) (postmarketOS) to the X96 M200.
Everything runs from Linux over a USB A-A cable on the OTG port; the
Windows-only Amlogic USB Burning Tool is not needed.

One image serves every variant. All are Amlogic S7D (family 0x47) on the same
board: external Maxio RGMII PHY, RTL8733BS WiFi/BT, same memory map. The
`vendor_boot` carries a multi-DTB container with one entry per variant, and
the stock U-Boot picks the one matching its `aml_dt`:

| SoC | RAM | `aml_dt` | DTB | Tested |
|---|---|---|---|---|
| S905A | 2 GB | `s7d_s905a_bm221` | `s7d_s905a_bm221` | yes |
| S905A | 4 GB | `s7d_s905a_bm221-4g` | `s7d_s905a_bm221_4g` | no |
| S905X5M | 2 GB | `s7d_s905x5m_bm201-2g` | `s7d_s905x5m_x96_m200` | no |
| S905X5M | 4 GB | `s7d_s905x5m_bm201-4g` | `s7d_s905x5m_x96_m200_4g` | no |

The IDs, CPU OPP tables and memory maps are those of the stock firmware's
device trees. Keep each box's own stock bootloader: they are signed for one
SoC. The U-Boot env (`env` partition) shows a box's `aml_dt`.

| Piece | Where |
|---|---|
| ADNL flasher (S7D burn flow, single partitions, env, slots) | `pyamlboot/` submodule, [M0Rf30/pyamlboot `s7d-adnl`](https://github.com/M0Rf30/pyamlboot/tree/s7d-adnl) |
| Kernel and device packages | [M0Rf30/pmaports `x96-m200`](https://gitlab.nura.eco/M0Rf30/pmaports/-/tree/x96-m200): `linux-amlogic-s7d`, `device-x96-m200`, `firmware-x96-m200` (files from [M0Rf30/postmarketos-vendor-x96-m200](https://github.com/M0Rf30/postmarketos-vendor-x96-m200)) |
| Session, flash and debug scripts | `nura/` |
| Debug vendor_boot builder | `debug-vb/` |
| Mainline kernel (7.2.14 + S7D support) | [M0Rf30/linux `x96-m200/7.2.14`](https://github.com/M0Rf30/linux/tree/x96-m200/7.2.14) |
| Mainline test loop (kexec, RAM log) | `mainline/` |

Clone with `git clone --recursive`. The scripts import `../pyamlboot`, so run
them from `nura/`.

## Install

1. Build and export the images:
   ```sh
   pmbootstrap init            # device x96-m200, pmaports branch x96-m200
   pmbootstrap install
   pmbootstrap export out/
   img2simg out/x96-m200.img x96-m200.simg
   ```
2. `./make_init_boot.sh` and flash `init_boot_tiny.img` to `init_boot_b` once,
   with `pyamlboot/adnl-part.py`. vbmeta_b must be disabled.
3. Get the box into ADNL (see below), then
   `cd nura && python flash_final.py ../out ../x96-m200.simg`.
   It writes `boot_b`, `vendor_boot_b`, and the rootfs into `super`.
   **That destroys Android's system/vendor partitions; slot a no longer boots.**
   A full burn of the stock firmware restores it. It then switches to slot b
   and reboots.
4. USB networking: `ssh user@172.16.42.1`.

The bootloader must stay unlocked (env `lock=10000000`).

## Restoring stock Android (slimBOX)

Use the ROM of the box's SoC: `sbx_x96_m200a_*` for the S905A,
`sbx_x96_m200_*` for the S905X5M (the burn refuses a bootloader built for
the other package).

1. With the A-A cable connected, power the box on: on a cold boot the stock
   U-Boot runs `usb_burning` (`adnl 1200`) and stays in burning mode while
   a host is attached. The host lists it as `1b8e:c004`, also under
   `fastboot devices`.
2. `cd pyamlboot && sudo python ubt.py --img sbx_x96_m200a_atv_14_30.img
   --wipe normal --reset`
3. **Unlock the bootloader again.** The burn resets env `lock` to
   `10101000` (locked), and slimBOX's modified images fail verified boot:
   `bootm` refuses the kernel and the box stays on the logo, with
   `userdata` and `metadata` never formatted. The slimBOX zip does this with
   `fastboot flashing unlock`; the same from burning mode:
   `sudo python adnl-part.py --reset env lock=10100000` (sets it, runs
   `saveenv`, reboots).
4. Unplug the A-A cable: with it connected every power-on stops in
   burning mode, which looks like "stuck in fastboot".

`nura/storeboot_steps.py a --bootm` runs the steps of `storeboot` one by one
and shows which fails; it is how the locked `bootm` was found.

## Updating a running box: fastboot

Once Nura runs, there is no need for ADNL. `reboot bootloader` on the box
lands in U-Boot fastboot (USB `18d1:0d02`):

```sh
fastboot flash boot_b boot.img
fastboot flash vendor_boot_b vendor_boot.img
fastboot set_active b
fastboot reboot
```

After `apk upgrade` of the kernel, boot-deploy leaves fresh images in
`/boot/boot.img` and `/boot/vendor_boot.img`; copy them over and flash
them. When slot b fails to boot, U-Boot falls back to slot a, which also
ends in fastboot. `fastboot oem` does not run arbitrary U-Boot commands.

`nura/flash_parts.py part=image ...` flashes partitions over ADNL instead.

## Reaching ADNL without power cycles

`nura/catch_env.txt` is a U-Boot env, installed by `dbg_session.py`
(`tpl_mwrite` to RAM plus `env import -t`, because ADNL `oem` commands
split on `;`). It opens a 1 s and then a 6 s ADNL window on every boot,
warm or cold. `slotb_try.catch()` grabs the window. Each boot is about 7 s
slower; restore the stock `preboot` to drop it. Amlogic's `aml_update_env`
(rollback, `upgrade_step=1`, `default_env`) wipes it.

On the host, `usbcore.initial_descriptor_timeout=500` (default 5000) helps
the A-A link catch the short windows.

## Debug loop

- `debug-vb/build_vb.sh <out.img> [dtb]` appends a cpio overlay to the pmOS
  vendor ramdisk:
  - `diag.sh` dumps diagnostics to `/dev/pmsg0` (ramoops) and runs a root
    getty on the ACM gadget;
  - its watchdog warm-reboots the box into the ADNL catch whenever neither
    USB nor the LAN is reachable;
  - `dinfo.sh` makes the gadget ACM-only and stops pmOS from rebinding it.
  Inputs: `vb/` from `unpack_bootimg` of a pmOS vendor_boot, `initfs/` with
  its ramdisk extracted. `RAMDISK=` and `IGNORE_UNUSED=` override the base
  ramdisk and the `clk_ignore_unused pd_ignore_unused` flags.
- `usb_session.py [vendor_boot]` flashes `boot_usb.img` and the given
  vendor_boot to slot b, then waits for the gadget. Otherwise it catches
  the watchdog reboot, dumps ramoops (`ramoops_dump.py`) and goes back to
  slot a.
- `acm_tty.py 'cmd' ...` runs commands over `/dev/ttyACM0`; `acm.py` does
  the same through libusb when the host lacks `cdc_acm`.
- `regread.py` reads MMIO from U-Boot with an `itest.l` binary search. Never
  `mread` MMIO: it faults and reboots the box.
- The others (`session3/4.py`, `prep_try.py`, `real_boot.py`,
  `fdt_tests.py`, `storeboot_steps.py`, `eth_session.py`, `regdump.py`)
  record earlier boot-bring-up experiments.

## Mainline

The S905A box boots mainline Linux 7.2.14 to the full Nura userspace
(systemd, SSH): eMMC in HS200, Ethernet at 1 Gbps through the Maxio PHY.
The kernel branch adds the S6/S7/S7D reset controller, the S7 and new S7D
clock controllers (PLL and peripherals), Maxio MAE0621A-Q2C PHY support,
S7 PWM, S7D USB, S7D HDMI, and the S7D and X96 M200 device trees.

Not working yet: audio. HDMI has not been tried with a real screen. Ethernet works, but the test unit's link is unreliable
with two different cables; the vendor kernel shows the same PHY idle errors, so
a cable, port or board fault is more likely than a mainline bug.

USB (kernel options `PHY_MESON_S7D_USB2`, `USB_XHCI_PLATFORM`, `USB_CRG_UDC`,
`USB_CONFIGFS`):

- OTG port, device mode: `ssh user@172.16.42.1` works as on the vendor
  kernel, at 332 Mbit/s from the box and 254 Mbit/s to it. The driver is
  Amlogic's Corigine transfer core with a new probe, pullup and recovery
  path. Host mode on this port is not supported.
- Host port: the controller, PHY and 5 V supply come up, but no device has
  been plugged in yet. `mainline/usbtest.sh` prints its state.
- The PHY PLLs only lock with their crystal inputs enabled; those are SCMI
  clocks 3 and 7 (host), 9 and 6 (OTG).
- The device controller hangs when transfers are queued behind a zero length
  packet, so the driver sets `quirk_zlp_not_supp`. The vendor driver queues
  such packets; its transfers stall now and then too.
- `f_ncm` could leave the last packets of a transfer unsent for many seconds
  when all its requests were busy. That is a mainline bug, not specific to
  this controller; the branch fixes it.

HDMI (`DRM_MESON`, `DRM_MESON_S7D_HDMI`): 8-bit RGB up to 340 MHz TMDS (4K30).
No 4K60, audio, CEC or HDCP.

- Tested without a screen: a forced mode plus the transmitter's own pixel
  capture give the right colours and refresh rate at 480p, 720p, 1080p, 1200p
  and 4K30. The signal on the connector, EDID reads and hot plug are untested.
- The display registers hang the bus while the VPU clock is gated, and the
  vendor kernel leaves it gated across a kexec.
- The vendor kernel also leaves the display's register DMA armed; it then
  overwrites the OSD setup at every vsync until the driver stops it.
- `VIU_OSD_BLEND_DUMMY_ALPHA` scales the OSD on S7D: 0 gives a black screen.
- `mainline/hdmiforce.py 1 <command>` sets 1080p60 with colour bars and holds
  it while the command runs (`MODE=720p` and others). `hdmidump.py` dumps the
  registers and samples the bars; it needs `smcreg/` (debug module for the
  registers behind the secure monitor) and `vpuregs.txt`. `hdmiref.sh` makes
  the same dump on the vendor kernel.

Bluetooth (the RTL8733BS's UART half, on uart_A) works with `hci_h5` and
`btrtl`: it needs `CONFIG_BT_HCIUART_3WIRE`, `CONFIG_BT_HCIUART_RTL` and
`rtl_bt/rtl8733bs_{fw,config}.bin` from `firmware-x96-m200`. Scanning is
tested, pairing is not. `mainline/bttest.sh` checks it.

`mainline/ml_boot.sh` installs a build on a box running vendor Nura, boots it
with kexec and finds it on WiFi, so Ethernet is not needed.

WiFi (RTL8733BS, SDIO `024c:b733`) works with Realtek's out-of-tree driver:

- Driver: [AveyondFly/RTL8733BS_WiFi_linux_v5.14.1.1-46](https://github.com/AveyondFly/RTL8733BS_WiFi_linux_v5.14.1.1-46)
  at `5862f27` plus `mainline/rtl8733bs-linux-7.2.patch`. Build it with
  `make -C <kernel> M=$PWD ARCH=arm64 CROSS_COMPILE=... CONFIG_RTL8733BS=m
  KCFLAGS=-Wno-error modules`. It needs no firmware files.
- The kernel's modules must be installed: the SDIO power sequence waits for
  `reset-gpio`. It also needs the 32.768 kHz clock from PWM_E on GPIOX_16.
- Installed under `/usr/lib/modules/7.2.14/updates` (then `depmod 7.2.14`), it
  loads at boot by itself.
- `mainline/wifitest.sh` loads the driver and scans; `mainline/tput.sh`
  copies data both ways and compares checksums. Over SSH on 5 GHz:
  75 Mbit/s to the box, 51 Mbit/s from it, with the bus in SD high-speed
  mode (50 MHz, 4 bits). The vendor device tree also allows SDR50/SDR104.

Reboot (`systemctl reboot`, `sysrq-b`) and `/dev/watchdog` work with the
stock mainline drivers: PSCI resets the SoC with all CPUs online, also with
the eMMC under load, and the watchdog resets it when it is no longer fed.
Hangs seen during the early bring-up no longer reproduce.

U-Boot falls back to the other slot when a slot runs out of boot tries, and
Nura does not mark its slot as good. After restoring stock Android, flash
`boot`, `vendor_boot`, `init_boot` and `vbmeta` to **both** slots, or the box
ends up in an Android slot whose `super` was overwritten.

### Test loop without UART or flashing

The box runs vendor Nura from slot b; mainline is started from it with
kexec, so a hung mainline costs no power cycle:

- `linux-amlogic-s7d` r8 adds `keep_on_kexec` to the vendor watchdog
  driver: the watchdog keeps running into the new kernel. Mainline's own
  driver takes it over and feeds it until `watchdog.open_timeout` expires,
  since nothing in userspace opens it; then the SoC resets into vendor Nura.
  Keep the same working kernel on both slots so a fallback by U-Boot never
  lands on a test image.
- `mainline/ml_try.sh NAME [nodes]` copies the DTB with the given nodes
  disabled, kexecs `Image` with it and reports when vendor Nura is back.
  Disabling nodes bisects a hang.
- `mainline/ml_log.sh` prints what mainline logged. Mainline keeps its
  ramoops console in the vendor's ramoops dmesg zone (`0x7400000`, 192 KB),
  which survives a warm reset and which the vendor kernel only writes on
  panic. `memprobe/` is the out-of-tree module that reads it from the
  vendor kernel. The mainline journal also persists on the shared rootfs:
  `journalctl -b -1` on vendor Nura.
- `mainline/mini-init` replaces the init of a pmOS initramfs: it waits for
  the drivers, logs the block devices and an Ethernet test (DHCP, ARP) to
  the kernel log, then waits for the watchdog reset. For the full system
  use the plain pmOS vendor ramdisk: `debug-vb/diag_mainline.sh` brings
  `eth0` up in the initramfs, after which NetworkManager treats it as
  externally configured and never runs DHCP. Mainline gets another DHCP
  lease than vendor Nura (here `.31` instead of `.19`).

### Mainline findings

- **Every peripheral sits in a power domain** of the secure power
  controller: `PWRC_S7D_SSD_EMMC_C_ID` (eMMC), `PWRC_S7D_EMMC_B_ID` (SD),
  `PWRC_S7D_EMMC_A_ID` (SDIO), `PWRC_S7D_ETH_ID`. A node that does not claim
  its domain dies about 1 ms after the late initcalls: genpd's
  `sync_state()` powers off unclaimed domains, `pd_ignore_unused`
  notwithstanding. Register reads then raise a synchronous external abort.
- **The HIFI1 PLL must not be reprogrammed while it runs**: the meson PLL
  init sequence on it froze the whole SoC, watchdog included.
- **The eMMC controller is a "v8" one** (`amlogic,meson-v8-mmc` in the
  vendor tree). Mainline's AXG driver works with it in HS200; its registers
  from `0x40` up only respond while the source clock (`NAND_CLK_CTRL`
  bit 7) runs.
- **kexec needs no pinctrl or clock hand-over**: U-Boot and vendor Nura
  leave the clocks mainline needs running (`clk_ignore_unused` for now).

## Findings

- **No kernel start**: U-Boot's lmb (`CONFIG_LMB_MAX_REGIONS=9`) overflows
  on the `dmc_monitor`, `log` and `bl30log` carve-outs; pmaports patch 0003
  drops them. U-Boot also wants a generic ramdisk in `init_boot`.
- **OTG device mode and HDMI dead**: 6.12's `clk_disable_unused()` gates the
  SCMI PLL source clocks (`CLKCTRL_OSCIN_CTRL` bits 3/6/7/9 USB, 5 HDMI)
  before the drivers claim them. Patch 0003 lists them in the DT, as Mica's
  `s7d_s905x5m_m100.dts` does.
- **Blank TV**: `aml_media`/`aml_drm` are modules, so they must be in
  `modules-initfs`. The Amlogic fbdev is mmap-only: writing to `/dev/fb0`
  fails.
- **Ethernet**: the jack is on an external Maxio MAE0621A RGMII PHY, not
  the internal one. The stock v1.8.1.4 PHY driver flips the PHY clock mode
  when the PHY is not running; the vendor tree's v1.8.1.2 lacks it, so the
  analog side never starts and the MAC DMA reset times out. Patch 0004.
- **WiFi**: Realtek RTL8733BS on SDIO, out-of-tree `8733bs` driver built
  by `linux-amlogic-s7d`. It must power the module itself
  (`set_usb_wifi_power()`, `sdio_reinit()`): nothing else does.
- **Bluetooth**: the same module's BT is an H5 UART device on `uart_A`
  (ttyS1): ROM lmp_subver 0x8723, hci_rev 0xf, hci_ver 0xb, firmware
  project ID 19, values from the stock `libbt-vendor_rtl.so` patch table.
  Patch 0005 teaches `btrtl`/`hci_h5` about it.
- **Stock modules**: `vendor_dlkm` and friends are Amlogic EROFS with
  compressor 14, decoded by the SoC's AMFC block. Build
  `CONFIG_AMLOGIC_AMFC`/`CONFIG_AMLOGIC_EROFS` as modules, load them on the
  box and loop-mount the images.
