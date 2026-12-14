#!/system/bin/sh

MODDIR=${MODDIR:-${0%/*}}
STATE="$MODDIR/state"
RECOVERY_ROOT=/data/adb
PROFILE_KEY=light_after_inactive_to
PROFILE_VALUE=10000
AUTO_OFF="$MODDIR/auto_off"
TARGET_PACKAGES="com.google.android.gms com.google.android.gsf com.android.vending"

save_value() {
  printf '%s\n' "$2" > "$STATE/$1.tmp" && mv -f "$STATE/$1.tmp" "$STATE/$1"
}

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

profile_value() {
  printf '%s\n' "$1" | awk -F, -v wanted="$PROFILE_KEY" '
    {
      for (i=1; i<=NF; i++) {
        entry=$i; key=entry; sub(/=.*/, "", key)
        gsub(/^[ \t]+|[ \t]+$/, "", key)
        if (key==wanted && index(entry, "=")>0) {
          sub(/^[^=]*=/, "", entry); value=entry; found=1
        }
      }
    }
    END { if (found) print value; else print "__VOIDDOZE_ABSENT__" }'
}

merge_profile() {
  printf '%s\n' "$1" | awk -F, -v wanted="$PROFILE_KEY" -v target="$PROFILE_KEY=$PROFILE_VALUE" '
    {
      for (i=1; i<=NF; i++) {
        entry=$i; key=entry; sub(/=.*/, "", key)
        gsub(/^[ \t]+|[ \t]+$/, "", key)
        if (entry!="" && entry!="null" && key!=wanted) output=output entry ","
      }
    }
    END { print output target }'
}

load_idle_dump() {
  command -v dumpsys >/dev/null 2>&1 || return 1
  IDLE_DUMP=$(dumpsys deviceidle 2>/dev/null) || return 1
  [ -n "$IDLE_DUMP" ]
}

effective_value() {
  command -v awk >/dev/null 2>&1 || { printf '%s\n' '__VOIDDOZE_ABSENT__'; return 1; }
  printf '%s\n' "$IDLE_DUMP" | awk -F= -v wanted="$PROFILE_KEY" '
    {
      key=$1; gsub(/^[ \t]+|[ \t]+$/, "", key)
      if (key==wanted) { sub(/^[^=]*=[ \t]*/, ""); value=$0; found=1 }
    }
    END { if (found) print value; else print "__VOIDDOZE_ABSENT__" }'
}

effective_matches_profile() {
  case "$1" in
    +10s0ms|10s0ms|+10s|10s|+10000ms|10000ms|+10000|10000) return 0 ;;
    *) return 1 ;;
  esac
}

light_enabled_value() {
  printf '%s\n' "$IDLE_DUMP" | awk '
    {
      for (i=1; i<=NF; i++) {
        if ($i ~ /^mLightEnabled=/) {
          value=$i; sub(/^mLightEnabled=/, "", value); found=1
        }
      }
    }
    END { if (found) print value; else print "__VOIDDOZE_UNKNOWN__" }'
}

getprop_value() {
  if command -v getprop >/dev/null 2>&1; then
    VALUE=$(getprop "$1" 2>/dev/null)
    [ -n "$VALUE" ] && { printf '%s' "$VALUE"; return; }
  fi
  printf '%s' 'unavailable'
}

list_whitelist() {
  if command -v cmd >/dev/null 2>&1; then
    cmd deviceidle whitelist 2>/dev/null && return 0
  fi
  command -v dumpsys >/dev/null 2>&1 || return 1
  dumpsys deviceidle whitelist 2>/dev/null
}

categories_of() {
  printf '%s\n' "$1" | awk -F, -v pkg="$2" '$2 == pkg && $1 != "" { print $1 }'
}

has_category() {
  categories_of "$1" "$2" | grep -Fxq "$3"
}

remove_user_package() {
  if command -v cmd >/dev/null 2>&1; then
    cmd deviceidle whitelist "-$1" >/dev/null 2>&1
  elif command -v dumpsys >/dev/null 2>&1; then
    dumpsys deviceidle whitelist "-$1" >/dev/null 2>&1
  else
    return 1
  fi
}

add_user_package() {
  if command -v cmd >/dev/null 2>&1; then
    cmd deviceidle whitelist "+$1" >/dev/null 2>&1
  elif command -v dumpsys >/dev/null 2>&1; then
    dumpsys deviceidle whitelist "+$1" >/dev/null 2>&1
  else
    return 1
  fi
}

