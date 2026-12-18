# Audit dan validasi VoidDoze 1.4.3

## Pembaruan stock XOS 16

ADB read-only pada build `X6886-16.3.0.165SP09(OP007PF001AZ)` (Android
16/API 36, slot B) menunjukkan:

- `/product/etc/sysconfig/google.xml` (6958 byte, SHA-256
  `ef66c2267ab316b3511958cd829ea606aa27cf9e6be260fe4fe3f71ac1101629`)
  memuat pengecualian GMS dan vending.
- `/system_ext/etc/vconfig/tranusf/config/doze/doze.json` (2881 byte,
  SHA-256 `03ab5f2df493826d417cf5023a5e64b5b9db7d14eda7ad9817cd6bf42a7e79b3`)
  memuat `com.android.vending` di array `allow-in-idle-user-app`.
- `/system/etc/permissions/platform.xml` hanya punya komentar
  `allow-in-idle-user-app`; tidak ada tag aktif di permissions yang diperiksa.
- KernelSU Next 3.4.2 aktif (`su` → `uid=0`, konteks `u:r:ksu:s0`), tetapi
  `/data/adb/modules` kosong dan tidak ada metamodule aktif. Installer akan
  menolak instalasi KernelSU sampai metamodule dipasang.
- `cmd deviceidle whitelist` dan `sys-whitelist` menampilkan GMS dan vending
  pada system/system-excidle; tidak ada entri user untuk ketiganya.
- `Settings.Global device_idle_constants` bernilai `null`. Default framework:
  `light_after_inactive_to=4m`, `inactive_to=15s`,
  `idle_after_inactive_to=15s`, `motion_inactive_to=30s`,
  `flex_time_short=1m`.

Profil 1.4.2 tetap menulis empat key: `light_after_inactive_to=10000`,
`inactive_to=20000`, `idle_after_inactive_to=0`, `flex_time_short=1000`.
Sensor, constraint, alarm, dan kebijakan vendor tetap berlaku; tidak ada
jaminan `IDLE` dalam 20 detik atau kernel suspend.

Installer sekarang mem-patch XML dan JSON. Untuk JSON, hanya entri paket
target yang dihapus dari array; paket lain, key, format, dan validitas JSON
dipertahankan. File XOS 16 memakai akhir baris CRLF; filter 1.4.3
menanganinya tanpa mengubah akhir baris. Tes dengan file asli hasil `adb pull`:

```sh
python3 -B tests/check.py /tmp/opencode/xos16-google.xml /tmp/opencode/xos16-doze.json
```

Hasil: `PASS: XML overlay, silent boot timers, user allowlist, installer
layouts, packaging.` Tidak ada reboot atau flash perangkat dilakukan; efek
setelah instalasi 1.4.3 belum diuji di perangkat. Percobaan instalasi 1.4.2
di perangkat gagal pada pengecekan JSON karena akhir baris CRLF; perbaikan
1.4.3 sudah lolos tes file asli.

## Riwayat OxygenOS 16

ADB read-only pada build `CPH2491_16.0.2.500(EX01)` (Android 16/API 36)
menunjukkan GMS di system/system-excidle, vending di system-excidle/user,
dan GSF di user allowlist. Sumber pengecualian standar ditemukan pada
`/product/etc/sysconfig/google.xml` (6127 bytes). Salinan berbeda juga ada di
`/my_product/etc/sysconfig/google.xml`; pemakaiannya oleh framework belum
dibuktikan. Tidak ada mount manual atau perubahan partisi vendor.

Dump deviceidle dapat dibaca di ROM ini. Nilai awal: light/inactive/pending/flex
masing-masing 60000 ms. Profil 1.4.1 menerapkan light=10000, inactive=20000,
idle_after_inactive=0, flex_time_short=1000. Sensor, constraint dan alarm tetap
berlaku, sehingga tidak ada jaminan `IDLE` dalam 20 detik atau kernel suspend.
`mWakefulness=Asleep` bukan bukti suspend CPU.

