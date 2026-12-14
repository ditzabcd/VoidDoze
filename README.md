# VoidDoze

VoidDoze adalah modul KernelSU Next untuk membuat **Google Play services dan Play Store ikut dioptimalkan Doze** dengan menghapus pengecualian allowlist lewat overlay XML, lalu menerapkan satu timer light-idle yang diverifikasi. Semua perubahan runtime diterapkan **sekali saat boot** oleh `boot-completed.sh` (skrip satu kali, bukan daemon), dan tombol **Action** tersedia untuk verifikasi, apply ulang, atau restore.

**Batas klaim:** allowlist GMS/vending dan timer `light_after_inactive_to` sudah diverifikasi read-only pada perangkat uji, tetapi modul tidak memaksa deep Doze atau suspend SoC dan belum ada pengukuran deep-sleep terkontrol. Notifikasi/FCM dapat tertunda—ini konsekuensi yang diterima. Overlay XML menyalin file sysconfig/permissions ROM saat instalasi, jadi modul ini **spesifik ROM**; pasang ulang setelah update ROM. Deep Doze tetap ditentukan Android, sensor gerak, charging, alarm, dan kebijakan vendor.

## Yang diubah pada 1.3.0

- **Overlay XML:** menyalin `/product/etc/sysconfig/google.xml`, `/system/etc/permissions/platform.xml`, dan file sysconfig/permissions lain yang cocok ke overlay modul, lalu menghapus hanya baris pengecualian:
  - `allow-in-power-save`, `allow-in-data-usage-save`, `allow-unthrottled-location`, dan `allow-ignore-location-settings` untuk `com.google.android.gms`;
  - `allow-in-power-save-except-idle` dan `allow-in-idle-user-app` untuk `com.android.vending`.
  - Tag `allow-in-idle-user-app` vending ditemukan di `/system/etc/permissions/platform.xml` ROM ini dan tetap membuat vending masuk whitelist penuh bila tidak dihapus.
  - KernelSU memakai direktori partisi di akar modul (`product/`, `system_ext/`, `vendor/`, `odm/`) yang dibaca `meta-overlayfs` dan `VoidZMount`; Magisk memakai `system/product/` dan setara. File `/system/etc/sysconfig` dan `/system/etc/permissions` tetap di `system/etc/...` pada kedua layout (bukan `system/system/...`). Installer membuat `system/` agar metamodule partisi tetap memindai/meng-inject `/system`.
- **User whitelist runtime:** saat apply, hanya entri **user** `com.google.android.gms`, `com.google.android.gsf`, dan `com.android.vending` yang dihapus lewat `cmd deviceidle whitelist -pkg` dan dicatat untuk restore. Entri `system`/`system-excidle` berasal dari XML ROM dan baru hilang setelah reboot lewat overlay; modul tidak memakai `sys-whitelist` agar tidak mengubah daftar sistem secara persisten.
- **Timer tunggal:** `Settings.Global device_idle_constants` key `light_after_inactive_to=10000`, ditulis dengan merge dan diverifikasi read-back.
- **Auto-apply sekali saat boot:** `boot-completed.sh` menjalankan apply lalu keluar. Tidak ada daemon, polling, service, atau logger.
- **Action:** toggle apply/restore. Restore mengembalikan setting dan hanya entri user whitelist yang pernah dihapus, lalu menulis marker `auto_off` agar boot berikutnya tidak apply lagi sampai Action ditekan.

## Kebutuhan

- Android 6.0+ (API 23) dan KernelSU Next.
- **Metamodule** untuk KernelSU: `meta-overlayfs`, `VoidZMount` (VFS, tanpa mount), atau metamodule lain yang aktif. Installer memindai `module.prop` dengan `metamodule=true`, marker legacy `/data/adb/metamodule`, dan driver `voidzmount` yang termuat; bila tidak ada metamodule aktif, instalasi berhenti dengan pesan jelas.
- Magisk memakai overlay bawaan sehingga tidak memerlukan metamodule; installer menaruh XML di `system/product/` dan setara.

## Instalasi

1. Bila memakai KernelSU Next dan belum punya metamodule: pasang `meta-overlayfs` atau `VoidZMount`, lalu **reboot**.
2. Pasang `VoidDoze-v1.3.0.zip` dari **KernelSU Next → Modules → Install from storage**.
3. **Reboot** agar overlay XML berlaku dan `boot-completed.sh` menjalankan apply otomatis.
4. Verifikasi (opsional, butuh root/ADB):

```sh
su -c 'cmd deviceidle whitelist' | grep -E 'com.google.android.gms|com.android.vending'
su -c 'settings get global device_idle_constants'
```