record_user_removal() {
  mkdir -p "$STATE" 2>/dev/null || :
  grep -Fxq "user:$1" "$STATE/whitelist" 2>/dev/null ||
    printf 'user:%s\n' "$1" >> "$STATE/whitelist"
}

remove_runtime_whitelist() {
  LIST=$(list_whitelist) || LIST=
  if [ -z "$LIST" ]; then
    printf '%s\n' '  Doze whitelist: runtime list unavailable; XML overlay is the durable change.'
    return 0
  fi
  for PKG in $TARGET_PACKAGES; do
    CATS=$(categories_of "$LIST" "$PKG" | tr '\n' ' ' | sed 's/ *$//')
    if [ -z "$CATS" ]; then
      printf '  Doze whitelist: %s not listed at runtime.\n' "$PKG"
      continue
    fi
    if printf '%s\n' "$CATS" | tr ' ' '\n' | grep -Fxq user; then
      if ! remove_user_package "$PKG"; then
        printf '  Doze whitelist: %s user entry could not be removed (no supported command).\n' "$PKG"
      else
        AFTER=$(list_whitelist) || AFTER=
        if [ -n "$AFTER" ] && has_category "$AFTER" "$PKG" user; then
          printf '  Doze whitelist: %s user entry still listed; removal was not verified.\n' "$PKG"
        else
          record_user_removal "$PKG"
          printf '  Doze whitelist: %s user entry removed (restorable).\n' "$PKG"
        fi
      fi
    fi
    case " $CATS " in
      *" system "*|*" system-excidle "*)
        printf '  Doze whitelist: %s has ROM allowlist entry (%s); XML overlay applies after reboot.\n' "$PKG" "$CATS"
        ;;
    esac
  done
}

restore_runtime_whitelist() {
  [ -s "$STATE/whitelist" ] || return 0
  FAIL=0
  while IFS= read -r ENTRY; do
    [ -n "$ENTRY" ] || continue
    case "$ENTRY" in
      user:*)
        PKG=${ENTRY#user:}
        if [ -z "$PKG" ]; then
          continue
        elif ! add_user_package "$PKG"; then
          printf '  Doze whitelist: %s user entry could not be re-added (no supported command).\n' "$PKG"
          FAIL=1
        else
          AFTER=$(list_whitelist) || AFTER=
          if [ -n "$AFTER" ] && ! has_category "$AFTER" "$PKG" user; then
            printf '  Doze whitelist: %s user entry re-add is not visible yet.\n' "$PKG"
          else
            printf '  Doze whitelist: %s user entry re-added.\n' "$PKG"
          fi
        fi
        ;;
      *)
        printf '  Doze whitelist: unrecognized journal entry ignored: %s\n' "$ENTRY"
        ;;
    esac
  done < "$STATE/whitelist"
  [ "$FAIL" -eq 0 ] || return 1
  rm -f "$STATE/whitelist"
}

