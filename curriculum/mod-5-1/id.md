---
title: Misi Perusahaan Besar: KopiKu Tumbuh Menjadi 500 Toko
duration: satu atau dua malam per misi
summary: Enam misi opsional untuk dikerjakan setelah capstone. KopiKu kini punya 500 toko dan beberapa tim data, dan masalah jenis baru muncul: uji coba yang tidak boleh menyentuh laporan asli, data pelanggan yang bisa dilihat terlalu banyak orang, tabel yang dipakai lima tim dan harus Anda ubah, tagihan cloud yang jauh terlalu tinggi, insiden di malam hari, dan kepindahan ke warehouse baru. Anda mendapat aturan dan pemeriksa; solusinya Anda tulis di komputer sendiri, gratis.
why: Proyek kecil mengajari Anda membuat pipeline berjalan. Di perusahaan besar, sebagian besar pipeline sudah berjalan. Yang sulit adalah mengubahnya tanpa merusak pekerjaan orang lain. Pewawancara menanyakan hal ini, dan tidak banyak kursus pemula yang memberi kesempatan melatihnya.
---

## @outcomes
- Menjalankan satu pipeline di dua environment, dev dan produksi, dengan semua perbedaan di file config
- Menahan proses di produksi sampai kode dan config yang persis sama lulus di dev
- Memberi setiap pekerjaan di perusahaan persis akses yang dibutuhkan di PostgreSQL, dan membuktikan apa yang tidak bisa dilihat setiap orang
- Mengganti kolom yang dipakai lima tim, selangkah demi selangkah, tanpa merusak pekerjaan siapa pun
- Menemukan query yang paling mahal, memangkas tagihan 95% atau lebih, dan membuktikan bahwa semua jawaban tetap sama
- Menangani insiden data dari telepon pertama sampai laporan: menemukan penyebabnya, memperbaiki pipeline, memuat ulang hari yang rusak
- Memindahkan laporan ke warehouse baru dan membuktikan lewat perbandingan otomatis bahwa setiap angka sama
- Menjelaskan kepada pewawancara bagaimana perubahan berjalan dari laptop Anda ke produksi, dan apa yang menghentikan perubahan yang buruk

## @prereq
Selesaikan minimal satu capstone dulu (4.1 paling cocok). Anda perlu Modul 0.1 (virtual environment), 1.2 (idempotensi, opsi command line), 2.1 (DuckDB), dan 2.5 (quality gate). Misi 2 juga memakai 1.3 (PostgreSQL), dan misi 4 memakai 2.6 (cara warehouse menagih). Semuanya berjalan di komputer Anda sendiri. Anda tidak perlu akun cloud dan tidak ada biaya.

## @lesson Cara kerja misi {optional}
> **Intinya:** setiap misi adalah satu masalah dari perusahaan besar. Anda mendapat aturan, file awal, dan pemeriksa. Solusinya Anda tulis sendiri.

KopiKu mulai dari satu toko. Sekarang tokonya **500**. Ada tim data, tim keuangan, dan tim pemasaran, dan semuanya membaca tabel yang sama. Kalau ada yang rusak, itu bukan lagi masalah Anda sendiri.

Misi ini **opsional**. Kursus utama sudah lengkap tanpanya. Setiap misi berdiri sendiri, jadi Anda boleh berhenti setelah misi mana pun.

Siapkan sekali saja, dari folder kursus:

```bash
cd ~/projects/DECourse && source venv/bin/activate
pip install -r labs/mod-5-1/requirements.txt
python3 labs/mod-5-1/fetch_data.py          # membuat data penjualan tiga hari untuk 500 toko
mkdir -p ~/bigco && cp -r labs/mod-5-1/starter/m1 ~/bigco/
python3 labs/mod-5-1/check.py ~/bigco --mission 1
```

Perintah terakhir menjalankan pemeriksa pada file awal yang belum diubah. Hasilnya harus gagal: Anda belum menulis apa pun. Anda akan melihat tiga baris `FAIL` dan `Summary: 1 passed, 3 failed`.

Pemeriksa menyalin file Anda ke folder terpisah, menjalankannya di sana, lalu membandingkan hasilnya dengan angka yang ia hitung sendiri. File Anda tidak pernah diubah. Kalau Anda buntu lebih dari 30 menit, minta petunjuk dengan `--hint 1`, lalu 2, lalu 3.

:::ask Pemeriksa mencetak FAIL pada file awal yang belum diubah. Apa artinya?
@options
ada yang kurang di komputer Anda, jadi instal ulang Python
* tidak ada yang salah: Anda belum menulis solusinya
pemeriksanya rusak dan misi ini sebaiknya dilewati
@why
Hasil merah sebelum mulai itu wajar, dan berguna: ia membuktikan bahwa pemeriksa bisa gagal. Kalau sekarang sudah hijau, hasil hijau nanti tidak berarti apa-apa.
:::

## @lesson Misi 1: tempat yang aman untuk salah {optional}
> **Intinya:** Anda menjalankan pipeline yang sama di dua tempat. **Dev** kecil dan aman. **Produksi** (prod) berisi laporan asli. Perubahan boleh masuk ke prod hanya setelah lulus di dev.

### Ceritanya
Hari Senin seorang rekan mencoba perubahan kecil di pipeline penjualan. Database-nya cuma satu, jadi uji coba itu menulis ke database asli. Pukul sembilan tim keuangan membuka laporannya: setengah pendapatan hilang. Rekan itu tidak melakukan hal yang aneh. Perusahaannya memang **tidak punya tempat yang aman untuk salah**.

### Tiga gagasan
**1. Satu kode, dua environment.** **Environment** adalah tempat lengkap untuk menjalankan sesuatu: database sendiri, pengaturan sendiri. Anda tidak menulis "versi dev" dan "versi prod" dari kodenya. Kalau begitu, Anda menguji satu program lalu menjalankan program yang lain. Anda menulis **satu** program dan memberi tahu ia harus berjalan di mana:

```bash
python pipeline.py --env dev  --input sales_2026-03-01.csv --home HOME
python pipeline.py --env prod --input sales_2026-03-01.csv --home HOME
```

**2. Perbedaannya tinggal di file config.** Di dalam kode tidak ada path database. Kode membaca `config.json` dan mengambil bagian untuk environment-nya:

```json
{
  "dev":  {"database": "dev/sales.duckdb",  "max_store_id": 50,   "max_reject_rate": 0.02},
  "prod": {"database": "prod/sales.duckdb", "max_store_id": null, "max_reject_rate": 0.02}
}
```

Dev bekerja dengan 50 toko, bukan 500, sehingga uji coba cepat dan murah. `null` berarti "tanpa batas".

**3. Tiket membuka pintu ke prod.** Setelah proses dev berhasil, pipeline menulis **tiket rilis**. Tiket itu berisi **sidik jari** (fingerprint) dari kode dan config yang lulus: sebuah SHA-256, yang Anda kenal dari hash di Modul 1.4. Kalau Anda mengubah satu huruf saja di salah satu file, sidik jarinya berubah, tiket lama tidak cocok lagi, dan prod tetap tertutup sampai dev lulus lagi.

:::ask Mengapa --env tidak punya nilai bawaan, misalnya dev kalau tidak diisi?
@options
karena argparse tidak bisa memberi nilai bawaan pada opsi
* karena Anda harus selalu menyebut tempat mana yang dimaksud
karena nilai bawaan membuat pipeline jauh lebih lambat
@why
Dengan nilai bawaan, opsi yang terlupa akan memilih sendiri secara diam-diam. Kalau bawaannya prod, uji coba mengenai laporan asli. Kalau bawaannya dev, proses malam menulis ke tempat yang salah dan tidak ada yang sadar. Error lebih baik daripada tebakan.
:::

:::drill python Pilih pengaturannya
Tulis `settings_for(config, env)`. Fungsi ini mengembalikan pengaturan `env` dari dictionary `config`. Kalau `env` tidak ada di `config` (juga kalau nilainya `None`), ia memunculkan `ValueError`: jangan pernah menebak.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("settings_for") ## Definisikan settings_for(config, env).
settings_for({"dev": {"db": "a"}, "prod": {"db": "b"}}, "prod") == {"db": "b"} ## Pengaturan prod.
settings_for({"dev": {"db": "a"}, "prod": {"db": "b"}}, "dev") == {"db": "a"} ## Pengaturan dev.
raises_error(ValueError, settings_for, {"dev": {}}, "production") == True ## Nama yang tidak dikenal adalah error.
raises_error(ValueError, settings_for, {"dev": {}}, None) == True ## Nama yang kosong juga error.
@hint
`if env not in config:` juga berlaku untuk `None`. Lalu `raise ValueError(...)`.
@solution
def settings_for(config, env):
    if env not in config:
        raise ValueError(f"unknown environment: {env}")
    return config[env]
:::

:::drill python Bolehkah proses ini mulai?
Tulis `may_run(env, fingerprint, tickets)`. `tickets` adalah list sidik jari yang sudah lulus di dev. Dev selalu boleh berjalan. Prod hanya boleh berjalan kalau sidik jarinya ada di list. Kembalikan `True` atau `False`.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("may_run") ## Definisikan may_run(env, fingerprint, tickets).
may_run("dev", "aa11", []) == True ## Dev selalu terbuka.
may_run("prod", "aa11", []) == False ## Belum ada yang lulus.
may_run("prod", "aa11", ["aa11"]) == True ## Persis kode ini sudah lulus.
may_run("prod", "bb22", ["aa11"]) == False ## Kodenya diubah setelah diuji.
@hint
Dua kasus dengan `or`: environment-nya dev, atau sidik jarinya ada di list.
@solution
def may_run(env, fingerprint, tickets):
    return env == "dev" or fingerprint in tickets
:::

:::talk Perubahannya cuma satu baris
@teacher Versi baru Anda lulus di dev pagi ini, jadi tiketnya ada. Tepat sebelum menjalankan prod, Anda melihat salah ketik di pesan log dan memperbaikinya. Satu kata, di satu baris.
@ask Anda menjalankan prod. Apa yang seharusnya terjadi?
@choice Berjalan, karena pesan log tidak bisa mengubah angka | Untuk perubahan ini Anda mungkin benar. Tetapi siapa yang menentukan perubahan mana yang terlalu kecil untuk diuji? Banyak insiden malam berawal dari "cuma satu baris". Coba lagi.
@choice * Ditolak, karena persis kode ini belum pernah lulus di dev | Ya. Sidik jarinya berbeda, jadi tiketnya tidak cocok. Anda menjalankan dev lagi, hanya beberapa detik, dan prod terbuka.
@choice Berjalan, tetapi mencetak peringatan soal file yang berubah | Pukul tiga pagi tidak ada yang membaca peringatan. Aturan yang hanya memperingatkan bukanlah gerbang. Coba lagi.
@teacher Gerbang ini tidak menilai perubahan Anda. Ia mengajukan satu pertanyaan sederhana: apakah persis ini yang lulus? Karena itu ia juga adil: berlaku sama untuk rekan yang paling baru dan yang paling senior.
:::

### Enam aturan
Aturan ini juga ada di bagian atas file awal. Pemeriksa menguji setiap aturan.

1. `--env` wajib diisi: `dev` atau `prod`. Kosong atau tidak dikenal: exit code `2`, dan tidak ada yang ditulis.
2. Semua perbedaan di antara keduanya berasal dari `config.json`. Tidak ada path dan tidak ada batas toko di dalam kode.
3. Tabelnya `daily_store_sales(store_id, sale_date, orders, revenue_idr)`. Menjalankan satu hari dua kali menghasilkan baris yang sama.
4. Sebuah penjualan ditolak kalau `total_idr` bukan bilangan bulat di atas 0. Kalau yang ditolak lebih dari `max_reject_rate`: exit code `3`, dan database tidak disentuh.
5. Setelah proses dev berhasil, tulis `HOME/releases/<fingerprint>.json`.
6. Prod tanpa tiket untuk sidik jarinya sendiri: exit code `4`, dan prod tidak disentuh.

Perhatikan urutannya. Aturan 1, 6, dan 4 adalah alasan untuk **berhenti**. Semuanya diperiksa sebelum penulisan pertama. "Tolak dulu, tulis terakhir" adalah kebiasaan baik untuk setiap pipeline.

