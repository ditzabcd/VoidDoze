#!/system/bin/sh
MODDIR=${0%/*}
. "$MODDIR/lib.sh"
[ "$(id -u)" = 0 ] || { printf '%s\n' 'Root access required.'; exit 1; }
case "${1:-apply}" in
  apply)
    [ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || {
      printf '%s\n' 'Module disabled or pending removal.'
      exit 1
    }
    apply_profile || { printf '%s\n' 'Profile could not be applied; settings backup preserved.'; exit 1; }
    show_status
    ;;
  components)
    [ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || {
      printf '%s\n' 'Module disabled or pending removal.'
      exit 1
    }
    . "$MODDIR/components.sh"
    disable_gms_components || { printf '%s\n' 'GMS component changes incomplete; backups preserved.'; exit 1; }
    printf '%s\n' 'GMS Device Admin receivers disabled for available users.'
    ;;
  gms)
    [ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || {
      printf '%s\n' 'Module disabled or pending removal.'
      exit 1
    }
    remove_gms_exemption || { printf '%s\n' 'GMS exemption could not be changed; backups preserved.'; exit 1; }
    show_status
    ;;
  status) show_status ;;
  restore) restore_profile ;;
  *) printf '%s\n' 'Usage: action.sh [apply|components|gms|status|restore]'; exit 1 ;;
esac