Installer diuji lokal dengan XML asli hasil `adb pull`, memeriksa validitas XML,
penghapusan pengecualian, dan pelestarian semua elemen lain. Tes:
`python3 tests/check.py /tmp/opencode/oxygen-product-google.xml`.
Hasil pascainstalasi 1.4.1 belum diuji; catatan berikut adalah riwayat 1.4.0.

## Ringkasan

1.4.3 adalah penyederhanaan sengaja: hanya overlay XML/JSON dan satu kali
apply saat boot. Tidak ada Action, restore, snapshot, jurnal, marker, state,
daemon, polling, atau logger. Timer idle dipercepat menjadi light 10 detik dan
deep 20 detik, tetapi modul tidak memanggil `force-idle` dan tidak menjamin
suspend.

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
- Patch XML/JSON pada layout KernelSU dan Magisk, termasuk `/system/etc/sysconfig`, `/system/etc/permissions`, dan doze JSON; validitas JSON, key lain, paket lain, file sumber tetap utuh, dan preservasi upgrade ikut diuji.
- Installer menolak instalasi KernelSU tanpa metamodule aktif, mendeteksi metamodule mountless (VoidZMount) lewat `module.prop`, dan mengabaikan metamodule yang di-disable.
- Boot merge dua timer tanpa menghapus key lain, konversi `null` menjadi dua key, idempotensi (boot kedua tidak menulis), dan perilaku saat `settings get` gagal.
- Boot hanya menghapus entri user whitelist GMS/GSF/vending; kategori `system`/`system-excidle` tetap utuh.
- Modul yang di-disable atau ditandai remove tidak melakukan apa pun saat boot.
- Upgrade di tempat mempertahankan overlay yang sudah aktif meskipun file yang terlihat sudah terpatch.
- ZIP berisi file eksplisit, dapat direproduksi, dan tidak memuat state atau `.git`.

## Hasil dan batas bukti

- **Diuji lokal:** logika skrip dan simulasi format Android; bukan implementasi SettingsProvider, DeviceIdleController, atau overlay KernelSU sebenarnya.
- **Diuji read-only di perangkat (1.3.0):** install, reboot, dan overlay nyata dengan VoidZMount; `light_after_inactive_to=10000`; GMS/vending tidak lagi di `whitelist`/`sys-whitelist`; file XML terbaca dalam versi terpatch.
- **Belum diuji di perangkat (1.4.3):** instalasi pada stock XOS 16, efek JSON/XML setelah reboot, `inactive_to=20000`, efek pada deep Doze, FCM/notifikasi, alarm, sinkronisasi, suspend SoC, drain baterai, temperatur, dan charging. Metamodule juga belum terpasang di perangkat saat audit.
- Hotspot, charging, layar nyala, sensor gerak, alarm, dan wakelock tetap dapat menahan deep Doze/suspend. Timer yang dipercepat bukan bukti deep sleep.
- Tidak ada klaim CPU/RAM nol, charging lebih cepat, suhu turun, atau notifikasi tepat waktu.

## Reproduksi

- Overlay: `customize.sh` memindai `/system`, `/system_ext`, `/product`, `/vendor`, `/odm` pada `etc/sysconfig` dan `etc/permissions` untuk XML, serta jalur doze JSON XOS/Transsion. File yang cocok disalin ke layout KernelSU atau Magisk, lalu baris/entri target dihapus dengan filter tetap; JSON tetap valid.
- Whitelist: `cmd deviceidle whitelist -pkg` (user) dengan fallback `dumpsys deviceidle whitelist`; `sys-whitelist` tidak digunakan.
- Boot: `boot-completed.sh` merge dua timer ke `Settings.Global device_idle_constants` dan menghapus user allowlist, lalu keluar. Tidak ada state.