> 💡 **Jeda latihan:** tulis aturan 1 dan aturan 2 sekarang, lalu jalankan `python3 labs/mod-5-1/check.py ~/bigco --mission 1`. Empat baris pertama seharusnya `PASS`. Lalu lanjutkan dengan aturan 6, 4, 3, dan 5.

### Cara perusahaan besar melakukannya
Gagasannya sama, alatnya lebih besar. Kode disimpan di Git. Sebuah pull request memulai pengujian otomatis (**CI**, Modul 1.2). Setelah ditinjau, sebuah alat membuat rilisnya dan memasangnya di environment bernama **staging**, yaitu salinan prod, lalu di prod. Itulah **CD**, continuous delivery. Tiket Anda berperan sebagai tanda centang hijau, dan sidik jari Anda berperan sebagai ID commit Git.

Ada satu perbedaan penting: di perusahaan sungguhan, seseorang sama sekali tidak bisa menulis ke prod dengan login pribadi. Hanya alat deployment yang bisa. Di misi ini seseorang bisa menulis tiket palsu dengan tangan. Gerbang ini melindungi dari kesalahan, bukan dari orang yang sengaja curang.

**Yang kini bisa Anda katakan saat wawancara:** "Saya menjalankan satu pipeline di dev dan prod dengan semua perbedaan di config. Proses prod ditolak kecuali sidik jari dari persis kode dan config itu sudah lulus di dev, dan saya menguji bahwa perubahan config menutup gerbangnya lagi."

## @lesson Misi 2: siapa boleh melihat apa {optional}
> **Intinya:** hari ini setiap login di KopiKu bisa membaca semua nomor telepon dan menghapus semua penjualan. Anda menutup semuanya dulu, lalu membuka persis apa yang dibutuhkan setiap pekerjaan. Ini disebut **least privilege** (hak akses minimum).

### Ceritanya
Seorang mahasiswa magang di tim pemasaran. Pada hari kedua ia membuka tabel pelanggan, sekadar melihat-lihat, dan menemukan nama, nomor telepon, dan tanggal lahir semua pelanggan. Tidak ada yang diretas. Bertahun-tahun lalu, ketika KopiKu baru punya satu toko, seseorang menulis "semua orang boleh melakukan semuanya" karena itu mudah. Tidak ada yang pernah mengubahnya.

Data pribadi dilindungi undang-undang, di Indonesia (UU PDP) dan di banyak negara lain. "Tidak ada yang sadar" bukan alasan. Jadi tim data mendapat tugas ini.

### Persiapan
Misi ini memakai PostgreSQL sungguhan. Pemeriksa menjalankan satu PostgreSQL kecil yang terpisah dan membuangnya setelah selesai.

```bash
pip install -r labs/mod-5-1/requirements.txt
cp -r labs/mod-5-1/starter/m2 ~/bigco/
python3 labs/mod-5-1/check.py ~/bigco --mission 2
```

Anda akan melihat `Summary: 6 passed, 14 failed`. (Di Python 3.14 tidak ada PostgreSQL bawaan. Jalankan `python3 scripts/doctor.py mod-5-1`: perintah Docker-nya ditampilkan di sana.)

Ada juga alat bantu kecil. Ia menjalankan satu query **sebagai salah satu orang di KopiKu**, sehingga Anda melihat apa yang mereka lihat:

> 🛠 **Coba sendiri (5 menit, di terminal Anda).** Dewi adalah analis. Minta data pelanggan dengan login Dewi, dengan hak akses hari ini:
> `python3 labs/mod-5-1/ask_as.py ~/bigco kopiku_dewi "SELECT full_name, email FROM crm.customers LIMIT 2" --today`
> **Seharusnya Anda melihat:** dua nama beserta alamat email-nya. Setelah misi Anda selesai, jalankan baris yang sama tanpa `--today`: jawabannya `permission denied for schema crm`.

### Empat gagasan
**1. Beri hak kepada pekerjaan, bukan kepada orang.** Di PostgreSQL, login dan grup sama-sama disebut **role**. KopiKu punya empat grup: `kopiku_loader`, `kopiku_analyst`, `kopiku_support`, dan `kopiku_manager`. Orang menjadi anggota grup. Analis baru masuk ke grup dan dalam satu detik punya akses yang tepat. Orang yang pindah tim keluar dari grup, dan tidak ada hak yang tertinggal.

**2. Tutup dulu, baru buka.** `GRANT` membuka dan `REVOKE` menutup. `PUBLIC` adalah nama khusus: artinya setiap login, termasuk yang baru dibuat besok. Untuk membaca tabel, sebuah role perlu **dua** hak: `USAGE` pada schema (pintu gedung) dan `SELECT` pada tabel (pintu ruangan).

```sql
REVOKE ALL ON ALL TABLES IN SCHEMA crm FROM PUBLIC;
GRANT USAGE ON SCHEMA crm TO kopiku_support;
```

Ada satu pintu tersembunyi. `ALTER DEFAULT PRIVILEGES` menentukan siapa yang boleh memakai tabel yang **belum ada**. Di database KopiKu, aturan ini membuka setiap tabel baru untuk semua orang. Kalau Anda hanya menutup tabel yang ada hari ini, masalahnya kembali besok.

**3. Tampilkan lebih sedikit kolom.** Analis ingin tahu berapa banyak pelanggan yang tinggal di Bandung, dan berapa umur mereka. Untuk itu tidak ada yang butuh nama atau nomor telepon. Ada dua alat:
- Sebuah **view** yang hanya berisi kolom aman. View biasa berjalan dengan hak **pemiliknya**, sehingga analis bisa membaca view tanpa hak apa pun pada tabel di belakangnya.
- Hak atas **beberapa kolom**: `GRANT SELECT (customer_id, full_name) ON crm.customers TO ...`. Dengan begitu `SELECT *` gagal, dan hanya kolom yang disebut yang bisa dibaca.

**4. Tampilkan lebih sedikit baris.** Manajer toko 3 hanya boleh melihat penjualan toko 3. Anda bisa membuat satu view per toko, tetapi nanti ada 500 view. **Row-level security** (keamanan tingkat baris) melakukannya dengan satu aturan, yaitu **policy**. Database menambahkan policy itu ke setiap query, apa pun yang ditulis pengguna:

```sql
ALTER TABLE sales.sales ENABLE ROW LEVEL SECURITY;
CREATE POLICY manager_own_stores ON sales.sales FOR SELECT TO kopiku_manager
    USING (store_id IN (SELECT m.store_id FROM sales.store_managers AS m WHERE m.login = current_user));
```

`current_user` adalah login yang bertanya. Hati-hati dengan baris pertama: begitu row-level security aktif, grup yang **tidak punya** policy melihat nol baris, dan tidak ada pesan error.

:::ask Anda mengaktifkan row-level security untuk sales.sales dan hanya menulis policy untuk manajer. Apa yang sekarang dilihat analis?
@options
semua baris, karena policy itu hanya tentang manajer
error yang berbunyi permission denied
* nol baris, dan sama sekali tidak ada error
@why
Dengan row-level security aktif, semuanya tersembunyi kecuali ada policy yang menampilkannya. Analis masih punya SELECT, jadi tidak ada error, hanya jawaban kosong. Dashboard akan menampilkan 0 penjualan. Karena itu setiap grup yang memakai tabel ini perlu policy sendiri.
:::

:::drill python Baris yang boleh dilihat manajer
Policy adalah filter yang ditambahkan database untuk Anda. Buat filter yang sama di Python. `sales` adalah list berisi dictionary dengan `store_id`. `managers` adalah list berisi pasangan `(login, store_id)`. Tulis `visible_sales(sales, managers, login)`: fungsi ini hanya mengembalikan penjualan dari toko milik login tersebut.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("visible_sales") ## Definisikan visible_sales(sales, managers, login).
visible_sales([{"store_id": 1}, {"store_id": 3}], [("ani", 1), ("budi", 3)], "ani") == [{"store_id": 1}] ## Ani melihat toko 1.
visible_sales([{"store_id": 1}, {"store_id": 2}, {"store_id": 3}], [("ani", 1), ("ani", 2)], "ani") == [{"store_id": 1}, {"store_id": 2}] ## Satu manajer bisa punya dua toko.
visible_sales([{"store_id": 1}], [("ani", 1)], "rudi") == [] ## Tidak ada di daftar: tidak ada baris.
@hint
Kumpulkan dulu toko milik login ini ke dalam sebuah set. Lalu simpan penjualan yang `store_id`-nya ada di set itu.
@solution
def visible_sales(sales, managers, login):
    stores = {store for name, store in managers if name == login}
    return [s for s in sales if s["store_id"] in stores]
:::

:::drill python Yang boleh diketahui analis tentang pelanggan
Tulis `safe_customer(customer)`. Fungsi ini menerima dictionary dengan `customer_id`, `full_name`, `phone`, `birth_date` (teks seperti `"1990-05-17"`), dan `city`. Ia mengembalikan dictionary **baru** yang hanya berisi `customer_id`, `city`, dan `birth_year` (bilangan bulat).
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("safe_customer") ## Definisikan safe_customer(customer).
safe_customer({"customer_id": 7, "full_name": "Customer 7", "phone": "+62800", "birth_date": "1990-05-17", "city": "Medan"}) == {"customer_id": 7, "city": "Medan", "birth_year": 1990} ## Tiga field, dan tahunnya berupa angka.
"email" not in safe_customer({"customer_id": 7, "full_name": "x", "phone": "x", "birth_date": "1990-05-17", "city": "Medan", "email": "x@example.com"}) ## Kolom baru di sumber tidak boleh ikut bocor.
@hint
Sebutkan field yang Anda inginkan. Jangan menyalin dictionary lalu menghapus field: field baru akan lolos. Tahunnya adalah `int(customer["birth_date"][:4])`.
@solution
def safe_customer(customer):
    return {"customer_id": customer["customer_id"], "city": customer["city"], "birth_year": int(customer["birth_date"][:4])}
:::

:::talk Nomor telepon yang di-hash
@teacher Tim pemasaran ingin mengenali pelanggan yang sama di dua sistem. Seorang rekan berkata: "Masukkan saja hash MD5 dari nomor teleponnya ke view yang aman. Tidak ada yang bisa mengubah hash kembali menjadi nomor."
@ask Apa jawaban Anda?
@choice Ide bagus: hash tidak bisa dibalik, jadi datanya anonim | Benar bahwa hash tidak bisa dihitung mundur. Tetapi bayangkan seseorang yang punya komputer dan daftar semua nomor telepon yang mungkin. Coba lagi.
@choice * Jangan: seseorang bisa meng-hash semua nomor yang mungkin lalu mencocokkannya | Tepat. Bagi komputer, jumlah nomor telepon yang mungkin tidak banyak. Ia meng-hash semuanya lalu mencari nomor Anda. Hash dari nomor telepon tetap data pribadi.
@choice Lebih baik pakai SHA-256, karena MD5 sudah tua dan lemah | SHA-256 lebih kuat dalam hal lain, tetapi triknya tetap sama: hash semua nomor yang mungkin lalu cocokkan. Coba lagi.
@teacher Kalau dua sistem harus mengenali satu pelanggan, pakai nomor yang tidak berarti apa-apa di luar KopiKu, misalnya `customer_id`. Atau pakai hash dengan kunci rahasia, dan jauhkan kunci itu dari para analis.
:::

### Enam aturan
Teks lengkapnya ada di bagian atas `~/bigco/m2/grants.sql`. Singkatnya:

1. File ini bisa dijalankan dua kali. Hak diberikan kepada grup, tidak pernah kepada orang atau `PUBLIC`.
2. Tutup semua yang terbuka hari ini, juga untuk tabel baru. Ada satu orang yang punya hak sisa: temukan di `m2_setup.sql`.
3. Loader menambahkan pelanggan dan penjualan. Ia tidak bisa membaca, mengubah, atau menghapus.
4. Analis membaca semua penjualan, dan view `mart.customers_safe(customer_id, city, birth_year)`.
5. Support membaca `customer_id`, `full_name`, dan `phone`, tidak lebih.
6. Manajer hanya membaca penjualan dari toko yang tercatat untuk login-nya di `sales.store_managers`, dan tidak bisa mengubah daftar itu.

