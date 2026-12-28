---
title: Format Tabel Terbuka: Apache Iceberg dan Delta Lake
duration: 3 minggu
summary: Pelajari bagaimana format tabel terbuka mengubah folder berisi file Parquet biasa menjadi tabel produksi sejati dengan transaksi ACID, histori snapshot, evolusi skema tanpa rewrite, dan row-level delete, dengan memeriksa langsung pohon metadata Iceberg dan transaction log Delta Lake di disk.
why: Banyak kursus memperlakukan data lake sebatas folder berisi file Parquet. Tanpa format tabel terbuka, Anda akan menghadapi pembacaan data parsial, konflik penulisan konkuren, mustahilnya penghapusan baris GDPR, dan kerusakan skema diam-diam, masalah nyata yang melahirkan teknologi table format.
---

## @outcomes
- Menjelaskan masalah-masalah teknis spesifik pada arsitektur "folder berisi file Parquet" yang diselesaikan oleh format tabel terbuka
- Menggambarkan pohon metadata Apache Iceberg (katalog, file metadata, manifest list, manifest, data files) dan menjelaskan fungsi arsitektur dari setiap lapisannya
- Menjelaskan mekanisme atomic commit, cara optimistic concurrency control menyelesaikan dua proses penulisan bersamaan, dan jaminan snapshot isolation bagi pembaca
- Mempraktikkan time travel, row-level delete, serta evolusi skema dan partisi, dan memahami mengapa perintah delete tidak menghapus data secara fisik seketika
- Membandingkan arsitektur Apache Iceberg dan Delta Lake (pohon metadata versus transaction log) serta menguasai tugas pemeliharaan berkala tabel produksi

## @prereq
Modul 2.1 (Parquet, row group, statistik min/max). Jalankan `pip install -r labs/mod-2-2/requirements.txt` untuk memasang PyIceberg dan delta-rs; tidak memerlukan Docker maupun akun cloud karena lab menggunakan katalog SQLite lokal dan folder disk biasa.

## @part Iceberg

## @lesson Masalah besar di balik folder berisi file Parquet
Modul 2.1 telah memberi Anda format file kolumnar yang sangat efisien. Langkah logis berikutnya adalah membangun sebuah **data lake**: menyimpan ribuan file Parquet di dalam object storage murah (Amazon S3, GCS, MinIO, atau folder lokal) lalu mengeksekusi query di atasnya. Namun di lingkungan produksi nyata, deretan masalah berikut akan langsung muncul:

1. **Ketiadaan Atomic Writes.** Pipeline batch yang menulis 200 file Parquet dapat tiba-tiba mati setelah menulis 120 file. Pembaca (analis/dashboard) kini melihat data yang baru terisi 60%, tanpa ada penanda bahwa proses tersebut gagal. Sebaliknya, pipeline yang berniat mengganti data dengan menghapus file lama lalu menulis file baru menciptakan celah waktu di mana tabel tampak kosong melompong.
2. **Ketiadaan Konsistensi Pembacaan (Consistent View).** Query yang melakukan listing folder lalu mulai membaca file dari disk berisiko membaca sebagian file baru dari proses penulisan yang belum selesai, sehingga data menjadi korup atau tidak sinkron.
3. **Konflik Antara Penulis Konkuren (Conflicting Writers).** Dua pipeline yang menulis data ke folder yang sama secara bersamaan tidak memiliki mekanisme koordinasi. Hasil salah satu proses dapat tertimpa tanpa jejak, atau tabel berakhir dengan jutaan baris duplikat.
4. **Mustahil Melakukan Row-Level Changes.** File Parquet bersifat immutable (tidak dapat dimodifikasi di tempat). Permintaan seperti "hapus data pengguna #4821" (kewajiban hukum regulasi privasi seperti GDPR / UU PDP) atau "perbarui status pesanan ini" memaksa engineer mencari setiap file yang memuat baris tersebut, menulis ulang seluruh file secara manual, dan menukar file di disk tanpa mengganggu query aktif.
5. **Operasi Listing Objek Sangat Lambat.** Cloud object storage melakukan operasi listing file secara lambat (maksimal beberapa ribu objek per detik). Tabel analitik berisi 500.000 file membutuhkan waktu bermenit-menit hanya untuk *mengetahui* file apa saja yang harus dibaca, bahkan sebelum membaca byte pertama.
6. **Perubahan Skema Sangat Rentan Rusak.** Mengubah nama kolom membuat query terhadap file lama gagal; menambah kolom membuat file lama kehilangan nilai tersebut; mengubah tipe data memicu error parsing tergantung urutan file yang dibaca.
7. **Kehilangan Histori dan Time Travel.** Anda tidak dapat memeriksa "seperti apa bentuk data tabel ini kemarin pagi" atau membatalkan (rollback) pemuatan data yang rusak.
8. **Partisi Berbasis Nama Folder** (`month=2026-01/`) memaksa setiap pengguna mengetahui struktur folder fisik; query dengan filter `WHERE order_ts > ...` gagal memanfaatkan folder partisi dan terpaksa memindai seluruh data dari awal (full table scan).

**Format tabel terbuka (Open Table Formats)** menyelesaikan seluruh masalah di atas melalui satu konsep revolusioner: **mendefinisikan tabel bukan sebagai "seluruh file yang berada di folder", melainkan sebagai daftar file eksplisit dan berversi yang dicatat di dalam lapisan metadata, serta memodifikasi tabel dengan mengganti pointer metadata tersebut secara atomik.** File data fisik tetap berupa file Parquet biasa yang immutable; format tabel menambahkan lapisan metadata cerdas di atasnya.

Tiga format tabel terbuka utama di industri saat ini adalah **Apache Iceberg**, **Delta Lake**, dan **Apache Hudi**. Mereka bukan format file penyimpanan (datanya tetap Parquet) dan bukan mesin komputasi: Spark, Trino, Flink, DuckDB, Snowflake, BigQuery, dan alat lainnya dapat membaca dan menulis format ini. Dipadukan dengan mesin query dan katalog metadata, lahirlah arsitektur **Lakehouse**: keandalan transaksi ACID setara data warehouse tradisional di atas media penyimpanan murah data lake.

> 🛠 **Coba sendiri (10 menit, Python dengan `pandas` dan `pyarrow`).** Impor `os` dan `import pandas as pd`, buat folder target dengan `os.makedirs("lake/orders", exist_ok=True)`, muat `data/orders.csv` dengan `pd.read_csv("data/orders.csv")`, lalu potong menjadi lima bagian berisi 727 baris (`df.iloc[i*727:(i+1)*727]`). Tulis sebagai `lake/orders/part-0.parquet` sampai `part-4.parquet`, tetapi buat job-nya mati dengan `raise RuntimeError("job killed")` tepat sebelum menulis file keempat. Sekarang baca foldernya dengan `pd.read_parquet("lake/orders")` dan bandingkan jumlah barisnya dengan 3634. Lalu perbaiki penulisnya agar pembaca tidak pernah melihat setengah tabel: tulis ke `lake/orders.tmp` dan baru `os.rename` menjadi `lake/orders` setelah kelima file ada. Buat crash lagi di folder baru dan periksa apa yang ditemukan pembaca. Hapus `lake/` setelah selesai.
>
> **Seharusnya Anda melihat:** penulis yang rusak meninggalkan `lake/orders` berisi 3 file dan pembaca mengembalikan `2181` baris dari 3634 **tanpa error sama sekali**. Dengan penulis folder-sementara-lalu-rename, `lake/orders` tidak ada setelah crash, sehingga pembaca gagal dengan jelas lewat `FileNotFoundError` alih-alih diam-diam mengembalikan data sebagian, dan sisa `orders.tmp` mudah ditemukan dan dibersihkan. Table format (pelajaran berikutnya) melakukan trik yang sama dengan file metadata, bukan rename folder.

:::ask Sebuah job menulis 200 file Parquet ke sebuah folder lalu crash setelah 120. Apa yang dilihat pembaca folder biasa?
@options
* 60% data, tanpa tanda bahwa isinya belum lengkap
error yang memblokir semua pembaca untuk sementara
tidak ada, karena penulisan sebagian dibatalkan
@why
Folder tidak punya transaksi. Separuh file begitu saja ada di sana, dan tidak ada tanda tabel belum lengkap. Format tabel memperbaikinya dengan menerbitkan perubahan hanya saat commit metadata-nya berhasil.
:::

## @lesson Arsitektur Iceberg: pohon metadata hierarkis
Bayangkan Iceberg seperti kartu katalog perpustakaan: alih-alih menyusuri setiap rak untuk mengecek buku apa yang ada saat ini, pembaca cukup melihat satu kartu indeks terbaru di meja depan (`metadata.json`), mengikuti rujukan daftar rak (`manifest list`), lalu membaca ringkasan tiap rak (`manifest`) sebelum menyentuh satu pun buku (`*.parquet`).

Arsitektur Apache Iceberg dirancang sebagai **pohon file metadata immutable (metadata tree)** dengan satu pointer atomik tunggal di bagian puncaknya:

