# VoidDoze

VoidDoze adalah modul KernelSU Next/Magisk yang membuat **Google Play services dan Play Store ikut dibatasi Doze** dengan mencabut pengecualian allowlist lewat overlay XML/JSON, lalu menerapkan timer idle **sekali saat boot**.

Versi 1.4.2 disesuaikan dengan **stock XOS 16 resmi** build `X6886-16.3.0.165SP09(OP007PF001AZ)` dan tetap seminimal mungkin:

- **Tanpa Action.** Tidak ada tombol, tidak ada menu, tidak ada status.
- **Tanpa restore.** Tidak ada snapshot, jurnal, marker, atau state di `/data`.
- **Tanpa daemon.** Tidak ada service, polling, loop, atau logger.
- **Tanpa paksaan.** Modul hanya menulis setting; tidak memanggil `force-idle`, tidak membunuh GMS, tidak membekukan aplikasi.

**Batas klaim:** XML dan JSON allowlist XOS 16 sudah diperiksa read-only; hasil setelah instalasi 1.4.2 belum diverifikasi di perangkat. Timer 20 detik memulai tahap deep idle, bukan batas maksimum waktu mencapai `IDLE`. Modul tidak menjamin deep sleep/suspend. Notifikasi/FCM dapat tertunda.

## Yang dilakukan modul

### 1. Overlay XML/JSON (saat instalasi)

Menyalin file sysconfig/permissions ROM yang cocok, lalu menghapus hanya baris:

- `allow-in-power-save`, `allow-in-data-usage-save`, `allow-unthrottled-location`, `allow-ignore-location-settings` untuk `com.google.android.gms`;
- `allow-in-power-save-except-idle` dan `allow-in-idle-user-app` untuk `com.android.vending`.

Tag `allow-in-idle-user-app` vending dapat berada di `/system/etc/permissions/platform.xml` pada ROM lain; di XOS 16 tag aktif itu sudah tidak ada, tetapi jalurnya tetap dipindai.

Di stock XOS 16, daftar pengecualian kedua ada di `/system_ext/etc/vconfig/tranusf/config/doze/doze.json`. Installer menyalin JSON itu dan menghapus hanya entri `com.google.android.gms`, `com.google.android.gsf`, dan `com.android.vending` dari array allowlist, sambil mempertahankan paket, key, dan format lainnya. Jalur vendor yang disebut komentar platform.xml juga dipindai bila ada.

- KernelSU memakai direktori partisi di akar modul (`product/`, `system_ext/`, `vendor/`, `odm/`) yang dibaca `meta-overlayfs`/`VoidZMount`; Magisk memakai `system/product/`, `system/system_ext/`, dan setara.
- `/system/etc/sysconfig` dan `/system/etc/permissions` tetap di `system/etc/...` pada kedua layout.
- Installer membuat `system/` agar metamodule partisi tetap memindai `/system`.

### 2. Timer idle (sekali saat boot)

`boot-completed.sh` berjalan senyap setelah boot, tanpa output dan tanpa file state:

```text
light_after_inactive_to=10000
inactive_to=20000
idle_after_inactive_to=0
flex_time_short=1000
```

Empat key di-merge ke `Settings.Global device_idle_constants`; key lain dipertahankan. Target light idle 10 detik memakai toleransi alarm 1 detik. Tahap awal deep idle ditargetkan 20 detik, lalu jeda `idle_after_inactive_to` dibuat nol. Sensor, constraint vendor, alarm, dan penjadwalan Android tetap dapat menunda masuk `IDLE`. Tidak ada bypass sensor atau `force-idle`.

### 3. User allowlist (sekali saat boot)

Hanya entri **user** `com.google.android.gms`, `com.google.android.gsf`, dan `com.android.vending` yang dihapus lewat `cmd deviceidle whitelist -pkg`. Entri `system`/`system-excidle` berasal dari XML ROM dan hilang setelah reboot lewat overlay; `sys-whitelist` tidak dipakai.

## Kebutuhan

- Android 6.0+ (API 23).
- KernelSU Next: metamodule aktif (`meta-overlayfs`, `VoidZMount`, atau lainnya). Installer memindai `module.prop` dengan `metamodule=true`, marker legacy `/data/adb/metamodule`, dan driver `voidzmount` yang termuat.
- Magisk: tidak perlu metamodule.

## Instalasi

1. Bila memakai KernelSU Next dan belum punya metamodule: pasang `meta-overlayfs` atau `VoidZMount`, lalu reboot.
2. Pasang `VoidDoze-v1.4.2.zip` dari root manager.
3. Reboot. Tidak ada langkah tambahan.

Verifikasi opsional (butuh root/ADB):

```sh
su -c 'settings get global device_idle_constants'
su -c 'cmd deviceidle whitelist' | grep -E 'com.google.android.gms|com.android.vending'
su -c 'cmd deviceidle sys-whitelist' | grep -E 'com.google.android.gms|com.android.vending'
```

Hasil yang diharapkan:

- `device_idle_constants` memuat `light_after_inactive_to=10000,inactive_to=20000`.
- GMS dan vending tidak muncul di `whitelist` maupun `sys-whitelist` setelah reboot.