> 💡 **Jeda latihan:** buka `labs/mod-5-1/m2_setup.sql` dan baca sepuluh baris terakhir. Untuk setiap `GRANT`, ucapkan siapa mendapat apa. Lalu tulis aturan 2 dan jalankan pemeriksa sebelum Anda membuka apa pun.

### Cara perusahaan besar melakukannya
Snowflake, BigQuery, dan Databricks punya gagasan yang sama dengan nama lain: masking policy untuk kolom, row access policy untuk baris, dan grup yang berasal dari sistem login perusahaan. Hak akses disimpan di Git, seperti `grants.sql` Anda, dan setiap perubahan harus ditinjau. Beberapa kali setahun seseorang meminta daftar "siapa bisa melihat apa", lalu membandingkannya dengan kebutuhan setiap pekerjaan.

**Yang kini bisa Anda katakan saat wawancara:** "Saya mengganti akses terbuka dengan least privilege di PostgreSQL: hak hanya untuk grup, view tanpa data pribadi, hak per kolom untuk support, dan row-level security sehingga setiap manajer hanya melihat tokonya sendiri. Saya mengujinya dengan login sebagai setiap orang, dan saya juga menguji apa yang tidak boleh mereka lihat."

## @lesson Misi 3: mengubah tabel yang dipakai lima tim {optional}
> **Intinya:** tabel bersama tidak pernah diubah dalam satu lompatan. Anda **menambah** kolom baru, **mengisinya**, membiarkan setiap tim **pindah**, dan baru setelah itu **membuang** yang lama. Setelah setiap langkah, semuanya tetap berjalan.

### Ceritanya
Programmer pertama KopiKu menyimpan total pesanan sebagai teks: `Rp 25.000`. Setiap tim yang ingin menghitungnya perlu ekspresi panjang untuk mengubah teks itu menjadi angka. Anda menginginkan kolom angka sungguhan, `total_idr`.

"Gampang," kata seorang rekan, "nanti malam saya ganti nama kolomnya." Tetapi lima tim membaca tabel ini, dan sebuah program menulis ke dalamnya setiap menit. Kalau nama kolom diganti pukul 22.00, program itu berhenti pukul 22.01, dan pukul 9.00 lima laporan rusak. Tidak ada yang berbuat salah. Mereka memakai apa yang kemarin masih ada.

Tabel yang dibaca orang lain adalah sebuah **janji**. Anda boleh mengubahnya, tetapi tidak mendadak.

### Persiapan
```bash
cp -r labs/mod-5-1/starter/m3 ~/bigco/
python3 labs/mod-5-1/check.py ~/bigco --mission 3
```

Anda akan melihat `Summary: 1 passed, 1 failed`. Misi ini hanya perlu DuckDB. Sebuah alat bantu menjalankan file Anda pada database latihan yang baru, sehingga Anda bisa melihat hasil setiap langkah:

> 🛠 **Coba sendiri (5 menit, di terminal Anda).** Lihat tabelnya sebelum Anda mengubahnya:
> `python3 labs/mod-5-1/run_sql.py ~/bigco 1_expand.sql`
> **Seharusnya Anda melihat:** 8 baris pertama dari 3.000 pesanan. Kolom `total` berisi teks dalam bentuk yang berbeda-beda, misalnya `Rp 496.000` dan `822000`. Setelah langkah 1 Anda tulis, jalankan lagi baris yang sama: ada kolom baru yang isinya `None`.

### Tambah, pindah, buang
Cara kerja ini punya nama: **expand and contract** (perluas lalu ciutkan). Ada juga yang menyebutnya parallel change.

| Langkah | Yang Anda lakukan | Siapa yang merasakannya? | Bisa kembali? |
|---|---|---|---|
| 1. Expand | menambah `total_idr`, masih kosong | tidak ada | ya, buang lagi |
| 2. Backfill | mengisinya untuk baris lama | tidak ada | ya, buang lagi |
| 3. Pindah | program dan lima tim beralih ke `total_idr`, satu per satu | setiap tim, pada harinya sendiri | ya, per tim |
| 4. Contract | membuang `total` | tidak ada, kalau langkah 3 benar-benar selesai | **tidak** |

Selama kedua kolom ada, program baru menulis **keduanya**. Itu sedikit pekerjaan tambahan selama beberapa minggu, dan hasilnya adalah waktu: tidak ada tim yang harus berubah di hari yang sama dengan tim lain.

:::ask Anda menambah kolom baru sebagai `total_idr BIGINT NOT NULL`. Program yang menambahkan pesanan belum mengenal kolom baru itu. Apa yang terjadi?
@options
tidak ada, karena kolomnya baru dan masih kosong
* program berhenti dengan error: ia tidak memberi nilai untuk kolom yang wajib diisi
database mengisi 0 sendiri untuk setiap pesanan baru
@why
`NOT NULL` adalah aturan untuk semua program yang menulis, termasuk yang belum Anda ubah. Tambahkan kolomnya tanpa aturan itu. Kalau semua program sudah mengisinya, aturannya bisa ditambahkan kemudian.
:::

### Backfill: mengisi masa lalu
**Backfill** berarti mengisi baris lama belakangan. Tiga aturan membuatnya aman:
- Isi hanya yang kosong (`WHERE total_idr IS NULL`). Baris yang sudah punya angka ditulis oleh program baru, dan program itu lebih tahu.
- Backfill bisa dijalankan lagi. Program lama terus menambah baris tanpa angka sampai ia diganti, jadi Anda akan perlu menjalankannya untuk kedua kali.
- Teks tanpa angka (`''`, `n/a`, `free`) tetap `NULL`. Jangan pernah menulis 0: nol adalah sebuah harga, sedangkan `NULL` berkata "kami tidak tahu".

Hati-hati dengan teksnya. Di Indonesia titik memisahkan ribuan dan koma mengawali sen. Kalau Anda membuang begitu saja semua yang bukan angka, `Rp 25.000,00` menjadi 2500000: seratus kali terlalu besar, tanpa error.

:::drill python Dari teks ke rupiah
Tulis `to_rupiah(text)`. Fungsi ini mengembalikan bilangan bulat untuk bentuk `Rp 25.000`, `Rp25.000`, `25000`, dan `Rp 25.000,00`. Untuk teks tanpa angka ia mengembalikan `None`.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("to_rupiah") ## Definisikan to_rupiah(text).
to_rupiah("Rp 25.000") == 25000 ## Titik memisahkan ribuan.
to_rupiah("Rp1.250.000") == 1250000 ## Tanpa spasi, dua titik.
to_rupiah("25000") == 25000 ## Hanya angka.
to_rupiah("Rp 25.000,00") == 25000 ## Bagian setelah koma adalah sen, bukan ribuan.
to_rupiah("n/a") is None ## Tidak ada angka: None, bukan 0.
to_rupiah("") is None ## Teks kosong juga.
@hint
Ambil dulu bagian sebelum koma: `text.split(",")[0]`. Lalu buang `Rp`, titik, dan spasi. `digits.isdigit()` memberi tahu apakah masih ada angka yang tersisa.
@solution
def to_rupiah(text):
    digits = text.split(",")[0].replace("Rp", "").replace(".", "").strip()
    return int(digits) if digits.isdigit() else None
:::

### Siapa yang masih membaca kolom lama?
Inilah pertanyaan yang sering dilupakan. Anda sudah mengirim pesan, semua menjawab "ya, sudah", dan tetap saja ada satu laporan yang terlupa. Jangan bertanya kepada orang, bertanyalah kepada **query log**. Setiap database besar punya catatan ini: siapa menjalankan query apa, dan kapan.

Di misi ini catatannya adalah tabel `query_log(team, ran_at, query_text)`. Anda mencari `total` di dalam teksnya. Ada tiga jebakan:
- `LIKE '%total%'` juga menemukan `total_idr`, sehingga Anda akan menunggu selamanya. Yang Anda cari adalah kata utuh: `regexp_matches(lower(query_text), '\btotal\b')`. Tanda `\b` berarti "tepi sebuah kata".
- `SELECT *` tidak menyebut nama kolomnya, tetapi membacanya.
- Baris log dari bulan lalu bukan alasan untuk menunggu. Lihat 7 hari terakhir saja.

:::drill python Apakah query ini masih membaca kolom lama?
Tulis `reads_old(query)`. Fungsi ini mengembalikan `True` kalau query memakai kata `total` (huruf besar atau kecil), atau kalau ia membaca `SELECT *`. `total_idr` dan `COUNT(*)` tidak masalah. Baris `import re` sudah tersedia.
@starter
import re

# tulis fungsi Anda di bawah baris ini

@check
defines("reads_old") ## Definisikan reads_old(query).
reads_old("SELECT total FROM orders") == True ## Kolom lama.
reads_old("SELECT MAX(Total) FROM orders") == True ## Huruf besar tidak ada bedanya di SQL.
reads_old("SELECT total_idr FROM orders") == False ## Kolom baru.
reads_old("SELECT * FROM orders") == True ## Semua kolom: termasuk yang lama.
reads_old("SELECT COUNT(*) FROM orders") == False ## Ini menghitung baris, tidak membaca kolom apa pun.
@hint
Pakai `q = query.lower()`. Dua pencarian dengan `or`: `re.search(r"\btotal\b", q)` dan `re.search(r"select\s+\*", q)`. Bungkus hasilnya dengan `bool(...)`.
@solution
import re


def reads_old(query):
    q = query.lower()
    return bool(re.search(r"\btotal\b", q) or re.search(r"select\s+\*", q))
:::

:::talk Semua orang bilang "sudah"
@teacher Kelima tim sudah menjawab pesan Anda: "kami memakai kolom baru". Hari ini Jumat sore. File `4_contract.sql` Anda berisi satu baris, dan sudah siap.
@ask Apa yang Anda lakukan lebih dulu?
@choice Jalankan sekarang, karena kelima tim sudah bilang ya | Mereka bersungguh-sungguh. Tetapi laporan yang berjalan sebulan sekali mudah terlupa, dan langkah ini tidak bisa dibatalkan. Coba lagi.
@choice * Jalankan 3_ready.sql, dan buang kolomnya hanya kalau hasilnya nol baris | Ya. Query log tahu apa yang dilupakan orang. Dan kalau masih ada satu tim di daftar itu, Anda tahu siapa yang harus dihubungi.
@choice Kirim satu pesan lagi, supaya benar-benar yakin | Pesan kedua akan mendapat jawaban yang sama dengan yang pertama. Anda perlu fakta, bukan janji. Coba lagi.
@teacher Dan kalau daftarnya kosong pada Jumat sore? Berarti Senin pagi pun kosong, saat semua orang ada untuk membantu kalau terjadi sesuatu. Langkah yang tidak bisa dibatalkan boleh menunggu waktu yang baik.
:::

### File-filenya
Aturan lengkapnya ada di bagian atas `~/bigco/m3/1_expand.sql`. Yang Anda tulis:

1. `1_expand.sql`: menambah kolom.
2. `2_backfill.sql`: mengisinya.
3. `3_ready.sql`: satu baris untuk setiap alasan menunggu. Nol baris berarti "silakan".
4. `new/finance.sql` dan empat lainnya: lima query milik tim-tim itu dengan kolom baru. Yang lama ada di `labs/mod-5-1/m3_teams/`. Jawabannya harus persis sama.
5. `4_contract.sql`: membuang kolom lama.

Pemeriksa memainkan seluruh ceritanya: program lama menambah pesanan di antara langkah Anda, program baru mulai, dan tim-tim pindah satu per satu.

> 💡 **Jeda latihan:** tulis langkah 1 dan 2 dulu, lalu jalankan pemeriksa. Lihat query finance: ekspresi yang Anda perlukan untuk backfill sudah ada di sana.

### Cara perusahaan besar melakukannya
Langkahnya sama, selama berminggu-minggu. Alat seperti Flyway, Liquibase, atau dbt menjalankan file bernomor secara berurutan dan mengingat mana yang sudah berjalan. Aturan "tambah, jangan ganti nama" menjadi bagian dari banyak **data contract** (Modul 2.5). Pada tabel dengan miliaran baris, backfill berjalan dalam bagian-bagian kecil supaya tidak menghalangi yang lain.

