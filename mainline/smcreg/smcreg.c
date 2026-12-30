// SPDX-License-Identifier: GPL-2.0
// Debug only: secure register access. "addr width" reads, "addr width val" writes.
#include <linux/arm-smccc.h>
#include <linux/debugfs.h>
#include <linux/module.h>
#include <linux/uaccess.h>
static unsigned long last; static struct dentry *d;
static ssize_t w(struct file *f, const char __user *u, size_t n, loff_t *p)
{
	char b[64] = {}; unsigned int a, wd, v; struct arm_smccc_res r; int c;
	if (n >= sizeof(b) || copy_from_user(b, u, n)) return -EINVAL;
	c = sscanf(b, "%x %u %x", &a, &wd, &v);
	if (c < 2) return -EINVAL;
	if (c == 3) arm_smccc_smc(0x82000019, a, v, wd, 0, 0, 0, 0, &r);
	else { arm_smccc_smc(0x82000018, a, wd, 0, 0, 0, 0, 0, &r); last = wd == 8 ? r.a0 & 0xff : r.a0 & 0xffffffff; }
	return n;
}
static ssize_t rd(struct file *f, char __user *u, size_t n, loff_t *p)
{ char b[24]; int l = scnprintf(b, sizeof(b), "0x%lx\n", last); return simple_read_from_buffer(u, n, p, b, l); }
static const struct file_operations fo = { .owner = THIS_MODULE, .read = rd, .write = w };
static int __init i(void) { d = debugfs_create_file("smcreg", 0600, NULL, NULL, &fo); return 0; }
static void __exit x(void) { debugfs_remove(d); }
module_init(i); module_exit(x); MODULE_LICENSE("GPL");