## Uninstall

Nonaktifkan atau hapus modul dari root manager, lalu reboot. Overlay XML hilang bersama modul. **Setting timer tidak dikembalikan** karena tidak ada fitur restore; Android akan memakai nilai itu sampai diubah manual. Untuk mengembalikan:

```sh
su -c 'settings get global device_idle_constants'
```

Untuk reset manual, hapus hanya empat key di atas dari nilai tersebut lalu tulis sisanya dengan `settings put global device_idle_constants`. Bila hanya ada key VoidDoze, gunakan `settings delete global device_idle_constants`. Menghapus seluruh setting juga menghapus konfigurasi modul lain.

## Stock XOS 16 yang diperiksa

Build `X6886-16.3.0.165SP09(OP007PF001AZ)`, Android 16/API 36, slot B. ADB read-only menunjukkan:

- `/product/etc/sysconfig/google.xml` (6958 byte) memuat pengecualian GMS dan vending di atas; `/system_ext/etc/vconfig/tranusf/config/doze/doze.json` (2881 byte) memuat `com.android.vending` di array `allow-in-idle-user-app`.
- `/system/etc/permissions/platform.xml` tidak lagi memiliki tag `allow-in-idle-user-app` aktif; hanya komentar yang menunjuk konfigurasi vendor.
- KernelSU Next 3.4.2 aktif (`su` → `uid=0`, konteks `u:r:ksu:s0`), tetapi belum ada modul maupun metamodule terpasang. Installer akan menolak instalasi KernelSU sampai metamodule aktif dipasang.

Sebelum instalasi, `cmd deviceidle whitelist` dan `sys-whitelist` menampilkan `com.google.android.gms` dan `com.android.vending` pada system/system-excidle; tidak ada entri user GMS/GSF/vending. Nilai `device_idle_constants` masih `null`; dump framework menunjukkan default `light_after_inactive_to=4m`, `inactive_to=15s`, `idle_after_inactive_to=15s`, `motion_inactive_to=30s`, `flex_time_short=1m`. Modul menulis empat key profil dan membiarkan `motion_inactive_to` tetap.

## Kenapa deep sleep belum tentu naik

Doze dan deep sleep itu berbeda:

- **Deep Doze (Android):** state yang ditentukan framework. Timer di atas mempercepat masuknya, tetapi tetap butuh layar mati, tidak ngecas, dan perangkat relatif diam.
- **Deep sleep (kernel):** CPU suspend. Ditentukan wakelock dan wakeup source. **Hotspot aktif** menahan Wi-Fi/SoftAP tetap hidup dan biasanya mencegah suspend, walaupun framework sudah `IDLE`.

Tes yang adil: matikan hotspot, cabut charger, matikan layar, diamkan 30–60 menit, lalu cek:

```sh
adb shell cmd deviceidle get deep
adb shell cmd deviceidle get light
adb shell dumpsys power | grep -E 'mWakefulness|mIsPowered|Wake Locks'
```

Kalau `get deep` tetap `ACTIVE`, periksa layar, charging, dan kebijakan framework. Wakelock dapat menahan suspend tanpa harus membuat state Doze `ACTIVE`. `mWakefulness=Asleep` juga bukan bukti kernel sudah suspend. Untuk tes manual sekali jalan (bukan bagian modul):

```sh
adb shell su -c 'cmd deviceidle force-idle deep'
```

`force-idle` hanya untuk observasi dan bisa mengganggu hotspot, alarm, dan FCM.

## Batas dan risiko

- Notifikasi, pesan, sinkronisasi, dan update Play Store dapat tertunda.
- File XML adalah salinan ROM saat instalasi; update ROM dapat membuat overlay basi—pasang ulang modul setelah update.
- `inactive_to=20000` adalah setting global dan memengaruhi semua aplikasi, bukan hanya GMS.
- Modul tidak memaksa deep Doze, tidak mengubah charging, governor CPU, RAM, thermal, atau hotspot.
- Angka `suspend_stats`, cpuidle, dan wakeup source bersifat kumulatif dan bukan bukti deep sleep terkontrol.

## Validasi

```sh
python3 tests/check.py
git diff --check
```

Tes menjalankan skrip lewat BusyBox ash dengan perintah Android tiruan: patch XML/JSON layout KernelSU/Magisk, upgrade di tempat, merge empat timer, penghapusan user allowlist, boot senyap dan idempoten, deteksi metamodule, serta ZIP reproducible. Lihat [laporan audit](docs/VALIDATION.md).

## Referensi

- [Android Doze](https://source.android.com/docs/core/power/platform_mgmt)
- [AOSP Android 15 DeviceIdleController](https://android.googlesource.com/platform/frameworks/base/+/android-15.0.0_r5/apex/jobscheduler/service/java/com/android/server/DeviceIdleController.java)
- [KernelSU module guide](https://kernelsu.org/guide/module.html)
- [KernelSU metamodule](https://kernelsu.org/guide/metamodule.html)

Lisensi: MIT. Author: ditzz.