**Yang kini bisa Anda katakan saat wawancara:** "Saya mengganti kolom teks yang dipakai lima tim dengan kolom angka, tanpa downtime: expand, dual write, backfill yang bisa dijalankan ulang, lima query dengan hasil yang terbukti sama, dan kolom lama baru saya buang setelah query log menunjukkan bahwa selama seminggu tidak ada yang membacanya."

## @lesson Misi 4: memangkas tagihan cloud {optional}
> **Intinya:** cari tahu dulu query mana yang paling mahal. Lalu hemat dengan tiga cara: **jalankan lebih jarang**, **baca lebih sedikit**, dan **hentikan** yang tidak dipakai siapa pun. Di akhir, Anda membuktikan bahwa semua jawabannya tetap sama.

### Ceritanya
Direktur keuangan mengirim satu kalimat: "Platform data ini biayanya hampir 11.000 dolar sebulan. Mengapa?" Tidak ada yang tahu. Setiap query berguna pada hari ia ditulis. Tidak ada yang melihat harganya.

Di banyak cloud warehouse Anda membayar untuk data yang **dibaca** oleh query (Modul 2.6). Sekecil apa pun jawabannya, tidak ada bedanya. Query yang membaca 250 GB untuk menemukan 33 baris tetap ditagih 250 GB.

### Persiapan
```bash
pip install -r labs/mod-5-1/requirements.txt
cp -r labs/mod-5-1/starter/m4 ~/bigco/
python3 labs/mod-5-1/check.py ~/bigco --mission 4
```

Anda akan melihat `Summary: 3 passed, 3 failed`.

Anda tidak perlu akun cloud. Tabel latihannya adalah **model berskala**: 1 MB di disk Anda mewakili 10 GB di KopiKu. Sebuah meteran sungguhan menghitung byte yang dibaca setiap query dari file, lalu mengubahnya menjadi dolar.

> 🛠 **Coba sendiri (5 menit, di terminal Anda).** Lihat tagihan hari ini:
> `python3 labs/mod-5-1/cost.py ~/bigco`
> **Seharusnya Anda melihat:** dua kolom, `today` dan `new`, dengan angka yang sama, karena Anda belum mengubah apa pun. Totalnya sekitar 10.900 dolar. Baris `support` saja sekitar 9.100. (Angkanya sedikit berbeda di antara versi DuckDB.)

Jalankan perintah ini lagi setelah setiap perubahan. Ini cara tercepat untuk belajar apa yang membantu dan apa yang tidak.

### Pertama: siapa menghabiskan berapa?
Jangan mulai dari query yang tampak jelek. Mulailah dari yang paling mahal. Untuk itu Anda menulis `bill.sql`: satu baris per query, dengan jumlah proses, biaya dalam dolar, dan hari terakhir seseorang melihat hasilnya.

Ada satu jebakan. Tabel `runs` dan `views` sama-sama punya banyak baris per query. Kalau Anda langsung men-join keduanya, setiap proses dipasangkan dengan setiap tampilan: 2.880 proses dan 543 tampilan menghasilkan lebih dari 1,5 juta baris, dan tagihannya 543 kali terlalu besar. Hitung setiap tabel **dulu**, baru join kedua hasil kecilnya.

:::ask Dashboard berjalan setiap 15 menit, 96 kali sehari. Datanya berubah sekali sehari, pukul dua malam. Apa langkah pertama yang terbaik?
@options
beli warehouse yang lebih cepat, supaya 96 proses itu lebih cepat selesai
* jalankan sekali setelah data baru masuk, lalu tampilkan jawaban yang tersimpan kepada semua orang
tulis SQL-nya lebih pendek, supaya yang dibaca lebih sedikit
@why
95 dari 96 proses itu menghitung jawaban yang persis sama. Tidak ada perubahan SQL yang bisa menghemat sebanyak tidak menjalankannya.
:::

### Tiga cara berhemat
**1. Jalankan lebih jarang.** Ajukan satu pertanyaan: seberapa sering datanya berubah? Proses yang lebih sering dari itu terbuang percuma. Tetapi support berbeda: setiap proses adalah untuk pelanggan lain yang sedang menelepon, jadi 200 proses itu semuanya dibutuhkan.

**2. Baca lebih sedikit.** Engine yang membaca Parquet bisa melewati dua hal:
- **Kolom** yang tidak Anda minta. `SELECT *` meminta semuanya. Layar support menampilkan empat kolom, tetapi query-nya juga mengambil `receipt_text` yang panjang, padahal kolom itulah bagian terbesar dari file.
- **Row group** yang tidak mungkin berisi baris Anda. File dibagi menjadi beberapa grup, dan untuk setiap grup tercatat nilai terkecil dan terbesarnya. Kalau tabel diurutkan menurut pelanggan, satu pelanggan ada di satu grup, dan engine melewati yang lain. Kalau tidak diurutkan, setiap grup mungkin berisi pelanggan itu, dan tidak ada yang bisa dilewati.

Dan kalau banyak query hanya butuh jumlah total, simpan totalnya. Sebuah tabel kecil dengan satu baris per hari, toko, dan metode pembayaran menjawab tiga dari lima query. Ini disebut **rollup**.

**3. Hentikan yang tidak dipakai.** Laporan untuk kampanye musim lalu masih berjalan setiap jam. Tetapi hati-hati: tim keuangan membuka laporannya hanya sebulan sekali. Jarang dipakai tidak sama dengan tidak pernah dipakai.

:::drill python Berapa biaya sebuah query dalam sebulan?
Tulis `monthly_usd(gb_per_run, runs_per_day)`. Satu terabyte adalah 1.000 GB dan harganya 6 dolar. Satu bulan 30 hari. Bulatkan ke 2 desimal.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("monthly_usd") ## Definisikan monthly_usd(gb_per_run, runs_per_day).
monthly_usd(1000, 1) == 180 ## Satu TB sehari: 6 dolar, 30 kali.
monthly_usd(250, 200) == 9000 ## Kira-kira seperti query support.
monthly_usd(250, 0) == 0 ## Query yang tidak pernah berjalan itu gratis.
monthly_usd(2, 200) == 72 ## Tetap 200 proses, tetapi masing-masing hanya membaca 2 GB.
@hint
Dolar per proses: `gb_per_run / 1000 * 6`. Lalu kalikan jumlah proses per hari, kalikan 30.
@solution
def monthly_usd(gb_per_run, runs_per_day):
    return round(gb_per_run / 1000 * 6 * runs_per_day * 30, 2)
:::

:::drill python Row group mana yang harus dibaca?
Sebuah file punya beberapa row group. Untuk setiap grup Anda tahu nomor pelanggan terkecil dan terbesar, sebagai pasangan. Tulis `groups_to_read(groups, customer)`: fungsi ini mengembalikan berapa grup yang **mungkin** berisi pelanggan itu.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("groups_to_read") ## Definisikan groups_to_read(groups, customer).
groups_to_read([(1, 3000), (3001, 6000), (6001, 9000)], 4711) == 1 ## Diurutkan menurut pelanggan: dua dari tiga grup dilewati.
groups_to_read([(1, 8990), (3, 9000), (2, 8998)], 4711) == 3 ## Tidak diurutkan: setiap grup mungkin berisi pelanggan itu.
groups_to_read([(1, 3000), (3000, 6000)], 3000) == 2 ## Pelanggan di perbatasan bisa ada di keduanya.
groups_to_read([(1, 3000)], 9999) == 0 ## Pasti tidak ada di file ini.
@hint
Hitung pasangan yang memenuhi `low <= customer <= high`.
@solution
def groups_to_read(groups, customer):
    return sum(low <= customer <= high for low, high in groups)
:::

:::talk Menyalin datanya?
@teacher File penjualan Anda tidak punya urutan yang berguna. Untuk support, Anda ingin penjualan diurutkan menurut pelanggan. Tetapi dashboard membutuhkannya menurut hari. Satu file hanya bisa punya satu urutan.
@ask Apa yang Anda lakukan?
@choice Pilih query yang paling penting, dan biarkan yang lain tetap mahal | Itu saja sudah menghemat banyak. Tetapi ada cara yang lebih baik, karena salah satu dari dua sumber daya di sini sangat murah. Coba lagi.
@choice * Simpan datanya dua kali: rollup kecil menurut hari, dan salinan yang diurutkan menurut pelanggan | Ya. Di model kita, menyimpan satu TB biayanya 20 dolar untuk sebulan penuh. Membaca satu TB biayanya 6 dolar setiap kali.
@choice Urutkan ulang file itu sebelum setiap query, supaya urutannya selalu benar | Untuk mengurutkan file, Anda harus membaca seluruhnya. Itu lebih mahal daripada query-nya sendiri. Coba lagi.
@teacher Penyimpanan murah, membaca berulang-ulang mahal. Tetapi setiap salinan harus diperbarui oleh proses malam yang sama. Salinan yang dibuat dengan tangan sudah usang setelah satu hari.
:::

### Lima aturan
Teks lengkapnya ada di bagian atas `~/bigco/m4/bill.sql`. Singkatnya:

1. `bill.sql`: `(query, runs, usd, last_viewed)`, yang paling mahal di atas. Query yang tidak pernah dilihat siapa pun juga ada di daftar.
2. `layout.sql`: proses malam. Ia membaca `{raw}`, menulis file yang lebih baik ke `{out}`, dan bisa berjalan setiap malam.
3. `queries/*.sql`: jawaban yang sama seperti sebelumnya, dari file Anda.
4. `schedule.csv`: seberapa sering setiap query berjalan. `0` hanya untuk query yang selama 90 hari tidak dilihat siapa pun.
5. Tagihan baru **paling banyak 5%** dari yang lama. Proses malam Anda dan penyimpanan tambahan termasuk dalam tagihan.

Pemeriksa membandingkan setiap jawaban dengan query lama, juga dengan data lain dan pelanggan lain. Jawaban yang murah tetapi salah bukanlah penghematan.

> 💡 **Jeda latihan:** ubah `schedule.csv` saja dulu dan jalankan `cost.py`. Lalu ubah hanya kolom di `queries/support.sql` (boleh tetap membaca `{raw}`). Catat kedua totalnya. Mana yang lebih membantu?

### Cara perusahaan besar melakukannya
Setiap warehouse mencatat semua query beserta byte atau detik yang dipakainya: `INFORMATION_SCHEMA.JOBS` di BigQuery, `QUERY_HISTORY` di Snowflake. Perusahaan besar menambahkan **label** pada setiap query supaya setiap tim melihat biayanya sendiri, dan memasang **anggaran** dengan alarm. Pekerjaan ini punya nama, **FinOps** (Modul 3.4). Penghematan selalu dilaporkan bersama buktinya: "93% lebih murah, dan jawabannya sama."

**Yang kini bisa Anda katakan saat wawancara:** "Saya mengurai tagihan sekitar 11.000 dolar sebulan per query, menemukan bahwa satu pencarian support menghabiskan lebih dari 80%, lalu menurunkan totalnya ke bawah 5%: rollup, salinan yang diurutkan menurut pelanggan sehingga row group bisa dilewati, proses yang lebih jarang, dan satu laporan mati dimatikan. Saya mengukur byte sebelum dan sesudahnya, dan membandingkan setiap jawaban."

## @lesson Misi 5: insiden di malam hari {optional}
> **Intinya:** ada yang salah, orang-orang menunggu, dan log berkata SUCCESS. Anda mencari tahu **apa** yang rusak, lalu **mengapa**, lalu memperbaiki **pipeline** dan **datanya**, dan di akhir menuliskan apa yang dipelajari tim.

### Ceritanya
Hari Minggu, pukul 06.40. Telepon Anda berdering: tim keuangan berkata pendapatan minggu lalu terlalu rendah, tetapi tidak setiap hari. Laporan mingguan dikirim ke direksi pukul 09.00. Anda membuka log pipeline malam, dan isinya SUCCESS, setiap malam.

Inilah jenis insiden yang paling umum dalam pekerjaan data. Tidak ada yang crash. Angkanya saja yang salah, dan tidak ada yang diberi tahu.

