# Audit dan validasi VoidDoze 1.4.0

## Ringkasan

1.4.0 adalah penyederhanaan sengaja: hanya overlay XML dan satu kali apply saat boot. Tidak ada Action, restore, snapshot, jurnal, marker, state, daemon, polling, atau logger. Timer idle dipercepat menjadi light 10 detik dan deep 20 detik, tetapi modul tidak memanggil `force-idle` dan tidak menjamin suspend.

## Temuan pada perangkat uji

Pemeriksaan read-only melalui ADB pada Infinix X6886, Android 15 (SDK 35), build `X6886-15.1.2.145SP10(OP001PF001AZ)` untuk versi 1.3.0:

- `/product/etc/sysconfig/google.xml` memuat `allow-in-power-save`, `allow-in-data-usage-save`, `allow-unthrottled-location`, dan `allow-ignore-location-settings` untuk `com.google.android.gms`, serta `allow-in-power-save-except-idle` untuk `com.android.vending`.
- `/system/etc/permissions/platform.xml` baris 440 memuat `allow-in-idle-user-app package="com.android.vending"`. Tag ini bukan bagian AOSP 15 dan tetap memasukkan vending ke whitelist penuh, sehingga harus ikut dihapus.
- `cmd deviceidle whitelist` berfungsi dan menampilkan `com.google.android.gms` serta `com.android.vending` pada kategori `system-excidle`; `com.android.vending` juga muncul pada kategori `system`.
- `dumpsys deviceidle` tanpa argumen tidak mengeluarkan data lewat `adb shell`.
- `adb shell su` tidak tersedia; status `/data/adb` hanya dapat diperiksa oleh skrip modul saat instalasi.

## Keputusan implementasi

- Overlay XML dibuat **saat instalasi** dengan menyalin file sysconfig/permissions yang cocok dan menghapus hanya baris pengecualian GMS/vending. File asli tidak diubah; menonaktifkan atau menghapus modul menghapus overlay. Overlay bersifat spesifik ROM.
- KernelSU memerlukan metamodule aktif. Installer memindai `module.prop` dengan `metamodule=true`, marker legacy `/data/adb/metamodule`, dan driver `voidzmount` di `/proc/modules`; metamodule yang di-disable diabaikan. Magisk memakai overlay bawaan.
- Partition root (`product/`, `system_ext/`, `vendor/`, `odm/`) dipakai untuk metamodule KernelSU; Magisk memakai `system/product/` dan setara, sedangkan `/system/etc/sysconfig` tetap `system/etc/sysconfig` pada kedua layout.
- `boot-completed.sh` berjalan sekali, senyap, tanpa output dan tanpa file state. Ia mengganti hanya dua key pada `Settings.Global device_idle_constants`:
  - `light_after_inactive_to=10000`
  - `inactive_to=20000`
- Key lain di `device_idle_constants` dipertahankan. Bila `settings get` gagal, timer tidak ditulis, tetapi penghapusan user allowlist tetap dijalankan.
- Runtime whitelist hanya menghapus entri **user** lewat `cmd deviceidle whitelist -pkg` dengan fallback `dumpsys`. Entri `system`/`system-excidle` tidak disentuh dan hilang lewat overlay XML setelah reboot; `sys-whitelist` tidak dipakai.
- Tidak ada cara restore di dalam modul. Uninstall menghapus overlay, tetapi setting global dibiarkan; README mencantumkan `settings delete global device_idle_constants`.

## Pemeriksaan lokal

```sh
python3 tests/check.py
git diff --check
python3 -m py_compile tests/check.py tools/package.py
python3 -m json.tool module.json
sh -n customize.sh boot-completed.sh META-INF/com/google/android/update-binary
```

Yang diuji dengan BusyBox ash dan perintah Android tiruan:

- Syntax shell, metadata, permission, daftar file ZIP, dan ketiadaan `action.sh`, `uninstall.sh`, service, state, atau loop polling.
- Patch XML pada layout KernelSU dan Magisk, termasuk `/system/etc/sysconfig` dan `/system/etc/permissions` yang tidak boleh menjadi `system/system/...`; hanya baris pengecualian GMS/vending yang hilang, file sumber tetap utuh, baris lain dipertahankan.
- Installer menolak instalasi KernelSU tanpa metamodule aktif, mendeteksi metamodule mountless (VoidZMount) lewat `module.prop`, dan mengabaikan metamodule yang di-disable.
- Boot merge dua timer tanpa menghapus key lain, konversi `null` menjadi dua key, idempotensi (boot kedua tidak menulis), dan perilaku saat `settings get` gagal.
- Boot hanya menghapus entri user whitelist GMS/GSF/vending; kategori `system`/`system-excidle` tetap utuh.
- Modul yang di-disable atau ditandai remove tidak melakukan apa pun saat boot.
- Upgrade di tempat mempertahankan overlay yang sudah aktif meskipun file yang terlihat sudah terpatch.
- ZIP berisi file eksplisit, dapat direproduksi, dan tidak memuat state atau `.git`.

## Hasil dan batas bukti

- **Diuji lokal:** logika skrip dan simulasi format Android; bukan implementasi SettingsProvider, DeviceIdleController, atau overlay KernelSU sebenarnya.
- **Diuji read-only di perangkat (1.3.0):** install, reboot, dan overlay nyata dengan VoidZMount; `light_after_inactive_to=10000`; GMS/vending tidak lagi di `whitelist`/`sys-whitelist`; file XML terbaca dalam versi terpatch.
- **Belum diuji di perangkat (1.4.0):** `inactive_to=20000`, efek pada deep Doze, FCM/notifikasi, alarm, sinkronisasi, suspend SoC, drain baterai, temperatur, dan charging.
- Hotspot, charging, layar nyala, sensor gerak, alarm, dan wakelock tetap dapat menahan deep Doze/suspend. Timer yang dipercepat bukan bukti deep sleep.
- Tidak ada klaim CPU/RAM nol, charging lebih cepat, suhu turun, atau notifikasi tepat waktu.

## Reproduksi

- Overlay: `customize.sh` memindai `/system`, `/system_ext`, `/product`, `/vendor`, `/odm` pada `etc/sysconfig` dan `etc/permissions`, menyalin file yang cocok ke layout KernelSU atau Magisk, lalu menghapus baris target dengan filter tetap.
- Whitelist: `cmd deviceidle whitelist -pkg` (user) dengan fallback `dumpsys deviceidle whitelist`; `sys-whitelist` tidak digunakan.
- Boot: `boot-completed.sh` merge dua timer ke `Settings.Global device_idle_constants` dan menghapus user allowlist, lalu keluar. Tidak ada state.
