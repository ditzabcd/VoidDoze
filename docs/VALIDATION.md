# Validasi VoidDoze 1.0.2

## Perubahan yang diperiksa

Implementasi sebelumnya mengubah XML modul lain, menonaktifkan komponen GMS, menulis OOM score, dan mengganti seluruh `device_idle_constants`. Uninstall menghapus seluruh setting tersebut dan mengubah sinkronisasi/backup/appops tanpa cadangan.

VoidDoze menggunakan Action manual yang mengubah tiga timer masuk idle. Tidak ada service atau hook boot. Perubahan disimpan bersama snapshot awal; pemulihan membandingkan nilai saat ini dengan nilai terakhir yang diterapkan sebelum menulis. Pengecualian GMS hanya dihapus lewat perintah system whitelist yang tersedia, tanpa menimpa pengecualian user.

## Menjalankan pemeriksaan lokal

```sh
python3 tests/check.py
```

Tes menjalankan skrip modul di BusyBox ash, menggunakan perintah Android tiruan dan direktori sementara. Installer disimulasikan dengan fungsi root manager tiruan; sumber root manager asli tidak dijalankan di host.

Yang diperiksa:

- Syntax ash semua skrip, termasuk entry point Magisk.
- Merge timer mempertahankan key ROM/pengguna yang tidak terkait.
- Snapshot awal tidak tertimpa pada Action berikutnya dan disalin saat upgrade.
- Restore ke nilai lama, termasuk setting yang awalnya belum ada (`null`).
- Setting yang diubah pihak lain tidak ditimpa saat apply/restore.
- Kegagalan menulis setting menyisakan snapshot untuk retry/pemulihan berikutnya.
- Pengecualian GMS user dihormati; perintah system whitelist tidak didukung dilewati.
- Status membedakan full system/user Doze exemption dengan system-excidle.
- Mode `gms` hanya menghapus pengecualian system GMS, mempertahankan setting timer global, dan bisa dipulihkan.
- Action menolak modul disabled; status saja tidak mengubah pengaturan atau membuat snapshot.
- Instalasi tidak menerapkan profil; ZIP tidak berisi service, hook boot, initrc, preinit, atau system.prop.
- Installer menolak API di bawah 23 dan instalasi di luar Android booted.
- ZIP berisi file eksplisit, metadata di root, permission skrip, checksum, serta byte yang dapat direproduksi.

## Batas hasil

Belum ada pengujian pada ponsel, install lewat root manager nyata, boot Android, pengukuran drain, kecepatan charging, atau ketepatan notifikasi/alarm. Ini bukan bukti kompatibilitas semua ROM/root manager. Pengujian Android/device tetap diperlukan sebelum mengklaim hasil baterai tertentu.

Tidak ada build/compile atau workflow CI dalam repository ini. ZIP adalah kompresi sumber teks saja. Tidak ada eksekusi boot, background daemon, runtime log file, scheduler, app tambahan, atau pemantauan layar. Uninstall menjalankan rollback hanya sebagai bagian dari tindakan penghapusan modul oleh pengguna.