```text
catalog                 "tabel shop.orders -> file metadata aktif"          (satu pointer atomik)
  └─ metadata.json      skema, spesifikasi partisi, daftar snapshot, snapshot aktif
       └─ manifest list (snap-*.avro)   satu per snapshot: daftar manifest yang membentuk versi tersebut
            └─ manifest (*.avro)        daftar file Parquet data beserta statistik min/max dan partisi
                 └─ data file (*.parquet)
```

(Manifest list dan manifest disimpan dalam format **Apache Avro** (`.avro`), yakni format biner berbasis baris yang ringkas dan menyertakan skemanya sendiri.)

Mari kita telaah tabel nyata dari lab praktis setelah menerima dua kali operasi penambahan data (append). File `metadata.json` mencatat skema tabel lengkap dengan **field id numerik**, spesifikasi partisi, dan daftar snapshot:

```json
{ "format-version": 2,
  "location": "file:///.../warehouse/shop/orders",
  "schemas": [{"fields": [{"id": 1, "name": "order_id", "type": "long"}, "...", {"id": 4, "name": "status", "type": "string"}]}],
  "partition-specs": [{"spec-id": 0, "fields": [{"source-id": 3, "transform": "day", "name": "order_day"}]}],
  "snapshots": [
    {"snapshot-id": 450127879888050227, "manifest-list": "snap-4501...avro",
     "summary": {"operation": "append", "added-records": "3", "total-records": "3"}},
    {"snapshot-id": 6372821490839696416, "parent-snapshot-id": 450127879888050227, "manifest-list": "snap-6372...avro",
     "summary": {"operation": "append", "added-records": "2", "total-records": "5"}}],
  "refs": {"main": {"snapshot-id": 6372821490839696416, "type": "branch"}} }
```

Bacalah dari lapisan paling atas. **Katalog (Catalog)** mencatat file metadata versi mana yang sedang aktif saat ini. File metadata tersebut mendaftarkan seluruh **snapshot** (masing-masing mewakili satu kondisi utuh tabel pada titik waktu tertentu); `refs.main` menunjuk ke snapshot aktif terkini. Setiap snapshot merujuk ke satu **manifest list**, yang mendaftarkan sekumpulan file **manifest**; setiap manifest mendaftarkan file-file data Parquet fisik beserta statistik rinci (jumlah rekaman, batas nilai min dan max per kolom, serta nilai partisi file). Daun terbawah dari pohon ini adalah file Parquet fisik.

Mengapa Iceberg membagi metadata ke dalam banyak lapisan hierarki? Jawabannya adalah **skalabilitas dan pruning tingkat tinggi.** Saat merencanakan eksekusi query, mesin pembaca cukup membaca file metadata kecil, lalu membaca manifest list, dan memanfaatkan ringkasan partisi serta statistik min/max di dalam manifest untuk **melewati (skip) seluruh file manifest dan file data sebelum membuka satu pun file Parquet**, sepenuhnya tanpa operasi listing direktori. Itulah rahasia mengapa tabel Iceberg dengan jutaan file data mampu menyusun rencana query hanya dalam satu detik.

Di media penyimpanan disk, struktur folder lab setelah tiga kali operasi penulisan data tampak seperti ini:

```text
warehouse/shop/orders/
  metadata/
    00000-....metadata.json   00001-....metadata.json   00002-....   00003-....    (satu per versi tabel)
    snap-....avro (x3)        ....-m0.avro (x3)                                     (manifest lists, manifests)
  data/
    order_day=2026-01-01/00000-0-....parquet
    order_day=2026-01-02/00000-0-....parquet   00000-0-....parquet
```

Perhatikan bahwa **tidak ada satu pun file yang pernah dimodifikasi di tempat**. Operasi penulisan baru akan menambahkan file data baru, file manifest baru, manifest list baru, dan satu file `metadata.json` baru. Seluruh file versi lama tetap utuh di tempatnya. Karakteristik inilah yang memungkinkan fitur histori masa lalu, time travel, dan pembacaan paralel yang sepenuhnya aman. Iceberg juga mendukung **delete files** (catatan baris yang harus disembunyikan) untuk operasi row-level delete.

> 💡 **Jeda Praktik: Pembuatan Tabel Iceberg & Inspeksi Layout Metadata**
> 1. Buka file `labs/mod-2-2/lakehouse.py` di Text Editor (VS Code / Cursor). Jangan mengeksekusi file Python langsung di bash terminal tanpa interpreter.
> 2. Temukan fungsi `create_orders_table(catalog)`. Buat namespace `shop` dan tabel `shop.orders` dengan skema lima kolom (`order_id`, `customer_id`, `order_ts`, `status`, `total_idr`) menggunakan `NestedField` ber-ID eksplisit (dengan `order_id` bertanda `required=True`), serta `PartitionSpec` dengan `DayTransform` pada `order_ts` (bernama `order_day`).
> 3. Implementasikan fungsi `append_batch(table, rows)` untuk menambahkan data sebagai satu snapshot baru, serta fungsi `layout(table)` untuk menghitung file `.metadata.json`, manifest list (`snap-*.avro`), file manifest `*.avro` lainnya di dalam `metadata/`, dan file data parquet di disk.
> 4. Buka terminal Anda dan uji pembentukan tabel Iceberg:
> `pytest labs/mod-2-2/test_lab.py -v -k "test_table_definition or test_data_is_partitioned or test_layout"`
> 5. Pastikan ke-3 pengujian lulus (`3 passed`). Amati bagaimana folder `metadata/` dan `data/` terbentuk di direktori penyimpanan lokal Anda.

:::drill python Lewati file tanpa membukanya
Sebuah manifest tahu hari terkecil dan terbesar di setiap file. Tulis `files_to_open(manifest, first, last)`: `manifest` adalah daftar `(name, min_day, max_day)`. Kembalikan nama file yang **mungkin** berisi hari dari `first` sampai `last`.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("files_to_open") ## Definisikan files_to_open(manifest, first, last).
files_to_open([("a", 1, 10), ("b", 11, 20), ("c", 21, 31)], 12, 14) == ["b"] ## Dua dari tiga file tidak pernah dibuka.
files_to_open([("a", 1, 10), ("b", 11, 20), ("c", 21, 31)], 10, 11) == ["a", "b"] ## Tepinya dihitung: hari 10 ada di a, hari 11 di b.
files_to_open([("a", 1, 31), ("b", 1, 30)], 5, 5) == ["a", "b"] ## Data tidak terurut: setiap file mencakup sebulan penuh, jadi tidak ada yang bisa dilewati.
files_to_open([("a", 5, 8)], 1, 31) == ["a"] ## File-nya berada di dalam rentang yang Anda minta.
@hint
Sebuah file boleh dilewati kalau `max_day < first` atau `min_day > last`. Simpan yang lain.
@solution
def files_to_open(manifest, first, last):
    return [name for name, low, high in manifest if high >= first and low <= last]
:::

:::ask Pada pohon metadata Iceberg, apa yang membuat sebuah commit atomik?
@options
setiap file data ditulis ulang ke folder baru
* satu penunjuk ke metadata baru diganti
pembaca mengunci tabel sampai penulisan selesai
@why
Semua file satu snapshot tidak bisa diubah dan ditulis lebih dulu. Commit adalah penggantian atomik tunggal pada penunjuk katalog, sehingga pembaca melihat snapshot lama atau baru, tidak pernah campuran.
:::

## @lesson Mekanisme Commit, transaksi ACID, dan penulis konkuren
Setiap modifikasi pada tabel Iceberg dieksekusi melalui prosedur **commit**: (1) tulis file-file data Parquet yang baru, (2) tulis file manifest baru, manifest list baru, dan file `metadata.json` baru, (3) minta katalog metadata untuk **menukar pointer tabel secara atomik (atomic swap)** dari file metadata lama ke file metadata baru, *namun hanya jika pointer katalog saat itu masih sama dengan versi saat proses dimulai*. Langkah 1 dan 2 tidak terlihat oleh pembaca (hanya file yatim tanpa referensi). Langkah 3 adalah satu operasi atomik tunggal (compare-and-swap di katalog). Hasilnya, pembaca hanya akan melihat versi lama yang utuh atau versi baru yang utuh, tidak pernah separuh versi. Pipeline yang mengalami crash di langkah 1 hanya meninggalkan file tanpa referensi yang tidak berbahaya, bukan tabel yang rusak. Inilah prinsip **Atomisitas (Atomicity)**.

:::talk Dua penulis sekaligus
@teacher Pekerjaan A dan B sama-sama membaca tabel Iceberg pada snapshot 7 dan masing-masing bersiap menambahkan datanya sendiri. A melakukan commit lebih dulu, membuat snapshot 8. Lalu B mencoba commit penambahannya di atas snapshot 7.
@ask Apa yang terjadi pada pekerjaan B?
@choice B menimpa A, karena penulis terakhir selalu menang | Kalau itu terjadi, data A hilang diam-diam, persis hal yang dirancang untuk dicegah oleh format tabel. Coba lagi.
@choice * Commit B ditolak, B melihat snapshot 8 yang baru dan mencoba lagi | Betul. Commit adalah compare-and-swap: "arahkan tabel ke snapshot baruku, hanya jika ia masih menunjuk ke snapshot 7". Ia sudah tidak menunjuk ke sana, jadi B menyegarkan dan mengulang, dan kedua penambahan selamat.
@choice Keduanya commit sekaligus, dan tabel sekarang punya dua versi | Sebuah tabel punya tepat satu snapshot saat ini pada setiap saat. Coba lagi.
@teacher Itulah optimistic concurrency: jangan mengunci, cukup periksa di saat terakhir apakah ada yang sudah mendahului.
:::