metamodule_present() {
  [ -e "${METAMODULE_MARKER:-/data/adb/metamodule}" ] && return 0
  for PROP in "${MODULES_ROOT:-/data/adb/modules}"/*/module.prop; do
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

overlay_present() {
  for BASE in "$MODDIR" "/data/adb/metamodule/mnt/${MODDIR##*/}"; do
    for PART in system_ext product vendor odm; do
      [ -d "$BASE/$PART" ] && return 0
    done
    if [ -d "$BASE/system/product" ] || [ -d "$BASE/system/system_ext" ] ||
       [ -d "$BASE/system/vendor" ] || [ -d "$BASE/system/odm" ]; then
      return 0
    fi
    for XML in "$BASE"/system/etc/sysconfig/*.xml "$BASE"/system/etc/permissions/*.xml; do
      [ -f "$XML" ] && return 0
    done
  done
  return 1
}

print_environment() {
  printf '%s\n' 'Environment:'
  printf '  Android: %s (SDK %s)\n' "$(getprop_value ro.build.version.release)" "$(getprop_value ro.build.version.sdk)"
  printf '  ROM build: %s\n' "$(getprop_value ro.build.display.id)"
  printf '  Device: %s | SoC: %s | board: %s\n' \
    "$(getprop_value ro.product.model)" "$(getprop_value ro.soc.model)" "$(getprop_value ro.board.platform)"
  printf '  ABI: %s | Kernel: %s (%s)\n' \
    "$(getprop_value ro.product.cpu.abi)" \
    "$(uname -r 2>/dev/null || printf unavailable)" "$(uname -m 2>/dev/null || printf unavailable)"
  if [ "${KSU:-}" = true ]; then
    printf '%s\n' '  Root manager: KernelSU-compatible Action environment detected.'
  else
    printf '%s\n' '  Root manager: KernelSU environment not identified; Action support is unverified.'
  fi
  for CMD in settings dumpsys cmd awk grep sed cat; do
    if command -v "$CMD" >/dev/null 2>&1; then
      printf '  command %-8s available\n' "$CMD"
    else
      printf '  command %-8s unavailable\n' "$CMD"
    fi
  done
  if load_idle_dump && [ "$(effective_value)" != '__VOIDDOZE_ABSENT__' ]; then
    case "$(light_enabled_value)" in
      true) printf '%s\n' '  Framework light idle: enabled. target constant is readable' ;;
      false) printf '%s\n' '  Framework light idle: disabled by ROM' ;;
      *) printf '%s\n' '  Framework light idle: enable state not exposed' ;;
    esac
  else
    printf '%s\n' '  DeviceIdle constants: key unavailable or framework dump unsupported'
  fi
  if overlay_present; then
    if metamodule_present; then
      printf '%s\n' '  XML overlay: present; active metamodule detected (partition/VFS overlay after reboot)'
    else
      printf '%s\n' '  XML overlay: present; metamodule not detected, overlay may not apply'
    fi
  else
    printf '%s\n' '  XML overlay: not present in this module copy'
  fi
}

print_idle_report() {
  LABEL=$1
  printf '%s\n' "$LABEL:"
  CURRENT=$(read_constants) || CURRENT=unavailable
  case "$CURRENT" in
    unavailable|'') printf '%s\n' '  Settings.Global device_idle_constants: unreadable' ;;
    *)
      VALUE=$(profile_value "$CURRENT")
      if [ "$VALUE" = '__VOIDDOZE_ABSENT__' ]; then
        printf '%s\n' '  Settings.Global light_after_inactive_to: unset (framework default may apply)'
      else
        printf '  Settings.Global light_after_inactive_to: %s ms\n' "$VALUE"
      fi
      if [ -f "$STATE/original" ] && [ -f "$STATE/applied" ]; then
        if [ "$CURRENT" = "$(cat "$STATE/applied")" ]; then
          printf '%s\n' '  VoidDoze setting: managed; restore available'
        else
          printf '%s\n' '  VoidDoze setting: conflict detected; no overwrite attempted'
        fi
      else
        if [ -f "$STATE/original" ] || [ -f "$STATE/applied" ]; then
          printf '%s\n' '  VoidDoze setting: incomplete snapshot; inspect before applying'
        else
          printf '%s\n' '  VoidDoze setting: no owned change recorded'
        fi
      fi
      ;;
  esac

  WL=$(list_whitelist 2>/dev/null) || WL=
  if [ -n "$WL" ]; then
    for PKG in $TARGET_PACKAGES; do
      CATS=$(categories_of "$WL" "$PKG" | tr '\n' ' ' | sed 's/ *$//')
      if [ -s "$STATE/whitelist" ] && grep -Fxq "user:$PKG" "$STATE/whitelist"; then
        if [ -n "$CATS" ]; then
          printf '  Doze whitelist: %s user entry removed by VoidDoze (restore available); ROM entry: %s\n' "$PKG" "$CATS"
        else
          printf '  Doze whitelist: %s user entry removed by VoidDoze (restore available)\n' "$PKG"
        fi
      elif [ -n "$CATS" ]; then
        printf '  Doze whitelist: %s listed as %s' "$PKG" "$CATS"
        case " $CATS " in
          *" system "*|*" system-excidle "*) printf ' (ROM XML; overlay after reboot)' ;;
        esac
        printf '\n'
      else
        printf '  Doze whitelist: %s not listed\n' "$PKG"
      fi
    done
  else
    printf '%s\n' '  Doze whitelist: runtime list unavailable'
  fi

  if load_idle_dump; then
    EFFECTIVE=$(effective_value)
    if [ "$EFFECTIVE" = '__VOIDDOZE_ABSENT__' ]; then
      printf '%s\n' '  Framework effective value: not exposed by this ROM'
    else
      printf '  Framework effective value: %s' "$EFFECTIVE"
      if effective_matches_profile "$EFFECTIVE"; then
        printf '%s\n' ' (matches the requested 10000 ms)'
      else
        printf '%s\n' ' (does not confirm the requested 10000 ms)'
      fi
    fi
    STATE_LINES=$(printf '%s\n' "$IDLE_DUMP" | grep -E 'm(State|LightState|ScreenOn|Charging|ForceIdle|DeepEnabled|LightEnabled)=' | sed -n '1,8p')
    if [ -n "$STATE_LINES" ]; then
      printf '%s\n' '  DeviceIdle state (observation only):'
      printf '%s\n' "$STATE_LINES" | sed 's/^/    /'
    else
      printf '%s\n' '  DeviceIdle state: no recognized state fields in framework dump'
    fi
  else
    printf '%s\n' '  Framework effective value/state: unavailable'
  fi
  printf '%s\n' '  Deep Doze / SoC suspend: not inferred from a saved setting.'
}

print_kernel_diagnostics() {
  printf '%s\n' 'Read-only kernel diagnostics (cumulative counters are not a controlled idle test):'
  if [ -r /sys/power/state ]; then
    printf '  Supported system sleep states: %s\n' "$(cat /sys/power/state 2>/dev/null)"
  else
    printf '%s\n' '  Supported system sleep states: not exposed'
  fi
  if [ -r /sys/power/mem_sleep ]; then
    printf '  Kernel mem_sleep selection: %s (availability/selection only; not proof of a suspend)\n' \
      "$(cat /sys/power/mem_sleep 2>/dev/null)"
  else
    printf '%s\n' '  Kernel mem_sleep: not exposed'
  fi
  if [ -r /sys/power/suspend_stats/success ] && [ -r /sys/power/suspend_stats/fail ]; then
    printf '  Kernel suspend_stats since boot: success=%s fail=%s\n' \
      "$(cat /sys/power/suspend_stats/success 2>/dev/null)" \
      "$(cat /sys/power/suspend_stats/fail 2>/dev/null)"
  else
    printf '%s\n' '  Kernel suspend_stats: not exposed'
  fi

  IDLE_NODES=0
  for NODE in /sys/devices/system/cpu/cpu[0-9]*/cpuidle/state*; do
    [ -r "$NODE/usage" ] && [ -r "$NODE/time" ] || continue
    IFS= read -r USAGE < "$NODE/usage" 2>/dev/null || continue
    IFS= read -r TIME < "$NODE/time" 2>/dev/null || continue
    case "$USAGE:$TIME" in *[!0-9:]*|:*) continue ;; esac
    IDLE_NODES=$((IDLE_NODES + 1))
  done
  if [ "$IDLE_NODES" -gt 0 ]; then
    printf '  CPU cpuidle usage/time counters: readable for %s state nodes (cumulative; not deep-Doze proof)\n' "$IDLE_NODES"
  else
    printf '%s\n' '  CPU cpuidle counters: not exposed/readable'
  fi

  if [ -r /sys/kernel/debug/wakeup_sources ]; then
    printf '%s\n' '  Wakeup sources (sample rows; cumulative since boot):'
    sed -n '1,6p' /sys/kernel/debug/wakeup_sources 2>/dev/null
  elif [ -r /d/wakeup_sources ]; then
    printf '%s\n' '  Wakeup sources (sample rows; cumulative since boot):'
    sed -n '1,6p' /d/wakeup_sources 2>/dev/null
  else
    printf '%s\n' '  Wakeup-source table: not exposed/readable'
  fi
}

