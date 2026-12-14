# Audit dan validasi VoidDoze 1.3.0

## Ringkasan

1.3.0 menambahkan jalur yang sengaja ditolak pada 1.2.0: overlay XML untuk mencabut pengecualian Doze GMS/vending, auto-apply sekali saat boot, dan penghapusan entri **user** whitelist. Ini keputusan pemilik perangkat dengan risiko yang diterima (notifikasi/FCM dapat tertunda). Modul tetap tanpa daemon, polling, service panjang, atau logger.

## Temuan pada perangkat uji

Pemeriksaan read-only melalui ADB pada Infinix X6886, Android 15 (SDK 35), build `X6886-15.1.2.145SP10(OP001PF001AZ)`:

- `/product/etc/sysconfig/google.xml` memuat `allow-in-power-save`, `allow-in-data-usage-save`, `allow-unthrottled-location`, dan `allow-ignore-location-settings` untuk `com.google.android.gms`, serta `allow-in-power-save-except-idle` untuk `com.android.vending`.
- `/system/etc/permissions/platform.xml` baris 440 memuat `allow-in-idle-user-app package="com.android.vending"`. Tag ini bukan bagian AOSP 15 dan tetap memasukkan vending ke whitelist penuh, sehingga harus ikut dihapus.
- `cmd deviceidle whitelist` berfungsi dan menampilkan `com.google.android.gms` serta `com.android.vending` pada kategori `system-excidle`; `com.android.vending` juga muncul pada kategori `system`.
- `dumpsys deviceidle` tanpa argumen tidak mengeluarkan data lewat `adb shell`, sehingga nilai efektif framework tidak dapat dibaca dari shell biasa; read-back Settings tetap dapat diverifikasi.
- `adb shell su` tidak tersedia; status `/data/adb` hanya dapat diperiksa oleh skrip modul saat instalasi/root manager.

## Keputusan implementasi

- Overlay XML dibuat **saat instalasi** dengan menyalin file sysconfig/permissions yang cocok dan menghapus hanya baris pengecualian GMS/vending. File asli tidak diubah; menonaktifkan atau menghapus modul menghapus overlay. Overlay bersifat spesifik ROM dan harus dipasang ulang setelah update ROM.
- KernelSU memerlukan metamodule aktif. Installer memindai `module.prop` dengan `metamodule=true`, marker legacy `/data/adb/metamodule`, dan driver `voidzmount` di `/proc/modules`, lalu berhenti dengan instruksi bila tidak ada. Ini penting untuk `VoidZMount` yang bekerja lewat VFS tanpa mount dan tanpa marker legacy. Magisk memakai overlay bawaan. Partition root (`product/`, `system_ext/`, `vendor/`, `odm/`) dipakai untuk metamodule KernelSU; Magisk memakai `system/product/` dan setara, sedangkan `/system/etc/sysconfig` tetap `system/etc/sysconfig` pada kedua layout.
- Runtime whitelist hanya menghapus entri **user** lewat `cmd deviceidle whitelist -pkg` dengan fallback `dumpsys`, lalu memverifikasi ulang daftar. Entri `system`/`system-excidle` tidak disentuh dan dilaporkan akan hilang lewat overlay XML setelah reboot; `sys-whitelist` tidak dipakai.
- Timer tetap satu key: `light_after_inactive_to=10000`, merge tanpa mengubah key lain, read-back diverifikasi.
- Auto-apply dijalankan `boot-completed.sh` (tahap boot-completed, sekali, lalu keluar). Restore Action menulis marker `auto_off` agar boot tidak menerapkan lagi; apply menghapus marker.
- Restore Action mengembalikan setting dan whitelist, tetapi tidak menghapus overlay XML karena overlay hanya hilang saat modul dinonaktifkan/dilepas.
- Jurnal konflik uninstall sekarang mencakup `original`, `applied`, dan `whitelist`; reinstall mengimpor ketiganya bila konsisten.

## Pemeriksaan lokal

```sh
python3 tests/check.py
git diff --check
python3 -m py_compile tests/check.py tools/package.py
python3 -m json.tool module.json
sh -n action.sh customize.sh uninstall.sh boot-completed.sh META-INF/com/google/android/update-binary
```

Yang diuji dengan BusyBox ash dan perintah Android tiruan:

- Syntax shell, metadata, permission, daftar file ZIP, dan ketiadaan service/boot daemon atau loop polling.
- Patch XML pada layout KernelSU dan Magisk, termasuk `/system/etc/sysconfig` dan `/system/etc/permissions` yang tidak boleh menjadi `system/system/...`; hanya baris pengecualian GMS/vending yang hilang, file sumber tetap utuh, baris lain dipertahankan.
- Installer menolak instalasi KernelSU tanpa metamodule aktif, mendeteksi metamodule mountless (VoidZMount) lewat `module.prop`, dan mengabaikan metamodule yang di-disable.
- Apply/restore setting dengan merge, read-back, restore `null`, dan deteksi konflik eksternal tanpa overwrite.
- Apply/restore hanya entri **user** whitelist GMS/GSF/vending, dengan verifikasi ulang daftar; kategori `system`/`system-excidle` tetap utuh dan tidak diubah lewat `sys-whitelist`.
- Upgrade di tempat mempertahankan overlay yang sudah aktif meskipun file yang terlihat sudah terpatch.
- `boot-completed.sh` apply sekali, senyap, dan berhenti saat `auto_off` ada.
- Jurnal konflik uninstall beserta impor ulang saat reinstall, migrasi versi lama, dan snapshot antar-1.3.x.
- ZIP berisi file eksplisit, dapat direproduksi, dan tidak memuat state atau `.git`.

## Hasil dan batas bukti

- **Diuji lokal:** logika skrip dan simulasi format Android; bukan implementasi SettingsProvider, DeviceIdleController, atau overlay KernelSU sebenarnya.
- **Diuji read-only di perangkat:** install, reboot, dan overlay nyata dengan VoidZMount. `settings` menunjukkan `light_after_inactive_to=10000`; `cmd deviceidle whitelist` dan `sys-whitelist` tidak lagi memuat GMS/vending; file `/product/etc/sysconfig/google.xml` dan `/system/etc/permissions/platform.xml` terbaca dalam versi terpatch.
- **Belum diuji di perangkat:** efek GMS/vending pada deep Doze, FCM/notifikasi, alarm, sinkronisasi, suspend SoC, drain baterai, temperatur, dan charging.
- `dumpsys deviceidle` yang kosong di shell menandakan klaim nilai efektif framework tidak dapat diandalkan dari ADB; gunakan output Action di root manager.
- Tidak ada klaim CPU/RAM nol, charging lebih cepat, suhu turun, atau notifikasi tepat waktu.

## Reproduksi

- Overlay: `customize.sh` memindai `/system` dan `/system_ext`, `/product`, `/vendor`, `/odm` pada `etc/sysconfig` dan `etc/permissions`, menyalin file yang cocok ke layout KernelSU (`$MODPATH/product/...`, partisi lain di akar) atau Magisk (`$MODPATH/system/product/...`), lalu menghapus baris target dengan filter tetap. `/system/etc/sysconfig` dan `/system/etc/permissions` ditulis ke `$MODPATH/system/etc/...` pada kedua layout.
- Whitelist: `cmd deviceidle whitelist -pkg` (user) dengan fallback `dumpsys deviceidle whitelist`; `sys-whitelist` tidak digunakan.
- Boot: `boot-completed.sh` memanggil `action.sh boot` sekali; `auto_off` mencegah pengulangan setelah restore.
