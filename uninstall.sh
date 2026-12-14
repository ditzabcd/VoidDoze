#!/system/bin/sh
MODDIR=${0%/*}
RECOVERY_ROOT=/data/adb

if sh "$MODDIR/action.sh" restore; then
  exit 0
fi

STATE="$MODDIR/state"
[ -f "$STATE/original" ] || [ -f "$STATE/applied" ] || [ -s "$STATE/whitelist" ] || exit 1
umask 077
TEMP="$RECOVERY_ROOT/.VoidDoze-restore.$$.tmp"
mkdir -p "$RECOVERY_ROOT" || {
  printf '%s\n' 'Restore conflict: could not preserve the recovery snapshot.'
  exit 1
}
mkdir "$TEMP" 2>/dev/null || {
  printf '%s\n' 'Restore conflict: could not prepare the recovery snapshot.'
  exit 1
}
for NAME in original applied whitelist; do
  if [ -f "$STATE/$NAME" ]; then
    cp "$STATE/$NAME" "$TEMP/$NAME" || {
      rm -f "$TEMP/original" "$TEMP/applied" "$TEMP/whitelist"
      rmdir "$TEMP" 2>/dev/null || :
      printf '%s\n' 'Restore conflict: could not copy the recovery snapshot.'
      exit 1
    }
  fi
done
chmod 0700 "$TEMP" || exit 1
for FILE in "$TEMP"/*; do
  [ -f "$FILE" ] || continue
  chmod 0600 "$FILE" || exit 1
done

DEST="$RECOVERY_ROOT/VoidDoze-restore"
if [ -e "$DEST" ]; then
  SAME=1
  for NAME in original applied whitelist; do
    if [ -f "$TEMP/$NAME" ]; then
      [ -f "$DEST/$NAME" ] && cmp -s "$TEMP/$NAME" "$DEST/$NAME" || SAME=0
    elif [ -e "$DEST/$NAME" ]; then
      SAME=0
    fi
  done
  if [ "$SAME" -eq 1 ]; then
    rm -f "$TEMP/original" "$TEMP/applied" "$TEMP/whitelist"
    rmdir "$TEMP" 2>/dev/null || :
    printf '%s\n' 'Restore conflict: existing recovery snapshot retained.'
    exit 1
  fi
  STAMP=$(date +%s 2>/dev/null)
  [ -n "$STAMP" ] || STAMP=unknown
  DEST="$DEST.$STAMP.$$"
fi
mv "$TEMP" "$DEST" || {
  printf '%s\n' 'Restore conflict: could not preserve the recovery snapshot.'
  exit 1
}
printf 'Restore conflict: snapshot preserved at %s for recovery after reinstall.\n' "$DEST"
exit 1