apply_profile() {
  command -v awk >/dev/null 2>&1 || {
    printf '%s\n' 'SKIPPED: awk is unavailable; safe parsing and verification cannot run.'
    return 0
  }
  command -v settings >/dev/null 2>&1 || {
    printf '%s\n' 'SKIPPED: Android settings command is unavailable.'
    return 0
  }
  CURRENT=$(read_constants) || {
    printf '%s\n' 'FAILED: Settings.Global could not be read; no setting was written.'
    return 1
  }
  [ -n "$CURRENT" ] || {
    printf '%s\n' 'FAILED: Settings.Global returned an empty value; no setting was written.'
    return 1
  }
  CURRENT_VALUE=$(profile_value "$CURRENT")
  if [ "$CURRENT_VALUE" = '__VOIDDOZE_ABSENT__' ] && [ "$CURRENT" != null ]; then
    printf '%s\n' 'SKIPPED: device_idle_constants does not define light_after_inactive_to on this ROM.'
    return 0
  fi
  if load_idle_dump && [ "$(light_enabled_value)" = false ]; then
    printf '%s\n' 'SKIPPED: framework reports light idle disabled; no setting was written.'
    return 0
  fi

  umask 077
  WRITE_NEEDED=0
  if [ -f "$STATE/original" ] || [ -f "$STATE/applied" ]; then
    [ -f "$STATE/original" ] || {
      printf '%s\n' 'FAILED: incomplete restore snapshot; refusing to apply.'
      return 1
    }
    if [ -f "$STATE/applied" ]; then
      APPLIED=$(cat "$STATE/applied") || return 1
    else
      APPLIED=__VOIDDOZE_NO_APPLIED_VALUE__
    fi
    ORIGINAL=$(cat "$STATE/original") || return 1
    if [ -f "$STATE/applied" ] && [ "$CURRENT" = "$APPLIED" ]; then
      printf '%s\n' 'Already configured by VoidDoze; original snapshot retained.'
    elif [ "$CURRENT" != "$ORIGINAL" ]; then
      printf '%s\n' 'SKIPPED: Settings.Global changed externally; snapshot retained and no overwrite attempted.'
      return 1
    else
      WRITE_NEEDED=1
    fi
  elif [ "$CURRENT_VALUE" = "$PROFILE_VALUE" ]; then
    printf '%s\n' 'Already set to 10000 ms by another source; VoidDoze made no settings change.'
  else
    mkdir -p "$STATE" || return 1
    save_value original "$CURRENT" || return 1
    WRITE_NEEDED=1
  fi

  if [ "$WRITE_NEEDED" -eq 1 ]; then
    mkdir -p "$STATE" || return 1
    TARGET=$(merge_profile "$CURRENT") || return 1
    save_value applied "$TARGET" || return 1
    if [ "$CURRENT" != "$TARGET" ]; then
      write_constants "$TARGET" || {
        printf '%s\n' 'FAILED: Settings.Global write failed; snapshot retained for restore.'
        return 1
      }
    fi
    [ "$(read_constants)" = "$TARGET" ] || {
      printf '%s\n' 'FAILED: Settings.Global read-back did not match; snapshot retained.'
      return 1
    }
    printf '%s\n' 'CONFIGURED: Settings.Global light_after_inactive_to=10000 ms; this is a setting, not proof of idle or suspend.'
  fi

  remove_runtime_whitelist
  rm -f "$AUTO_OFF"
}

