#!/system/bin/sh
# Shared functions. MODDIR must be set by the calling script.
STATE="$MODDIR/state"
GMS=com.google.android.gms

# Enter light/deep idle rapidly, extend idle intervals, and cap light-idle
# maintenance budgets. These are global Android settings, not GMS-only timers.
TUNING='light_after_inactive_to=10000,light_pre_idle_to=10000,light_idle_to_initial_flex=10000,light_idle_to=900000,light_idle_factor=2,light_max_idle_to=21600000,light_idle_maintenance_min_budget=10000,light_idle_maintenance_max_budget=30000,inactive_to=30000,idle_after_inactive_to=30000,idle_to=3600000,max_idle_to=21600000,idle_factor=3'

read_constants() {
  settings get global device_idle_constants 2>/dev/null
}

write_constants() {
  if [ "$1" = null ]; then
    settings delete global device_idle_constants >/dev/null 2>&1
  else
    settings put global device_idle_constants "$1" >/dev/null 2>&1
  fi
}

read_device_config() {
  CONFIG_LIST=$(device_config list device_idle 2>/dev/null) || return 1
  CONFIG_LINE=$(printf '%s\n' "$CONFIG_LIST" | grep -m 1 "^$1=")
  case "$CONFIG_LINE" in
    "$1="*) printf '%s\n' "${CONFIG_LINE#*=}" ;;
    *) printf '%s\n' '__VOIDDOZE_ABSENT__' ;;
  esac
}

