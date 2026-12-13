# VoidDoze

Modul root **Doze agresif** oleh **ditzz**: static systemless XML patch saat instalasi dan penerapan tweak/komponen GMS lewat tombol **Action**. Tidak ada service, daemon, polling, skrip boot, proses background menetap, runtime logger, atau MDE.

Notifikasi dan pekerjaan latar belakang dapat tertunda saat Doze. Tidak ada jaminan baterai nol persen terpakai atau charging lebih cepat. Belum diuji pada perangkat Android fisik; rilis ini diuji dengan simulasi perintah Android di BusyBox ash.

## Instalasi

1. Jika memakai YinDoze atau modul pengatur Doze lain, uninstall dahulu dan reboot. Jangan jalankan dua pengatur Doze bersamaan.
2. Unduh [VoidDoze-v1.1.0.zip](https://github.com/ditzabcd/VoidDoze/releases/download/v1.1.0/VoidDoze-v1.1.0.zip).
3. Pasang ZIP melalui menu Modules pada Magisk, KernelSU/KernelSU Next, atau APatch, lalu reboot.
4. Setelah reboot tersebut, overlay XML aktif. Buka KernelSU → Modules → VoidDoze → **Action** untuk menerapkan profil Doze dan optimasi GMS. Skrip langsung selesai setelah itu.

Android 6.0/API 23 atau lebih baru diperlukan. Gunakan root manager yang mendukung format modul Magisk dan tombol Action; aplikasi pemberi akses `su` saja tidak cukup. Pasang dari Android yang sudah menyala, bukan custom recovery. **KernelSU memerlukan metamodule yang dapat me-mount overlay sistem** (lihat [panduan KernelSU](https://kernelsu.org/guide/module.html)); Magisk/APatch juga perlu mendukung systemless `system/` overlay. Tanpa dukungan mount, tweak Action tetap berjalan tetapi patch XML tidak aktif. Implementasi OEM dapat mengabaikan sebagian parameter atau perintah GMS.

## Cara kerja

Tidak ada skrip VoidDoze yang berjalan saat boot atau layar mati. Installer membuat overlay statis dari file XML sistem, lalu perlu reboot agar overlay di-mount. Tombol Action menjalankan sekali pengaturan global Android, menghapus pengecualian Doze GMS, dan menonaktifkan dua receiver Device Admin GMS untuk setiap user yang memasang GMS. Action keluar setelah selesai; Android sendiri menentukan transisi Doze. Tidak ada penerapan ulang otomatis jika ROM/aplikasi lain mengubah setting atau allowlist.

**Ini patch XML systemless, bukan patch APK Google Play services.** Saat instalasi, VoidDoze memindai XML `sysconfig`/`permissions` pada `system`, `system_ext`, `product`, `vendor`, `odm`, dan `oem`, lalu meng-overlay ulang file yang memberi GMS pengecualian power-save/data/location. File asal disimpan di modul untuk upgrade. Action menghapus pengecualian Doze *system* dan *user* jika tersedia. Sesudah pengecualian hilang, GMS memenuhi syarat untuk Doze normal; Android tetap menentukan kapan Doze aktif.

Timer Doze adalah pengaturan global Android dan memengaruhi aplikasi lain, bukan timer khusus GMS. Action menulis profil ke `Settings.Global` dan, jika tersedia, namespace `DeviceConfig device_idle` agar sesuai dengan Android 12–15. Perubahan receiver hanya menyasar dua komponen GMS. Action menyimpan keadaan awal timer, whitelist, dan receiver agar `restore`/uninstall dapat memulihkannya. Penonaktifan receiver admin dapat mengganggu Find My Device atau pengelolaan perangkat/kerja.

| Pengaturan | Nilai | Efek |
| --- | --- | --- |
| `light_after_inactive_to`, `light_pre_idle_to` (Android lama), `light_idle_to_initial_flex` (Android 15) | 10 detik | Mempercepat awal light idle dan memperkecil fleksibilitas alarm awal |
| `inactive_to`, `idle_after_inactive_to` | 30 detik | Mempercepat tahap awal deep idle, tetap mengikuti motion/sensor dan syarat Android |
| `light_idle_to`, `light_max_idle_to`, `light_idle_factor` | 15 menit, 6 jam, 2 | Memperpanjang jarak light-idle maintenance sampai batasnya |
| `light_idle_maintenance_min_budget`, `light_idle_maintenance_max_budget` | 10/30 detik | Membatasi budget maintenance light idle |
| `idle_to`, `max_idle_to`, `idle_factor` | 1 jam, 6 jam, 3 | Meningkatkan jarak deep-idle maintenance hingga maksimum 6 jam |

Ini bukan jaminan Doze aktif tepat 30 detik setelah layar mati: charging, gerakan, sensor, alarm, aktivitas berjalan, dan kebijakan ROM tetap menentukan transisi. Parameter lain yang tidak tercantum dipertahankan. ROM/OEM masih dapat mengabaikan atau menimpa nilai yang disimpan; cek `dumpsys deviceidle` setelah Action untuk melihat nilai yang benar-benar dibaca Android.

XML menghapus deklarasi allowlist GMS dari file yang ditemukan; Action juga mencoba menghapus pengecualian runtime system/user. `system-excidle` untuk Battery Saver tidak diubah. Receiver yang dinonaktifkan: `auth.managed.admin.DeviceAdminReceiver` dan `mdm.receivers.MdmDeviceAdminReceiver`. Komponen lain, Play Store, prioritas proses, radio, dan sinkronisasi tidak diubah.

VoidDoze tidak mengubah mode charging, memalsukan status baterai, memaksa `force-idle`, atau mengubah batas arus/tegangan dan proteksi suhu. Android secara normal keluar dari Doze ketika charging; kecepatan cas tetap ditentukan perangkat, charger, kabel, suhu, dan kondisi baterai.

## Action dan cek status

Tombol **Action** menerapkan profil agresif: timer global, penghapusan allowlist runtime GMS, dan penonaktifan receiver admin. Untuk status saja tanpa mengubah pengaturan, jalankan di terminal Android:

```sh
su -c 'sh /data/adb/modules/VoidDoze/action.sh status'
```

Perintah opsional untuk menerapkan tindakan GMS saja tanpa menyentuh timer global:

```sh
su -c 'sh /data/adb/modules/VoidDoze/action.sh gms'
su -c 'sh /data/adb/modules/VoidDoze/action.sh components'
```

`components` hanya menonaktifkan dua receiver. Status menampilkan timer, DeviceConfig, allowlist GMS, pengecualian khusus Battery Saver (`system-excidle`), dan state idle Android. Status `applied` membuktikan nilai tersimpan; bukan pengukuran baterai atau bukti ROM mematuhi setiap timer. Tidak ada log yang disimpan.

## Pemulihan dan uninstall

Pengaturan awal disimpan di `/data/adb/modules/VoidDoze/state/`; cadangan dipertahankan saat upgrade. Overlay XML akan dilepas ketika modul di-uninstall/dinonaktifkan dan perangkat reboot. Sebelum menonaktifkan modul, jalankan `restore` untuk memulihkan timers, whitelist, dan receiver:

```sh
su -c 'sh /data/adb/modules/VoidDoze/action.sh restore'
```

Setelah itu disable atau uninstall melalui root manager, lalu reboot. Disable saja tidak memulihkan setting runtime; uninstall normal mencoba restore saat manager memanggil `uninstall.sh`.

Upgrade dari 1.0.x mempertahankan snapshot runtime. Upgrade dari 1.0.0 perlu reboot untuk membuang service boot sekali jalan lama. VoidDoze 1.1.0 tidak menyertakan skrip boot.

Pemulihan timer dilakukan hanya jika nilainya masih sama dengan nilai terakhir yang diterapkan. Perubahan lain dibiarkan utuh; salin folder `state/` sebelum uninstall bila ada konflik. Whitelist/receiver dipulihkan hanya jika VoidDoze menyimpan snapshot perubahan itu. XML overlay otomatis dilepas oleh root manager saat modul dibuang.

Versi YinDoze lama tidak menyimpan nilai awal dan menggunakan ID berbeda. VoidDoze tidak dapat menebak/memulihkan pengaturan sebelum versi lama dipasang; uninstall versi lama dahulu sebelum memasang ini. Modul yang pernah dimodifikasi installer lama juga perlu diperiksa atau dipasang ulang secara terpisah.

Jika notifikasi penting terlambat, restore dan uninstall modul. Untuk membandingkan hasil, gunakan durasi screen-off dan kondisi jaringan yang sama sebelum/sesudah, lalu periksa statistik baterai Android; angka persentase sesaat bukan ukuran konsumsi yang presisi.

## Membuat ZIP lokal

Tidak ada build, compile, SDK/NDK, download dependency, atau GitHub Actions. Skrip Python berikut hanya mengompres file yang tercantum eksplisit dan membuat checksum:

```sh
python3 tools/package.py
```

Hasil di folder proyek: `VoidDoze-v1.1.0.zip` dan `VoidDoze-v1.1.0.zip.sha256`. ZIP memuat `module.prop` langsung di root, bukan di subfolder.

## Validasi pengembangan

```sh
python3 tests/check.py
```

Tes memakai BusyBox ash lokal, stub perintah Android, dan direktori sementara. Cakupan: XML patch/overlay, Action manual, timer global, receiver multi-user, rollback, konflik pengaturan, whitelist GMS, dan ZIP tanpa hook boot. Tes tidak memvalidasi mount/boot, kompatibilitas OEM, notifikasi, atau hasil baterai pada perangkat nyata. Detail: [validasi](docs/VALIDATION.md).

## Lisensi dan referensi

Kode proyek ini menggunakan [MIT](LICENSE), copyright ditzz. [Universal GMS Doze](https://github.com/gloeyisk/universal-gms-doze) menjadi referensi patch XML, penghapusan allowlist dan dua receiver Device Admin. VoidDoze menerapkannya dengan file overlay statis yang dibuat saat instalasi dan perubahan runtime hanya ketika Action ditekan; tanpa service boot atau daemon.

- [Android Doze](https://developer.android.com/training/monitoring-device-state/doze-standby)
- [AOSP Android 15 DeviceIdleController](https://android.googlesource.com/platform/frameworks/base/+/android-15.0.0_r5/apex/jobscheduler/service/java/com/android/server/DeviceIdleController.java)
- [Magisk module guide](https://topjohnwu.github.io/Magisk/guides.html)
- [KernelSU module guide](https://kernelsu.org/guide/module.html)
- [APatch module guide](https://apatch.dev/guide/apm-guide.html)
