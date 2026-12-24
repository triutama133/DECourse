---
title: Misi Perusahaan Besar: KopiKu Tumbuh Menjadi 500 Toko
duration: satu atau dua malam per misi
summary: Misi opsional untuk dikerjakan setelah capstone. KopiKu kini punya 500 toko dan beberapa tim data, dan masalah jenis baru muncul: uji coba yang tidak boleh menyentuh laporan asli, dan misi lain yang akan menyusul. Anda mendapat aturan dan pemeriksa; solusinya Anda tulis di komputer sendiri, gratis.
why: Proyek kecil mengajari Anda membuat pipeline berjalan. Di perusahaan besar, sebagian besar pipeline sudah berjalan. Yang sulit adalah mengubahnya tanpa merusak pekerjaan orang lain. Pewawancara menanyakan hal ini, dan tidak banyak kursus pemula yang memberi kesempatan melatihnya.
---

## @outcomes
- Menjalankan satu pipeline di dua environment, dev dan produksi, dengan semua perbedaan di file config
- Menahan proses di produksi sampai kode dan config yang persis sama lulus di dev
- Menjelaskan kepada pewawancara bagaimana perubahan berjalan dari laptop Anda ke produksi, dan apa yang menghentikan perubahan yang buruk

## @prereq
Selesaikan minimal satu capstone dulu (4.1 paling cocok). Anda perlu Modul 0.1 (virtual environment), 1.2 (idempotensi, opsi command line), 2.1 (DuckDB), dan 2.5 (quality gate). Semuanya berjalan di komputer Anda sendiri. Anda tidak perlu akun cloud dan tidak ada biaya.

## @lesson Cara kerja misi {optional}
> **Singkatnya:** setiap misi adalah satu masalah dari perusahaan besar. Anda mendapat aturan, file awal, dan pemeriksa. Solusinya Anda tulis sendiri.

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
> **Singkatnya:** Anda menjalankan pipeline yang sama di dua tempat. **Dev** kecil dan aman. **Produksi** (prod) berisi laporan asli. Perubahan boleh masuk ke prod hanya setelah lulus di dev.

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

## @lab Lab: misi-misinya
Setiap misi punya folder sendiri di workspace `~/bigco` dan bagian sendiri di pemeriksa. Kerjakan dengan kecepatan yang Anda suka.

### @steps
1. **Persiapan.** Jalankan lima perintah dari materi pertama. Pemeriksa harus berjalan dan gagal pada file awal.
2. **Misi 1, config.** Buka `~/bigco/m1/config.json` dan beri dev toko 1 sampai 50. Lalu tulis aturan 1 dan 2 di `~/bigco/m1/pipeline.py`.
3. **Misi 1, alasan untuk berhenti.** Tulis aturan 6 (tidak ada tiket, exit code 4) dan aturan 4 (terlalu banyak baris ditolak, exit code 3). Tidak boleh ada yang ditulis sebelum pemeriksaan ini.
4. **Misi 1, pekerjaannya.** Tulis aturan 3 (hapus hari-hari yang ada di file lalu masukkan lagi, dalam satu transaksi) dan aturan 5 (tiketnya).
5. **Coba seperti pengguna.** Jalankan dev, lalu prod, pada `labs/mod-5-1/data/sales_2026-03-01.csv` dengan `--home ~/bigco/m1/home`. Ubah satu huruf di komentar `pipeline.py` dan jalankan prod lagi: ia harus menolak.
6. **Bukti.** Setelah `--mission all` lulus, jalankan `python3 scripts/prove.py mod-5-1 ~/bigco`.

### @files
- labs/mod-5-1/starter/m1/pipeline.py :: Misi 1: file kerja Anda, dengan enam aturan di bagian atas :: starter
- labs/mod-5-1/starter/m1/config.json :: Misi 1: pengaturan dev dan prod :: starter
- labs/mod-5-1/check.py :: Pemeriksa: satu bagian per misi, tiga tingkat petunjuk :: test
- labs/mod-5-1/check_m1.py :: Pemeriksaan untuk misi 1 :: test
- labs/mod-5-1/fetch_data.py :: Membuat data penjualan tiga hari untuk 500 toko dan memeriksa hash-nya :: config
- labs/mod-5-1/requirements.txt :: DuckDB :: config

### @deliverables
- `python3 labs/mod-5-1/check.py ~/bigco --mission all` lulus di komputer Anda sendiri
- Anda bisa menjelaskan mengapa dev dan prod menjalankan kode yang sama, dan di mana perbedaannya disimpan
- Anda bisa menjelaskan apa saja yang dicakup sidik jari, dan mengapa perubahan config juga harus menutup gerbang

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

## @resources
- [The Twelve-Factor App: Config](https://12factor.net/config)
- [GitHub Docs: Mengelola environment untuk deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
- [Dokumentasi DuckDB: Transaksi](https://duckdb.org/docs/stable/sql/statements/transactions)
- [Dokumentasi Python: hashlib](https://docs.python.org/3/library/hashlib.html)
