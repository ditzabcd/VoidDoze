#!/system/bin/sh

ui_print "- VoidDoze 1.1.0 by ditzz"
[ "${BOOTMODE:-false}" = true ] || abort "Install from a root manager on booted Android."
[ "${API:-0}" -ge 23 ] || abort "Android 6.0 (API 23) or newer is required."

# Preserve the first pre-install snapshot across upgrades. Never source state.
OLD=/data/adb/modules/VoidDoze
if [ "$OLD" != "$MODPATH" ] && [ -d "$OLD/state" ]; then
  mkdir -p "$MODPATH/state" || abort "Cannot prepare the settings backup."
  cp -R "$OLD/state/." "$MODPATH/state/" || abort "Cannot preserve the settings backup."
fi

# Build device-specific static overlays during this manual installation.
XML_ROOT=${XML_ROOT:-/}
. "$MODPATH/xml.sh"
prepare_xml_overlay || abort "Cannot prepare GMS XML overlays; installation aborted."
rm -f "$MODPATH/skip_mount"
set_perm_recursive "$MODPATH" 0 0 0755 0644
for SCRIPT in uninstall.sh action.sh; do
  set_perm "$MODPATH/$SCRIPT" 0 0 0755
done
if [ -d "$MODPATH/state" ]; then
  set_perm_recursive "$MODPATH/state" 0 0 0700 0600
fi
ui_print "- Static XML mount + manual Action. No module boot scripts or daemon."
ui_print "- KernelSU needs system mounting support/metamodule for the XML patch."
ui_print "- Action disables GMS admin receivers; Find My Device/work profiles may be affected."
ui_print "- Stock charging and thermal protections are preserved."
ui_print "- Remove the old YinDoze/GMS Doze module before rebooting."
ui_print "- Reboot to finish installation, then press Action to apply/check."