Pendekatan ini menerapkan **Optimistic Concurrency Control (OCC)** (bayangkan seperti `git push` ketimbang mengunci satu file bersama: tiap orang bekerja di salinannya sendiri, lalu katalog mengecek saat commit apakah ada orang lain yang push duluan): proses penulisan tidak mengambil distributed lock; mereka bekerja dengan asumsi tidak ada pihak lain yang mengubah tabel, dan memverifikasinya di langkah commit. Jika dua pipeline penulisan mulai bekerja dari snapshot yang sama dan pipeline pertama berhasil commit, maka operasi compare-and-swap pipeline kedua akan gagal. Langkah berikutnya bergantung pada apakah kedua perubahan tersebut saling *berkonflik*. Pada pengujian lab, pipeline kedua yang memegang metadata lama mencoba melakukan operasi append setelah pipeline pertama commit; PyIceberg mencatat log `Commit failed due to a concurrent update, retrying` dan **berhasil commit pada percobaan ulang**, karena dua operasi append menulis file-file independen yang tidak saling berbenturan, sehingga pipeline kedua dapat me-refresh metadata acuan dan mengulang komit di atas versi terbaru. Sebaliknya, jika dua pipeline mencoba **menghapus atau menimpa baris yang sama**, atau satu pipeline menimpa partisi yang baru saja ditambahkan oleh pipeline lain, kedua operasi tersebut bertentangan dan commit kedua akan gagal dengan error yang harus ditangani engineer.

Bagi proses pembacaan (reader), jaminan yang diberikan adalah **Snapshot Isolation**: query dimulai dari satu snapshot tertentu dan melihat data yang konsisten dari snapshot tersebut sepanjang masa hidup query, bahkan saat puluhan pipeline penulisan melakukan commit baru. Pembaca tidak pernah memblokir penulis, dan pembaca tidak pernah melihat hasil pemuatan separuh jalan. Sifat **Durability** dijamin oleh ketahanan media cloud storage; **Consistency** ditegakkan oleh skema tabel dan protokol commit.

Panduan implementasi praktis:

- Operasi append dari banyak pipeline paralel berjalan sangat mulus; namun *operasi overwrite bersamaan* memerlukan koordinasi yang cermat. Pola umum di industri: pipeline streaming melakukan append terus-menerus, dan satu job pemeliharaan melakukan pemadatan (compaction); atur konfigurasi pemadatan agar tidak menimpa partisi yang sedang aktif ditulis oleh streaming.
- Katalog metadata adalah koordinator pusat tunggal: katalog wajib mendukung pembaruan pointer secara atomik (misalnya PostgreSQL, layanan REST Catalog, AWS Glue, Nessie, atau Unity Catalog). Katalog juga menjadi tempat penegakan aturan hak akses (**access control**).
- Percobaan ulang komit memiliki batas (PyIceberg melakukan retry beberapa kali dengan backoff). Pipeline produksi Anda wajib memicu alert monitoring jika sebuah commit akhirnya gagal permanen.

:::drill python Commit hanya kalau tidak ada yang lebih cepat
`table` adalah dictionary seperti `{"version": 7, "files": ["a"]}`. Tulis `commit(table, base, new_files)`: kalau versinya masih `base`, tambahkan file-nya, naikkan versi 1, dan kembalikan `True`. Kalau tidak, jangan ubah **apa pun** dan kembalikan `False`.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("commit") ## Definisikan commit(table, base, new_files).
(lambda t: (commit(t, 7, ["b"]), t))({"version": 7, "files": ["a"]}) == (True, {"version": 8, "files": ["a", "b"]}) ## Tidak ada yang lebih cepat: versi 8 dengan kedua file.
(lambda t: (commit(t, 7, ["c"]), t))({"version": 8, "files": ["a", "b"]}) == (False, {"version": 8, "files": ["a", "b"]}) ## Anda terlambat: ditolak, dan tabelnya tidak tersentuh.
(lambda t: (commit(t, 7, ["b"]), commit(t, 7, ["c"]), commit(t, t["version"], ["c"]), t["files"]))({"version": 7, "files": ["a"]}) == (True, False, True, ["a", "b", "c"]) ## Penulis yang terlambat melihat lagi dan mencoba lagi: kedua tambahan ada.
@hint
Pertama `if table["version"] != base: return False`. Hanya setelah baris itu Anda boleh mengubah tabelnya.
@solution
def commit(table, base, new_files):
    if table["version"] != base:
        return False
    table["files"].extend(new_files)
    table["version"] += 1
    return True
:::

:::ask Dua writer melakukan commit ke tabel Iceberg yang sama pada saat yang sama. Apa yang menjaga tabel tetap konsisten?
@options
* tukar pointer atomik; yang kalah coba lagi
lock yang dipegang writer pertama sepanjang job
file data digabung secara otomatis
@why
Iceberg memakai **optimistic concurrency**: writer membangun file mereka tanpa lock, lalu mencoba menukar pointer tabel dalam satu langkah atomik. Jika commit lain menang, writer kedua memvalidasi terhadap snapshot baru dan mencoba lagi. Pembaca selalu melihat satu snapshot yang lengkap.
:::

> 💡 **Jeda Praktik: Operasi Snapshot & Optimistic Concurrency Control**
> 1. Di Text Editor pada `labs/mod-2-2/lakehouse.py`, buka fungsi `snapshot_ops(table)`.
> 2. Ambil riwayat snapshot tabel (`table.snapshots()`) dan kembalikan daftar jenis operasi pembuatannya (`s.summary.operation.value`, misalnya `['append', 'append', ...]`).
> 3. Jalankan pengujian snapshot dan konkurensi di terminal (sertakan `--log-cli-level=INFO` agar pesan log retry PyIceberg tampil):
> `pytest labs/mod-2-2/test_lab.py -v --log-cli-level=INFO -k "test_each_append_is_one_snapshot or test_a_writer_with_a_stale_view_still_commits"`
> 4. Pastikan kedua pengujian lulus (`2 passed`). Perhatikan pesan log INFO yang menunjukkan PyIceberg melakukan retry commit secara otomatis ketika terjadi pembaruan konkuren.

## @lesson Time travel, penghapusan baris, dan alasan data tidak langsung musnah
Karena setiap commit menghasilkan snapshot baru dan snapshot lama tetap disimpan, Anda mendapatkan kapabilitas **Time Travel** secara cuma-cuma: membaca kondisi tabel pada snapshot id atau timestamp tertentu di masa lalu. Pada lab praktis, setelah tabel menerima penambahan data berturut-turut sebanyak 3, 2, dan 2 baris, membaca snapshot 0 menghasilkan 3 baris dan membaca snapshot 2 menghasilkan 7 baris. Fitur ini sangat berharga untuk debugging insiden ("seperti apa kondisi data saat dashboard eksekutif rusak tadi malam?"), mereproduksi dataset pelatihan model machine learning, audit regulasi, dan melakukan **rollback instan** jika ada pemuatan batch yang rusak.

:::talk Sudah dihapus, tetapi masih ada
@teacher Seorang pelanggan meminta Anda menghapus data pribadinya. Anda menjalankan `DELETE FROM orders WHERE customer_id = 4242` pada tabel Iceberg, dan sebuah count memastikan baris-barisnya sudah hilang. Seorang rekan lalu menjalankan query time-travel pada snapshot minggu lalu.
@ask Apakah datanya muncul?
@choice Tidak: DELETE menghapus baris dari setiap snapshot | Sebuah snapshot adalah tampilan beku tabel pada satu saat. Delete yang baru tidak mengubah snapshot lama. Coba lagi.
@choice * Ya: snapshot lama masih menunjuk ke file lama, yang masih menyimpan barisnya | Betul. Delete membuat snapshot baru tanpa barisnya, tetapi snapshot minggu lalu beserta file-nya masih ada sampai Anda menghapus kedaluwarsa snapshot dan membersihkan file yatim.
@choice Hanya kalau query time-travel memakai cache | Tidak ada cache di sini: begitulah cara kerja snapshot. Coba lagi.
@teacher Time travel dan penghapusan sungguhan saling berlawanan. Untuk permintaan privasi, hapus, lalu kedaluwarsakan snapshot lama dan bersihkan file data yatim, dan catat kapan Anda melakukannya.
:::

Operasi manipulasi baris individual (**Row-Level Changes** seperti `DELETE`, `UPDATE`, `MERGE`) adalah keunggulan utama format tabel dibanding folder Parquet biasa. Saat 1 dari 100.000 baris di dalam file immutable berubah, pilihannya adalah mencetak ulang seluruh halaman tanpa baris itu (Copy-on-Write) atau menempelkan catatan kecil bertuliskan "abaikan baris 42" (Merge-on-Read):