restore_profile() {
  HAS_SETTING=0
  if [ -f "$STATE/original" ] || [ -f "$STATE/applied" ]; then
    HAS_SETTING=1
  fi
  HAS_WHITELIST=0
  [ -s "$STATE/whitelist" ] && HAS_WHITELIST=1
  if [ "$HAS_SETTING" -eq 0 ] && [ "$HAS_WHITELIST" -eq 0 ]; then
    printf '%s\n' 'No VoidDoze-owned change to restore.'
    return 0
  fi
  ALREADY_ORIGINAL=0
  if [ "$HAS_SETTING" -eq 1 ]; then
    [ -f "$STATE/original" ] || {
      printf '%s\n' 'FAILED: original snapshot is missing; no settings were changed.'
      return 1
    }
    CURRENT=$(read_constants) || return 1
    ORIGINAL=$(cat "$STATE/original") || return 1
    if [ -f "$STATE/applied" ]; then
      APPLIED=$(cat "$STATE/applied") || return 1
    else
      APPLIED=__VOIDDOZE_NO_APPLIED_VALUE__
    fi
    if [ "$CURRENT" = "$APPLIED" ]; then
      write_constants "$ORIGINAL" || return 1
      [ "$(read_constants)" = "$ORIGINAL" ] || {
        printf '%s\n' 'FAILED: restore read-back did not match; snapshot retained.'
        return 1
      }
    elif [ "$CURRENT" = "$ORIGINAL" ]; then
      ALREADY_ORIGINAL=1
    else
      printf '%s\n' 'CONFLICT: Settings.Global changed outside VoidDoze; left untouched and kept snapshot.'
      return 1
    fi
  fi

  WL_COMPARE=
  if [ -s "$STATE/whitelist" ]; then
    WL_COMPARE="$STATE/whitelist.restored"
    cp "$STATE/whitelist" "$WL_COMPARE" || {
      printf '%s\n' 'FAILED: cannot preserve the whitelist snapshot; no changes were reverted.'
      return 1
    }
  fi
  if ! restore_runtime_whitelist; then
    rm -f "$WL_COMPARE"
    printf '%s\n' 'FAILED: Doze whitelist restore failed; snapshot retained.'
    return 1
  fi
  clear_snapshots "$WL_COMPARE"
  rm -f "$WL_COMPARE"
  rmdir "$STATE" 2>/dev/null || :
  : > "$AUTO_OFF"
  if [ "$ALREADY_ORIGINAL" -eq 1 ]; then
    printf '%s\n' 'Already at original value; stale VoidDoze snapshot cleared.'
  elif [ "$HAS_SETTING" -eq 1 ]; then
    printf '%s\n' 'RESTORED: original Settings.Global value verified. Automatic boot apply disabled until Action is used again.'
  else
    printf '%s\n' 'RESTORED: Doze whitelist entries re-added. Automatic boot apply disabled until Action is used again.'
  fi
}

