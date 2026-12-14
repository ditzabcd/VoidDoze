# Changelog

Version 1.3.0 is the current project version. It adds a GMS/vending Doze
allowlist overlay, one-shot boot auto-apply, and keeps Action for verification
and restore. Version 1.2.0 reduced the profile to one verified idle setting.
Version 1.0.0 historically included a one-shot boot service, removed in 1.0.1.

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

## 1.0.1

- Remove service.sh and all automatic boot execution; apply and check only when Action is pressed.
- Remove the separate voiddoze.sh entry point; action.sh also supports manual status and restore.
- Avoid rewriting idle settings that already match the profile.
- Allow retry after a failed write when settings still match the original snapshot.
- Preserve existing backups and settings when upgrading from 1.0.0.

## 1.0.0

- Rename the module and repository to VoidDoze; author: ditzz.
- Replace system XML overlays with a script-only, single profile.
- Enter light idle after 30 seconds and shorten two deep-idle entry waits to 60 seconds each, subject to Android's normal idle conditions.
- Preserve other idle constants, alarm margins, maintenance windows and thermal/charging controls.
- Remove a full system GMS exemption only when supported; respect explicit user exemptions.
- Save original settings, preserve backups on upgrades, and provide conditional rollback.
- Remove cross-module edits, component disabling, standby-bucket forcing, OOM changes and unrelated uninstall resets.
- Add root-manager ZIP packaging, status commands, documentation and MIT license.