| Strategi | Mekanisme Eksekusi Delete | Biaya Tulis (Write) | Biaya Baca (Read) |
|---|---|---|---|
| **Copy-on-Write (CoW)** | Menulis ulang seluruh file Parquet yang memuat baris yang dihapus, tanpa menyertakan baris tersebut | Sangat tinggi (menulis ulang file utuh) | Nol (file data selalu bersih) |
| **Merge-on-Read (MoR)** | Menulis file kecil berisi daftar penanda baris yang dihapus (**delete file**); pembaca menggabungkannya saat query | Sangat rendah | Sedikit lebih tinggi hingga proses compaction berjalan |

Copy-on-write ideal untuk tabel analitik yang jarang diperbarui namun rutin dibaca dalam volume besar. Merge-on-read ideal untuk pipeline yang menerima pembaruan baris berfrekuensi tinggi (seperti Change Data Capture, Modul 3.2). Di lab praktis, perintah `table.delete(EqualTo("status", "cancelled"))` menghasilkan snapshot baru dengan operasi `delete`; tabel kemudian menampilkan 5 baris aktif, namun **snapshot 2 yang diambil sebelum delete tetap mengembalikan 7 baris**.

Fakta teknis ini melahirkan konsekuensi hukum yang sangat krusial: **Operasi DELETE pada format tabel terbuka hanya menyembunyikan baris dari snapshot aktif; operasi tersebut sama sekali tidak memusnahkan data dari media penyimpanan fisik.** File data Parquet lama yang memuat baris tersebut masih tersimpan di bucket storage dan masih dirujuk oleh snapshot-snapshot lama, sehingga data tersebut masih bisa dibaca melalui query time travel. Untuk koreksi bisnis biasa, ini adalah fitur proteksi data yang luar biasa. Namun untuk **permintaan penghapusan data privasi (GDPR / Hak untuk Dilupakan)**, ini adalah jebakan kepatuhan hukum: data pribadi pengguna sebenarnya masih tersimpan di storage Anda. Untuk menghapusnya secara fisik, Anda wajib **menjadikan snapshot lama kedaluwarsa (expire snapshots)** sehingga tidak ada lagi metadata yang merujuk file tersebut, kemudian **menghapus file yatim (remove orphan files)** dari bucket penyimpanan fisik, serta menangani cadangan backup dan tabel turunan. Rancang kebijakan retensi dan penghapusan data secara sadar untuk setiap tabel.

:::drill python File mana yang boleh benar-benar dihapus?
`snapshots` adalah daftar berisi daftar file, yang tertua lebih dulu. Anda menyimpan `keep` snapshot terbaru dan mengakhiri sisanya. Tulis `erasable(snapshots, keep)`: daftar terurut file yang tidak lagi dibutuhkan snapshot **yang disimpan** mana pun.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("erasable") ## Definisikan erasable(snapshots, keep).
erasable([["a"], ["a", "b"], ["b2", "a"]], 1) == ["b"] ## b ditulis ulang menjadi b2. File a sudah lama, tetapi masih dipakai.
erasable([["a"], ["a", "b"], ["b2", "a"]], 2) == [] ## Dua snapshot disimpan: baris yang dihapus di b masih bisa dibaca!
erasable([["x"], ["y"], ["z"]], 1) == ["x", "y"] ## Semua yang lama boleh pergi.
erasable([["x"]], 1) == [] ## Jangan pernah menyentuh versi saat ini.
@hint
Buat set semua file di `snapshots[-keep:]` dan set semua file di `snapshots[:-keep]`. Kurangkan.
@solution
def erasable(snapshots, keep):
    needed = {f for snap in snapshots[-keep:] for f in snap}
    old = {f for snap in snapshots[:-keep] for f in snap}
    return sorted(old - needed)
:::

:::ask Anda menjalankan `DELETE` pada tabel Iceberg. Apakah baris lama langsung hilang dari penyimpanan?
@options
ya: file data lama langsung dihapus dari penyimpanan
hanya jika tabelnya kebetulan berukuran kecil
* tidak: tunggu sampai snapshot kedaluwarsa
@why
Time travel bekerja karena snapshot lama masih menunjuk ke file lama. Delete menulis snapshot baru (dan file delete atau file yang ditulis ulang); ruang baru dikembalikan ketika snapshot **kedaluwarsa**. Karena itu data pribadi yang "dihapus" butuh langkah kedaluwarsa dan pembersihan yang nyata.
:::

> 💡 **Jeda Praktik: Time Travel & Row-Level Delete**
> 1. Di Text Editor pada `labs/mod-2-2/lakehouse.py`, buka fungsi `count_as_of(table, snapshot_index)` dan `delete_status(table, status)`.
> 2. Pada `count_as_of`, ambil snapshot pada indeks yang diminta lalu jalankan `table.scan(snapshot_id=snap.snapshot_id).to_arrow().num_rows` untuk membaca kondisi masa lalu.
> 3. Pada `delete_status`, jalankan penghapusan baris dengan `table.delete(EqualTo("status", status))`.
> 4. Jalankan pengujian time travel dan delete di terminal:
> `pytest labs/mod-2-2/test_lab.py -v -k "test_time_travel_sees_the_past or test_delete_creates_a_snapshot"`
> 5. Pastikan kedua pengujian lulus (`2 passed`). Buktikan sendiri bahwa snapshot sebelum delete tetap mengembalikan 7 baris, meskipun data aktif kini hanya menampilkan 5 baris.

## @part Evolusi, Delta Lake, dan operasional

## @lesson Evolusi skema, evolusi partisi, dan hidden partitioning
:::talk Mengganti nama kolom di tabel raksasa
@teacher Sebuah tabel Iceberg menyimpan 3 TB data pesanan dalam ribuan file Parquet. Seseorang memutuskan bahwa kolom `status` sebaiknya bernama `order_status`.
@ask Apa yang harus terjadi pada file data?
@choice Semuanya harus ditulis ulang dengan nama kolom yang baru | Itu yang terjadi pada file Parquet biasa yang dicocokkan menurut nama kolom. Iceberg melacak setiap kolom dengan field id. Coba lagi.
@choice File diganti namanya satu per satu, memakan beberapa jam | File tidak disentuh sama sekali. Coba lagi.
@choice * Tidak ada: hanya metadata tabel yang berubah, karena kolom dilacak dengan id | Betul. File data tetap memegang field id 4, dan metadata baru berkata bahwa id 4 sekarang bernama `order_status`. Perubahan itu selesai sekejap, berapa pun ukuran tabelnya.
@teacher Karena itu format tabel bisa mengembangkan skema dengan aman: makna sebuah kolom ada di metadata, bukan di file.
:::

**Evolusi Skema (Schema Evolution).** Iceberg mengidentifikasi setiap kolom menggunakan **numeric field id** permanen yang tidak pernah berubah, bukan berdasarkan nama teks atau posisi urutan kolom. Field ID ini tercatat di metadata (`{"id": 4, "name": "status"}`) dan di dalam setiap file Parquet data. Konsekuensinya sangat revolusioner dan terbukti pada pengujian lab:

- **Mengubah Nama Kolom (Rename):** hanya file metadata yang diperbarui; ID 4 sekarang bernama `order_status`; file data Parquet lama tetap memegang field ID 4, dan query yang memanggil nama baru tetap membacanya dengan sempurna.
- **Menambah Kolom Baru (Add):** kolom baru (misal ID 6, `channel`) ditambahkan; file data lama yang tidak memiliki field ID 6 otomatis mengembalikan nilai `NULL` saat di-query.
- **Menghapus Kolom (Drop):** ID kolom tersebut dipensiunkan permanen dan tidak akan pernah digunakan kembali, sehingga data pada file lama tidak akan pernah salah dibaca sebagai kolom baru.
- Jumlah file data Parquet sebelum dan sesudah operasi rename plus add terbukti sama persis. **Nol byte data yang ditulis ulang.**

Bandingkan dengan file Parquet biasa yang mencocokkan kolom berdasarkan *nama teks*: mengubah nama kolom membuat file lama tidak terbaca; menghapus kolom lalu menambahkan kolom baru dengan nama sama membuat data lama tertafsir salah. Iceberg juga mendukung perluasan tipe data yang aman (int menjadi long) dan penataan ulang urutan kolom. Perubahan yang secara inheren tidak aman (seperti mempersempit tipe data) akan ditolak secara tegas oleh engine.

**Hidden Partitioning.** Pada format Hive lama, Anda terpaksa membuat kolom tiruan `month`, struktur folder `month=2026-01/`, dan setiap pengguna wajib menyertakan filter `WHERE month = '2026-01'` jika tidak ingin query-nya memindai seluruh data. Iceberg menyimpan **fungsi transformasi partisi (partition transform)** dari kolom yang sudah ada: contohnya transformasi `day(order_ts)` yang dinamai `order_day`. Pengguna cukup menulis filter alami `WHERE order_ts >= '2026-01-10'`; mesin query memahami relasi transformasi tersebut, secara otomatis menerjemahkannya ke nilai partisi yang relevan, dan memangkas file data yang tidak perlu. Tidak ada kolom tiruan tambahan dan pengguna mustahil salah melakukan filter. Transformasi partisi yang didukung mencakup `year`, `month`, `day`, `hour`, `bucket(N, col)` (hashing ke N bucket untuk id berkardinalitas tinggi), dan `truncate(W, col)`.

