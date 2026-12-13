# Validasi VoidDoze 1.0.0

## Perubahan yang diperiksa

Implementasi sebelumnya mengubah XML modul lain, menonaktifkan komponen GMS, menulis OOM score, dan mengganti seluruh `device_idle_constants`. Uninstall menghapus seluruh setting tersebut dan mengubah sinkronisasi/backup/appops tanpa cadangan.

VoidDoze menggantinya dengan satu skrip boot yang mengubah tiga timer masuk idle. Perubahan disimpan bersama snapshot awal; pemulihan membandingkan nilai saat ini dengan nilai terakhir yang diterapkan sebelum menulis. Pengecualian GMS hanya dihapus lewat perintah system whitelist yang tersedia, tanpa menimpa pengecualian user.

## Menjalankan pemeriksaan lokal

```sh
python3 tests/check.py
```

Tes menjalankan skrip modul di BusyBox ash, menggunakan perintah Android tiruan dan direktori sementara. Perintah sleep pada salinan service untuk tes diganti dengan penghitung agar pengujian timeout tidak menunggu 240 detik. Installer disimulasikan dengan fungsi root manager tiruan; sumber root manager asli tidak dijalankan di host.

Yang diperiksa:

- Syntax ash semua skrip, termasuk entry point Magisk.
- Merge timer mempertahankan key ROM/pengguna yang tidak terkait.
- Snapshot awal tidak tertimpa pada boot berikutnya dan disalin saat upgrade.
- Restore ke nilai lama, termasuk setting yang awalnya belum ada (`null`).
- Setting yang diubah pihak lain tidak ditimpa saat apply/restore.
- Kegagalan menulis setting menyisakan snapshot untuk pemulihan berikutnya.
- Pengecualian GMS user dihormati; perintah system whitelist tidak didukung dilewati.
- Boot yang tidak selesai berhenti setelah 120 iterasi, dan modul disabled tidak diterapkan.
- Installer menolak API di bawah 23 dan instalasi di luar Android booted.
- ZIP berisi file eksplisit, metadata di root, permission skrip, checksum, serta byte yang dapat direproduksi.

## Batas hasil

Belum ada pengujian pada ponsel, install lewat root manager nyata, boot Android, pengukuran drain, kecepatan charging, atau ketepatan notifikasi/alarm. Ini bukan bukti kompatibilitas semua ROM/root manager. Pengujian Android/device tetap diperlukan sebelum mengklaim hasil baterai tertentu.

Tidak ada build/compile atau workflow CI dalam repository ini. ZIP adalah kompresi sumber teks saja. Tidak ada background daemon, runtime log file, scheduler, app tambahan, atau pemantauan layar.
