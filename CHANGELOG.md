# Changelog

Version 1.4.3 is the current project version: a deliberately minimal module
with no Action, no restore, and a silent one-shot boot apply, adapted to stock
XOS 16 and its vendor doze JSON allowlist.

## 1.4.3

- Fix the XOS 16 doze JSON filter on CRLF files. The original
  `/system_ext/etc/vconfig/tranusf/config/doze/doze.json` uses `\r\n`, so the
  removed package line retained a trailing CR and the safety check aborted
  installation with "A target package remains in the rewritten JSON overlay".
- Preserve CRLF line endings and valid JSON while removing the GMS/GSF/vending
  entries; extend the regression test with CRLF input and the pulled ROM file.

## 1.4.2

- Inspect stock XOS 16 build `X6886-16.3.0.165SP09(OP007PF001AZ)`, Android
  16/API 36, slot B, through read-only ADB.
- Keep the `/product/etc/sysconfig/google.xml` XML overlay for GMS/vending.
  On this ROM `/system/etc/permissions/platform.xml` has no active
  `allow-in-idle-user-app` tag.
- Add overlay patching for the XOS/Transsion doze JSON at
  `/system_ext/etc/vconfig/tranusf/config/doze/doze.json`, removing
  `com.google.android.gms`, `com.google.android.gsf`, and
  `com.android.vending` from its allowlist arrays while preserving valid JSON,
  other packages, and unrelated keys. Also scan the vendor path named by the
  platform.xml comment.
- Preserve patched JSON overlays during in-place reinstall in both KernelSU
  partition-root and Magisk `system/` layouts.
- Verify with the actual pulled XOS 16 XML (6958 byte, SHA-256
  `ef66c2267ab316b3511958cd829ea606aa27cf9e6be260fe4fe3f71ac1101629`) and
  doze JSON (2881 byte, SHA-256
  `03ab5f2df493826d417cf5023a5e64b5b9db7d14eda7ad9817cd6bf42a7e79b3`).
- Device read-only state before install: KernelSU Next 3.4.2 root active, no
  modules or metamodule installed; GMS and vending are in system/system-excidle
  and sys-whitelist; `device_idle_constants` is `null`. Post-install behavior
  remains unverified; no flash or reboot was performed.

## 1.4.1

- Inspect OxygenOS 16 build CPH2491_16.0.2.500(EX01), Android 16/API 36:
  exemptions remain in `/product/etc/sysconfig/google.xml`.
- Set `idle_after_inactive_to=0` to remove the additional deep idle pending
  delay, and `flex_time_short=1000` to reduce light alarm scheduling tolerance.
  Retain light 10s and initial deep 20s timers, without forcing idle or sensors.
- Clarify that deep idle entry can exceed 20s and is not proof of CPU suspend.
- Validate the installer against the actual OxygenOS product XML, preserving
  unrelated XML elements. Post-install behavior remains unverified.

## 1.4.0

- Remove `action.sh` and `uninstall.sh`; there is no Action button, status
  report, restore path, snapshot, journal, `auto_off` marker, or state directory.
- Apply silently once at boot from `boot-completed.sh`, with all output
  discarded and no daemon, service, polling loop, or logger.
- Set both idle timers in `Settings.Global device_idle_constants`:
  `light_after_inactive_to=10000` and `inactive_to=20000`. Existing unrelated
  keys are preserved; a second boot writes nothing.
- Keep the GMS/vending XML overlay and the runtime removal of user allowlist
  entries only. ROM `system`/`system-excidle` entries still disappear after
  reboot through the overlay.
- Keep in-place upgrade preservation of already-patched XML overlays.
- Uninstall removes the overlay but intentionally leaves the timer setting in
  place; the README documents `settings delete global device_idle_constants`.
- Tests rewritten for the boot-only flow and packaging without the removed
  scripts.

## 1.3.0

- Copy matching sysconfig and permissions XML files into a module overlay and
  remove only the GMS `allow-in-power-save`, `allow-in-data-usage-save`,
  `allow-unthrottled-location`, and `allow-ignore-location-settings` entries plus
  vending's `allow-in-power-save-except-idle` and `allow-in-idle-user-app`
  entries; originals are never modified.
- Write KernelSU overlays at partition roots (`product/`, `system_ext/`, `vendor/`,
  `odm/`) because meta-overlayfs reads those, while Magisk uses
  `system/product/` and equivalents. `/system/etc/sysconfig` stays at
  `system/etc/sysconfig` for both layouts. Keep `system/` present so
  meta-overlayfs moves the partition content into its image.
- Require an active KernelSU metamodule for the overlay, detected once at
  install from `metamodule=true` module.prop entries, the legacy
  `/data/adb/metamodule` marker, or a loaded `voidzmount` driver; disabled
  metamodules are ignored. This covers mountless VFS metamodules such as
  VoidZMount that leave no legacy marker.
- Run one-shot boot auto-apply through `boot-completed.sh`; no daemon or polling.
- Remove only user GMS/GSF/vending Doze whitelist entries during apply and restore
  exactly those entries on Action restore. ROM `system`/`system-excidle` entries
  stay untouched and are removed by the XML overlay after reboot.
- Restore writes an `auto_off` marker so boot does not re-apply until Action is
  used again; restore does not remove the XML overlay (uninstall/disable does).
- Keep conflict-safe snapshot, uninstall journal, and legacy upgrade migration,
  now including the user-whitelist journal.

## 1.2.0

- Replace the broad global timer profile with only `light_after_inactive_to=10000`, after capability detection.
- Verify Settings.Global read-back and report whether `dumpsys deviceidle` shows the requested effective value.
- Match AOSP's signed `TimeUtils.formatDuration` dump values, and skip writes unless light idle is explicitly enabled.
- Remove DeviceConfig duplication, XML overlay transformation, GMS allowlist edits, and Device Admin component changes.
- Add environment, Doze-state, kernel suspend/cpuidle, and wakeup-source capability diagnostics without claiming measured deep sleep.
- Make the KernelSU Action a one-button apply/restore toggle, including restore while disabled; preserve conflict-safe rollback and uninstall recovery snapshots.
- Restore legacy 1.0.x/1.1.0 changes during upgrade, and preserve 1.2.x snapshots across upgrades.
- Remove `lib.sh`, `components.sh`, and `xml.sh`; retain no overlay, boot hook, daemon, or extra binary.

## 1.1.0

- Remove GMS power-save, data-save, and location exemption entries from discovered system XML overlays.
- Expand Action to remove runtime GMS system/user Doze exemptions and disable the two Device Admin receivers across installed users.
- Expand the reversible global profile: faster idle entry, longer light/deep idle intervals, and shorter light-idle maintenance budgets.
- Apply and roll back individual `DeviceConfig device_idle` keys in addition to `Settings.Global`, for Android 12+ including Android 15.
- Preserve original XML files for upgrade-safe overlay generation; root manager removes overlays when the module is removed.
- Document KernelSU metamodule requirement and potential Find My Device/work-profile impact.

## 1.0.2

- Clarify that VoidDoze does not modify/patch the Google Play services APK.
- Show whether GMS still has a full system/user Doze exemption; distinguish the system battery-saver-only entry.
- Document which parts follow Universal GMS Doze and which changes are deliberately omitted for manual, lightweight operation.
- Clarify that the aggressive idle-entry timers are global Android settings and affect other apps too.
- Add a manual `action.sh gms` option to remove only the full system GMS idle exemption.
