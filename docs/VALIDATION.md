# Validasi VoidDoze 1.1.0

## Perubahan yang diperiksa

Implementasi sebelumnya mengubah XML modul lain, menonaktifkan komponen GMS, menulis OOM score, dan mengganti seluruh `device_idle_constants`. Uninstall menghapus seluruh setting tersebut dan mengubah sinkronisasi/backup/appops tanpa cadangan.

VoidDoze membuat overlay XML saat instalasi dan memakai Action manual untuk timer global, allowlist GMS, serta dua receiver Device Admin. Tidak ada service atau hook boot. Perubahan runtime disimpan bersama snapshot awal dan dipulihkan secara kondisional. Overlay merupakan file systemless dan dilepas root manager ketika modul dinonaktifkan/dihapus.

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
- Pengecualian Doze system/user GMS dihapus dan dipulihkan dari snapshot terpisah; perintah system yang tidak didukung dilaporkan.
- Status membedakan full system/user Doze exemption dengan system-excidle.
- Mode `gms` menghapus pengecualian runtime system/user GMS tanpa menyentuh timer dan bisa dipulihkan.
- Key DeviceConfig digabung per key, diverifikasi setelah ditulis, dan dipulihkan atau dibiarkan jika ada konflik.
- Parameter Android 15 `light_idle_to_initial_flex` disetel bersama key lama `light_pre_idle_to`.
- XML transformer menghapus hanya tag allowlist GMS yang didukung, mempertahankan entri paket lain, comment, dan XML unrelated.
- XML overlay installer dibuat dari input fixture dan menyimpan file asal untuk upgrade.
- Action menonaktifkan dua receiver untuk multi-user dan tidak mengubah receiver yang sejak awal disabled.
- Action menolak modul disabled; status saja tidak mengubah pengaturan atau membuat snapshot.
- Instalasi tidak menerapkan profil; ZIP tidak berisi service, hook boot, initrc, preinit, atau system.prop.
- Installer menolak API di bawah 23 dan instalasi di luar Android booted.
- ZIP berisi file eksplisit, metadata di root, permission skrip, checksum, serta byte yang dapat direproduksi.

## Batas hasil

Belum ada pengujian pada ponsel Android 15, install lewat root manager nyata, boot/mount overlay Android, pengukuran drain, kecepatan charging, atau ketepatan notifikasi/alarm. Simulasi DeviceConfig menguji mekanisme skrip, bukan perilaku DeviceIdleController sungguhan. Ini bukan bukti kompatibilitas semua ROM/root manager.

Tidak ada build/compile atau workflow CI dalam repository ini. ZIP adalah kompresi sumber teks saja. Tidak ada eksekusi boot, background daemon, runtime log file, scheduler, app tambahan, atau pemantauan layar. Uninstall menjalankan rollback hanya sebagai bagian dari tindakan penghapusan modul oleh pengguna.
