// SPDX-License-Identifier: GPL-2.0
/*
 * memprobe: map a physical RAM range (a reserved, no-map region) and
 *  - write=1: fill it with a pattern (to test survival across reset)
 *  - always: report how much of the pattern survived, and expose the raw
 *    bytes as /sys/kernel/debug/memprobe/<phys> (read-only blob)
 * insmod memprobe.ko phys=0x4f00000 size=0x100000 [write=1]
 */
#include <linux/debugfs.h>
#include <linux/io.h>
#include <linux/module.h>

static unsigned long phys;
static unsigned long size = 0x10000;
static bool write;
module_param(phys, ulong, 0444);
module_param(size, ulong, 0444);
module_param(write, bool, 0444);

static void *base;
static struct dentry *dir;
static struct debugfs_blob_wrapper blob;

#define PATTERN(i) (0x5a5a0000u ^ (u32)(i))

static int __init memprobe_init(void)
{
	char name[24];
	u32 *p;
	size_t i, n, ok = 0;

	if (!phys || !size)
		return -EINVAL;
	base = memremap(phys, size, MEMREMAP_WB);
	if (!base)
		return -ENOMEM;
	p = base;
	n = size / 4;
	if (write) {
		for (i = 0; i < n; i++)
			p[i] = PATTERN(i);
		pr_info("memprobe: wrote pattern at %#lx+%#lx\n", phys, size);
	}
	for (i = 0; i < n; i++)
		ok += p[i] == PATTERN(i);
	pr_info("memprobe: %#lx+%#lx: %zu/%zu words hold the pattern\n",
		phys, size, ok, n);

	blob.data = base;
	blob.size = size;
	snprintf(name, sizeof(name), "%lx", phys);
	dir = debugfs_create_dir("memprobe", NULL);
	debugfs_create_blob(name, 0400, dir, &blob);
	return 0;
}

static void __exit memprobe_exit(void)
{
	debugfs_remove_recursive(dir);
	memunmap(base);
}

module_init(memprobe_init);
module_exit(memprobe_exit);
MODULE_LICENSE("GPL");