### Persiapan
```bash
python3 labs/mod-5-1/make_incident.py ~/bigco
python3 labs/mod-5-1/check.py ~/bigco --mission 5
```

Perintah pertama membangun sistem yang rusak di `~/bigco/m5/home` dan mencetak pesan dari tim keuangan. Perintah kedua seharusnya berkata `Summary: 1 passed, 16 failed`.

Yang Anda temukan di `home`: file dari 14 hari (`landing/`), log (`logs/`), daftar perubahan terbaru (`logs/changes.md`), waktu kedatangan semua file (`logs/arrivals.csv`), dan database (`warehouse.duckdb`). Anda bisa bertanya kepada database; perintah ini hanya membaca:

> 🛠 **Coba sendiri (10 menit, di terminal Anda).** Sebelum membaca kode apa pun, lihat dulu hasilnya:
> `python3 labs/mod-5-1/make_incident.py ~/bigco --query "SELECT * FROM daily_revenue ORDER BY day"`
> **Seharusnya Anda melihat:** 14 baris dengan kolom `day`, `stores`, `orders`, dan `revenue_idr`. Pada beberapa hari, satu kolom nilainya berbeda dari hari-hari lainnya. Catat hari-hari itu.

### Urutan kerja
Ketika orang-orang menunggu, godaannya adalah cepat-cepat mengubah sesuatu. Urutan yang tetap membantu Anda untuk tenang:

1. **Beri kabar.** Satu pesan: "Kami juga melihatnya. Angka minggu lalu belum bisa dipercaya. Kabar berikutnya pukul 07.15." Setelah itu tidak ada yang perlu menelepon Anda setiap lima menit.
2. **Apa yang rusak?** Hari apa saja, toko mana, berapa uangnya? Bukan "minggu lalu", melainkan sebuah daftar.
3. **Mengapa?** Bandingkan hari yang rusak dengan hari yang baik. Apa bedanya? Apa yang berubah tepat sebelum hari rusak yang pertama?
4. **Perbaiki pipeline dulu, baru datanya.** Kalau data diperbaiki dulu, proses malam ini akan merusaknya lagi.
5. **Periksa, lalu beri kabar lagi.**
6. **Tulis laporannya** pada hari yang sama, selagi Anda masih ingat.

:::ask Dua hari rusak, dan hari di antaranya baik. Tim keuangan bilang "minggu lalu salah". Hari mana yang Anda catat?
@options
seluruh minggu, supaya aman
* hanya hari yang bisa Anda buktikan bahwa ada yang hilang
hanya hari terakhir, karena yang lain sudah lama
@why
Daftar yang tepat sangat berharga. Tim keuangan tahu angka mana yang sudah boleh dipakai, Anda tahu apa yang harus dimuat ulang, dan laporan bisa menyebut berapa uang yang hilang. Hari baik di tengah itu juga petunjuk: mengapa hari itu berjalan baik?
:::

### Mengapa tidak ada yang sadar?
Lihat log dari hari yang rusak. Ada satu baris `WARNING`, dan setelah itu proses berlanjut lalu berakhir dengan `SUCCESS`. Bagi program itu, file yang hilang adalah hal biasa. Itulah masalah sebenarnya: **proses yang tidak lengkap tidak boleh terlihat seperti berhasil.**

Pipeline yang sudah diperbaiki punya dua sifat yang sudah Anda kenal:
- Ia **menolak** sebelum menulis. Kesepuluh file diperiksa dulu, termasuk untuk kasus "filenya ada, tetapi kosong". Kalau ada yang kurang: exit code 3, dan tidak ada yang berubah.
- Ia bisa memuat satu hari **lagi** (idempoten, Modul 1.2). Versi lama hanya menambah baris. Kalau Anda begitu saja menjalankannya lagi untuk hari yang rusak, sembilan region tercatat dua kali di tabel.

:::drill python File mana yang kurang?
Tulis `missing_regions(row_counts)`. Fungsi ini menerima dictionary berisi jumlah baris per region yang datang, misalnya `{"region_01": 302, "region_02": 0}`. Seharusnya ada sepuluh region, `region_01` sampai `region_10`. Ia mengembalikan list terurut berisi region yang tidak punya baris atau sama sekali tidak ada di dictionary.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("missing_regions") ## Definisikan missing_regions(row_counts).
missing_regions({f"region_{n:02d}": 300 for n in range(1, 11)}) == [] ## Kesepuluhnya ada.
missing_regions({f"region_{n:02d}": 300 for n in range(1, 11) if n != 5}) == ["region_05"] ## Satu tidak ada di dictionary.
missing_regions({f"region_{n:02d}": (0 if n == 3 else 300) for n in range(1, 11)}) == ["region_03"] ## File kosong sama dengan file yang hilang.
len(missing_regions({})) == 10 ## Tidak ada yang datang.
@hint
Jangan melakukan loop pada dictionary-nya: yang hilang tidak ada di dalamnya. Lakukan loop pada sepuluh nama yang Anda harapkan, dan pakai `row_counts.get(name, 0)`.
@solution
def missing_regions(row_counts):
    expected = [f"region_{n:02d}" for n in range(1, 11)]
    return [name for name in expected if row_counts.get(name, 0) == 0]
:::

### Backfill: memuat ulang hari yang rusak
Anda menulis program kecil `backfill.py` yang menelusuri rentang hari dan menjalankan pipeline untuk setiap hari. Kalau satu hari gagal, ia melanjutkan hari lainnya, dan di akhir menyebutkan mana yang gagal. Pukul 07.50 Anda ingin punya empat hari yang sudah benar dan satu masalah tersisa, bukan nol hari yang benar.

:::drill python Semua hari dalam satu rentang
Tulis `days_between(first, last)` untuk dua teks seperti `"2026-04-29"`. Fungsi ini mengembalikan list berisi semua hari sebagai teks, termasuk kedua ujungnya.
@starter
from datetime import date, timedelta

# tulis fungsi Anda di bawah baris ini

@check
defines("days_between") ## Definisikan days_between(first, last).
days_between("2026-06-20", "2026-06-22") == ["2026-06-20", "2026-06-21", "2026-06-22"] ## Kedua ujungnya termasuk.
days_between("2026-04-29", "2026-05-01") == ["2026-04-29", "2026-04-30", "2026-05-01"] ## Melewati akhir bulan.
days_between("2026-06-20", "2026-06-20") == ["2026-06-20"] ## Satu hari.
@hint
`date.fromisoformat(first)` membuat sebuah tanggal. Tambahkan `timedelta(days=1)` sampai Anda melewati hari terakhir. `str(day)` mengubahnya kembali menjadi teks.
@solution
from datetime import date, timedelta


def days_between(first, last):
    day, end = date.fromisoformat(first), date.fromisoformat(last)
    out = []
    while day <= end:
        out.append(str(day))
        day += timedelta(days=1)
    return out
:::

### Alarm yang berbunyi pada saat yang tepat
Anda juga menulis satu query, `monitor.sql`, yang seharusnya bisa menemukan masalah ini di malam pertama.

:::talk Angka mana yang Anda pantau?
@teacher Anda ingin alarm pada tabel `daily_revenue`. Hari kerja menghasilkan sekitar 380 juta rupiah. Hari Minggu sekitar 130 juta. Dalam insiden ini, hari yang rusak kira-kira 10% terlalu rendah.
@ask Aturan mana yang Anda pilih?
@choice Berbunyi kalau pendapatan di bawah 300 juta | Kalau begitu ia berbunyi setiap Minggu, padahal tidak ada yang salah. Setelah tiga hari Minggu tidak ada lagi yang mendengarkan. Dan hari kerja yang rusak nilainya sekitar 350 juta: alarm diam saja. Coba lagi.
@choice * Berbunyi kalau kurang dari 500 toko yang punya penjualan pada hari itu | Ya. Jumlah toko selalu 500, di hari kerja yang baik maupun di hari Minggu yang sepi. Angka itu menjawab persis pertanyaan Anda: apakah harinya lengkap?
@choice Berbunyi kalau pendapatan turun 10% dibanding hari sebelumnya | Hari Minggu selalu jauh lebih rendah daripada Sabtu. Dan setelah satu hari yang rusak, hari rusak berikutnya terlihat normal. Coba lagi.
@teacher Cari angka yang tidak bergantung pada ramainya penjualan. "Apakah semuanya hadir?" adalah pertanyaan yang lebih baik daripada "apakah jumlahnya banyak?"
:::

### Laporannya
File terakhir adalah `REPORT.md`, sebuah **post-mortem** (Modul 2.5). Isinya menjawab empat pertanyaan: apa yang dilihat orang, mengapa itu bisa terjadi, bagaimana kita mengetahuinya, dan apa yang akan kita ubah? Yang disebut adalah sistem, bukan orang. Template-nya ada di `labs/shared/writing/postmortem_template_id.md`, dan bentuknya bisa Anda periksa kapan saja:

```bash
python3 scripts/check_writing.py postmortem ~/bigco/m5/REPORT.md
```

### Yang Anda serahkan
1. `answer.json`: region-nya, hari rusak yang pertama, semua hari yang rusak, dan pendapatan yang hilang.
2. `pipeline.py`: sudah diperbaiki. Aturannya ada di bagian atas file.
3. `backfill.py`: memuat ulang satu rentang hari.
4. `monitor.sql`: satu baris untuk setiap hari yang tidak lengkap.
5. `REPORT.md`: dengan pendapatan yang hilang sebagai angka lengkap, dan nama region-nya.

Pemeriksa menguji program Anda pada insiden lain, dengan region lain dan hari lain. Jadi solusi yang hanya mengenal region dan hari dari insiden ini tidak cukup.

> 💡 **Jeda latihan:** isi `answer.json` dulu, sebelum Anda mengubah kode apa pun. Lalu perbaiki sistem Anda sendiri: `python3 ~/bigco/m5/backfill.py --home ~/bigco/m5/home --from <hari rusak pertama> --to <hari rusak terakhir>`, dan lihat `daily_revenue` lagi. Kalau ada yang salah, `make_incident.py ~/bigco --again` mengembalikan keadaan pukul 06.40.

### Cara perusahaan besar melakukannya
Setiap minggu ada satu orang yang **on call** (piket), dan alarm masuk ke telepon orang itu, bukan ke tim keuangan. Untuk insiden besar, satu orang memimpin dan orang lain menulis kabarnya. Post-mortem juga dibaca tim lain, dan sebulan kemudian seseorang memeriksa apakah tindak lanjutnya sudah selesai. Google menyebutnya budaya post-mortem tanpa menyalahkan; tautannya ada di bagian sumber.

**Yang kini bisa Anda katakan saat wawancara:** "Pipeline kami melaporkan sukses padahal satu region hilang selama empat hari. Saya menemukannya dengan membandingkan jumlah toko, melacaknya ke ekspor yang bergeser satu jam, membuat pipeline menolak hari yang tidak lengkap, membuatnya aman dijalankan ulang, memuat ulang hari-hari itu, dan menambahkan alarm pada jumlah toko. Laporannya memuat kronologi, jumlah uangnya, dan empat tindak lanjut."

## @lesson Misi 6: pindah ke warehouse baru {optional}
> **Intinya:** Anda menyalin datanya, menerjemahkan laporannya, lalu membiarkan warehouse lama dan baru berjalan **berdampingan** dan membandingkan **setiap angka**. Anda beralih hanya setelah keduanya sama selama beberapa malam.

### Ceritanya
Warehouse lama KopiKu terlalu kecil untuk 500 toko. Perusahaan membeli yang baru. Rencana dari manajemen hanya satu baris: "Pindahkan semuanya sebelum akhir bulan."

Menyalin tabel selesai dalam satu sore. Setelah itu masalahnya dimulai. Laporan yang sama, dengan SQL yang sama, pada data yang sama, menghasilkan **angka lain** di warehouse baru. Tidak ada pesan error. Kalau tidak ada yang membandingkan, angka yang salah sampai ke direksi, dan sesudah itu tidak ada lagi yang percaya pada sistem baru.

Di misi ini warehouse lamanya adalah **SQLite** dan yang baru **DuckDB**. Di perusahaan bisa jadi Oracle dan Snowflake. Pekerjaannya sama.

