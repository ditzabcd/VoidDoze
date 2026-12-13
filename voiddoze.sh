#!/system/bin/sh
MODDIR=${0%/*}
[ "$(id -u)" = 0 ] || { printf '%s\n' 'Run with root access.'; exit 1; }
. "$MODDIR/lib.sh"
case "${1:-status}" in
  status) show_status ;;
  restore) restore_profile ;;
  *) printf '%s\n' 'Usage: voiddoze.sh [status|restore]'; exit 1 ;;
esac
