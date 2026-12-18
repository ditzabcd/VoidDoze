#!/system/bin/sh

# One-shot, silent boot apply. No daemon, no polling, no logging, no state.
MODDIR=${0%/*}
TARGET_PACKAGES="com.google.android.gms com.google.android.gsf com.android.vending"
PROFILE="light_after_inactive_to=10000,inactive_to=20000,idle_after_inactive_to=0,flex_time_short=1000"

[ -f "$MODDIR/disable" ] && exit 0
[ -f "$MODDIR/remove" ] && exit 0
command -v settings >/dev/null 2>&1 || exit 0

# Keep unrelated constants. XOS 16 has an idle-pending delay and a 60-second
# light alarm flex; shorten these without forcing idle or sensors.
if CURRENT=$(settings get global device_idle_constants 2>/dev/null) &&
   [ -n "$CURRENT" ] && command -v awk >/dev/null 2>&1; then
  MERGED=$(printf '%s\n' "$CURRENT" | awk -F, -v profile="$PROFILE" '
    {
      output = ""
      for (i = 1; i <= NF; i++) {
        entry = $i
        if (entry == "" || entry == "null") continue
        key = entry
        sub(/=.*/, "", key)
        gsub(/^[ \t]+|[ \t]+$/, "", key)
        if (key == "light_after_inactive_to" || key == "inactive_to" ||
            key == "idle_after_inactive_to" || key == "flex_time_short") continue
        output = output entry ","
      }
      print output profile
    }')
  if [ -n "$MERGED" ] && [ "$MERGED" != "$CURRENT" ]; then
    settings put global device_idle_constants "$MERGED" >/dev/null 2>&1
  fi
fi

# Only the user allowlist is removable at runtime; ROM system entries are
# removed by the XML overlay after reboot.
if command -v cmd >/dev/null 2>&1; then
  for PKG in $TARGET_PACKAGES; do
    cmd deviceidle whitelist "-$PKG" >/dev/null 2>&1
  done
elif command -v dumpsys >/dev/null 2>&1; then
  for PKG in $TARGET_PACKAGES; do
    dumpsys deviceidle whitelist "-$PKG" >/dev/null 2>&1
  done
fi

exit 0
