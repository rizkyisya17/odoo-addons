# Scrum Prompt — Odoo 20

Versi catatan **0.4.2** — daftar fitur tersedia di [CHANGELOG.md](CHANGELOG.md).

Modul berada di `D:\HIT\Odoo 20\odoo\odoo\custom_addons\scrum_prompt`.
Halaman HTML mandiri: **http://localhost:8021/scrum_prompt** (login Odoo diperlukan).
Tidak ada menu atau ikon aplikasi Scrum Prompt di backend Odoo. Desain chat memiliki
antarmuka ringkas berbahasa Inggris, contoh prompt, shortcut Ctrl+Enter, dan kartu hasil task yang responsif.

## Instalasi

1. Pada `D:\HIT\Odoo 20\odoo\odoo.conf`, ubah/tambahkan:

   ```ini
   addons_path = D:\HIT\Odoo 20\odoo\odoo\addons,D:\HIT\Odoo 20\odoo\addons,D:\HIT\Odoo 20\odoo\odoo\custom_addons
   ```

   Contoh terpisah tersedia di `odoo.conf.example`. Pertahankan konfigurasi database yang sudah ada.
2. Restart Odoo, aktifkan developer mode, Update Apps List, hapus filter **Apps**,
   cari **Scrum Prompt**, lalu install.
   Atau dari folder `odoo`, dengan Python environment Odoo yang sudah lengkap:

   ```powershell
   python odoo-bin -c odoo.conf -d NAMA_DATABASE -i scrum_prompt --stop-after-init
   ```

3. `/analyst` dapat diakses user internal; `/scrum` memerlukan akses **Project / User**
   atau **Project / Administrator**.
4. Buka **Settings → Scrum Prompt** sebagai administrator. **Wajib** isi URL API,
   API token/key, dan model, lalu **Save**. Chat menolak request sebelum ketiganya lengkap.
5. Buka langsung `/scrum_prompt` melalui browser.

URL API, token, dan model hanya berasal dari Settings database aktif. Tidak ada provider
atau model bawaan dalam kode. Pengaturan yang sudah tersimpan tetap dipertahankan.
Perubahan berlaku pada prompt berikutnya setelah **Save**, tanpa restart server.
Token disimpan server-side dan tidak dikirim ke halaman chat.

Addon standar/custom selalu dideteksi otomatis dari server Odoo aktif dan status installed
pada database yang dipakai. Tidak ada input path manual maupun preview path di Settings.
`NoteAI.txt` hanya catatan development, tidak ditampilkan di Settings dan tidak dibaca saat
chat berjalan. Aturan `/scrum` dan `/analyst` menjadi bagian dari kode modul.

Restart Odoo dan upgrade modul untuk menerapkan perubahan versi ini.
Alternatif upgrade dari folder `D:\HIT\Odoo 20\odoo`:

```powershell
python odoo-bin -c odoo.conf -d NAMA_DATABASE -u scrum_prompt --stop-after-init
```

Provider harus mendukung API OpenAI-compatible `chat/completions` dan JSON mode
(`response_format: json_object`). Base URL boleh host saja atau berakhiran `/v1`.

## Penggunaan

Pilih mode **Task /scrum** atau **Analisa /analyst** pada composer. Prefix juga dapat
diketik langsung; setiap pesan harus dimulai dengan salah satu command tersebut.
`/scrumpt` juga diterima sebagai alias `/scrum`; keduanya membuat task dengan hak
akses dan persyaratan assignee yang sama. Prefix lain tetap menghasilkan `Not Available`.
Prompt berbahasa Inggris memperoleh jawaban dalam bahasa Inggris; prompt Indonesia
memperoleh jawaban Indonesia. Ini mencakup analisa, judul/deskripsi task, pertanyaan
klarifikasi, dan konfirmasi pembuatan task. Nama field/model/project/user dipertahankan.

### Analisa alur Odoo

```text
/analyst Field gaji pada employee ditentukan dari mana? Jelaskan menu,
kondisi, model, dan alur kode dari hulu ke hilir pada Odoo ini.
```