**Evolusi Partisi (Partition Evolution).** Jika volume data meningkat drastis sehingga partisi bulanan menjadi terlalu besar, Anda dapat mengubah skema partisi (misalnya dari `month` menjadi `day`) **tanpa menulis ulang data historis**. File data lama tetap menggunakan skema partisi lama, file data baru menggunakan skema partisi baru, dan metadata Iceberg mencatat skema partisi mana yang berlaku untuk setiap file, sehingga query optimizer mampu mengeksekusi rencana query melintasi kedua era partisi dengan benar. Pada format direktori konvensional, mengubah skema partisi berarti menulis ulang seluruh isi tabel data lake Anda dari awal.

> 💡 **Jeda Praktik: Evolusi Skema Tanpa Rewrite Data File**
> 1. Di Text Editor pada `labs/mod-2-2/lakehouse.py`, arahkan ke fungsi `evolve(table)`.
> 2. Gunakan context manager `with table.update_schema() as update:` untuk menambahkan kolom opsional `channel` bertipe string dan mengubah nama kolom `status` menjadi `order_status` dalam satu commit atomik.
> 3. Jalankan pengujian evolusi skema di terminal:
> `pytest labs/mod-2-2/test_lab.py -v -k "test_schema_evolution or test_new_schema"`
> 4. Pastikan kedua pengujian lulus (`2 passed`). Verifikasi bahwa daftar file data Parquet di disk tidak berubah sama sekali (nol byte yang ditulis ulang) dan data lama membaca kolom baru sebagai `NULL`.

:::drill python Baca file lama dengan skema baru
Di dalam file, kolom disimpan menurut **id**. Tulis `read_row(row, schema)`: `row` adalah dictionary dari id ke nilai (dari file lama), `schema` dictionary dari id ke nama **saat ini**. Kembalikan dictionary dari nama ke nilai. Kolom yang tidak ada di file bernilai `None`.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("read_row") ## Definisikan read_row(row, schema).
read_row({1: 501, 4: "paid"}, {1: "order_id", 4: "order_status"}) == {"order_id": 501, "order_status": "paid"} ## Berganti nama: file lama dibaca dengan nama baru.
read_row({1: 501}, {1: "order_id", 6: "channel"}) == {"order_id": 501, "channel": None} ## Ditambahkan belakangan: baris lama menampilkan None.
read_row({1: 501, 4: "paid"}, {1: "order_id"}) == {"order_id": 501} ## Dibuang: nilainya masih ada di file, tetapi tidak ada yang melihatnya.
@hint
`{name: row.get(col_id) for col_id, name in schema.items()}`
@solution
def read_row(row, schema):
    return {name: row.get(col_id) for col_id, name in schema.items()}
:::

:::ask Di Iceberg Anda mengganti nama kolom `status` menjadi `order_status`. Apa yang terjadi pada file data lama?
@options
setiap file lama ditulis ulang dengan nama baru
file lama tak cocok lagi dan kolomnya NULL
* tidak ada: hanya metadata berubah, kolom pakai id
@why
Iceberg mengenali kolom lewat field id permanen, bukan nama atau posisi. Penggantian nama hanya mengubah satu entri metadata, dan file lama tetap memegang id yang sama, jadi terbaca benar.
:::

## @lesson Delta Lake: arsitektur berbasis transaction log
**Delta Lake** mencapai tujuan yang serupa menggunakan arsitektur yang berbeda: buku besar transaksi terurut (**transaction log**) yang terdiri dari kumpulan file commit JSON di dalam folder `_delta_log/` tepat di samping file data Parquet.

```text
delta_orders/
  order_day=2026-01-01/part-....parquet
  order_day=2026-01-02/part-....parquet
  _delta_log/
    00000000000000000000.json      <- versi 0
    00000000000000000001.json      <- versi 1
    00000000000000000002.json      <- versi 2
```

Setiap file commit JSON berisi serangkaian **aksi (actions)**, ditulis satu objek JSON per baris. Struktur nyata dari lab:

```text
version 0: commitInfo, protocol, metaData, add      (pembuatan tabel: skema, versi protokol, file data pertama)
version 1: commitInfo, add                          (append: menambahkan file data baru)
version 3: commitInfo, add, remove                  (delete: menghapus file lama dan menambahkan file hasil penulisan ulang)
```

:::talk File yang dihapus tetapi masih ada
@teacher Sebuah commit Delta Lake berisi aksi `remove` untuk sebuah file data, karena sebuah `UPDATE` menulis ulangnya. Anda melihat ke folder tabel itu.
@ask Apakah file Parquet yang dihapus itu masih ada di disk?
@choice Tidak: `remove` menghapus file seketika | `remove` adalah entri di dalam log, bukan penghapusan. Coba lagi.
@choice * Ya: log hanya berkata bahwa file itu tidak lagi bagian dari tabel saat ini, dan file tetap ada sampai `VACUUM` menghapusnya | Betul. Itulah yang memungkinkan time travel: versi tabel yang lebih lama masih menunjuk ke file lama. Itu juga mengapa penyimpanan membesar sampai Anda membersihkannya.
@choice Hanya jika tabelnya kecil | Perilakunya tidak bergantung pada ukuran. Coba lagi.
@teacher Dalam format tabel, "dihapus" pertama-tama berarti "tidak lagi ada di versi saat ini". Penghapusan fisik adalah langkah terpisah yang disengaja.
:::

Status aktif tabel pada saat tertentu adalah **hasil rekonsiliasi pemutaran ulang (replay) seluruh log dari awal**: mulai dari kondisi kosong, terapkan setiap aksi `add` (tambah file) dan `remove` (hapus file) dari setiap commit; kumpulan file yang tersisa adalah daftar file data yang valid saat ini. Agar proses ini tidak melambat seiring bertambahnya transaksi, Delta Lake secara berkala menerbitkan file **checkpoint** (file Parquet yang merangkum status tabel terkini, default tiap 10 commit), sehingga pembaca cukup membaca checkpoint terbaru ditambah beberapa commit sesudahnya. Commit bersifat atomik karena pembuatan file log nomor urut berikutnya menggunakan mekanisme "put if absent": jika dua proses mencoba membuat `...0003.json` bersamaan, hanya satu yang menang dan proses lainnya harus mengulang. Fitur time travel membaca data pada nomor versi log tertentu (di lab, versi 2 berisi 6 baris; operasi delete di versi 3 menyisakan 5 baris, dan versi 2 tetap dapat dibaca utuh).

Perintah **`VACUUM`** adalah operasi pembersihan fisik Delta Lake: menghapus file data di storage yang sudah tidak lagi dirujuk oleh versi tabel dalam rentang batas retensi (default 7 hari). Sebelum perintah `VACUUM` dieksekusi, data yang dihapus tetap dapat dibaca melalui time travel, karakteristik yang serupa dengan Apache Iceberg.

Perbandingan komparatif Apache Iceberg dan Delta Lake:

| Fitur Utama | Apache Iceberg | Delta Lake |
|---|---|---|
| Sumber Kebenaran Tunggal | Pohon file metadata hierarkis + pointer katalog atomik | Buku besar log JSON terurut (ditambah file checkpoint) |
| Mekanisme Atomic Commit | Compare-and-swap pada pointer katalog metadata | Penulisan file log JSON berikutnya secara atomik (put if absent) |
| Identifikasi Kolom Skema | Field ID numerik permanen | Nama kolom secara default (mendukung column mapping) |
| Pendekatan Partisi | Hidden partitioning, evolusi partisi dinamis | Kolom partisi fisik (tersedia fitur liquid clustering dan generated columns) |
| Keunggulan Terbesar | Netralitas terhadap berbagai query engine, hidden partitioning, skala metadata masif | Integrasi native yang sangat dalam dengan Apache Spark dan Databricks, model log sederhana |
| Ekosistem Tipikal | Arsitektur multi-engine (Trino, Flink, DuckDB, Snowflake, Spark) | Platform terpusat Databricks dan Apache Spark |

Kedua format ini kini semakin konvergen, dan berbagai alat perantara telah hadir untuk menghubungkan kedua format tersebut. Panduan praktis memilih: gunakan **Delta Lake** jika ekosistem utama Anda berpusat pada Databricks dan Spark; gunakan **Apache Iceberg** jika Anda memprioritaskan independensi arsitektur bebas vendor di berbagai mesin komputasi (Trino, Flink, DuckDB, Spark). Opsi ketiga adalah **Apache Hudi**, yang sangat kuat untuk pemrosesan inkremental dan upsert berkecepatan tinggi. Prinsip-prinsip inti dalam modul ini (snapshot, atomic commit, pruning, pemeliharaan, serta field id saat column mapping diaktifkan) berlaku setara untuk ketiganya.

