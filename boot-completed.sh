#!/system/bin/sh

MODDIR=${0%/*}
[ -f "$MODDIR/auto_off" ] && exit 0
sh "$MODDIR/action.sh" boot >/dev/null 2>&1
exit 0
