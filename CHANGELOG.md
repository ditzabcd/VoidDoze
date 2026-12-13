# Changelog

Version 1.1.0 is the current release. It adds a static systemless XML overlay,
aggressive global Doze constants, and reversible GMS Device Admin receiver disabling.
Version 1.0.0 included a one-shot boot service; reboot after upgrading to remove it.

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
