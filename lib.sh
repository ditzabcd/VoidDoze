#!/system/bin/sh
# Shared functions. MODDIR must be set by the calling script.
STATE="$MODDIR/state"
GMS=com.google.android.gms

# Keep maintenance intervals, alarm margins, motion sensing and push exemptions
# at ROM defaults. Reduce only the waits before normal idle entry.
TUNING='light_after_inactive_to=30000,inactive_to=60000,idle_after_inactive_to=60000'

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

save_value() {
  printf '%s\n' "$2" > "$STATE/$1.tmp" &&
    mv -f "$STATE/$1.tmp" "$STATE/$1"
}

merge_constants() {
  # Preserve vendor/user keys unrelated to the three entry delays.
  printf '%s\n' "$1" | awk -v tuning="$TUNING" '
    BEGIN { FS=","; out="" }
    { for (i=1; i<=NF; i++) {
        entry=$i; key=entry; sub(/=.*/, "", key)
        gsub(/^[ \t]+|[ \t]+$/, "", key)
        if (entry != "" && entry != "null" &&
            key != "light_after_inactive_to" && key != "inactive_to" &&
            key != "idle_after_inactive_to") out=out entry ","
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

  # A user GMS exemption is deliberate; leave it alone. Remove only the full
  # system exemption, where the ROM supports a reversible sys-whitelist command.
  LIST=$(dumpsys deviceidle whitelist 2>/dev/null) || return 0
  if printf '%s\n' "$LIST" | grep -q '^user,com\.google\.android\.gms,'; then
    return 0
  fi
  if printf '%s\n' "$LIST" | grep -q '^system,com\.google\.android\.gms,'; then
    if dumpsys deviceidle help 2>/dev/null | grep -q 'sys-whitelist'; then
      save_value gms-system removed || return 1
      dumpsys deviceidle sys-whitelist -"$GMS" >/dev/null 2>&1
    fi
  fi
}

restore_profile() {
  [ -d "$STATE" ] || return 0
  RESULT=0
  if [ -f "$STATE/applied" ] && [ -f "$STATE/original" ]; then
    CURRENT=$(read_constants) || return 1
    [ -n "$CURRENT" ] || return 1
    if [ "$CURRENT" = "$(cat "$STATE/applied")" ]; then
      ORIGINAL=$(cat "$STATE/original") || return 1
      write_constants "$ORIGINAL" || return 1
      [ "$(read_constants)" = "$ORIGINAL" ] || return 1
      rm -f "$STATE/original" "$STATE/applied"
      printf '%s\n' 'Original idle settings restored.'
    elif [ "$CURRENT" = "$(cat "$STATE/original")" ]; then
      rm -f "$STATE/original" "$STATE/applied"
    else
      printf '%s\n' 'Idle settings changed externally; left untouched. Backup kept in state/original.'
      RESULT=1
    fi
  fi
  if [ -f "$STATE/gms-system" ]; then
    if dumpsys deviceidle sys-whitelist +"$GMS" >/dev/null 2>&1; then
      rm -f "$STATE/gms-system"
      printf '%s\n' 'GMS system exemption restored.'
    else
      RESULT=1
    fi
  fi
  return "$RESULT"
}

show_status() {
  printf '%s\n' 'VoidDoze 1.0.1 | ditzz | manual Action only'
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
  printf '%s\n' 'GMS exemptions (system-excidle alone does not exempt deep Doze):'
  LIST=$(dumpsys deviceidle whitelist 2>/dev/null) || return 1
  printf '%s\n' "$LIST" | grep ',com\.google\.android\.gms,' ||
    printf '%s\n' 'No permanent GMS exemption listed.'
  printf '%s\n' 'Device idle state:'
  dumpsys deviceidle 2>/dev/null | grep -E 'm(State|LightState|ScreenOn|Charging|ForceIdle|DeepEnabled|LightEnabled)='
}
