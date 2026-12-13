# Changelog

Version 1.0.1 is the current release and uses manual Action only. Version 1.0.0
included a one-shot boot service; upgrade to 1.0.1 and reboot to remove it.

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
