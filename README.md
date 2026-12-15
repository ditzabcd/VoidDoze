# VoidDoze

VoidDoze adalah modul KernelSU Next/Magisk yang membuat **Google Play services dan Play Store ikut dibatasi Doze** dengan mencabut pengecualian allowlist lewat overlay XML, lalu menerapkan timer idle **sekali saat boot**.

Versi 1.4.0 sengaja dibuat seminimal mungkin:

- **Tanpa Action.** Tidak ada tombol, tidak ada menu, tidak ada status.
- **Tanpa restore.** Tidak ada snapshot, jurnal, marker, atau state di `/data`.
- **Tanpa daemon.** Tidak ada service, polling, loop, atau logger.
- **Tanpa paksaan.** Modul hanya menulis setting; tidak memanggil `force-idle`, tidak membunuh GMS, tidak membekukan aplikasi.

**Batas klaim:** allowlist GMS/vending dan `light_after_inactive_to=10000` sudah diverifikasi read-only pada perangkat uji versi 1.3.0. Timer baru `inactive_to=20000` belum diukur di perangkat. Modul tidak menjamin deep sleep/suspend; hotspot, charging, layar nyala, sensor gerak, alarm, dan wakelock tetap bisa menahan HP bangun. Notifikasi/FCM dapat tertunda.

## Yang dilakukan modul

### 1. Overlay XML (saat instalasi)

Menyalin file sysconfig/permissions ROM yang cocok, lalu menghapus hanya baris:

- `allow-in-power-save`, `allow-in-data-usage-save`, `allow-unthrottled-location`, `allow-ignore-location-settings` untuk `com.google.android.gms`;
- `allow-in-power-save-except-idle` dan `allow-in-idle-user-app` untuk `com.android.vending`.

Tag `allow-in-idle-user-app` vending ada di `/system/etc/permissions/platform.xml` ROM uji dan tetap membuat vending masuk whitelist penuh bila tidak dihapus.

- KernelSU memakai direktori partisi di akar modul (`product/`, `system_ext/`, `vendor/`, `odm/`) yang dibaca `meta-overlayfs`/`VoidZMount`; Magisk memakai `system/product/` dan setara.
- `/system/etc/sysconfig` dan `/system/etc/permissions` tetap di `system/etc/...` pada kedua layout.
- Installer membuat `system/` agar metamodule partisi tetap memindai `/system`.

### 2. Timer idle (sekali saat boot)

`boot-completed.sh` berjalan senyap setelah boot, tanpa output dan tanpa file state:

```text
light_after_inactive_to=10000
inactive_to=20000
```

Kedua key di-merge ke `Settings.Global device_idle_constants`; key lain dipertahankan. Artinya Android mencoba light idle sekitar **10 detik** dan deep idle sekitar **20 detik** setelah layar mati dan perangkat tidak ngecas.

### 3. User allowlist (sekali saat boot)

Hanya entri **user** `com.google.android.gms`, `com.google.android.gsf`, dan `com.android.vending` yang dihapus lewat `cmd deviceidle whitelist -pkg`. Entri `system`/`system-excidle` berasal dari XML ROM dan hilang setelah reboot lewat overlay; `sys-whitelist` tidak dipakai.

## Kebutuhan

- Android 6.0+ (API 23).
- KernelSU Next: metamodule aktif (`meta-overlayfs`, `VoidZMount`, atau lainnya). Installer memindai `module.prop` dengan `metamodule=true`, marker legacy `/data/adb/metamodule`, dan driver `voidzmount` yang termuat.
- Magisk: tidak perlu metamodule.

## Instalasi

1. Bila memakai KernelSU Next dan belum punya metamodule: pasang `meta-overlayfs` atau `VoidZMount`, lalu reboot.
2. Pasang `VoidDoze-v1.4.0.zip` dari root manager.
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
su -c 'settings delete global device_idle_constants'
```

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

Kalau `get deep` tetap `ACTIVE`, ada wakelock/aplikasi/hotspot yang menahan—bukan berarti XML gagal. Untuk tes manual sekali jalan (bukan bagian modul):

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

Tes menjalankan skrip lewat BusyBox ash dengan perintah Android tiruan: patch XML layout KernelSU/Magisk, upgrade di tempat, merge dua timer, penghapusan user allowlist, boot senyap dan idempoten, deteksi metamodule, serta ZIP reproducible. Lihat [laporan audit](docs/VALIDATION.md).

## Referensi

- [Android Doze](https://source.android.com/docs/core/power/platform_mgmt)
- [AOSP Android 15 DeviceIdleController](https://android.googlesource.com/platform/frameworks/base/+/android-15.0.0_r5/apex/jobscheduler/service/java/com/android/server/DeviceIdleController.java)
- [KernelSU module guide](https://kernelsu.org/guide/module.html)
- [KernelSU metamodule](https://kernelsu.org/guide/metamodule.html)

Lisensi: MIT. Author: ditzz.