:::advanced Fitur Delta Lake 3 yang akan Anda temui di produksi
**Fitur Modern Delta Lake 3.0+ & Databricks di Lingkungan Produksi:**
1. **Liquid Clustering (`CLUSTER BY (order_date, customer_id)`):** Menggantikan folder partisi fisik `PARTITION BY` yang kaku dan perintah manual `OPTIMIZE ... ZORDER BY`. Delta menata file secara inkremental menggunakan kurva ruang multi-dimensi dan mengizinkan Anda mengubah kunci clustering kapan saja tanpa menulis ulang data lama.
2. **Deletion Vectors (Merge-on-Read di Delta Lake):** Daripada menulis ulang seluruh file Parquet 512 MB saat satu baris dihapus atau di-update, Delta menulis bitmap kecil (*deletion vector*) yang menandai posisi baris yang dihapus, lalu memadatkannya belakangan saat `OPTIMIZE` berjalan.
3. **Change Data Feed (`delta.enableChangeDataFeed = true`):** Mengekspos perubahan tingkat baris (`_change_type` = `insert`, `update_preimage`, `update_postimage`, `delete`) di antara dua versi tabel sehingga pipeline hilir (Silver/Gold) cukup memproses baris yang berubah tanpa memindai ulang seluruh tabel Bronze.
4. **Delta Universal Format (UniForm):** Secara otomatis menghasilkan pohon **metadata Apache Iceberg** setiap kali terjadi commit di `_delta_log`, sehingga mesin pembaca Iceberg (Snowflake, BigQuery, Trino, DuckDB) dapat meng-query tabel Delta di Databricks secara langsung tanpa duplikasi data.
:::

Di Python, library **`deltalake`** (berbasis `delta-rs` dalam Rust) menyediakan operasi-operasi ini tanpa memerlukan Spark:

```python
from deltalake import DeltaTable, write_deltalake

write_deltalake(path, first_batch, mode="overwrite")   # versi 0 (gunakan mode="append" untuk batch berikutnya)
dt = DeltaTable(path)                                  # tabel aktif; dt.version() mengembalikan versi terbaru
dt.delete("order_id = 4")                              # hapus tingkat baris (membuat versi baru)
old_rows = DeltaTable(path, version=0).to_pyarrow_table().num_rows   # time travel ke versi lebih lama
```

> 💡 **Jeda Praktik: Mengelola Transaction Log Delta Lake**
> 1. Di Text Editor pada `labs/mod-2-2/lakehouse.py`, navigasikan ke Bagian B (Delta Lake).
> 2. Implementasikan `delta_write_versions(path, batches)` menggunakan `write_deltalake`, `delta_rows_at(path, version)` untuk time travel Delta, `delta_delete(path, predicate)` untuk menghapus baris, dan `delta_log_actions(path, version)` untuk membaca aksi JSON di folder `_delta_log/`.
> 3. Jalankan rangkaian pengujian Delta Lake di terminal:
> `pytest labs/mod-2-2/test_lab.py -v -k TestDelta`
> 4. Pastikan ke-3 pengujian Delta Lake lulus (`3 passed`). Perhatikan bagaimana operasi delete di Delta Lake menuliskan aksi `remove` untuk file lama dan aksi `add` untuk file baru hasil rewrite.

:::trace Memutar ulang log Delta
@code
log = [
    {"add": ["a.parquet"]},
    {"add": ["b.parquet"]},
    {"remove": ["a.parquet"], "add": ["c.parquet"]},
]
live = set()
for commit in log:
    live -= set(commit.get("remove", []))
    live |= set(commit.get("add", []))
print(sorted(live))
@notes
6 | Mulai tanpa file. Tabel **didefinisikan oleh** log, bukan oleh isi folder.
8 | Untuk tiap commit secara berurutan: pertama buang file yang dihapusnya...
9 | ...lalu tambahkan file yang ditambahkannya. Setelah commit 2 himpunan aktifnya a dan b; setelah commit 3 menjadi b dan c.
10 | Hasilnya adalah tabel pada versi terbaru. Hentikan loop lebih awal dan Anda mendapat **time travel** ke versi lama.
:::

:::drill python Putar ulang log
Tulis `replay(log)`: `log` adalah daftar commit; tiap commit berupa dictionary yang boleh punya daftar `"add"` dan `"remove"` berisi nama file. Kembalikan daftar terurut file yang aktif setelah semua commit.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("replay") ## Definisikan replay(log).
replay([{"add": ["a"]}, {"add": ["b"]}]) == ["a", "b"] ## Dua append: kedua file aktif.
replay([{"add": ["a"]}, {"remove": ["a"], "add": ["c"]}]) == ["c"] ## Penulisan ulang: a dihapus, c ditambah.
replay([]) == [] ## Log kosong adalah tabel kosong.
replay([{"add": ["x", "y"]}, {"remove": ["x"]}]) == ["y"] ## Sebuah commit boleh hanya berisi remove.
@hint
Pertahankan sebuah `set` berisi nama file yang sedang aktif. Telusuri setiap commit secara berurutan: hapus dulu nama file yang tercantum di `"remove"` (jika tidak ada, anggap daftar kosong), lalu tambahkan nama file yang tercantum di `"add"`, dan kembalikan daftar yang sudah diurutkan.
@solution
def replay(log):
    live = set()
    for commit in log:
        live -= set(commit.get("remove", []))
        live |= set(commit.get("add", []))
    return sorted(live)
:::

## @lesson Pengoperasian tabel di produksi: pemeliharaan dan katalog
Tabel lakehouse bukanlah sesuatu yang "dibuat lalu ditinggalkan". Setiap commit menambahkan file baru ke storage, dan tanpa perawatan rutin, performa tabel akan mengalami degradasi. Rangkaian tugas pemeliharaan berkala yang wajib dijadwalkan:

- **Pemadatan File (Compaction):** pemuatan data berfrekuensi tinggi (seperti pipeline streaming yang menulis file tiap menit) menciptakan ribuan file mini, yang memperlambat penyusunan rencana query dan pembacaan data (*small files problem* dari Modul 2.1). Job pemeliharaan berkala akan menulis ulang kumpulan file mini tersebut menjadi file Parquet berukuran optimal (128 MB hingga 1 GB) serta mengurutkannya (clustering/Z-order) untuk memaksimalkan skipping data. Di Delta operasi ini bernama `OPTIMIZE`; di Iceberg bernama `rewrite_data_files`.
- **Kedaluwarsa Snapshot (Expire Snapshots):** menghapus referensi snapshot lama yang melampaui batas retensi, sehingga ukuran metadata tetap ramping dan data yang telah dihapus dapat benar-benar dihilangkan secara fisik. Langkah ini menentukan seberapa jauh ke belakang time travel dapat digunakan.
- **Pembersihan File Yatim (Remove Orphan Files):** menghapus file data fisik di bucket yang tidak dirujuk oleh snapshot mana pun (misalnya file sisa dari proses penulisan yang gagal), dengan jeda batas aman agar tidak menghapus file dari commit yang sedang aktif berjalan.
- **Penulisan Ulang Manifest (Rewrite Manifests):** menggabungkan manifest-manifest berukuran kecil agar proses penyusunan rencana query tetap kilat.
- **Monitoring Berkelanjutan:** pantau metrik jumlah file data, rata-rata ukuran file, jumlah snapshot aktif, dan usia snapshot tertua. Pasang alert alarm sebelum tabel melambat, bukan setelah pengguna mengeluh.

**Peran Katalog Metadata.** Katalog memetakan nama tabel ke file metadata aktif terkini dan menjamin operasi pointer swap atomik. Ragam pilihan katalog meliputi: katalog berbasis basis data relasional (seperti SQLite di lab ini; bagus untuk belajar lokal), **Hive Metastore (HMS)**, **AWS Glue Data Catalog**, **REST Catalog** (antarmuka HTTP API standar terbuka yang diimplementasikan oleh Apache Polaris, Project Nessie, Unity Catalog, dan lainnya), serta katalog terkelola cloud. Katalog juga merupakan tempat alami untuk tata kelola data (**governance**): siapa yang boleh membaca atau menulis tabel mana. Pilihlah katalog yang didukung oleh seluruh mesin query Anda, karena kataloglah yang menentukan mesin mana saja yang dapat mengakses dan berbagi tabel lakehouse Anda.

Praktik perancangan terbaik: buat partisi secara moderat (partisi harian adalah standar paling umum) dan biarkan pengurutan data serta statistik min/max menangani filter beresolusi tinggi; jangan pernah partisi pada kolom ber-kardinalitas tinggi. Lakukan penulisan dalam batch besar. Tetapkan kebijakan batas retensi snapshot dan prosedur penghapusan sejak awal. Rancang jalur penulisan data yang terpusat dan teruji konkurensinya, karena kegagalan data di lapisan lakehouse membutuhkan biaya investigasi yang sangat mahal.

