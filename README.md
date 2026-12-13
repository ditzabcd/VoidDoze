# VoidDoze

Modul root ringan oleh **ditzz** untuk mempercepat masuk Doze saat layar mati. **Manual melalui tombol Action saja**: tanpa skrip boot, service, daemon, polling, proses background yang menetap, runtime logger, MDE, atau dependensi mount/metamodule.

Notifikasi dan pekerjaan latar belakang dapat tertunda saat Doze. Tidak ada jaminan baterai nol persen terpakai atau charging lebih cepat. Belum diuji pada perangkat Android fisik; rilis ini diuji dengan simulasi perintah Android di BusyBox ash.

## Instalasi

1. Jika memakai YinDoze atau modul pengatur Doze lain, uninstall dahulu dan reboot. Jangan jalankan dua pengatur Doze bersamaan.
2. Unduh [VoidDoze-v1.0.2.zip](https://github.com/ditzabcd/VoidDoze/releases/download/v1.0.2/VoidDoze-v1.0.2.zip).
3. Pasang ZIP melalui menu Modules pada Magisk, KernelSU/KernelSU Next, atau APatch, lalu reboot.
4. Buka KernelSU → Modules → VoidDoze → **Action** untuk menerapkan profil sekaligus melihat status. Skrip langsung selesai setelah itu.

Android 6.0/API 23 atau lebih baru diperlukan. Gunakan root manager yang mendukung format modul Magisk dan tombol Action; aplikasi pemberi akses `su` saja tidak cukup. Pasang dari Android yang sudah menyala, bukan custom recovery. Implementasi OEM dapat mengabaikan sebagian parameter atau perintah GMS.

## Cara kerja

Tidak ada kode VoidDoze yang berjalan saat boot atau layar mati. Tombol Action menjalankan skrip singkat untuk menyimpan pengaturan ke Android, lalu keluar. Android sendiri menjalankan Doze berdasarkan pengaturan tersebut. Nilai global dan penghapusan whitelist biasanya bertahan setelah reboot; tidak ada pemeriksaan atau penerapan ulang otomatis jika ROM/aplikasi lain mengubahnya.

**Ini bukan patch APK Google Play services.** Action meminta Android menghapus pengecualian Doze *system* penuh untuk `com.google.android.gms` bila ROM menyediakan `dumpsys deviceidle sys-whitelist`. Sesudah itu GMS memenuhi syarat untuk Doze normal; Android tetap menentukan kapan Doze aktif. Pengecualian yang sengaja ditambahkan user tidak dihapus. Action menampilkan jika pengecualian system masih ada atau pengecualian user masih aktif.

Waktu `device_idle_constants` di bawah adalah pengaturan global Android: nilainya memengaruhi kebijakan idle perangkat dan aplikasi lain juga, bukan timer khusus GMS. Bagian GMS yang spesifik hanyalah pengecualian whitelist. Jika hanya ingin menghapus pengecualian GMS tanpa timer global, jalankan `su -c 'sh /data/adb/modules/VoidDoze/action.sh gms'` dari terminal Android; tombol Action manager memakai profil penuh.

| Pengaturan | Nilai | Efek |
| --- | --- | --- |
| `light_after_inactive_to` | 30 detik | Memperpendek penantian masuk light idle |
| `inactive_to` | 60 detik | Memperpendek tahap awal deep idle |
| `idle_after_inactive_to` | 60 detik | Memperpendek penantian setelah tahap motion |

Ini bukan jaminan deep Doze aktif tepat 60 detik setelah layar mati: kondisi charging, gerakan, sensor, alarm, dan kebijakan ROM tetap menentukan transisi. Parameter lain yang sudah ada dipertahankan, termasuk interval maintenance dan margin alarm. Jika ROM mengabaikan `device_idle_constants`, profil tidak memaksanya lewat DeviceConfig.

Jika GMS memiliki pengecualian **system** penuh, VoidDoze mencoba menghapusnya lewat perintah `sys-whitelist` yang tersedia di ROM. Pengecualian **user** tetap dihormati. `system-excidle` bukan pengecualian deep Doze dan tidak diubah. Play Store, komponen admin GMS/Find My Device, prioritas proses, radio, sinkronisasi, dan modul lain tidak diubah.

VoidDoze tidak mengubah mode charging, memalsukan status baterai, memaksa `force-idle`, atau mengubah batas arus/tegangan dan proteksi suhu. Android secara normal keluar dari Doze ketika charging; kecepatan cas tetap ditentukan perangkat, charger, kabel, suhu, dan kondisi baterai.

## Action dan cek status

Tombol **Action** menerapkan profil dan menampilkan hasil. Tekan kembali untuk menerapkan/mengecek secara manual; nilai timer yang sudah sama tidak ditulis ulang. Untuk status saja tanpa mengubah pengaturan, jalankan di terminal Android:

```sh
su -c 'sh /data/adb/modules/VoidDoze/action.sh status'
```

Untuk hanya menghapus pengecualian system GMS tanpa menyentuh timer global:

```sh
su -c 'sh /data/adb/modules/VoidDoze/action.sh gms'
```

Status menampilkan profil, status pengecualian Doze penuh GMS, pengecualian khusus Battery Saver (`system-excidle`), dan state idle Android. Status `applied` membuktikan timer tersimpan; bukan pengukuran penghematan baterai atau bukti ROM menggunakan setiap timer. `system-excidle` saja tidak mengecualikan GMS dari deep Doze. Jika pengguna/aplikasi lain mengubah setting setelah profil diterapkan ke nilai lain dari profil maupun snapshot awal, Action menolak menimpanya. Tidak ada log yang disimpan.

## Pemulihan dan uninstall

Pengaturan awal disimpan sebagai teks di `/data/adb/modules/VoidDoze/state/`; cadangan dipertahankan saat upgrade VoidDoze. Untuk memulihkan lalu menonaktifkan modul:

```sh
su -c 'sh /data/adb/modules/VoidDoze/action.sh restore'
```

Setelah itu disable atau uninstall melalui root manager, lalu reboot. Profil tidak diterapkan kembali sampai Action ditekan. Disable saja tidak memulihkan setting global dan penghapusan whitelist yang sudah tersimpan. Uninstall normal menjalankan pemulihan sebagai bagian dari permintaan uninstall, bukan proses background rutin.

Upgrade dari 1.0.0 mempertahankan cadangan dan setting yang sudah diterapkan. Versi 1.0.0 punya service boot sekali jalan; reboot setelah upgrade untuk menyelesaikan penggantian versi dan menghapusnya. Versi 1.0.1 dan sesudahnya tidak menyertakan `service.sh` atau skrip boot lain.

Pemulihan setting dilakukan hanya jika nilainya masih sama dengan nilai terakhir yang diterapkan VoidDoze. Perubahan dari pengguna atau aplikasi lain dibiarkan utuh; salin `state/original` sebelum uninstall bila ingin menyimpan cadangan konflik. Pengecualian system GMS dipulihkan hanya jika tercatat dihapus modul ini. Perubahan whitelist yang dilakukan pihak lain setelah instalasi tidak dapat dibedakan dari perubahan modul.

Versi YinDoze lama tidak menyimpan nilai awal dan menggunakan ID berbeda. VoidDoze tidak dapat menebak/memulihkan pengaturan sebelum versi lama dipasang; uninstall versi lama dahulu sebelum memasang ini. Modul yang pernah dimodifikasi installer lama juga perlu diperiksa atau dipasang ulang secara terpisah.

Jika notifikasi penting terlambat, restore dan uninstall modul. Untuk membandingkan hasil, gunakan durasi screen-off dan kondisi jaringan yang sama sebelum/sesudah, lalu periksa statistik baterai Android; angka persentase sesaat bukan ukuran konsumsi yang presisi.

## Membuat ZIP lokal

Tidak ada build, compile, SDK/NDK, download dependency, atau GitHub Actions. Skrip Python berikut hanya mengompres file yang tercantum eksplisit dan membuat checksum:

```sh
python3 tools/package.py
```

Hasil di folder proyek: `VoidDoze-v1.0.2.zip` dan `VoidDoze-v1.0.2.zip.sha256`. ZIP memuat `module.prop` langsung di root, bukan di subfolder.

## Validasi pengembangan

```sh
python3 tests/check.py
```

Tes memakai BusyBox ash lokal, stub perintah Android, dan direktori sementara. Cakupan: Action manual, status tanpa perubahan, tidak ada hook boot dalam ZIP, merge setting, rollback, upgrade, konflik pengaturan, whitelist GMS, dan layout ZIP. Tes ini tidak memvalidasi boot, charger, notifikasi, atau hasil baterai pada perangkat nyata. Detail: [validasi](docs/VALIDATION.md).

## Lisensi dan referensi

Kode pengganti dalam repository ini menggunakan [MIT](LICENSE), copyright ditzz. [Universal GMS Doze](https://github.com/gloeyisk/universal-gms-doze) menjadi referensi perilaku: menghilangkan pengecualian system GMS agar kebijakan Doze Android dapat berlaku. Proyek referensi melakukannya melalui edit XML system dan tindakan boot/runtime, serta menonaktifkan dua komponen Device Admin GMS. VoidDoze memilih perintah AOSP [`sys-whitelist`](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/DeviceIdleController.java) pada Action manual (bila tersedia), bukan edit XML atau service boot. VoidDoze juga tidak menonaktifkan komponen GMS/Find My Device, tidak menghapus data GMS, dan tidak mengedit modul lain. Karena itu VoidDoze **tidak memodifikasi APK GMS**.

- [Android Doze](https://developer.android.com/training/monitoring-device-state/doze-standby)
- [Magisk module guide](https://topjohnwu.github.io/Magisk/guides.html)
- [KernelSU module guide](https://kernelsu.org/guide/module.html)
- [APatch module guide](https://apatch.dev/guide/apm-guide.html)
