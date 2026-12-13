# VoidDoze

Modul root ringan oleh **ditzz** untuk mempercepat masuk Doze saat layar mati. Satu profil otomatis, tanpa aplikasi, daemon, pemantauan layar berulang, MDE, atau dependensi mount/metamodule.

Notifikasi dan pekerjaan latar belakang dapat tertunda saat Doze. Tidak ada jaminan baterai nol persen terpakai atau charging lebih cepat. Belum diuji pada perangkat Android fisik; rilis ini diuji dengan simulasi perintah Android di BusyBox ash.

## Instalasi

1. Jika memakai YinDoze atau modul pengatur Doze lain, uninstall dahulu dan reboot. Jangan jalankan dua pengatur Doze bersamaan.
2. Unduh [VoidDoze-v1.0.0.zip](https://github.com/ditzabcd/VoidDoze/releases/download/v1.0.0/VoidDoze-v1.0.0.zip).
3. Pasang ZIP melalui menu Modules pada Magisk, KernelSU/KernelSU Next, atau APatch, lalu reboot.

Android 6.0/API 23 atau lebih baru diperlukan. Gunakan root manager yang mendukung format modul Magisk dan skrip `service.sh`; aplikasi pemberi akses `su` saja tidak cukup. Pasang dari Android yang sudah menyala, bukan custom recovery. Implementasi OEM dapat mengabaikan sebagian parameter atau perintah GMS.

## Cara kerja

Skrip berjalan sekali setelah boot selesai, menerapkan profil, lalu keluar. Penantian boot dibatasi 240 detik. Tidak ada proses VoidDoze yang menetap setelah itu.

| Pengaturan | Nilai | Efek |
| --- | --- | --- |
| `light_after_inactive_to` | 30 detik | Memperpendek penantian masuk light idle |
| `inactive_to` | 60 detik | Memperpendek tahap awal deep idle |
| `idle_after_inactive_to` | 60 detik | Memperpendek penantian setelah tahap motion |

Ini bukan jaminan deep Doze aktif tepat 60 detik setelah layar mati: kondisi charging, gerakan, sensor, alarm, dan kebijakan ROM tetap menentukan transisi. Parameter lain yang sudah ada dipertahankan, termasuk interval maintenance dan margin alarm. Jika ROM mengabaikan `device_idle_constants`, profil tidak memaksanya lewat DeviceConfig.

Jika GMS memiliki pengecualian **system** penuh, VoidDoze mencoba menghapusnya lewat perintah `sys-whitelist` yang tersedia di ROM. Pengecualian **user** tetap dihormati. `system-excidle` bukan pengecualian deep Doze dan tidak diubah. Play Store, komponen admin GMS/Find My Device, prioritas proses, radio, sinkronisasi, dan modul lain tidak diubah.

Tidak ada mode yang perlu dipilih. VoidDoze tidak memalsukan status baterai, memaksa `force-idle`, atau mengubah batas arus/tegangan dan proteksi suhu. Android secara normal keluar dari Doze ketika charging; kecepatan cas tetap ditentukan perangkat, charger, kabel, suhu, dan kondisi baterai.

## Cek status

Tekan tombol **Action** jika root manager mendukungnya, atau jalankan di terminal Android:

```sh
su -c 'sh /data/adb/modules/VoidDoze/voiddoze.sh status'
```

Status menampilkan nilai setting yang terbaca, pengecualian GMS, dan state idle Android. Status `applied` membuktikan setting tersimpan; bukan pengukuran penghematan baterai atau bukti ROM menggunakan setiap timer. Jika pengguna/aplikasi lain mengubah setting setelah profil diterapkan, VoidDoze tidak menimpanya lagi pada boot berikutnya.

## Pemulihan dan uninstall

Pengaturan awal disimpan sebagai teks di `/data/adb/modules/VoidDoze/state/`; cadangan dipertahankan saat upgrade VoidDoze. Untuk memulihkan lalu menonaktifkan modul:

```sh
su -c 'sh /data/adb/modules/VoidDoze/voiddoze.sh restore'
```

Setelah itu disable atau uninstall melalui root manager, lalu reboot. Jika modul tetap aktif, profil akan diterapkan kembali saat boot berikutnya. Disable saja menghentikan skrip, tetapi tidak memulihkan setting global dan penghapusan whitelist yang sudah tersimpan. Uninstall normal menjalankan pemulihan secara otomatis.

Pemulihan setting dilakukan hanya jika nilainya masih sama dengan nilai terakhir yang diterapkan VoidDoze. Perubahan dari pengguna atau aplikasi lain dibiarkan utuh; salin `state/original` sebelum uninstall bila ingin menyimpan cadangan konflik. Pengecualian system GMS dipulihkan hanya jika tercatat dihapus modul ini. Perubahan whitelist yang dilakukan pihak lain setelah instalasi tidak dapat dibedakan dari perubahan modul.

Versi YinDoze lama tidak menyimpan nilai awal dan menggunakan ID berbeda. VoidDoze tidak dapat menebak/memulihkan pengaturan sebelum versi lama dipasang; uninstall versi lama dahulu sebelum memasang ini. Modul yang pernah dimodifikasi installer lama juga perlu diperiksa atau dipasang ulang secara terpisah.

Jika notifikasi penting terlambat, restore dan uninstall modul. Untuk membandingkan hasil, gunakan durasi screen-off dan kondisi jaringan yang sama sebelum/sesudah, lalu periksa statistik baterai Android; angka persentase sesaat bukan ukuran konsumsi yang presisi.

## Membuat ZIP lokal

Tidak ada build, compile, SDK/NDK, download dependency, atau GitHub Actions. Skrip Python berikut hanya mengompres file yang tercantum eksplisit dan membuat checksum:

```sh
python3 tools/package.py
```

Hasil di folder proyek: `VoidDoze-v1.0.0.zip` dan `VoidDoze-v1.0.0.zip.sha256`. ZIP memuat `module.prop` langsung di root, bukan di subfolder.

## Validasi pengembangan

```sh
python3 tests/check.py
```

Tes memakai BusyBox ash lokal, stub perintah Android, dan direktori sementara. Cakupan: merge setting, rollback, upgrade, konflik pengaturan, whitelist GMS, penantian boot, dan layout ZIP. Tes ini tidak memvalidasi boot, charger, notifikasi, atau hasil baterai pada perangkat nyata.

## Lisensi dan referensi

Kode pengganti dalam repository ini menggunakan [MIT](LICENSE), copyright ditzz. Konsep berasal dari modul GMS Doze; berkas lama mengacu pada [Universal GMS Doze](https://github.com/gloeyisk/universal-gms-doze). Tidak ada installer atau skrip runtime proyek tersebut yang disalin dalam versi ini.

- [Android Doze](https://developer.android.com/training/monitoring-device-state/doze-standby)
- [Magisk module guide](https://topjohnwu.github.io/Magisk/guides.html)
- [KernelSU module guide](https://kernelsu.org/guide/module.html)
- [APatch module guide](https://apatch.dev/guide/apm-guide.html)
