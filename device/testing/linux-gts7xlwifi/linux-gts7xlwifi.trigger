#!/bin/sh
# Runs after a kernel package install/upgrade. The writer is a dry run unless
# /etc/gts7xlwifi/write-boot.conf contains WRITE_BOOT=yes.
[ -f /in-pmbootstrap ] && exit 0
[ -x /usr/libexec/gts7xlwifi-write-boot ] || {
	echo "gts7xlwifi-boot trigger: /usr/libexec/gts7xlwifi-write-boot missing" >&2
	exit 1
}
exec /usr/libexec/gts7xlwifi-write-boot