> 💡 **Jeda Praktik: Verifikasi Seluruh Rangkaian Pengujian Lakehouse**
> 1. Setelah semua fungsi Iceberg dan Delta Lake selesai diimplementasikan di `labs/mod-2-2/lakehouse.py`, jalankan seluruh unit test dari terminal:
> `pytest labs/mod-2-2 -v`
> 2. Pastikan ke-12 pengujian lulus sempurna (`12 passed`).
> 3. Hasilkan kode bukti penyelesaian Anda dengan menjalankan:
> `python3 scripts/prove.py mod-2-2`
> 4. Selamat! Anda telah membuktikan secara nyata bagaimana transaksi ACID, time travel, evolusi skema, dan transaction log bekerja di disk pada dua format tabel terbuka standar industri.

:::ask Sebuah job streaming menambahkan satu file kecil ke tabel Iceberg setiap menit. Sebulan kemudian query lambat. Tugas pemeliharaan mana yang paling membantu?
@options
* kompaksi: tulis ulang file kecil menjadi sedikit
hapus metadata agar tabel mulai dari awal
tambah kolom agar tiap file memuat lebih banyak
@why
Ribuan file kecil membuat perencanaan dan pemindaian lambat (masalah file kecil). Kompaksi menulis ulangnya menjadi file lebih besar dalam snapshot baru, dan file lama dibersihkan kemudian lewat kedaluwarsa snapshot.
:::

## @lab Lab: membangun tabel lakehouse dan membedah struktur internalnya
Bangun tabel Apache Iceberg produksi, lakukan manipulasi data bertahap, dan buktikan janji-janji arsitektur table format melalui unit test otomatis: verifikasi pembuatan snapshot, pembacaan time travel, operasi delete yang mempertahankan histori, evolusi skema tanpa penulisan ulang data, dan inspeksi langsung struktur file metadata di disk. Kemudian lakukan observasi yang sama terhadap transaction log Delta Lake.

### @steps
> **Sudah menyelesaikan Jeda Praktik 1–6?** File `labs/mod-2-2/lakehouse.py` Anda sudah selesai diimplementasikan dan lulus seluruh 12 pengujian! Anda dapat langsung melompat ke eksplorasi mandiri di Langkah 7–8 dan **@verify** (`python3 scripts/prove.py mod-2-2`) di bawah.

1. Pasang dependensi yang diperlukan dan jalankan pengujian awal untuk melihat spesifikasi yang diharapkan:

```bash
python -m pip install -r labs/mod-2-2/requirements.txt
pytest labs/mod-2-2 -v
```

2. Pelajari file `labs/mod-2-2/lakehouse.py`. Fungsi pembantu `make_catalog` telah disediakan: sebuah katalog Iceberg lokal dengan backend SQLite dan direktori warehouse di folder disk lokal. Implementasikan fungsi `create_orders_table`: skema lima kolom dengan field ID numerik eksplisit, serta partisi harian (**day**) pada kolom `order_ts` yang dinamai `order_day`.
3. Implementasikan fungsi `append_batch`, `snapshot_ops`, `count_as_of`, dan `delete_status`. Jalankan pengujian pytest setelah menyelesaikan setiap fungsi. Pembacaan time travel (`count_as_of`) menggunakan pemanggilan `table.scan(snapshot_id=...)`; pengujian delete memastikan bahwa snapshot yang diambil sebelum operasi delete tetap mengembalikan baris yang dihapus.
4. Implementasikan fungsi `evolve` (menambahkan kolom baru `channel`, mengubah nama kolom `status` menjadi `order_status` dalam satu commit atomik). Unit test akan memverifikasi bahwa **tidak ada file data yang ditulis ulang**, baris lama mengembalikan nilai `NULL` untuk kolom `channel`, dan snapshot lama tetap dapat dibaca secara normal.
5. Implementasikan fungsi `layout`: hitung secara langsung di sistem file disk jumlah file metadata `.metadata.json`, file manifest list, file manifest, serta file data Parquet. Buka file metadata `*.metadata.json` terbaru di teks editor Anda dan temukan skema kolom, spesifikasi partisi, daftar snapshot, dan pointer `refs`.
6. Bagian B, Delta Lake: implementasikan fungsi `delta_write_versions`, `delta_rows_at`, `delta_delete`, dan `delta_log_actions`. Buka file log `_delta_log/*.json` di editor dan cocokkan daftar aksi yang Anda kembalikan dengan aksi nyata yang tertulis di file (`protocol`, `metaData`, `add`, `remove`).
7. Eksplorasi mandiri di luar pengujian: buat dua koneksi bersamaan ke tabel yang sama dan lakukan append dari keduanya; amati daftar file data setelah operasi delete; coba masukkan baris baru menggunakan nama kolom lama setelah `evolve` dieksekusi dan pelajari pesan error yang dimunculkan.
8. Opsional, dengan Docker: jalankan tabel yang sama di object storage yang kompatibel dengan S3. Jalankan `docker compose up -d s3 s3-init`, lalu buat katalog dengan `SqlCatalog("s3", uri="sqlite:///catalog.db", warehouse="s3://warehouse/", **{"s3.endpoint": "http://localhost:8333", "s3.access-key-id": "dataforge", "s3.secret-access-key": "dataforge-secret", "s3.path-style-access": "true", "s3.region": "us-east-1"})`. Lakukan append satu batch, baca kembali, lalu tampilkan daftar objek di bucket (`curl "http://localhost:8333/warehouse?list-type=2"`) dan cocokkan dengan hasil hitungan `layout` Anda. (Diperiksa manual: create, append, dan read berfungsi pada stack ini.)

### @files
- labs/mod-2-2/lakehouse.py :: File kerja utama Anda: fungsi Iceberg dan Delta Lake yang wajib diimplementasikan :: starter
- labs/mod-2-2/test_lab.py :: Rangkaian 12 pengujian otomatis validasi arsitektur lakehouse :: test
- labs/mod-2-2/requirements.txt :: Dependensi pyiceberg (dengan sqlite, pyarrow, pyiceberg-core), deltalake, pytest :: config
- labs/mod-2-2/reference/lakehouse.py :: Solusi referensi lengkap (coba kerjakan sendiri dulu!) :: reference

### @deliverables
- Seluruh 12 unit test di `test_lab.py` berhasil lolos (PASS)
- Anda dapat membuktikan dengan menunjukkan file-file nyata di disk, file mana saja yang diciptakan oleh operasi `append` dan file mana yang dibiarkan utuh
- Anda mampu menjelaskan dalam dua kalimat mengapa menghapus data satu pengguna belum membuat data tersebut benar-benar hilang dari media penyimpanan

### @verify
```bash
pytest labs/mod-2-2 -v
python3 scripts/prove.py mod-2-2
```

Jalankan pengujian terhadap solusi referensi pembanding: `LAB_DIR=reference pytest labs/mod-2-2 -v`. Catatan: penulisan data ke tabel Iceberg dengan partisi harian membutuhkan ekstensi Rust (`pyiceberg-core`); file requirements sudah menyertakannya.

## @chaos Permintaan penghapusan data privasi yang ternyata tidak benar-benar terhapus
### @scenario
Seorang pelanggan menggunakan hak privasi hukumnya dan meminta KopiKu untuk menghapus seluruh data pribadinya. Tim data menjalankan perintah SQL row-level `DELETE` pada tabel Iceberg `orders` untuk customer id pelanggan tersebut, dan memverifikasi bahwa query `SELECT ... WHERE customer_id = 4242` kini mengembalikan hasil kosong. Tim data mengonfirmasi ke tim legal bahwa data pelanggan telah berhasil dimusnahkan.

Enam minggu kemudian, auditor regulasi perlindungan data yang diberikan akses baca menjalankan query time travel terhadap snapshot bulan sebelumnya, dan berhasil menarik riwayat pesanan lengkap milik pelanggan tersebut beserta nama dan alamat pengirimannya langsung dari bucket data lake.

### @cause
Operasi delete hanya menghasilkan *snapshot baru* di mana baris pelanggan disembunyikan dari query aktif. Snapshot-snapshot sebelumnya, beserta file-file data Parquet fisik yang memuat baris tersebut, sama sekali tidak tersentuh di bucket storage karena Iceberg tidak pernah memodifikasi file di tempat. Fitur time travel (dan siapa pun yang memiliki akses baca langsung ke storage bucket) masih dapat mengakses data tersebut secara utuh. Tim data tidak pernah menjadwalkan prosedur kedaluwarsa snapshot (snapshot expiry), sehingga histori lama tersimpan tanpa batas waktu; proses pembersihan file yatim tidak pernah dijalankan; dan salinan data masih tersisa di tabel mart hilir serta file backup.

Tidak ada bug teknis di sini: inilah cara kerja resmi format tabel dalam melindungi histori data. Kesalahan fatalnya adalah menganggap "query menghasilkan data kosong" sama dengan "data telah musnah secara fisik dari disk".