Setelah reboot, baris allowlist GMS/vending tidak boleh muncul lagi (termasuk kategori `system`/`system-excidle`), dan `light_after_inactive_to` bernilai `10000`. Pada perangkat uji, hasil ini sudah terverifikasi lewat ADB.

Saat upgrade di tempat, `customize.sh` mempertahankan overlay yang sudah ada meskipun file yang terlihat di `/product` sudah dipatch oleh modul lama. Tanpa ini, reinstall bisa menghapus patch `/product` secara tidak sengaja.

## Pemakaian

- **Normal:** tidak perlu menekan apa pun. Setiap boot, modul menerapkan setting dan menghapus entri user whitelist sekali, lalu berhenti. Entri sistem dari XML ROM hilang setelah reboot lewat overlay.
- **Action (apply/restore):** Action pertama memastikan/menerapkan perubahan dan menampilkan status; Action berikutnya me-restore setting dan entri user whitelist yang pernah dihapus, serta mematikan auto-apply.
- **Status:** `action.sh status` untuk laporan sebelum/sesudah, kategori whitelist, dump framework, dan diagnostik kernel.

Restore dari Action **tidak menghapus overlay XML**; overlay hanya hilang saat modul dinonaktifkan atau di-uninstall. Untuk mengembalikan pengecualian GMS sepenuhnya, nonaktifkan/lepas modul lalu reboot.

## Status verifikasi perangkat

Perangkat uji: Infinix X6886, Android 15 (SDK 35), build `X6886-15.1.2.145SP10(OP001PF001AZ)`, KernelSU dengan metamodule mountless `VoidZMount`.

Hasil setelah install dan reboot, dibaca read-only lewat ADB:

```text
sys.boot_completed = 1
settings get global device_idle_constants
  light_after_inactive_to=10000

cmd deviceidle whitelist
  tidak ada com.google.android.gms
  tidak ada com.android.vending

cmd deviceidle sys-whitelist
  tidak ada com.google.android.gms
  tidak ada com.android.vending

/product/etc/sysconfig/google.xml
  6162 bytes, baris allowlist GMS/vending hilang

/system/etc/permissions/platform.xml
  27403 bytes, allow-in-idle-user-app vending hilang
```

Saat pengecekan, status light/deep idle masih `ACTIVE` karena perangkat sedang aktif/terhubung. Itu bukan kegagalan; deep Doze hanya relevan saat layar mati, tidak ngecas, dan tidak ada aktivitas. Efek deep sleep, FCM, dan konsumsi baterai belum diukur terkontrol.

## Batas dan risiko

- Notifikasi, pesan, sinkronisasi, dan update Play Store dapat tertunda karena GMS/vending keluar dari allowlist.
- File XML yang di-overlay adalah salinan ROM saat instalasi. Update ROM dapat membuat overlay basi; pasang ulang modul setelah update.
- Entri `system`/`system-excidle` tidak dapat dihapus dengan aman lewat `cmd deviceidle whitelist`; modul mengandalkan overlay XML untuk itu. Hapus entri sistem secara paksa lewat `sys-whitelist` akan mengubah state `/data/system/deviceidle.xml`, sehingga tidak dilakukan.
- `dumpsys deviceidle` pada ROM ini tidak mengeluarkan dump lewat shell biasa, sehingga verifikasi nilai efektif framework bisa tidak tersedia; setting tetap diverifikasi lewat read-back.
- Angka `suspend_stats`, cpuidle, dan wakeup-source bersifat kumulatif dan bukan bukti deep sleep terkontrol.

## Validasi

```sh
python3 tests/check.py
git diff --check
```

Tes menjalankan skrip lewat BusyBox ash dengan perintah Android tiruan: patch XML pada layout KernelSU dan Magisk, upgrade di tempat, apply/restore setting, user whitelist, boot hook dan `auto_off`, konflik eksternal, jurnal uninstall/reinstall, migrasi versi lama, metadata, permission, dan ZIP reproducible. Hasil allowlist dan timer juga sudah diverifikasi read-only pada X6886/XOS 15.1.2.145; deep Doze, FCM, dan drain baterai tidak diuji. Lihat [laporan audit dan validasi](docs/VALIDATION.md).

## Referensi

- [Android Doze](https://source.android.com/docs/core/power/platform_mgmt)
- [AOSP Android 15 DeviceIdleController](https://android.googlesource.com/platform/frameworks/base/+/android-15.0.0_r5/apex/jobscheduler/service/java/com/android/server/DeviceIdleController.java)
- [KernelSU module guide](https://kernelsu.org/guide/module.html)
- [KernelSU metamodule](https://kernelsu.org/guide/metamodule.html)
- [Universal GMS Doze](https://github.com/gloeyisk/universal-gms-doze)

Lisensi: MIT. Author: ditzz.