apply_device_config() {
  command -v device_config >/dev/null 2>&1 || {
    printf '%s\n' 'device_config unavailable; using the Settings.Global profile.'
    return 0
  }
  umask 077
  mkdir -p "$STATE" || return 1
  for ENTRY in $(printf '%s\n' "$TUNING" | tr ',' ' '); do
    KEY=${ENTRY%%=*}; VALUE=${ENTRY#*=}
    CURRENT=$(read_device_config "$KEY") || return 1
    ORIGINAL_FILE="$STATE/device-config-original-$KEY"
    APPLIED_FILE="$STATE/device-config-applied-$KEY"
    if [ ! -f "$ORIGINAL_FILE" ]; then
      save_value "device-config-original-$KEY" "$CURRENT" || return 1
    elif [ -f "$APPLIED_FILE" ] && [ "$CURRENT" != "$(cat "$APPLIED_FILE")" ] &&
         [ "$CURRENT" != "$(cat "$ORIGINAL_FILE")" ]; then
      printf '%s\n' "DeviceConfig $KEY changed externally; profile not reapplied."
      return 1
    fi
    save_value "device-config-applied-$KEY" "$VALUE" || return 1
    if [ "$CURRENT" != "$VALUE" ]; then
      device_config put device_idle "$KEY" "$VALUE" >/dev/null 2>&1 || return 1
    fi
    [ "$(read_device_config "$KEY")" = "$VALUE" ] || return 1
  done
  printf '%s\n' 'Android DeviceConfig profile applied.'
}

restore_device_config() {
  if ! command -v device_config >/dev/null 2>&1; then
    for ENTRY in $(printf '%s\n' "$TUNING" | tr ',' ' '); do
      KEY=${ENTRY%%=*}
      if [ -f "$STATE/device-config-original-$KEY" ]; then
        printf '%s\n' 'device_config unavailable; DeviceConfig snapshots were retained.'
        return 1
      fi
    done
    return 0
  fi
  DEVICE_CONFIG_RESULT=0
  for ENTRY in $(printf '%s\n' "$TUNING" | tr ',' ' '); do
    KEY=${ENTRY%%=*}
    ORIGINAL_FILE="$STATE/device-config-original-$KEY"
    APPLIED_FILE="$STATE/device-config-applied-$KEY"
    [ -f "$ORIGINAL_FILE" ] && [ -f "$APPLIED_FILE" ] || continue
    CURRENT=$(read_device_config "$KEY") || { DEVICE_CONFIG_RESULT=1; continue; }
    ORIGINAL=$(cat "$ORIGINAL_FILE") || { DEVICE_CONFIG_RESULT=1; continue; }
    APPLIED=$(cat "$APPLIED_FILE") || { DEVICE_CONFIG_RESULT=1; continue; }
    if [ "$CURRENT" = "$APPLIED" ]; then
      if [ "$ORIGINAL" = '__VOIDDOZE_ABSENT__' ]; then
        device_config delete device_idle "$KEY" >/dev/null 2>&1 || { DEVICE_CONFIG_RESULT=1; continue; }
      else
        device_config put device_idle "$KEY" "$ORIGINAL" >/dev/null 2>&1 || { DEVICE_CONFIG_RESULT=1; continue; }
      fi
      [ "$(read_device_config "$KEY")" = "$ORIGINAL" ] || { DEVICE_CONFIG_RESULT=1; continue; }
      rm -f "$ORIGINAL_FILE" "$APPLIED_FILE"
    elif [ "$CURRENT" = "$ORIGINAL" ]; then
      rm -f "$ORIGINAL_FILE" "$APPLIED_FILE"
    else
      printf '%s\n' "DeviceConfig $KEY changed externally; left untouched."
      DEVICE_CONFIG_RESULT=1
    fi
  done
  return "$DEVICE_CONFIG_RESULT"
}

save_value() {
  printf '%s\n' "$2" > "$STATE/$1.tmp" &&
    mv -f "$STATE/$1.tmp" "$STATE/$1"
}

remove_gms_exemption() {
  umask 077
  LIST=$(dumpsys deviceidle whitelist 2>/dev/null) || return 1
  mkdir -p "$STATE" || return 1
  if printf '%s\n' "$LIST" | grep -q '^user,com\.google\.android\.gms,'; then
    [ -f "$STATE/gms-user" ] || save_value gms-user removed || return 1
    dumpsys deviceidle whitelist -"$GMS" >/dev/null 2>&1 || return 1
  fi
  if printf '%s\n' "$LIST" | grep -q '^system,com\.google\.android\.gms,'; then
    if ! dumpsys deviceidle help 2>/dev/null | grep -q 'sys-whitelist'; then
      printf '%s\n' 'This ROM lacks sys-whitelist; full GMS system exemption remains.'
      return 1
    fi
    [ -f "$STATE/gms-system" ] || save_value gms-system removed || return 1
    dumpsys deviceidle sys-whitelist -"$GMS" >/dev/null 2>&1 || return 1
  fi
  LIST=$(dumpsys deviceidle whitelist 2>/dev/null) || return 1
  if printf '%s\n' "$LIST" | grep -qE '^(system|user),com\.google\.android\.gms,'; then
    printf '%s\n' 'ROM still reports a full GMS Doze exemption.'
    return 1
  fi
  printf '%s\n' 'Removed full GMS system/user Doze exemptions.'
}

merge_constants() {
  # Preserve vendor/user keys unrelated to the three entry delays.
  printf '%s\n' "$1" | awk -v tuning="$TUNING" '
    BEGIN { FS=","; out="" }
    { for (i=1; i<=NF; i++) {
        entry=$i; key=entry; sub(/=.*/, "", key)
        gsub(/^[ \t]+|[ \t]+$/, "", key)
        if (entry != "" && entry != "null" &&
            key != "light_after_inactive_to" && key != "light_pre_idle_to" &&
            key != "light_idle_to_initial_flex" && key != "light_idle_to" && key != "light_idle_factor" &&
            key != "light_max_idle_to" &&
            key != "light_idle_maintenance_min_budget" &&
            key != "light_idle_maintenance_max_budget" && key != "inactive_to" &&
            key != "idle_after_inactive_to" && key != "idle_to" &&
            key != "max_idle_to" && key != "idle_factor") out=out entry ","
      }
    }
    END { print out tuning }'
}

apply_profile() {
  umask 077
  mkdir -p "$STATE" || return 1
  CURRENT=$(read_constants) || return 1
  [ -n "$CURRENT" ] || return 1

  if [ ! -f "$STATE/original" ]; then
    save_value original "$CURRENT" || return 1
  elif [ -f "$STATE/applied" ] && [ "$CURRENT" != "$(cat "$STATE/applied")" ] &&
       [ "$CURRENT" != "$(cat "$STATE/original")" ]; then
    # Respect an edit made after this module ran. Do not fight other tuners.
    printf '%s\n' 'Idle settings changed externally; profile not reapplied.'
    return 1
  fi

  TARGET=$(merge_constants "$CURRENT") || return 1
  # Journal before modifying Settings so an interrupted write is recoverable.
  save_value applied "$TARGET" || return 1
  if [ "$CURRENT" != "$TARGET" ]; then
    write_constants "$TARGET" || return 1
  fi
  [ "$(read_constants)" = "$TARGET" ] || return 1

  apply_device_config || return 1

  remove_gms_exemption || return 1
  . "$MODDIR/components.sh"
  disable_gms_components || return 1
}

restore_profile() {
  [ -d "$STATE" ] || return 0
  RESULT=0
  if [ -f "$STATE/applied" ] && [ -f "$STATE/original" ]; then
    CURRENT=$(read_constants) || CURRENT=
    if [ -z "$CURRENT" ]; then
      RESULT=1
    elif [ "$CURRENT" = "$(cat "$STATE/applied")" ]; then
      ORIGINAL=$(cat "$STATE/original") || return 1
      if write_constants "$ORIGINAL" && [ "$(read_constants)" = "$ORIGINAL" ]; then
        rm -f "$STATE/original" "$STATE/applied"
        printf '%s\n' 'Original idle settings restored.'
      else
        RESULT=1
      fi
    elif [ "$CURRENT" = "$(cat "$STATE/original")" ]; then
      rm -f "$STATE/original" "$STATE/applied"
    else
      printf '%s\n' 'Idle settings changed externally; left untouched. Backup kept in state/original.'
      RESULT=1
    fi
  fi
  restore_device_config || RESULT=1
  LIST=$(dumpsys deviceidle whitelist 2>/dev/null) || LIST=
  if [ -f "$STATE/gms-user" ]; then
    if printf '%s\n' "$LIST" | grep -q '^user,com\.google\.android\.gms,' ||
       { dumpsys deviceidle whitelist +"$GMS" >/dev/null 2>&1 &&
         dumpsys deviceidle whitelist 2>/dev/null | grep -q '^user,com\.google\.android\.gms,'; }; then
      rm -f "$STATE/gms-user"
      printf '%s\n' 'GMS user Doze exemption restored.'
    else RESULT=1; fi
  fi
  if [ -f "$STATE/gms-system" ]; then
    if printf '%s\n' "$LIST" | grep -q '^system,com\.google\.android\.gms,' ||
       { dumpsys deviceidle sys-whitelist +"$GMS" >/dev/null 2>&1 &&
         dumpsys deviceidle whitelist 2>/dev/null | grep -q '^system,com\.google\.android\.gms,'; }; then
      rm -f "$STATE/gms-system"
      printf '%s\n' 'GMS system Doze exemption restored.'
    else RESULT=1; fi
  fi
  . "$MODDIR/components.sh"
  restore_gms_components || RESULT=1
  return "$RESULT"
}

show_status() {
  printf '%s\n' 'VoidDoze 1.1.0 | ditzz | XML overlay + manual Action'
  CURRENT=$(read_constants) || return 1
  [ -n "$CURRENT" ] || return 1
  if [ -f "$STATE/applied" ]; then
    if [ "$CURRENT" = "$(cat "$STATE/applied")" ]; then
      printf '%s\n' 'Profile: applied'
    else
      printf '%s\n' 'Profile: changed externally'
    fi
  else
    printf '%s\n' 'Profile: not applied / restored'
  fi
  if command -v device_config >/dev/null 2>&1; then
    CONFIG_OK=1
    for ENTRY in $(printf '%s\n' "$TUNING" | tr ',' ' '); do
      KEY=${ENTRY%%=*}; VALUE=${ENTRY#*=}
      CONFIG_CURRENT=$(read_device_config "$KEY") || { CONFIG_OK=0; break; }
      [ "$CONFIG_CURRENT" = "$VALUE" ] || CONFIG_OK=0
    done
    if [ "$CONFIG_OK" -eq 1 ]; then
      printf '%s\n' 'DeviceConfig profile: applied'
    else
      printf '%s\n' 'DeviceConfig profile: unavailable or changed externally'
    fi
  else
    printf '%s\n' 'DeviceConfig profile: command unavailable; Settings.Global only'
  fi
  LIST=$(dumpsys deviceidle whitelist 2>/dev/null) || return 1
  HAS_SYSTEM=0
  HAS_USER=0
  printf '%s\n' "$LIST" | grep -q '^system,com\.google\.android\.gms,' && HAS_SYSTEM=1
  printf '%s\n' "$LIST" | grep -q '^user,com\.google\.android\.gms,' && HAS_USER=1
  if [ "$HAS_SYSTEM" -eq 1 ] && [ "$HAS_USER" -eq 1 ]; then
    printf '%s\n' 'GMS Doze: full system and user exemptions present; GMS remains exempt.'
  elif [ "$HAS_SYSTEM" -eq 1 ]; then
    printf '%s\n' 'GMS Doze: full system exemption STILL PRESENT; Android may exempt GMS.'
  elif [ "$HAS_USER" -eq 1 ]; then
    printf '%s\n' 'GMS Doze: user exemption retained; remove it manually to let GMS enter Doze.'
  else
    printf '%s\n' 'GMS Doze: no full system/user exemption listed; eligible for normal Doze.'
  fi
  if printf '%s\n' "$LIST" | grep -q '^system-excidle,com\.google\.android\.gms,'; then
    printf '%s\n' 'GMS also has a system battery-saver-only exemption (not a full Doze exemption).'
  fi
  printf '%s\n' 'Device idle state:'
  dumpsys deviceidle 2>/dev/null | grep -E 'm(State|LightState|ScreenOn|Charging|ForceIdle|DeepEnabled|LightEnabled)='
}