### Persiapan
```bash
python3 labs/mod-5-1/make_warehouse.py ~/bigco
python3 labs/mod-5-1/check.py ~/bigco --mission 6
```

Anda akan melihat `Summary: 1 passed, 1 failed`. Di `~/bigco/m6` ada `old.sqlite` dengan 6.000 penjualan, lima laporan lama di `reports_old/`, dan file-file Anda. Laporan baru di `reports/` masih berupa salinan dari yang lama.

> 🛠 **Coba sendiri (5 menit, di terminal Anda).** Apakah pembagian selalu sama? Ajukan pertanyaan yang sama kepada kedua engine:
> `python3 -c "import sqlite3, duckdb; q = 'SELECT 7 / 2'; print(sqlite3.connect(':memory:').execute(q).fetchone(), duckdb.execute(q).fetchone())"`
> **Seharusnya Anda melihat:** `(3,) (3.5,)`. SQLite membagi bilangan bulat dan membuang sisanya. DuckDB memberikan pecahan. Keduanya benar menurut aturannya sendiri, dan laporan Anda jadi berbeda.

### SQL yang sama, jawaban yang lain
Setiap database punya **dialek** sendiri (Modul 1.3). Pesan error adalah kasus yang baik: Anda langsung melihatnya. Yang berbahaya adalah yang berikut ini, karena semuanya diam:

| | SQLite (lama) | DuckDB (baru) |
|---|---|---|
| `7 / 2` | 3 | 3.5 (pakai `//` untuk 3) |
| `'QRIS' LIKE 'qris%'` | benar | salah (pakai `ILIKE`) |
| `ORDER BY city` dengan `NULL` | `NULL` di awal | `NULL` di akhir (pakai `NULLS FIRST`) |
| menambah 7 jam pada waktu | `date(sold_at, '+7 hours')` | `CAST(sold_at + INTERVAL 7 HOUR AS DATE)` |

Yang ketiga tampak tidak berbahaya: hanya urutannya yang berbeda. Tetapi dengan `LIMIT 5`, baris yang masuk daftar menjadi lain.

:::ask Laporan lama menghitung penjualan tanpa kartu anggota sebagai satu pelanggan tambahan. Itu kesalahan di laporan lama. Apa yang Anda lakukan di laporan baru?
@options
perbaiki sekarang, karena warehouse baru sebaiknya mulai dengan bersih
* buat persis seperti yang lama, dan perbaiki setelah peralihan
tinggalkan laporan itu, karena angkanya memang salah
@why
Kalau Anda memperbaiki sesuatu selama kepindahan, yang lama dan yang baru menjadi berbeda, dan Anda tidak bisa lagi melihat apakah sebuah perbedaan itu perbaikan atau kesalahan baru. Samakan dulu, baru perbaiki. Catat kesalahannya di sebuah daftar, beri tahu pemilik laporannya, dan ubah setelah peralihan, sebagai perubahan tersendiri.
:::

### Bandingkan semuanya
"Saya sudah melihat beberapa angka dan kelihatannya benar" tidak cukup. Anda menulis program `compare.py` yang membandingkan kedua tabel **baris demi baris** dan kelima laporan. Menghitung jumlah baris juga tidak cukup: kalau satu penjualan kelebihan 1 rupiah dan penjualan lain kekurangan 1 rupiah, jumlah baris dan totalnya tetap benar.

Tetapi programnya juga tidak boleh ribut tanpa alasan. SQLite memberikan teks `2026-03-01`, DuckDB memberikan tanggal. SQLite berkata 25000, DuckDB mungkin berkata 25000.0. Ubah dulu kedua nilai ke **satu bentuk**, baru bandingkan.

:::drill python Apakah nilainya sama?
Tulis `same_value(a, b)`. Angka dianggap sama kalau nilainya sama sebagai angka (`25000` dan `25000.0`). Selain itu dibandingkan sebagai teks, jadi sebuah tanggal sama dengan teks tanggal itu. Tetapi `None` hanya sama dengan `None`: tidak sama dengan teks kosong dan tidak sama dengan 0.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("same_value") ## Definisikan same_value(a, b).
same_value(25000, 25000.0) == True ## Angka yang sama dalam dua bentuk.
same_value(25000, 25001) == False ## Satu rupiah pun adalah perbedaan.
same_value("2026-03-01", __import__("datetime").date(2026, 3, 1)) == True ## Teks dan tanggal untuk hari yang sama.
same_value(None, "") == False ## Tidak diketahui tidak sama dengan kosong.
same_value(None, None) == True ## Keduanya tidak diketahui: tidak ada perbedaan di antara kedua sistem.
same_value(None, 0) == False ## Tidak diketahui bukan nol.
@hint
Mulai dari kasus `None`: `if a is None or b is None: return a is b`. Lalu: `if isinstance(a, (int, float)) and isinstance(b, (int, float))`, bandingkan langsung. Selain itu bandingkan `str(a)` dan `str(b)`.
@solution
def same_value(a, b):
    if a is None or b is None:
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    return str(a) == str(b)
:::

### Berdampingan, lalu beralih
Selama beberapa waktu kedua warehouse berjalan setiap malam. Orang-orang masih membaca yang lama. Setiap pagi Anda membandingkannya. Perbedaan sekarang bukan bencana, melainkan hadiah: Anda menemukannya sebelum ada yang memakai angkanya.

Kapan Anda beralih? Tentukan aturannya **sebelum** mulai, ketika tidak ada yang terburu-buru. Di misi ini: 5 malam terakhir, kelima laporan, tanpa perbedaan. Anda menulisnya sebagai query, `switch.sql`, yang menjawab `go` atau `wait`.

:::drill python Bolehkah kita beralih?
Tulis `decision(nights)`. `nights` adalah list dengan satu angka untuk setiap malam terakhir, yang paling lama di depan: jumlah perbedaan yang ditemukan, atau `None` kalau pada malam itu tidak ada yang membandingkan. Kembalikan `"go"` kalau ada minimal 5 malam dan 5 malam terakhir semuanya `0`. Selain itu kembalikan `"wait"`.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("decision") ## Definisikan decision(nights).
decision([0, 0, 0, 0, 0]) == "go" ## Lima malam yang baik.
decision([12, 3, 0, 0, 0, 0, 0]) == "go" ## Masalah lama sudah selesai, dan lima malam terakhir baik.
decision([0, 0, 0, 0]) == "wait" ## Baru empat malam.
decision([0, 0, 0, 1, 0]) == "wait" ## Ada satu perbedaan.
decision([0, 0, None, 0, 0]) == "wait" ## Malam tanpa perbandingan tidak membuktikan apa pun.
@hint
`nights[-5:]` memberikan lima yang terakhir. Bandingkan dengan `[0, 0, 0, 0, 0]`: list yang terlalu pendek, angka 1, atau `None` membuatnya tidak sama.
@solution
def decision(nights):
    return "go" if nights[-5:] == [0] * 5 else "wait"
:::

:::talk Empat malam yang baik dan manajer yang tidak sabar
@teacher Hari ini hari terakhir bulan ini. Sudah empat malam tanpa perbedaan. Aturan Anda berkata lima. Manajer Anda bertanya: "Empat atau lima, apa bedanya? Lisensi sistem lama habis hari ini."
@ask Apa jawaban Anda?
@choice Benar juga, empat hampir lima, kita beralih | Mungkin tidak terjadi apa-apa. Tetapi aturan itu dibuat justru untuk saat seperti ini. Kalau diubah begitu ada yang terburu-buru, itu bukan aturan. Coba lagi.
@choice * Belum. Satu malam lagi, dan saya akan mencari cara supaya sistem lama bisa dipakai satu hari lagi | Ya. Anda memegang aturannya, menyebutkan kapan jawabannya datang, dan membantu masalah yang sebenarnya, yaitu lisensinya.
@choice Itu bukan masalah saya, bicaralah dengan orang yang membuat rencananya | Angka Andalah yang nanti salah. Dan manajer Anda membutuhkan jalan keluar, bukan pintu tertutup. Coba lagi.
@teacher Engineer yang baik ramah kepada orang dan tegas soal bukti. Dan lain kali mereka menetapkan akhir lisensi dua minggu setelah rencana peralihan.
:::

### Empat aturan
1. `migrate.py`: menyalin kedua tabel. Teks kosong tetap teks kosong, dan `NULL` tetap `NULL`. Ia berjalan setiap malam lalu menunjukkan keadaan terkini, juga ketika penjualan lama dikoreksi atau dihapus. File lama tidak pernah diubah.
2. `reports/*.sql`: kelima laporan, dengan jawaban yang persis seperti dulu.
3. `compare.py`: `OK` atau `DIFF` untuk setiap tabel dan setiap laporan. Semua perbedaan selalu ditampilkan.
4. `switch.sql`: `go` atau `wait`.

> 💡 **Jeda latihan:** tulis `migrate.py` dan `compare.py` dulu, dan biarkan laporannya apa adanya. Lalu jalankan:
> `cd ~/bigco/m6 && python migrate.py --old old.sqlite --new new.duckdb`
> `python compare.py --old old.sqlite --new new.duckdb --old-reports reports_old --new-reports reports`
> `compare.py` yang baik sekarang memberi tahu empat laporan mana yang berbeda. Perbaiki satu per satu. Lalu tambahkan satu malam dengan `make_warehouse.py ~/bigco --night` (dari folder kursus), kemudian migrasikan dan bandingkan lagi.

### Cara perusahaan besar melakukannya
Kepindahan sungguhan melibatkan ratusan tabel, jadi dilakukan per kelompok: mulai dari satu tim dengan beberapa laporan, lalu tim berikutnya. Ada alat yang membandingkan tabel (`data-diff` dan dbt audit helper bekerja seperti `compare.py` Anda), dan alat seperti SQLGlot yang menerjemahkan SQL. Sistem lama masih bisa dibaca selama beberapa minggu setelah peralihan, sehingga ada jalan kembali. Pada hari terakhir harus ada yang cukup berani untuk mematikannya, karena dua sistem berarti biaya ganda setiap bulan.

**Yang kini bisa Anda katakan saat wawancara:** "Saya memindahkan warehouse kecil dari SQLite ke DuckDB. Saya menjaga laporannya tetap identik, menemukan empat perbedaan dialek yang diam-diam lewat perbandingan otomatis setiap baris dan setiap laporan, dan beralih menurut aturan yang sudah kami tetapkan sebelumnya: lima malam berturut-turut tanpa perbedaan."

### Keenam misi sudah selesai
Lihat apa yang sekarang bisa Anda lakukan: memisahkan dev dan produksi, memberi orang akses yang persis dibutuhkan, mengubah tabel bersama, memangkas tagihan, menangani insiden, dan memindahkan warehouse. Letakkan folder `~/bigco` Anda di GitHub (tanpa data yang dihasilkan skrip) dan tulis satu paragraf untuk setiap misi: masalahnya, apa yang Anda lakukan, dan angka yang membuktikannya. Itu jawaban yang lebih baik untuk "apakah Anda punya pengalaman dengan sistem besar?" daripada sebuah sertifikat.

## @lab Lab: misi-misinya
Setiap misi punya folder sendiri di workspace `~/bigco` dan bagian sendiri di pemeriksa. Kerjakan dengan kecepatan yang Anda suka.

