# Nura on the X96 M200 (S905A)

Tools used to port [Nura](https://nura.eco) (postmarketOS) to the X96 M200,
S905A revision: Amlogic S7D, family 0x47, BM221 reference board, 2 GB RAM.
Everything runs from Linux over a USB A-A cable on the OTG port; the
Windows-only Amlogic USB Burning Tool is not needed.

| Piece | Where |
|---|---|
| ADNL flasher (S7D burn flow, single partitions, env, slots) | `pyamlboot/` submodule, [M0Rf30/pyamlboot `s7d-adnl`](https://github.com/M0Rf30/pyamlboot/tree/s7d-adnl) |
| Kernel and device packages | [M0Rf30/pmaports `x96-m200`](https://gitlab.nura.eco/M0Rf30/pmaports/-/tree/x96-m200): `linux-amlogic-s7d`, `device-x96-m200` |
| Session, flash and debug scripts | `nura/` |
| Debug vendor_boot builder | `debug-vb/` |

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
- **Open**: Ethernet showed no link (`meson8b-dwmac` and the internal PHY
  probe); the cable was not verified.
