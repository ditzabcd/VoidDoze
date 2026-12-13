#!/system/bin/sh
MODDIR=${0%/*}
. "$MODDIR/lib.sh"

# Bounded boot wait only. Nothing stays resident after the profile is applied.
WAIT=0
while [ "$(getprop sys.boot_completed)" != 1 ]; do
  [ "$WAIT" -lt 120 ] || exit 0
  [ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || exit 0
  sleep 2
  WAIT=$((WAIT + 1))
done
[ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || exit 0
apply_profile >/dev/null 2>&1
