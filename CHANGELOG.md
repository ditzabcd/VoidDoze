# Changelog

## 1.0.0

- Rename the module and repository to VoidDoze; author: ditzz.
- Replace system XML overlays with a script-only, single automatic profile.
- Enter light idle after 30 seconds and shorten two deep-idle entry waits to 60 seconds each, subject to Android's normal idle conditions.
- Preserve other idle constants, alarm margins, maintenance windows and thermal/charging controls.
- Remove a full system GMS exemption only when supported; respect explicit user exemptions.
- Save original settings, preserve backups on upgrades, and provide conditional rollback.
- Remove cross-module edits, component disabling, standby-bucket forcing, OOM changes and unrelated uninstall resets.
- Add root-manager ZIP packaging, status commands, documentation and MIT license.