- Hanya menampilkan analisa; tidak membuat task atau mengubah data bisnis.
- Source dibatasi ke addon **installed** yang digunakan server Odoo aktif. Metadata model/field
  dan menu runtime mengikuti akses user yang login serta perusahaan aktif.
- Jawaban menggunakan bahasa bisnis: label/string field di layar, nama model,
  asal nilai, urutan menu/langkah pengguna, persetujuan, syarat, dan dampak ke proses berikutnya.
  Tidak menampilkan nama method, nama teknis field, kode, XML ID, ID group, atau detail implementasi.
- Default jawaban singkat dalam 3–5 poin (sekitar maksimal 150 kata), langsung
  menjawab pertanyaan. Penjelasan lebih panjang hanya jika diminta user.
- Referensi file/baris tetap divalidasi terhadap source sebagai bukti internal;
  referensi tersebut tidak ditambahkan ke narasi jawaban user.
- Riwayat perubahan hanya dibahas jika diminta, menggunakan bukti Git lokal bila
  tersedia; penjelasan berupa dampak bisnis tanpa detail commit/file.
- Di luar Odoo aktif, field/modul yang tidak ditemukan, permintaan perubahan data,
  atau tidak ada referensi valid menghasilkan **Unavailable**.
- Data yang dibaca adalah metadata; nilai record bisnis atau nominal gaji tidak
  diambil otomatis. Percakapan disimpan untuk user pemiliknya.

### Membuat task developer

```text
/scrum Tambahkan approval diskon di atas 20% pada Sales Order.
Project Odoo, assign ke developer@example.com, tag Sales, deadline 2026-11-15.
```

- Setiap pesan pembuatan task, termasuk jawaban klarifikasi, harus diawali `/scrum` secara persis.
  `/SCRUM`, `/scrummy`, dan teks tanpa prefix menghasilkan **Not Available** tanpa memanggil AI.
- Assignee wajib; jika belum jelas, assistant bertanya sebelum membuat task.
  Contoh jawaban: `/scrum Assign ke developer@example.com`.
- Project default **Odoo**; jika project yang diminta belum ada, modul membuatnya
  menggunakan hak akses analyst. Jika izin tidak cukup, Odoo menampilkan error.
- User internal aktif dicocokkan dari nama lengkap atau login. Nama ambigu harus
  diperjelas. Hanya administrator Settings yang dapat membuat user baru, dan login
  berbentuk email harus disebutkan secara eksplisit. User baru hanya memperoleh
  akses Project User; tidak ada password atau undangan email otomatis. Administrator
  dapat mengatur akses login melalui pengaturan user Odoo.
- Tags dan deadline opsional. Deadline disimpan di akhir hari timezone user.
- Output berisi tautan task asli `project.task`, project, assignee, tags, deadline,
  dan deskripsi teknis yang dapat dibuka di kartu hasil.
- Chat menyimpan konteks selama halaman terbuka; refresh atau Chat baru memulai
  percakapan baru. Riwayat server hanya dapat dibaca pemilik dalam perusahaan aktif.
- Semua task dari satu respons dibuat dalam satu savepoint: kegagalan salah satu
  task membatalkan perubahan dari respons tersebut. Retry terakhir pada percakapan
  yang sama menggunakan ID permintaan yang sama tidak membuat task duplikat.

## Konteks source

**Deteksi addons otomatis** mengikuti namespace addon server Odoo aktif dan lokasi
manifest yang dipilih loader Odoo. Addon standar maupun custom otomatis disertakan
jika berstatus **installed** pada database sesi saat itu. Jika ada dua source dengan
nama modul sama, konteks memakai lokasi yang benar-benar dipilih Odoo.

Deteksi ini selalu aktif, tanpa path custom addon yang ditulis dalam kode modul.
`addons_path` pada konfigurasi server Odoo tetap diperlukan agar Odoo dapat menemukan
folder addon saat startup. Menambah folder addon baru pada server mengikuti mekanisme
konfigurasi dan restart Odoo; tidak perlu mengubah kode Scrum Prompt.

