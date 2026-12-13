#!/system/bin/sh
# Only the two Device Admin receivers used by Universal GMS Doze.
COMPONENTS='com.google.android.gms.auth.managed.admin.DeviceAdminReceiver
com.google.android.gms.mdm.receivers.MdmDeviceAdminReceiver'

component_state() {
  # AOSP pm has setters but no portable component-state getter. Read its
  # explicit per-user overrides from the package dump; absence means default.
  dumpsys package "$GMS" 2>/dev/null | awk -v user="$1" -v component="$2" -v package="$GMS" '
    BEGIN { state="default"; found=0; section="" }
    /^[[:space:]]*User [0-9]+:/ {
      line=$0; sub(/^[[:space:]]*User /,"",line); sub(/:.*/,"",line)
      active=(line==user); if (active) found=1
      section=""; next
    }
    active {
      line=$0; sub(/^[[:space:]]*/,"",line); sub(/[[:space:]]*$/,"",line)
      if (line=="enabledComponents:") { section="enabled"; next }
      if (line=="disabledComponents:") { section="disabled"; next }
      short=component; sub("^" package,"",short)
      if ((line==component || line==package "/" component || line==package "/" short) && section!="") state=section
      else if (line ~ /:/ || line=="") section=""
    }
    END { if (!found) exit 1; print state }'
}

disable_gms_components() {
  umask 077
  mkdir -p "$STATE" || return 1
  USERS=$(pm list users 2>/dev/null | sed -n 's/.*UserInfo{\([0-9][0-9]*\):.*/\1/p')
  [ -n "$USERS" ] || { printf '%s\n' 'Cannot enumerate Android users.'; return 1; }
  COMPONENT_RESULT=0
  for USER in $USERS; do
    if ! pm list packages --user "$USER" "$GMS" 2>/dev/null | grep -Fxq "package:$GMS"; then
      printf '%s\n' "GMS not installed for user $USER; skipped."
      continue
    fi
    INDEX=0
    for COMPONENT in $COMPONENTS; do
      INDEX=$((INDEX + 1))
      KEY="component-$USER-$INDEX"
      BEFORE=$(component_state "$USER" "$COMPONENT") || { COMPONENT_RESULT=1; continue; }
      [ "$BEFORE" != disabled ] || continue
      if [ -f "$STATE/$KEY" ]; then
        if [ "$BEFORE" != "$(cat "$STATE/$KEY")" ]; then
          printf '%s\n' "GMS receiver changed externally; left unchanged: user $USER, $COMPONENT"
          COMPONENT_RESULT=1
          continue
        fi
      else
        save_value "$KEY" "$BEFORE" || return 1
      fi
      if pm disable --user "$USER" "$GMS/$COMPONENT" >/dev/null 2>&1 &&
         [ "$(component_state "$USER" "$COMPONENT")" = disabled ]; then
        printf '%s\n' "GMS receiver disabled: user $USER, ${COMPONENT##*.} ($INDEX)"
      else
        printf '%s\n' "Cannot disable GMS receiver: user $USER, $COMPONENT"
        COMPONENT_RESULT=1
      fi
    done
  done
  return "$COMPONENT_RESULT"
}

restore_gms_components() {
  COMPONENT_RESULT=0
  for SNAPSHOT in "$STATE"/component-*-*; do
    [ -f "$SNAPSHOT" ] || continue
    KEY=${SNAPSHOT##*/}; PART=${KEY#component-}; USER=${PART%-*}; INDEX=${PART##*-}
    case "$USER" in ''|*[!0-9]*) COMPONENT_RESULT=1; continue ;; esac
    case "$INDEX" in
      1) COMPONENT=com.google.android.gms.auth.managed.admin.DeviceAdminReceiver ;;
      2) COMPONENT=com.google.android.gms.mdm.receivers.MdmDeviceAdminReceiver ;;
      *) COMPONENT_RESULT=1; continue ;;
    esac
    ORIGINAL=$(cat "$SNAPSHOT") || return 1
    case "$ORIGINAL" in
      default) OP=default-state ;; enabled) OP=enable ;;
      *) COMPONENT_RESULT=1; continue ;;
    esac
    CURRENT_COMPONENT=$(component_state "$USER" "$COMPONENT") || { COMPONENT_RESULT=1; continue; }
      if [ "$CURRENT_COMPONENT" = "$ORIGINAL" ]; then
      rm -f "$SNAPSHOT"
    elif [ "$CURRENT_COMPONENT" = disabled ]; then
      if pm "$OP" --user "$USER" "$GMS/$COMPONENT" >/dev/null 2>&1 &&
         [ "$(component_state "$USER" "$COMPONENT")" = "$ORIGINAL" ]; then
        rm -f "$SNAPSHOT"
      else
        COMPONENT_RESULT=1
      fi
    else
      printf '%s\n' "GMS receiver changed externally; backup retained: user $USER, $COMPONENT"
      COMPONENT_RESULT=1
    fi
  done
  return "$COMPONENT_RESULT"
}