### @steps
1. **Persiapan.** Jalankan lima perintah dari materi pertama. Pemeriksa harus berjalan dan gagal pada file awal.
2. **Misi 1, config.** Buka `~/bigco/m1/config.json` dan beri dev toko 1 sampai 50. Lalu tulis aturan 1 dan 2 di `~/bigco/m1/pipeline.py`.
3. **Misi 1, alasan untuk berhenti.** Tulis aturan 6 (tidak ada tiket, exit code 4) dan aturan 4 (terlalu banyak baris ditolak, exit code 3). Tidak boleh ada yang ditulis sebelum pemeriksaan ini.
4. **Misi 1, pekerjaannya.** Tulis aturan 3 (hapus hari-hari yang ada di file lalu masukkan lagi, dalam satu transaksi) dan aturan 5 (tiketnya).
5. **Coba seperti pengguna.** Jalankan dev, lalu prod, pada `labs/mod-5-1/data/sales_2026-03-01.csv` dengan `--home ~/bigco/m1/home`. Ubah satu huruf di komentar `pipeline.py` dan jalankan prod lagi: ia harus menolak.
6. **Misi 2, tutup.** Salin `labs/mod-5-1/starter/m2` ke `~/bigco`, baca `labs/mod-5-1/m2_setup.sql`, lalu tulis aturan 2 di `~/bigco/m2/grants.sql`. Jalankan pemeriksa dengan `--mission 2`.
7. **Misi 2, buka.** Tulis aturan 3, 4, dan 5, satu grup setiap kali. Setelah masing-masing, lihat dari mata orang itu dengan `ask_as.py`.
8. **Misi 2, baris.** Tulis aturan 6 paling akhir. Kalau analis tiba-tiba melihat nol baris, Anda tahu policy mana yang belum ada.
9. **Misi 3, tambah.** Salin `labs/mod-5-1/starter/m3` ke `~/bigco`. Tulis `1_expand.sql` dan `2_backfill.sql`, lalu lihat hasilnya dengan `run_sql.py`.
10. **Misi 3, siap?** Tulis `3_ready.sql`: mulai dari dua alasan tentang angka, lalu alasan tentang query log.
11. **Misi 3, pindah dan buang.** Tulis lima query di `new/`, dan terakhir `4_contract.sql`.
12. **Misi 4, tagihan.** Salin `labs/mod-5-1/starter/m4` ke `~/bigco`, jalankan `cost.py`, dan tulis `bill.sql`.
13. **Misi 4, hemat.** Ubah `schedule.csv`, lalu tulis `layout.sql` dan empat query. Jalankan `cost.py` setelah setiap perubahan.
14. **Misi 5, cari tahu.** Jalankan `make_incident.py`, lihat `daily_revenue`, log, dan daftar perubahannya, lalu isi `answer.json`.
15. **Misi 5, perbaiki.** Perbaiki `pipeline.py`, tulis `backfill.py`, dan perbaiki sistem Anda sendiri dengannya.
16. **Misi 5, belajar.** Tulis `monitor.sql` dan `REPORT.md`.
17. **Misi 6, salin dan bandingkan.** Jalankan `make_warehouse.py`, tulis `migrate.py` dan `compare.py`, lalu lihat laporan mana yang berbeda.
18. **Misi 6, terjemahkan dan putuskan.** Perbaiki laporan satu per satu sampai `compare.py` hanya berkata OK, dan tulis `switch.sql`.
19. **Bukti.** Setelah `--mission all` lulus, jalankan `python3 scripts/prove.py mod-5-1 ~/bigco`.

### @files
- labs/mod-5-1/starter/m1/pipeline.py :: Misi 1: file kerja Anda, dengan enam aturan di bagian atas :: starter
- labs/mod-5-1/starter/m1/config.json :: Misi 1: pengaturan dev dan prod :: starter
- labs/mod-5-1/starter/m2/grants.sql :: Misi 2: file kerja Anda, dengan enam aturan di bagian atas :: starter
- labs/mod-5-1/m2_setup.sql :: Misi 2: database dan hak akses hari ini :: data
- labs/mod-5-1/ask_as.py :: Misi 2: jalankan query sebagai salah satu orang di KopiKu :: config
- labs/mod-5-1/starter/m3/1_expand.sql :: Misi 3: langkah 1, dengan semua aturan di bagian atas :: starter
- labs/mod-5-1/starter/m3/2_backfill.sql :: Misi 3: langkah 2 :: starter
- labs/mod-5-1/starter/m3/3_ready.sql :: Misi 3: langkah 3 :: starter
- labs/mod-5-1/starter/m3/4_contract.sql :: Misi 3: langkah terakhir :: starter
- labs/mod-5-1/starter/m3/new/finance.sql :: Misi 3: salah satu dari lima query baru :: starter
- labs/mod-5-1/m3_teams/finance.sql :: Misi 3: salah satu dari lima query lama :: data
- labs/mod-5-1/run_sql.py :: Misi 3: jalankan file Anda pada database latihan yang baru :: config
- labs/mod-5-1/starter/m4/bill.sql :: Misi 4: siapa menghabiskan berapa, dengan semua aturan di bagian atas :: starter
- labs/mod-5-1/starter/m4/layout.sql :: Misi 4: proses malam yang menulis file yang lebih baik :: starter
- labs/mod-5-1/starter/m4/schedule.csv :: Misi 4: seberapa sering setiap query berjalan :: starter
- labs/mod-5-1/starter/m4/queries/support.sql :: Misi 4: salah satu dari empat query yang ditulis ulang :: starter
- labs/mod-5-1/cost.py :: Misi 4: mencetak tagihan, hari ini dan dengan file Anda :: config
- labs/mod-5-1/make_incident.py :: Misi 5: membangun sistem yang rusak di workspace Anda :: config
- labs/mod-5-1/starter/m5/pipeline.py :: Misi 5: pipeline malam itu, dengan aturan perbaikannya :: starter
- labs/mod-5-1/starter/m5/backfill.py :: Misi 5: memuat ulang satu rentang hari :: starter
- labs/mod-5-1/starter/m5/monitor.sql :: Misi 5: alarmnya :: starter
- labs/mod-5-1/starter/m5/answer.json :: Misi 5: apa yang Anda temukan :: starter
- labs/mod-5-1/starter/m5/REPORT.md :: Misi 5: post-mortem :: starter
- labs/mod-5-1/make_warehouse.py :: Misi 6: menaruh warehouse lama di workspace Anda :: config
- labs/mod-5-1/starter/m6/migrate.py :: Misi 6: menyalin tabel, dengan semua aturan di bagian atas :: starter
- labs/mod-5-1/starter/m6/compare.py :: Misi 6: membandingkan yang lama dan yang baru :: starter
- labs/mod-5-1/starter/m6/switch.sql :: Misi 6: go atau wait :: starter
- labs/mod-5-1/starter/m6/reports/basket.sql :: Misi 6: salah satu dari lima laporan yang diterjemahkan :: starter
- labs/mod-5-1/check.py :: Pemeriksa: satu bagian per misi, tiga tingkat petunjuk :: test
- labs/mod-5-1/check_m1.py :: Pemeriksaan untuk misi 1 :: test
- labs/mod-5-1/check_m2.py :: Pemeriksaan untuk misi 2 :: test
- labs/mod-5-1/check_m3.py :: Pemeriksaan untuk misi 3 :: test
- labs/mod-5-1/check_m4.py :: Pemeriksaan untuk misi 4 :: test
- labs/mod-5-1/check_m6.py :: Pemeriksaan untuk misi 6 :: test
- labs/mod-5-1/check_m5.py :: Pemeriksaan untuk misi 5 :: test
- labs/mod-5-1/m4_meter.py :: Meteran yang menghitung byte yang dibaca query :: config
- labs/mod-5-1/m3_data.py :: Membuat tabel dan query log untuk misi 3 :: config
- labs/mod-5-1/m2_db.py :: Menjalankan PostgreSQL terpisah untuk misi 2 :: config
- labs/mod-5-1/fetch_data.py :: Membuat data penjualan tiga hari untuk 500 toko dan memeriksa hash-nya :: config
- labs/mod-5-1/requirements.txt :: DuckDB, PostgreSQL untuk misi 2, fsspec untuk misi 4 :: config

### @deliverables
- `python3 labs/mod-5-1/check.py ~/bigco --mission all` lulus di komputer Anda sendiri
- Anda bisa menjelaskan mengapa dev dan prod menjalankan kode yang sama, dan di mana perbedaannya disimpan
- Anda bisa menjelaskan apa saja yang dicakup sidik jari, dan mengapa perubahan config juga harus menutup gerbang
- Untuk setiap grup dari empat grup itu, Anda bisa menyebutkan apa yang bisa dilihat, apa yang tidak, dan baris `grants.sql` mana yang menentukannya
- Anda bisa menjelaskan dalam urutan apa tabel bersama diubah, dan langkah mana yang tidak bisa dibatalkan
- Anda bisa menyebutkan query mana yang paling mahal, dan untuk setiap penghematan: apakah ia mengurangi proses, mengurangi bacaan, atau menghentikan sesuatu
- Anda bisa menceritakan insidennya dalam dua menit: apa yang dilihat orang, penyebabnya, perbaikannya, dan apa yang mencegahnya lain kali
- Anda bisa menyebutkan empat hal yang bekerja berbeda di dua dialek SQL tanpa pesan error

### @verify
```bash
python3 labs/mod-5-1/check.py ~/bigco --mission all
python3 scripts/prove.py mod-5-1 ~/bigco
```

## @chaos Uji coba yang mengosongkan tabel asli
### @scenario
Sebuah jaringan dengan ratusan toko punya satu tabel penjualan. Semua laporan membacanya. Seorang engineer ingin mencoba cara memuat data yang lebih cepat. Skripnya mulai dengan menghapus seluruh isi tabel, karena "sebentar lagi saya muat ulang". Pengaturan koneksi di laptopnya sama dengan di produksi: database-nya cuma satu, dan semua orang memakai login yang sama.

Penghapusannya berhasil. Pemuatannya berhenti di tengah jalan karena error. Saat itu pukul 8.55. Pukul 9.00 para manajer toko membuka laporan dan hampir tidak melihat apa-apa.

### @cause
**Tidak ada tempat terpisah untuk uji coba**, dan tidak ada yang bertanya "apakah ini sudah pernah lulus di suatu tempat?". Engineer itu membuat kesalahan yang wajar. Tembok yang tidak ada mengubahnya menjadi insiden.

Dua hal lain memperburuknya: login pribadi bisa menghapus tabel produksi, dan penghapusan serta pemuatan tidak berada dalam satu transaksi, sehingga pekerjaan yang setengah jadi terlihat oleh semua orang.

### @fix
1. **Pulihkan dulu**: kembalikan tabel dari time travel atau backup (Modul 2.6), lalu cocokkan totalnya dengan sumber.
2. **Buat environment dev** dengan database sendiri dan sebagian kecil data.
3. **Cabut akses tulis** ke produksi dari login pribadi. Hanya pipeline yang sudah dirilis yang boleh menulis di sana.
4. **Tambahkan gerbang**: produksi hanya menerima versi yang sudah lulus di dev.
5. **Letakkan hapus dan masukkan dalam satu transaksi**, sehingga pembaca melihat tabel lama atau tabel baru, tidak pernah setengahnya.

### @pattern
Orang akan selalu berbuat salah, jadi beri kesalahan itu tempat yang tidak berbahaya. Pakai satu basis kode, simpan perbedaannya di config, dan biarkan produksi hanya menerima apa yang sudah lulus.

## @quiz
### Mengapa dev dan prod sebaiknya menjalankan kode yang sama?
- [ ] Dua versi butuh dua database, dan itu terlalu mahal untuk sebagian besar tim data
- [x] Kalau berbeda, Anda menguji satu program lalu menjalankan program lain yang belum diuji
- [ ] Kode yang sama membuat kedua environment selalu berisi baris yang persis sama setiap saat
- [ ] Git tidak bisa menyimpan dua versi dari satu file, jadi tidak ada cara lain untuk itu

> Sebuah uji hanya bercerita tentang hal yang diuji. Perbedaan seperti database dan ukuran data tempatnya di config.

### Di mana path database produksi sebaiknya ditulis?
- [ ] Di dalam kode, di blok `if env == "prod"`, supaya semua orang bisa membacanya di sana
- [ ] Di nama skripnya, supaya tidak ada yang salah menjalankan skrip secara tidak sengaja
- [x] Di config untuk environment prod, yang dibaca oleh kode ketika program mulai berjalan
- [ ] Di pesan untuk tim, karena path seperti ini adalah rahasia bagi orang di luar perusahaan

> Kode bertanya kepada config ke mana harus menulis. Environment baru berarti satu blok config baru, tanpa perubahan di kode.

