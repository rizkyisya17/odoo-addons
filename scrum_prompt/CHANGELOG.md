# Catatan Versi Scrum Prompt

## 0.4.2 — 24 November 2026

- `/scrumpt` diterima sebagai alias `/scrum`, termasuk validasi frontend, izin Project, dan pembuatan task.
- Jawaban `/analyst` dipersingkat menjadi 3–5 poin bisnis yang langsung menjawab pertanyaan.
- Bahasa jawaban, judul/deskripsi task, klarifikasi assignee, dan konfirmasi task mengikuti prompt Inggris/Indonesia.
- Jawaban lanjutan berupa nama singkat mengikuti bahasa percakapan sebelumnya.

Versi teknis manifest Odoo: **20.0.1.3.2**.

## 0.4.1 — 24 November 2026

- Halaman chat disederhanakan dengan judul "Scrum Prompt use /scrum or /analyst".
- Panel panduan sidebar dan pengingat awalan command dihapus.
- Teks antarmuka dan contoh prompt menggunakan bahasa Inggris; tombol kirim menjadi "Enter".
- Validasi command, mode analyst/scrum, dan shortcut Ctrl+Enter tetap tersedia.

Versi teknis manifest Odoo: **20.0.1.3.1**.

## 0.4 — 28 Oktober 2026

- Settings disederhanakan: preview path, daftar lokasi addon, path manual, dan pengaturan NoteAI dihapus.
- Deteksi addon selalu otomatis dari server Odoo aktif; tidak ada path custom addon bawaan dalam kode modul.
- NoteAI menjadi catatan development saja dan tidak dibaca saat chat berjalan.
- URL API, token, dan model wajib diisi di Settings sebelum chat dapat dipakai.
- Tidak ada provider/model bawaan atau pemilihan reasoning berdasarkan nama model di kode.
- Pengaturan AI yang sudah tersimpan dipertahankan. Database tetap mengikuti sesi Odoo aktif.

Versi teknis manifest Odoo: **20.0.1.3.0**.

## 0.3 — 26 Oktober 2026

- Token/API key, API URL, model, dan opsi AI dikelola dari Settings per database.
- NoteAI hanya berisi panduan prompt; credentials lama di Settings tetap dipertahankan.
- Deteksi otomatis path addon standar/custom dari server Odoo aktif.
- Konteks hanya menyertakan addon installed pada database aktif dan lokasi source yang benar-benar dipakai Odoo.
- Settings menampilkan nama database aktif, path efektif, serta daftar/jumlah addon.
- Mode path manual tetap tersedia bila deteksi otomatis dimatikan.
- Nama database tidak perlu diisi di modul; mengikuti database sesi Odoo.

Versi teknis manifest Odoo: **20.0.1.2.0**.

## 0.2.2 — 26 Oktober 2026

- Jawaban `/analyst` menggunakan bahasa bisnis, label field di layar, dan nama model.
- Menjelaskan asal nilai, menu, langkah pengguna, syarat, dan dampak ke proses berikutnya.
- Detail kode dan referensi file/baris disimpan untuk verifikasi internal, tidak ditambahkan ke narasi user.
- Panduan NoteAI dan contoh prompt disesuaikan. `/scrum` tetap menghasilkan task teknis developer.

Versi teknis manifest Odoo: **20.0.1.1.2**.

## 0.2.1 — 26 Oktober 2026

- Perbaikan timeout `/analyst`: konteks source diperkecil dan metadata/riwayat chat dibatasi.
- Bukti model, menu, view, dan security diambil bergantian agar konteks ringkas tetap berguna.
- Pengaturan AI Timeout (default 90 detik), Analyst Source Budget (default 24.000 karakter),
  dan Analyst Reasoning Effort (Auto: low pada GLM-5.3).
- Pesan terpisah untuk timeout, DNS, TLS, koneksi terputus, HTTP provider, dan output yang terpotong.
- Log diagnostik hanya berisi durasi dan ukuran request, tanpa API key atau isi prompt/source.

Versi teknis manifest Odoo: **20.0.1.1.1**.

## 0.2 — 26 Oktober 2026

- `/analyst` untuk analisa flow bisnis/kode tanpa membuat task atau mengubah data bisnis.
- Penelusuran field/model dari hulu ke hilir, beserta menu, kondisi, dan referensi file/baris.
- Bukti hanya dari addon terpasang pada path konfigurasi dan metadata yang dapat diakses user.
- Riwayat perubahan kode dari Git lokal jika tersedia; tidak mengarang riwayat yang tidak ada.
- Permintaan analyst di luar konteks menghasilkan `Unavailable`.
- Pilihan mode Task/Analisa pada halaman chat; konteks dan panduan NoteAI dipisah per mode.
- Data analisa berupa metadata; nilai record transaksi/personal tidak dibaca otomatis.

Versi teknis manifest Odoo: **20.0.1.1.0**.

## 0.1 — 26 Oktober 2026

- Halaman chat HTML custom di `/scrum_prompt`, tanpa menu aplikasi Odoo.
- Prompt wajib diawali `/scrum`; selain itu menampilkan `Not Available`.
- Integrasi AI dengan pengaturan URL, API key, dan model.
- Panduan prompt dari `NoteAI.txt` dan konteks source addon standar/custom.
- Terjemahan kebutuhan bisnis menjadi spesifikasi teknis developer.
- Pembuatan task langsung di `project.task`, dengan tautan dan deskripsi hasil.
- Project default **Odoo**; project baru dapat dibuat sesuai hak akses.
- Assignee wajib, dengan tanya balik jika belum jelas; user baru hanya dibuat oleh administrator.
- Tags dan deadline opsional.
- Contoh prompt, chat baru, dan shortcut Ctrl+Enter.
- Akses mengikuti login, hak akses, dan perusahaan aktif di Odoo.

Catatan: versi ini membuat task developer. Perubahan field, kode, atau fitur bisnis
yang dijelaskan dalam task belum diterapkan otomatis ke Odoo.

Versi catatan: **0.1**. Versi teknis manifest Odoo: **20.0.1.0.4**.