clear_snapshots() {
  WL_COMPARE=${1:-}
  for PENDING in "$RECOVERY_ROOT"/VoidDoze-restore*; do
    [ -d "$PENDING" ] || continue
    MATCH=1
    for NAME in original applied; do
      if [ -f "$STATE/$NAME" ]; then
        [ -f "$PENDING/$NAME" ] && cmp -s "$STATE/$NAME" "$PENDING/$NAME" || MATCH=0
      elif [ -e "$PENDING/$NAME" ]; then
        MATCH=0
      fi
    done
    if [ -f "$PENDING/whitelist" ]; then
      if [ -n "$WL_COMPARE" ] && [ -f "$WL_COMPARE" ]; then
        cmp -s "$WL_COMPARE" "$PENDING/whitelist" || MATCH=0
      elif [ -f "$STATE/whitelist" ]; then
        cmp -s "$STATE/whitelist" "$PENDING/whitelist" || MATCH=0
      else
        MATCH=0
      fi
    elif [ -f "$STATE/whitelist" ] || [ -n "$WL_COMPARE" ]; then
      MATCH=0
    fi
    if [ "$MATCH" -eq 1 ]; then
      rm -f "$PENDING/original" "$PENDING/applied" "$PENDING/whitelist"
      rmdir "$PENDING" 2>/dev/null || :
    fi
  done
  rm -f "$STATE/original" "$STATE/applied" "$STATE/whitelist"
  [ -n "$WL_COMPARE" ] && rm -f "$WL_COMPARE"
}

main() {
  [ "$(id -u 2>/dev/null)" = 0 ] || { printf '%s\n' 'Root access required.'; return 1; }
  MODE=${1:-toggle}
  case "$MODE" in
    apply|restore|status|toggle|boot) ;;
    *) printf '%s\n' 'Usage: action.sh [apply|restore|status|toggle|boot]'; return 2 ;;
  esac
  if [ "$MODE" = boot ]; then
    [ -f "$AUTO_OFF" ] && return 0
    apply_profile >/dev/null 2>&1
    return $?
  fi
  if { [ -f "$MODDIR/disable" ] || [ -f "$MODDIR/remove" ]; } &&
     [ "$MODE" != restore ] && [ "$MODE" != status ]; then
    if [ "$MODE" != toggle ] ||
       { [ ! -f "$STATE/original" ] && [ ! -f "$STATE/applied" ] && [ ! -s "$STATE/whitelist" ]; }; then
      printf '%s\n' 'Module is disabled or pending removal; no apply performed.'
      return 1
    fi
  fi

  print_environment
  print_idle_report 'Before'
  case "$MODE" in
    apply) apply_profile || return 1 ;;
    restore) restore_profile || return 1 ;;
    status) ;;
    toggle)
      if [ -f "$STATE/original" ] || [ -f "$STATE/applied" ] || [ -s "$STATE/whitelist" ]; then
        restore_profile || return 1
      else
        apply_profile || return 1
      fi
      ;;
  esac
  print_idle_report 'After'
  print_kernel_diagnostics
  printf '%s\n' 'No charging, CPU governor, RAM policy, thermal, or background process controls were changed; only the light-idle setting, user Doze whitelist entries, and the installed XML overlay.'
}

main "$@"