### @fix
1. Eksekusi prosedur **kedaluwarsa snapshot (expire snapshots)** yang melampaui batas jendela retensi, lalu jalankan perintah **pembersihan file yatim (remove orphan files)**, sehingga tidak ada lagi metadata yang merujuk file data lama dan storage provider dapat menghapus file fisik tersebut.
2. Tetapkan **kebijakan retensi formal per tabel** (misalnya, buat snapshot kedaluwarsa otomatis setelah 7 hari) yang durasinya lebih pendek daripada batas waktu hukum penyelesaian permohonan penghapusan data.
3. Lacak alur penghapusan data secara menyeluruh (end-to-end): tabel turunan di hilir, ekstrak data mart, search index, cache, dan cadangan backup wajib memiliki prosedur penghapusan tersinkronisasi. Pertimbangkan teknik **crypto-shredding** (menghapus kunci enkripsi data pengguna) untuk kasus data yang sangat sensitif.
4. Batasi akses izin baca langsung ke raw object storage bucket dan batasi hak eksekusi query time travel ke snapshot lama, serta verifikasi penghapusan fisik melalui pengujian audit nyata (jalankan query time travel dan listing file storage setelah proses pemeliharaan selesai).
5. Rancang arsitektur model data di mana data identitas pribadi (PII) dipisahkan dari tabel fakta transaksi (misalnya di tabel dimensi identitas kecil terpisah) sehingga proses penghapusan data privasi hanya menyentuh sedikit file.

### @pattern
Pada format tabel terbuka, operasi delete hanya menyembunyikan data, sedangkan operasi pemeliharaanlah yang memusnahkannya secara fisik. Jadikan prosedur kedaluwarsa snapshot dan pembersihan file yatim sebagai bagian mutlak dari setiap alur penghapusan data privasi, dan selalu verifikasi hasilnya.

## @quiz
### Apa konsep inti mendasar yang sama-sama diterapkan oleh Apache Iceberg, Delta Lake, dan Apache Hudi?
- [ ] Menyimpan data ke dalam format file biner baru pengganti Parquet yang lebih cepat dibaca
- [x] Mendefinisikan tabel sebagai daftar file berversi di metadata, yang diubah secara atomik
- [ ] Memindahkan seluruh data ke server database terkelola yang memasang lock pada setiap query
- [ ] Mengompresi seluruh isi folder menjadi satu file arsip tunggal yang wajib diunduh utuh oleh mesin query

> File data fisik tetap berupa Parquet biasa. Yang ditambahkan oleh open table format adalah lapisan metadata terstruktur yang mencatat secara presisi file mana saja yang membentuk setiap versi tabel, dan operasi commit menukar pointer metadata tersebut secara atomik.

### Pada pohon metadata Apache Iceberg, manakah urutan hierarki yang benar dari puncak teratas ke bawah?
- [ ] Data file, manifest, manifest list, metadata file, lalu entri katalog tabel
- [ ] Manifest list, entri katalog, data file, metadata file, lalu manifest partisi
- [x] Entri katalog, lalu metadata file, lalu manifest list, lalu manifest, lalu data file
- [ ] Metadata file, data file, entri katalog, manifest, lalu manifest list setiap snapshot

> Katalog menunjuk ke file metadata aktif, file metadata mendaftarkan seluruh snapshot; setiap snapshot menunjuk ke manifest list, manifest list menunjuk ke manifest, dan manifest mendaftarkan file data Parquet beserta statistiknya.

### Dua pipeline memuat data ke tabel Iceberg yang sama. Pipeline B mulai bekerja dari snapshot lama dan mencoba commit operasi append setelah pipeline A berhasil commit. Skenario apa yang paling mungkin terjadi?
- [ ] Data pipeline A tertimpa tanpa peringatan karena proses penulisan terakhir selalu menggantikan isi tabel
- [ ] Tabel terkunci bagi pipeline B hingga pipeline A selesai, lalu kedua data digabung oleh katalog
- [x] Compare-and-swap gagal, pipeline B me-refresh metadata dan mengulang commit, lalu append berhasil
- [ ] Struktur tabel menjadi rusak sehingga kedua pipeline harus diulang dari awal setelah restore backup

> Komit bersifat optimistik: penukaran pointer hanya berhasil jika snapshot acuan belum berubah. Karena dua operasi append independen tidak saling berbenturan data, klien me-refresh metadata dan mengulang komit di atas versi terbaru; konflik baru memicu error jika terjadi penimpaan data yang sama.

### Anda mengubah nama kolom `status` menjadi `order_status` pada tabel Apache Iceberg. Apa yang terjadi pada file-file data Parquet yang sudah ada di disk?
- [ ] File-file tersebut ditulis ulang di latar belakang dengan nama kolom baru, yang memakan waktu berjam-jam untuk tabel besar
- [ ] File-file lama menjadi rusak dan tidak bisa dibaca sehingga data lama harus dimuat ulang dari sistem sumber
- [x] File-file tersebut sama sekali tidak tersentuh, karena kolom dilacak berdasarkan field ID dan hanya metadata yang berubah
- [ ] File-file tersebut mempertahankan nama lama sehingga query terhadap data lama wajib memanggil nama lama

> Iceberg melacak setiap kolom menggunakan field ID numerik permanen yang tercatat di metadata dan di dalam file data. Mengubah nama kolom hanya memperbarui label nama untuk field ID tersebut di file metadata, tanpa menulis ulang data Parquet.

### Manfaat apa yang diberikan oleh hidden partitioning bagi pengguna query dibanding format partisi direktori konvensional gaya Hive?
- [ ] Mengenkripsi nilai partisi agar analis bisnis tidak dapat melihat pembagian data di storage
- [x] Filter pada kolom asli (seperti order_ts) memangkas file tanpa memerlukan kolom partisi khusus
- [ ] Menghilangkan kebutuhan partisi karena mesin query membaca seluruh file secara paralel
- [ ] Menyimpan setiap partisi di katalog yang berbeda agar tabel dapat diskalakan ke lebih banyak pengguna

> Tabel menyimpan fungsi transformasi dari kolom nyata (misalnya day dari order_ts). Klausa filter pada kolom asli secara otomatis diterjemahkan oleh engine menjadi nilai partisi yang relevan, sehingga pengguna tidak mungkin melewatkan optimasi pruning.

### Setelah menjalankan `DELETE FROM orders WHERE customer_id = 4242`, query time travel ke snapshot minggu lalu masih menampilkan baris pelanggan tersebut. Mengapa, dan bagaimana cara memusnahkan data tersebut secara fisik?
- [ ] Operasi delete gagal secara diam-diam sehingga Anda harus menjalankannya ulang dengan level isolasi lebih tinggi
- [ ] Katalog metadata mengalami caching oleh engine sehingga Anda harus me-restart cluster untuk melihat perubahannya
- [x] Snapshot lama masih merujuk file lama, jadi jadwalkan kedaluwarsa snapshot dan bersihkan file yatim
- [ ] Fitur time travel selalu mengabaikan operasi delete karena selalu membaca file sumber awal pemuatan

> Operasi delete menghasilkan snapshot baru yang menyembunyikan baris; delete tidak pernah mengedit file Parquet di tempat. Sebelum snapshot lama dibuat kedaluwarsa (expired) dan file fisik yang tidak lagi dirujuk dibersihkan, data tersebut tetap tersimpan dan dapat diakses.

### Bagaimana cara Delta Lake menentukan kondisi aktif terkini dari sebuah tabel?
- [ ] Melakukan listing seluruh file di folder dan membaca file-file terbaru yang baru saja dibuat
- [ ] Bertanya ke server basis data eksternal file mana saja yang menjadi bagian dari tabel saat ini
- [x] Memutar ulang aksi add dan remove di `_delta_log`, dimulai dari checkpoint terbaru yang valid
- [ ] Membaca satu file manifest tunggal yang ditulis ulang secara utuh setiap kali ada commit baru

> Buku besar transaksi Delta Lake adalah daftar commit JSON terurut. Menerapkan aksi add dan remove menghasilkan daftar file data yang valid saat ini; file checkpoint mencegah pemutaran ulang dari versi 0.

### Sebuah pipeline streaming melakukan operasi append ke tabel setiap 1 menit selama tiga bulan, dan query analitik perlahan menjadi sangat lambat. Apa penyebab paling mungkin dan solusi standarnya?
- [ ] Tabel memiliki partisi yang terlalu sedikit sehingga Anda harus mempartisinya berdasarkan customer id
- [x] Ada ribuan file kecil dan snapshot berlebih, sehingga compaction dan snapshot expiry perlu dijadwalkan
- [ ] File Parquet melambat seiring bertambahnya usia sehingga data harus dikonversi ke CSV sebelum dibaca
- [ ] Ruang penyimpanan katalog metadata mulai habis sehingga tabel harus dipindahkan ke server katalog yang lebih besar

> Commit kecil yang berfrekuensi tinggi menciptakan ribuan file data mini dan file manifest kecil yang memperlambat perencanaan query dan proses pemindaian. Pemadatan berkala (compaction), kedaluwarsa snapshot, dan penulisan ulang manifest memulihkan performa tabel.

## @resources
- [Apache Iceberg documentation](https://iceberg.apache.org/docs/latest/)
- [Apache Iceberg table spec](https://iceberg.apache.org/spec/)
- [PyIceberg documentation](https://py.iceberg.apache.org/)
- [Delta Lake documentation](https://docs.delta.io/latest/)
- [delta-rs (Python deltalake) documentation](https://delta-io.github.io/delta-rs/)