### Database aktif

Nama database **tidak perlu didefinisikan dalam modul**. Pembacaan metadata, chat,
konfigurasi AI, dan pembuatan task mengikuti database pada sesi Odoo (`env.cr.dbname`).
Settings menampilkan nama database sebagai informasi read-only. Pada instalasi dengan
beberapa database, pengaturan AI masing-masing database terpisah. Konfigurasi startup
Odoo seperti `db_name`/`dbfilter` tetap mengikuti kebutuhan server Anda.

Retriever `/scrum` membaca manifest addon terpasang dari path efektif tersebut, memilih hingga
6 addon relevan berdasarkan kata dalam percakapan, lalu membaca maksimal 4 file
Python/XML per addon dari folder models/views/controllers. Inventory dibatasi
8.000 karakter dan total konteks sekitar 32.000 karakter. Source terpilih dikirim
ke provider AI. Symlink dan file konfigurasi server tidak diikuti. Sistem ini bukan
indeks semantik penuh; istilah nama modul/model yang spesifik akan meningkatkan hasil.
Tidak ada data transaksi bisnis yang diambil otomatis dari database.

Retriever `/analyst` menelusuri file models/views/wizards/controllers/reports/data/security
pada addon terpasang (maksimal 6.000 file atau 24 MB). Sampai 18 excerpt berisi nomor baris
dipilih dari source relevan; bukti default dibatasi 24.000 karakter (termasuk riwayat Git lokal),
metadata runtime 8.000 karakter, dan riwayat percakapan yang dikirim 12.000 karakter.
Model/menu/view/security diambil bergantian; kondisi yang belum tercakup dinyatakan belum terverifikasi.
Alias istilah bisnis Indonesia seperti `gaji` -> `wage/salary` membantu penelusuran.
Restart Odoo, upgrade modul ke **20.0.1.3.2**, lalu refresh halaman untuk memakai perbaikan terbaru.

### Jika analyst lambat / timeout

Pada **Settings → Scrum Prompt**, tersedia **AI Timeout** (default 90 detik),
**Analyst Source Budget** (default 24.000 karakter, rentang 8.000–48.000), dan
**Analyst Reasoning Effort**. Default mengikuti provider tanpa asumsi nama model.
Pilih low/high/max hanya jika model/endpoint Anda mendukung `reasoning_effort`.
Jika provider merespons lambat, gunakan opsi reasoning lebih ringan yang didukungnya.

Riwayat chat dan metadata dipadatkan sebelum request. Persempit pertanyaan ke satu
field/proses jika source luas. Jika menaikkan timeout, pastikan batas request server
Odoo/proxy lebih panjang daripada timeout AI ditambah waktu pengambilan konteks.
Log `Scrum Prompt AI request` menunjukkan host, model, ukuran request dan durasi;
API key, isi source, prompt, dan jawaban tidak dicatat. Pesan error membedakan
timeout, DNS, TLS, HTTP provider, serta koneksi yang ditolak/terputus.

## Validasi

Tes offline tanpa Odoo/dependency eksternal, jalankan dari `D:\HIT\Odoo 20`:

```powershell
python -m unittest discover -s odoo/odoo/custom_addons/scrum_prompt/checks -v
node --check odoo/odoo/custom_addons/scrum_prompt/static/src/chat.js
node odoo/odoo/custom_addons/scrum_prompt/checks/test_chat.js
```

Tes integrasi memakai database Odoo **pengujian** dan dependency Odoo lengkap,
jalankan dari `D:\HIT\Odoo 20\odoo`:

```powershell
python odoo-bin -c odoo.conf -d DB_TEST -i scrum_prompt --test-enable --test-tags /scrum_prompt --stop-after-init
```

Tes mem-mock provider AI sehingga tidak memakai API key/kredit. Untuk uji nyata,
gunakan prompt tanpa assignee, jawab klarifikasi dengan `/scrum`, dan pastikan task
ditampilkan di Project. Tes provider nyata membuat task dan menggunakan kredit AI.
