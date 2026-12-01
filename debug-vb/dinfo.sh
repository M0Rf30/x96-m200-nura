# x96 debug: a single ACM-only gadget, never rebound. The crg UDC breaks on
# rebind and the PC has no cdc_ncm: the shell runs on ttyGS0 (see the hook).
deviceinfo_usb_network_function="acm.usb0"
start_unudhcpd() { :; }
setup_usb_storage_configfs() { :; }
setup_usb_acm_configfs() { :; }
debug_shell() { echo "x96: shell on ttyGS0"; }