### Sebuah pipeline dijalankan tanpa `--env`. Apa perilaku yang paling aman?
- [ ] Pakai dev, karena proses di dev tidak akan pernah merugikan siapa pun di perusahaan
- [ ] Pakai environment dari proses sebelumnya, karena kemungkinan besar itu yang dimaksud
- [ ] Jalankan di kedua environment secara berurutan, lalu bandingkan kedua hasilnya di akhir
- [x] Berhenti dengan error dan tidak menulis apa pun, karena tempat tujuannya tidak jelas

> Nilai bawaan yang diam-diam menyembunyikan kesalahan. Kalau proses malam lupa opsinya dan masuk ke dev, prod diam-diam tidak mendapat data baru.

### Apa yang dibuktikan oleh sidik jari di tiket rilis?
- [x] Bahwa persis kode ini dan config ini sudah lulus di dev, sampai ke huruf terakhirnya
- [ ] Bahwa kodenya tidak berisi kesalahan, karena SHA-256 memeriksa logika sebuah program
- [ ] Bahwa orang yang memulai proses ini punya izin untuk mengubah tabel di produksi
- [ ] Bahwa data di dev dan data di prod isinya sama pada hari ketika rilis dilakukan

> Hash hanya mengenali filenya. Ia berkata "inilah versi yang lulus". Seberapa baik ujinya adalah pertanyaan lain.

### Seseorang hanya mengubah `config.json` setelah proses dev. Apakah prod masih boleh terbuka?
- [ ] Ya, karena kodenya tetap sama dan di dalam pipeline hanya kode yang bisa punya bug
- [x] Tidak, pengaturan yang salah bisa merusak prod separah kode yang salah, jadi harus diuji
- [ ] Ya, tetapi hanya kalau orang itu menuliskan alasan perubahannya di dalam tiket rilis
- [ ] Tidak, karena file config sama sekali tidak boleh diubah lagi setelah rilis yang pertama

> Path database atau batas yang salah adalah salah satu penyebab insiden yang paling umum. Karena itu sidik jari mencakup kedua file.

### Dev bekerja dengan 50 dari 500 toko. Apa risikonya?
- [ ] Proses dev lebih lama daripada proses prod karena harus melewati 450 toko lainnya
- [ ] Kedua environment tidak bisa lagi memakai nama tabel dan nama kolom yang sama
- [x] Masalah yang hanya ada di toko lain tidak terlihat sebelum proses di prod
- [ ] Tidak ada, karena semua toko mengirim data dengan cara dan pada waktu yang sama

> Dev yang kecil itu cepat dan murah, tetapi tidak melihat semuanya. Karena itu prod tetap punya quality gate sendiri (aturan 4), dan perusahaan besar menambahkan environment staging dengan data penuh.

### Dalam urutan apa pipeline yang hati-hati bekerja?
- [ ] Tulis datanya, periksa, lalu hapus lagi kalau pemeriksaannya menemukan masalah
- [ ] Buka database, hapus hari yang lama, periksa filenya, lalu masukkan baris yang baru
- [x] Periksa dulu semua alasan untuk berhenti, lalu tulis kalau tidak ada yang berlaku
- [ ] Tulis tiket rilisnya, jalankan pemeriksaannya, lalu muat datanya ke dalam tabel

> Tolak dulu, tulis terakhir. Proses yang ditolak meninggalkan semuanya persis seperti semula, dan Anda tidak perlu membersihkan apa pun.

### Dari hal apa gerbang ini TIDAK melindungi Anda?
- [ ] Proses prod dengan kode yang diubah setelah proses dev terakhir yang berhasil selesai
- [ ] Proses prod dengan config yang diubah setelah proses dev terakhir yang berhasil selesai
- [ ] Proses prod pertama dari pipeline baru yang belum pernah dijalankan siapa pun di dev
- [x] Orang dengan akses tulis yang membuat tiket palsu atau mengubah prod secara langsung

> Gerbang ini menghentikan kesalahan, bukan kecurangan. Perusahaan sungguhan juga mencabut akses tulis ke produksi dari login pribadi, dan itu urusan kontrol akses.

### Anda mengaktifkan row-level security dan satu dashboard tiba-tiba menampilkan 0 penjualan. Apa kemungkinan penyebabnya?
- [ ] Policy itu menghapus baris lama, sehingga tabelnya harus dimuat ulang dari sumber data
- [x] Grup milik dashboard itu tidak punya policy, jadi jawabannya kosong dan bukan error
- [ ] Row-level security membuat query begitu lambat sampai dashboard berhenti menunggu
- [ ] Dashboard itu kehilangan hak atas schema, dan error-nya disembunyikan dari pengguna

> Dengan row-level security aktif, baris tersembunyi kecuali ada policy yang menampilkannya. `SELECT` atau `USAGE` yang kurang menghasilkan error. Policy yang kurang menghasilkan keheningan.

### Mengapa hak diberikan kepada grup dan bukan langsung kepada orang?
- [ ] PostgreSQL tidak mengizinkan GRANT kepada sebuah login, jadi memang tidak ada cara lain
- [ ] Grup lebih cepat, karena database hanya perlu memeriksa satu hak untuk setiap query
- [x] Saat orang masuk atau pindah kerja, cukup satu keanggotaan berubah, tanpa hak tersisa
- [ ] Anggota sebuah grup bisa saling melihat query, sehingga pemeriksaan tahunan lebih mudah

> Hak yang diberikan kepada seseorang "untuk satu sore saja" mudah terlupa. Di misi ini ada satu yang umurnya sudah dua tahun.

### Dalam urutan apa Anda mengganti kolom yang dibaca tim lain?
- [ ] Ganti nama kolomnya di malam hari, lalu beri tahu semua tim nama barunya di pagi hari
- [ ] Buang kolom lama, tambah kolom baru, lalu isi lagi semuanya dari file-file sumbernya
- [x] Tambah kolom baru, isi, biarkan setiap tim pindah, dan buang kolom lama paling akhir
- [ ] Buat salinan tabel untuk masing-masing tim, sehingga semua orang punya versi sendiri

> Dalam urutan ini tidak ada saat ketika sesuatu yang kemarin berjalan tiba-tiba berhenti. Hanya langkah terakhir yang tidak bisa dibatalkan.

### Semua tim bilang sudah pindah. Mengapa Anda tetap melihat query log sebelum membuang kolom lama?
- [ ] Log itu mempercepat penghapusan, karena database jadi tahu baris mana yang dilewati
- [x] Laporan yang terlupa masih membaca kolom itu, dan log menunjukkannya saat orang lupa
- [ ] Database menolak membuang kolom sampai ada orang yang membaca seluruh isi query log
- [ ] Log itu menyimpan salinan kolom lama, sehingga bisa dipulihkan lagi saat dibutuhkan

> Orang menjawab dari ingatan. Log menunjukkan apa yang benar-benar berjalan. Laporan yang berjalan seminggu atau sebulan sekali biasanya yang dilupakan semua orang.

### Sebuah query mencari satu pelanggan di file 250 GB dan mengembalikan 33 baris. Kapan ia membaca jauh lebih sedikit?
- [ ] Kalau Anda menambahkan LIMIT 33, karena engine berhenti begitu baris itu ditemukan
- [ ] Kalau warehouse-nya lebih besar, karena lebih banyak mesin membaca file bersamaan
- [x] Kalau file diurutkan menurut pelanggan, karena grup tanpa pelanggan itu dilewati
- [ ] Kalau query berjalan malam hari, karena engine punya lebih banyak waktu mencarinya

> Engine membandingkan nomor pelanggan dengan nilai terkecil dan terbesar di setiap row group. Hanya di file yang terurut rentang itu menyingkirkan sebagian besar grup.

### Sebuah laporan sudah lima minggu tidak dibuka. Bolehkah Anda mematikannya?
- [ ] Ya, lima minggu itu lama, dan laporan yang dibutuhkan pasti dibuka setiap hari kerja
- [x] Belum, mungkin itu laporan bulanan: lihat rentang lebih panjang, tanya pemiliknya
- [ ] Tidak, laporan tidak boleh dimatikan lagi begitu ada orang yang pernah memintanya
- [ ] Ya, karena setiap prosesnya berbiaya, dan pemiliknya selalu bisa menulis ulang query-nya

> Jarang dipakai dan tidak dipakai terlihat sama di log yang pendek. Di misi ini tim keuangan membuka laporannya sekitar sebulan sekali, dan laporan itu tetap dibutuhkan.

### Proses malam melewati file yang hilang dan berakhir dengan SUCCESS. Apa masalah sebenarnya?
- [ ] Filenya terlambat, jadi tim lain harus berjanji untuk selalu tepat waktu mulai sekarang
- [x] Pipeline menganggap hari yang tidak lengkap sebagai baik, jadi tidak ada yang diberi tahu
- [ ] Log-nya terlalu panjang, sehingga orang yang piket tidak melihat baris peringatannya
- [ ] Database menerima lebih sedikit baris dari biasanya dan seharusnya menolak semuanya

> File akan terlambat lagi. Yang harus berubah adalah proses tidak lengkap yang terlihat sukses. Setelah itu, file yang terlambat hanya berarti sedikit penundaan, bukan laporan yang salah.

### Dalam urutan apa Anda bekerja ketika angka beberapa hari terakhir salah?
- [ ] Muat ulang semua hari sekaligus, lalu cari penyebabnya nanti kalau sudah ada waktu
- [ ] Tulis laporannya, perbaiki data, perbaiki pipeline, baru setelah itu beri kabar
- [ ] Perbaiki datanya langsung di tabel dengan tangan, karena itu cara yang paling cepat
- [x] Beri kabar, temukan hari dan penyebabnya, perbaiki pipeline, baru kemudian datanya

> Kalau Anda memuat ulang dengan pipeline yang masih rusak, barisnya bisa menjadi ganda, dan malam ini hal yang sama terjadi lagi.

### Warehouse lama dan baru punya jumlah penjualan dan total pendapatan yang sama. Apakah salinannya benar?
- [ ] Ya, karena dua salinan yang salah tidak mungkin punya jumlah baris dan total yang sama
- [x] Belum terbukti, karena dua kesalahan bisa saling menutupi, jadi bandingkan per baris
- [ ] Ya, kalau warehouse baru lebih cepat dan tidak ada pesan error di laporan mana pun
- [ ] Tidak, karena dua sistem database berbeda tidak bisa berisi nilai yang persis sama

> Satu penjualan yang kelebihan 1.000 dan satu yang kekurangan 1.000 tidak mengubah kedua angka itu, padahal pendapatan dua toko menjadi salah.

### Selama kepindahan Anda menemukan kesalahan di laporan lama. Apa rencana terbaik?
- [ ] Perbaiki di warehouse baru saja, karena yang lama sebentar lagi akan dimatikan
- [ ] Perbaiki di keduanya pada hari yang sama, dan hentikan perbandingan sampai selesai
- [x] Pindahkan beserta kesalahannya, catat, lalu perbaiki nanti sebagai perubahan sendiri
- [ ] Jangan ikutkan laporan ini, karena tidak boleh ada yang melihat angka yang salah

> Samakan dulu, baru perbaiki. Selama kedua sisi seharusnya sama, setiap perbedaan adalah kesalahan kepindahan, dan mudah terlihat.

## @resources
- [The Twelve-Factor App: Config](https://12factor.net/config)
- [GitHub Docs: Mengelola environment untuk deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
- [Martin Fowler: Parallel Change (expand and contract)](https://martinfowler.com/bliki/ParallelChange.html)
- [Dokumentasi DuckDB: Performa Parquet](https://duckdb.org/docs/stable/guides/performance/file_formats)
- [Google SRE Book: Budaya post-mortem](https://sre.google/sre-book/postmortem-culture/)
- [Dokumentasi DuckDB: Dialek SQL-nya](https://duckdb.org/docs/stable/sql/dialect/overview)
- [SQLGlot: menerjemahkan SQL antardialek](https://github.com/tobymao/sqlglot)
- [Dokumentasi PostgreSQL: Hak akses](https://www.postgresql.org/docs/16/ddl-priv.html)
- [Dokumentasi PostgreSQL: Row Security Policies](https://www.postgresql.org/docs/16/ddl-rowsecurity.html)
- [Dokumentasi DuckDB: Transaksi](https://duckdb.org/docs/stable/sql/statements/transactions)
- [Dokumentasi Python: hashlib](https://docs.python.org/3/library/hashlib.html)
