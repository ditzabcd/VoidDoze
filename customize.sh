#!/system/bin/sh

ui_print '- VoidDoze 1.3.0'
[ "${BOOTMODE:-false}" = true ] || abort 'Install from a root manager on booted Android.'
[ "${API:-0}" -ge 23 ] || abort 'Android 6.0 (API 23) or newer is required.'

ROOT=${ROOT:-}
METAMODULE_MARKER=${METAMODULE_MARKER:-/data/adb/metamodule}
MODULES_ROOT=${MODULES_ROOT:-/data/adb/modules}
SYSCONFIG_DIRS="system/etc/sysconfig system_ext/etc/sysconfig product/etc/sysconfig vendor/etc/sysconfig odm/etc/sysconfig system/etc/permissions system_ext/etc/permissions product/etc/permissions vendor/etc/permissions odm/etc/permissions"
XML_PATTERNS='allow-in-power-save package="com.google.android.gms"
allow-in-data-usage-save package="com.google.android.gms"
allow-unthrottled-location package="com.google.android.gms"
allow-ignore-location-settings package="com.google.android.gms"
allow-in-power-save-except-idle package="com.android.vending"
allow-in-idle-user-app package="com.android.vending"'

# KernelSU permits one active metamodule. meta-overlayfs uses a marker file,
# VoidZMount and other metamodules declare "metamodule=true" in module.prop.
# Check both without assuming a mount or a marker path.
metamodule_present() {
  [ -e "$METAMODULE_MARKER" ] && return 0
  for PROP in "$MODULES_ROOT"/*/module.prop; do
    [ -f "$PROP" ] || continue
    MOD_DIR=${PROP%/module.prop}
    if [ -f "$MOD_DIR/disable" ] || [ -f "$MOD_DIR/remove" ]; then
      continue
    fi
    grep -Fxq 'metamodule=true' "$PROP" && return 0
  done
  grep -q '^voidzmount ' /proc/modules 2>/dev/null && return 0
  return 1
}

# KernelSU with meta-overlayfs consumes partition directories at the module
# root (product/, system_ext/, ...). Magisk consumes system/product/ instead.
KSU_MODE=0
if [ "${KSU:-}" = true ] || [ "${KSU_NEXT:-}" = true ] || [ -n "${KSU_VER_CODE:-}" ]; then
  KSU_MODE=1
fi

# The XML overlay only mounts when KernelSU has an active metamodule.
if [ "$KSU_MODE" -eq 1 ] && ! metamodule_present; then
  abort 'XML overlay needs an active KernelSU metamodule (meta-overlayfs or VoidZMount). Install it, reboot, then install VoidDoze again.'
fi

OLD=${OLD_MODULE:-/data/adb/modules/VoidDoze}
RECOVERY_ROOT=/data/adb
if [ "$OLD" != "$MODPATH" ] && [ -f "$OLD/module.prop" ] &&
   grep -Fxq 'id=VoidDoze' "$OLD/module.prop"; then
  OLD_CODE=$(sed -n 's/^versionCode=//p' "$OLD/module.prop")
  case "$OLD_CODE" in
    ''|*[!0-9]*) abort 'Cannot identify the installed VoidDoze version; refusing an unsafe upgrade.' ;;
    *) ;;
  esac
  if [ "$OLD_CODE" -lt 120 ] && [ -x "$OLD/action.sh" ]; then
    ui_print '- Restoring legacy VoidDoze runtime changes before upgrade.'
    sh "$OLD/action.sh" restore || abort 'Legacy restore failed or found a conflict. Resolve it before upgrading.'
  elif [ "$OLD_CODE" -lt 120 ]; then
    abort 'Legacy Action is missing; refusing to discard a possible settings snapshot.'
  elif [ "$OLD_CODE" -ge 120 ] && [ -d "$OLD/state" ]; then
    mkdir -p "$MODPATH/state" || abort 'Cannot preserve the current restore snapshot.'
    cp -R "$OLD/state/." "$MODPATH/state/" || abort 'Cannot preserve the current restore snapshot.'
  fi
fi

# A conflicting uninstall preserves its journal outside the module directory.
# Import one pending journal without replacing any current-version snapshot.
PENDING_FOUND=
for PENDING in "$RECOVERY_ROOT"/VoidDoze-restore*; do
  [ -d "$PENDING" ] || continue
  [ -z "$PENDING_FOUND" ] || abort 'Multiple pending restore snapshots exist; resolve them before installing.'
  PENDING_FOUND=$PENDING
done
if [ -n "$PENDING_FOUND" ]; then
  [ -f "$PENDING_FOUND/original" ] || abort 'Pending restore snapshot is incomplete; it was preserved.'
  mkdir -p "$MODPATH/state" || abort 'Cannot import the pending restore snapshot.'
  for NAME in original applied whitelist; do
    if [ -f "$PENDING_FOUND/$NAME" ]; then
      if [ -f "$MODPATH/state/$NAME" ]; then
        cmp -s "$MODPATH/state/$NAME" "$PENDING_FOUND/$NAME" ||
          abort 'Pending and installed restore snapshots differ; both were preserved.'
      else
        cp -p "$PENDING_FOUND/$NAME" "$MODPATH/state/$NAME" ||
          abort 'Cannot import the pending restore snapshot.'
      fi
    elif [ -e "$MODPATH/state/$NAME" ]; then
      abort 'Pending and installed restore snapshots differ; both were preserved.'
    fi
  done
  ui_print '- Preserved an unresolved restore snapshot; use Action to retry restore.'
fi

# meta-overlayfs only moves content into its ext4 image when the module has a
# system/ directory. Keep it even when only /product XML matches.
if [ "$KSU_MODE" -eq 1 ]; then
  mkdir -p "$MODPATH/system" || abort 'Cannot prepare the module overlay directory.'
fi

# Copy every sysconfig or permissions XML that grants GMS/vending power, data,
# location, or idle exemptions into the correct module overlay and drop only
# those exemption lines. The originals are never modified; disabling or
# removing the module removes the overlay.
PATCHED=0
for DIR in $SYSCONFIG_DIRS; do
  SRC_DIR="$ROOT/$DIR"
  [ -d "$SRC_DIR" ] || SRC_DIR="/$DIR"
  [ -d "$SRC_DIR" ] || continue
  for SRC in "$SRC_DIR"/*.xml; do
    [ -f "$SRC" ] || continue
    MATCH=0
    while IFS= read -r PATTERN; do
      [ -n "$PATTERN" ] || continue
      if grep -Fq "$PATTERN" "$SRC"; then
        MATCH=1
        break
      fi
    done <<EOF
$XML_PATTERNS
EOF
    # During an in-place upgrade the active metamodule may already expose the
    # patched file at SRC, so its exemption lines are gone. If the previous
    # module has an overlay at this path, keep copying the visible file (and
    # filter again) instead of dropping the patch on reinstall.
    REL="/$DIR/${SRC##*/}"
    if [ "$MATCH" -eq 0 ] && [ "$OLD" != "$MODPATH" ]; then
      for OLD_SRC in "$OLD$REL" "$OLD/system$REL"; do
        if [ -f "$OLD_SRC" ]; then
          MATCH=2
          break
        fi
      done
    fi
    [ "$MATCH" -eq 0 ] && continue
    # /system files live at the same relative path in both layouts because a
    # module's system/ directory is the /system overlay. Other partitions get a
    # system/ prefix only for Magisk; meta-overlayfs reads them at the root.
    case "$DIR" in
      system/*) DEST="$MODPATH/$DIR/${SRC##*/}" ;;
      *)
        if [ "$KSU_MODE" -eq 1 ]; then
          DEST="$MODPATH/$DIR/${SRC##*/}"
        else
          DEST="$MODPATH/system/$DIR/${SRC##*/}"
        fi
        ;;
    esac
    mkdir -p "${DEST%/*}" || abort 'Cannot create the XML overlay directory.'
    cp -f "$SRC" "$DEST" || abort 'Cannot copy an XML file into the overlay.'
    grep -Fv \
      -e 'allow-in-power-save package="com.google.android.gms"' \
      -e 'allow-in-data-usage-save package="com.google.android.gms"' \
      -e 'allow-unthrottled-location package="com.google.android.gms"' \
      -e 'allow-ignore-location-settings package="com.google.android.gms"' \
      -e 'allow-in-power-save-except-idle package="com.android.vending"' \
      -e 'allow-in-idle-user-app package="com.android.vending"' \
      "$SRC" > "$DEST.tmp" || abort 'Cannot rewrite the XML overlay file.'
    [ -s "$DEST.tmp" ] || abort 'Rewritten XML overlay became empty; aborting.'
    mv -f "$DEST.tmp" "$DEST" || abort 'Cannot finalize the XML overlay file.'
    PATCHED=$((PATCHED + 1))
    ui_print "  Patched XML: /$DIR/${SRC##*/}"
  done
done
if [ "$PATCHED" -eq 0 ]; then
  ui_print '- No matching GMS/vending sysconfig or permissions entries found; XML overlay skipped.'
elif [ "$KSU_MODE" -eq 1 ]; then
  ui_print '- XML overlays placed at partition roots for active metamodules (active after reboot).'
else
  ui_print '- XML overlays placed under system/ for Magisk (active after reboot).'
fi

set_perm_recursive "$MODPATH" 0 0 0755 0644
set_perm "$MODPATH/action.sh" 0 0 0755
set_perm "$MODPATH/uninstall.sh" 0 0 0755
set_perm "$MODPATH/boot-completed.sh" 0 0 0755
if [ -d "$MODPATH/state" ]; then
  set_perm_recursive "$MODPATH/state" 0 0 0700 0600
fi
ui_print '- Auto-applies once at boot through boot-completed.sh; no daemon or polling loop.'
ui_print '- Tap Action to verify, re-apply, or restore runtime changes.'
