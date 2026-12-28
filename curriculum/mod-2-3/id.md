---
title: Transformasi dengan dbt: SQL Model, Pengujian, dan Pemuatan Inkremental
duration: 3 minggu
summary: Bangun lapisan transformasi data teruji dan terdokumentasi menggunakan dbt: model staging dan mart, pengujian kualitas data, model inkremental yang tangguh terhadap data yang terlambat berubah, dan snapshot histori SCD Tipe 2, lalu jalankan dua kali dan buktikan eksekusi kedua menghasilkan angka yang presisi.
why: Banyak tutorial dbt hanya memperlihatkan pembuatan beberapa model sederhana tanpa pengujian data sama sekali. Di dunia kerja nyata, data mentah berubah setelah dimuat, model inkremental diam-diam menghasilkan angka usang, dan tidak ada yang menyadarinya sampai laporan di meja direksi menampilkan data yang keliru.
---

## @outcomes
- Menjelaskan fungsi (dan batasan) dbt dalam arsitektur ELT modern, serta menyusun struktur folder proyek yang rapi ke dalam lapisan sources, staging, dan marts
- Menulis model SQL modular memanfaatkan fungsi Jinja `ref()` dan `source()`, memilih materialisasi yang tepat, serta membaca output log `dbt build`
- Menerapkan pengujian generic dan singular test dengan tingkat severity yang proporsional, serta mengonfigurasi dokumentasi dan freshness check
- Merancang model inkremental yang tangguh terhadap pembaruan data dan mutasi yang datang terlambat (late-arriving data), serta menjelaskan mengapa logika "hanya filter tanggal baru" berbahaya
- Membangun tabel histori SCD Tipe 2 menggunakan dbt snapshot, dan menerapkan mekanisme slim CI agar pull request hanya menguji model yang terdampak perubahan

## @prereq
Modul 1.3 dan 1.4 (window function, pemodelan dimensional) serta Modul 2.1 (DuckDB). Jalankan `pip install -r labs/mod-2-3/requirements.txt` untuk memasang dbt Core beserta adapter DuckDB; tidak memerlukan akun cloud data warehouse.

## @part Dasar dbt

## @lesson Paradigma ELT dan posisi strategis dbt
Modul 0.2 telah memperkenalkan pendekatan **ELT**: muat data mentah ke dalam storage/warehouse terlebih dahulu, baru kemudian lakukan transformasi data *di dalam* warehouse menggunakan SQL. Pendekatan ini sangat efektif (daya komputasi warehouse murah dan scalable, serta data mentah asli selalu terjaga utuh), namun menyisakan tantangan praktis di lapangan. Lapisan transformasi yang ditulis sebagai tumpukan skrip SQL mentah sangat rapuh: tidak ada yang tahu urutan dependensi antar-skrip, urutan eksekusi mana yang benar, apakah hasil tabel valid, atau apa arti bisnis dari kolom-kolom tertentu.

**dbt** (data build tool) membawa praktik rekayasa perangkat lunak (software engineering) ke dalam lapisan SQL tersebut. Anda menulis setiap transformasi sebagai sebuah **model**: satu perintah `SELECT` mandiri di dalam satu file berekstensi `.sql`. dbt kemudian secara otomatis:

- Menyusun **grafik dependensi berarah (DAG - Directed Acyclic Graph)** dari relasi antar-model, dan mengeksekusinya dalam urutan yang tepat;
- Melakukan **materialisasi (materialization)** dari setiap model menjadi SQL view atau tabel fisik (termasuk tabel inkremental) dengan membungkus query `SELECT` Anda ke dalam sintaks DDL `CREATE ... AS`;
- Menjalankan **pengujian kualitas data (data tests)** terhadap tabel hasil transformasi, serta menerbitkan **dokumentasi interaktif** lengkap dengan visualisasi data lineage;
- Mendukung pemisahan **lingkungan (environments)**, sehingga kode SQL yang sama persis dapat dibangun di skema pengembang lokal, lingkungan CI GitHub Actions, maupun lingkungan produksi;
- Mengelola seluruh kode di dalam **sistem kontrol versi Git**: ditinjau melalui pull request, berversi, dan dapat direproduksi kapan saja.

:::talk Nama tabel yang ditulis tangan
@teacher Di sebuah model, seseorang menulis `select * from analytics_prod.stg_orders`. Kemudian seorang developer membangun proyek di skemanya sendiri, `dev_ani`, untuk mencoba perubahan.
@ask Tabel mana yang dibaca model itu pada putarannya?
@choice * Tabel produksi `analytics_prod.stg_orders`: namanya tetap, jadi putaran ujinya membaca data asli dan ia tidak pernah menguji perubahan hulunya sendiri | Betul. Nama yang ditulis tangan mengabaikan lingkungan. dbt juga tidak tahu model ini bergantung pada `stg_orders`, sehingga bisa membangunnya dengan urutan yang salah.
@choice `dev_ani.stg_orders` miliknya sendiri, karena dbt menulis ulang nama skema untuknya | dbt hanya menulis ulang apa yang ia pahami. Nama tabel biasa hanyalah teks. Coba lagi.
@choice Tidak ada: dbt menolak menjalankan model dengan nama skema tetap | dbt tidak melarangnya. SQL-nya sekadar berjalan. Coba lagi.
@teacher Dengan `{{ ref('stg_orders') }}`, dbt mengisi skema yang tepat untuk lingkungan saat ini dan mencatat bahwa model ini bergantung pada `stg_orders`. Satu kebiasaan itu memberi Anda grafiknya.
:::

Hal yang *tidak* dilakukan oleh dbt: dbt tidak mengekstrak atau memuat data dari API/database sumber (alat terpisah bertugas membawa data mentah masuk; Modul 2.4 akan mengorkestrasi keduanya) dan dbt tidak menyimpan data atau menghitung komputasi sendiri. dbt menerjemahkan kode Anda menjadi query SQL murni dan mengirimkannya ke mesin data warehouse Anda (Snowflake, BigQuery, PostgreSQL, DuckDB, dll melalui **adapter**). **dbt Core** adalah tool command-line sumber terbuka (open-source) yang kita gunakan di kursus ini; dbt Cloud menambahkan antarmuka web dan orkestrasi terkelola di atasnya.

Contoh satu model dbt utuh:

```sql
-- models/marts/dim_customers.sql
select
    customer_id,
    full_name,
    coalesce(city, 'Unknown') as city,
    tier
from {{ ref('stg_customers') }}
```

Sintaks kurung kurawal ganda `{{ ... }}` adalah **Jinja**, bahasa templating yang dievaluasi oleh dbt sebelum SQL dikirim ke engine. Ada dua bentuk kurung Jinja yang dipakai di model dbt: `{{ ... }}` menghitung lalu mencetak ekspresi ke dalam SQL (seperti `{{ ref('stg_customers') }}` atau `{{ source(...) }}`), sedangkan `{% ... %}` menjalankan alur kontrol template seperti `{% if is_incremental() %}` (Materi 5). Pemanggilan `ref('stg_customers')` menjalankan dua fungsi krusial: pertama, menerjemahkan nama tabel menjadi nama fisik yang sesuai dengan lingkungan saat ini (`dev_alice.stg_customers` atau `analytics.stg_customers`), dan kedua, mencatat dependensi ke dalam DAG sehingga dbt menjamin model `stg_customers` selesai dibangun sebelum `dim_customers` mulai dieksekusi.

> 🛠 **Coba sendiri (10 menit, Python).** Tulis empat "model" sebagai string SQL di sebuah dict Python: `stg_orders` (`select * from raw.orders`), `stg_customers` (`select * from raw.customers`), `fct_orders` (join dari `{{ ref('stg_orders') }}` dan `{{ ref('stg_customers') }}`), dan `mart_daily` (sebuah `group by` atas `{{ ref('fct_orders') }}`). Ambil dependensi setiap model dengan `re.findall(r"ref\('(\w+)'\)", sql)`, cetak dict dependensinya, dan cetak urutan build dengan `list(graphlib.TopologicalSorter(graph).static_order())`. Lalu tambahkan `{{ ref('mart_daily') }}` di dalam `stg_customers` dan jalankan lagi.
>
> **Seharusnya Anda melihat:** `mart_daily` bergantung pada `fct_orders`, `fct_orders` pada kedua model staging, dan model staging tidak bergantung pada apa pun; urutan build-nya adalah kedua model `stg_` (urutan bebas), lalu `fct_orders`, lalu `mart_daily`. Setelah Anda menambahkan referensi melingkar, `graphlib.CycleError` menyebut putarannya (`mart_daily`, `stg_customers`, `fct_orders`). Persis inilah yang dilakukan dbt dengan `ref()`: ia membangun DAG dan menolak menjalankan siklus.

:::ask Di dbt, model `orders_clean` memilih dari `{{ ref('orders_raw') }}`. Apa yang diberikan `ref` selain nama tabel?
@options
query lebih cepat, karena ref menyimpan cache
* garis dependensi agar raw dibangun dulu
izin untuk menulis ke tabel orders_raw
@why
`ref` adalah cara dbt mengetahui graf dependensi. Dari referensi saja ia mengurutkan eksekusi, bisa menjalankan model beserta induknya, dan membangun dokumentasi serta lineage.
:::

## @lesson Anatomi proyek dbt dan perintah-perintah CLI inti
Struktur direktori standar proyek dbt:

```text
kopiku_dbt/
  dbt_project.yml        nama proyek, struktur folder, konfigurasi bawaan per folder
  profiles.yml           koneksi database (di proyek nyata disimpan di luar git; lab memakai env var)
  models/
    sources.yml          deklarasi tabel mentah yang dibaca dbt namun tidak dibuat oleh dbt
    staging/             stg_*.sql  (+ file schema.yml berisi tes dan deskripsi)
    marts/               dim_*.sql, fct_*.sql
  snapshots/             tabel histori perubahan data (SCD Tipe 2)
  tests/                 singular tests: file SQL kustom yang mengembalikan baris yang rusak
  macros/                fungsi Jinja modular yang dapat digunakan berulang
```

Tiga hal sederhana yang perlu diketahui tentang file-file ini sebelum menjalankan apa pun:

- File `.yml` adalah **YAML**: indentasi menunjukkan apa yang berada di dalam apa (Modul 0.1, materi 6 memuat aturannya).
- `dbt_project.yml` menyatakan *apa* yang dibangun; `profiles.yml` menyatakan *di mana* membangunnya (file atau server database mana, dan kata sandinya). Profil itu disimpan di luar Git karena bisa memuat rahasia.
- Lab memberi tahu dbt di mana database berada lewat **environment variable** (`export KOPIKU_DB=...`). Variabel itu milik jendela terminal tempat Anda mengetiknya, jadi atur lagi di setiap terminal baru. Jika dbt tak bisa menemukan database, jalankan `echo $KOPIKU_DB` lebih dulu.

:::ask Anda mengatur `export KOPIKU_DB=...` dan `dbt run` berhasil. Besok paginya Anda membuka terminal baru dan `dbt run` berkata tak bisa menemukan database. Apa yang Anda periksa lebih dulu?
@options
pasang ulang dbt, karena instalasinya mungkin rusak
tulis ulang model SQL, karena pasti salah
* cek `echo $KOPIKU_DB` apakah kosong
@why
Tidak ada yang berubah di proyek Anda semalam; hanya terminalnya. Variabel yang di-export hidup di satu jendela terminal, jadi jendela baru mulai tanpa variabel itu. Periksa dengan `echo`, atur lagi, lalu coba lagi.
:::

Dua fungsi utama yang menghubungkan kode SQL ke dalam grafik DAG:

- **`source('raw', 'orders')`** merujuk ke tabel mentah yang tidak dibuat oleh dbt (dimuat oleh pipeline ingestion eksternal). Deklarasi tabel sumber di `sources.yml` mendokumentasikan skema, memusatkan nama tabel di satu tempat, dan memungkinkan dbt memeriksa keterbaruan data (**freshness check**).
- **`ref('model')`** merujuk ke model dbt lain di dalam proyek, seperti yang telah dijelaskan di atas.

Daftar perintah CLI dbt yang akan rutin Anda gunakan:

| Perintah | Fungsi Eksekusi |
|---|---|
| `dbt run` | Membangun seluruh model (membuat view/tabel fisik di database) |
| `dbt test` | Menjalankan seluruh pengujian kualitas data |
| `dbt build` | Menjalankan model, tes, snapshot, dan seed (tabel referensi CSV statis kecil yang dimuat dbt) **dalam urutan dependensi DAG**, otomatis melewati (skip) model turunan jika model induk gagal |
| `dbt compile` | Menerjemahkan template Jinja menjadi query SQL murni tanpa menjalankannya (`target/compiled/`) |
| `dbt ls --select ...` | Menampilkan daftar model yang cocok dengan kriteria seleksi |
| `dbt docs generate` | Menerbitkan website dokumentasi interaktif dan diagram lineage grafis |

Anda dapat memilih sub-grafik tertentu menggunakan argumen flag `--select`: `stg_orders` (satu model saja), `stg_orders+` (model tersebut beserta seluruh model hilir yang bergantung padanya), `+fct_daily_revenue` (model tersebut beserta seluruh model hulu yang dibutuhkannya), `tag:daily`, atau `state:modified+` (hanya model yang kodenya berubah dibanding rilis produksi; lihat panduan CI di bawah). Output dari eksekusi build pertama proyek KopiKu:

```text
Done. PASS=21 WARN=1 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=22
```

Dua puluh dua entitas pada proyek referensi: tujuh model (empat view, tiga tabel, salah satunya tabel inkremental), satu snapshot histori, dan empat belas pengujian data (jika hanya mengikuti daftar TODO di file starter, terbentuk 11 data test, `PASS=18 WARN=1`, `TOTAL=19`, dan menambahkan tiga cek `not_null` tambahan membawanya menjadi 14 test dan `TOTAL=22`). Jika ada satu model yang gagal kompilasi atau tesnya bernilai error, perintah `dbt build` secara cerdas menandai model dan pengujian di hilirnya sebagai `SKIP`, sehingga data yang rusak tidak akan pernah mengalir mencemari lapisan data mart pelaporan.

:::ask Apa yang diberikan `{{ ref('stg_orders') }}` yang tidak diberikan nama tabel yang ditulis langsung?
@options
* dbt mempelajari dependensinya dan memilih schema
tidak ada: ia hanya mencetak nama tabel yang sama
ia membuat query itu sendiri berjalan lebih cepat
@why
`ref()` adalah cara dbt membangun graf model-nya: ia tahu `fct_orders` membutuhkan `stg_orders` lebih dulu, membangun dalam urutan yang benar, melewati anak dari model yang gagal, dan menunjuk ke schema dev atau prod secara otomatis.
:::

> 💡 **Jeda Praktik 1 (Eksplorasi CLI & Struktur Proyek):**
> 1. Dari folder kursus, aktifkan virtual environment Anda (yang dibuat di Modul 0.1, misalnya `source venv/bin/activate`) dan pasang dependensi lab jika belum:
>    `python -m pip install -r labs/mod-2-3/requirements.txt`
> 2. Siapkan data mentah KopiKu dan buat database DuckDB:
>    `python3 labs/shared/shopgen.py --out data`
>    `export KOPIKU_DB=$PWD/kopiku.duckdb`
>    `python3 labs/mod-2-3/load_raw.py data $KOPIKU_DB`
> 3. Pastikan dbt dapat membaca proyek dan menjangkau database:
>    `dbt debug --project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`
>    `dbt ls --project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`
> 4. **Indikator Sukses:** `dbt debug` berakhir dengan `All checks passed!`, dan `dbt ls` menampilkan 7 kerangka model serta 5 source dengan bersih. Saat selesai, daftar TODO di file starter membuat 11 data test (`TOTAL=19`, `PASS=18 WARN=1`) dan 1 snapshot; menambahkan tiga cek `not_null` tambahan membawanya menjadi 14 data test (`TOTAL=22`).

## @lesson Arsitektur lapisan model dan strategi materialisasi
Konvensi arsitektur yang telah terbukti keandalannya di ribuan perusahaan teknologi membagi model ke dalam tiga lapisan:

1. **Staging** (`stg_`): satu model per tabel sumber, berfungsi sebagai lapisan pembersihan awal yang ramping. Bertugas mengganti nama kolom, casting tipe data, standardisasi format string, deduplikasi rekaman identik, dan memilih versi terbaru dari setiap entitas. Lapisan ini tidak boleh memuat logika bisnis rumit atau join antar-tabel. Dimaterialisasikan sebagai **view** (ringan, tanpa biaya penyimpanan, dan selalu mencerminkan data sumber terbaru).
2. **Intermediate** (`int_`, opsional): lapisan perantara yang modular untuk menggabungkan atau menyederhanakan logika transformasi sebelum masuk ke mart.
3. **Marts** (`dim_`, `fct_`): entitas bisnis final yang siap dikonsumsi langsung oleh analis dan dashboard BI, dirancang mengikuti kaidah star schema Modul 1.4. Dimaterialisasikan sebagai **tabel fisik** (atau tabel inkremental) demi kecepatan respon query analitik.

(Pola ini selaras dengan arsitektur *Medallion*: data mentah adalah Bronze, staging dan intermediate adalah Silver, dan marts adalah Gold. Yang terpenting adalah menjaga batas tanggung jawab tiap lapisan dan memastikan arah dependensi selalu satu arah dari hulu ke hilir.)

:::talk View atau tabel?
@teacher Sebuah model `fct_orders` menggabungkan dan membersihkan 2 TB data. Lima dasbor mengquery-nya sepanjang hari. Model itu dimaterialisasi sebagai view, sehingga setiap query dasbor menjalankan join itu lagi.
@ask Apa pilihan yang lebih baik?
@choice Pertahankan view: ia selalu mutakhir | Ia mutakhir, tetapi setiap query membayar biaya penuh join, lima dasbor berlipat. Coba lagi.
@choice * Materialisasi sebagai tabel: bayar biaya pembangunan sekali per putaran dan biarkan query membaca baris yang sudah jadi | Betul. Tabel memindahkan biaya dari waktu query ke waktu build. Pakai view untuk model murah atau jarang dipakai, tabel untuk model mahal yang dibaca banyak orang.
@choice Jadikan incremental sekarang juga | Incremental adalah optimasi sebuah tabel, dan ia menambah risiko. Pilih dulu tabel daripada view. Coba lagi.
@teacher Pilih menurut siapa yang membayar: view membuat setiap pembaca membayar, tabel membuat build membayar sekali.
:::

Opsi **Materialisasi** menentukan bagaimana dbt menyimpan hasil query di database:

| Tipe Materialisasi | Format Penyimpanan | Biaya Saat `dbt run` | Performa Query Analis | Kasus Penggunaan Ideal |
|---|---|---|---|---|
| `view` | SQL View tersimpan | Nol | Query dihitung ulang tiap kali diakses | Staging, transformasi ringan |
| `table` | Tabel fisik utuh | Membangun ulang seluruh tabel tiap run | Sangat cepat | Marts berukuran kecil s.d. menengah |
| `incremental` | Tabel fisik yang diperbarui bertahap | Hanya memproses data baru/berubah | Sangat cepat | Tabel fakta transaksi berukuran masif |
| `ephemeral` | Disisipkan sebagai CTE inline | Nol | Bagian dari query hilir | Logika helper kecil yang tidak perlu jadi tabel |

Konfigurasikan nilai bawaan per direktori di file `dbt_project.yml` (`staging: +materialized: view`) dan override pada model tertentu menggunakan blok konfigurasi `{{ config(materialized='incremental') }}`.

**Model staging nyata** dari lab KopiKu. Tabel mentah `orders` bersifat append-only: pembaruan status pesanan tiba sebagai *baris baru* dengan timestamp `_loaded_at` yang lebih baru. Staging bertugas mengambil versi terkini dari tiap order dan membersihkan kekacauan format teks:

```sql
with ranked as (
    select
        order_id::bigint as order_id,
        customer_id::bigint as customer_id,
        coalesce(try_strptime(order_ts, '%Y-%m-%dT%H:%M:%S'),
                 try_strptime(order_ts, '%d/%m/%Y %H:%M')) as order_ts,
        lower(trim(status)) as status,
        trim(payment_method) as payment_method,
        try_cast(replace(regexp_replace(total_idr, '^\s*[Rr][Pp]\s*', ''), '.', '') as bigint) as total_idr,
        _loaded_at,
        row_number() over (partition by order_id order by _loaded_at desc) as rn   -- versi terbaru menang (Modul 1.3)
    from {{ source('raw', 'orders') }}
)
select
    order_id, customer_id, order_ts, cast(order_ts as date) as order_date,
    status, payment_method, total_idr, _loaded_at
from ranked
where rn = 1 and order_ts is not null and total_idr > 0
```

Fungsi `try_strptime` dan `try_cast` mengembalikan nilai NULL alih-alih melempar error saat menghadapi input string yang rusak, memungkinkan Anda memfilter atau mengisolasi data anomali secara terkendali. (Dialek SQL bervariasi: Snowflake menggunakan `try_to_timestamp`, BigQuery menggunakan `safe_cast`. Kita dapat menyatukannya melalui macro Jinja).

:::ask Materialization mana yang tidak menyimpan data dan menjalankan SELECT-nya lagi setiap kali seseorang mengquery-nya?
@options
table
* view
incremental
@why
**View** hanyalah query tersimpan: murah dibangun dan selalu segar, tetapi setiap pembacaan membayar biaya penuh. **Table** menyimpan hasilnya (cepat dibaca, dibangun ulang di setiap run), dan tabel **incremental** hanya memproses data yang baru atau berubah.
:::

> 💡 **Jeda Praktik 2 (Membangun Model Staging & Mart Inti):**
> 1. Buka teks editor Anda (VS Code / Cursor), lalu buka dan implementasikan keempat model staging di `labs/mod-2-3/kopiku_dbt/models/staging/`: `stg_orders.sql`, `stg_customers.sql`, `stg_order_items.sql`, dan `stg_products.sql` (ikuti komentar `-- TODO` di tiap file; gunakan CTE `ranked` dengan `row_number() over (partition by ... order by _loaded_at desc)` untuk `stg_orders` dan `stg_customers`, dan jangan mengeksekusi file `.sql` langsung di bash terminal).
> 2. Implementasikan dua model mart non-inkremental di `labs/mod-2-3/kopiku_dbt/models/marts/`: `dim_customers.sql` dan `fct_order_items.sql` (biarkan `fct_daily_revenue.sql` untuk Materi 5).
> 3. Jalankan kompilasi dan materialisasi lapisan staging beserta kedua mart tersebut:
>    `dbt run --exclude fct_daily_revenue --project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`
> 4. **Indikator Sukses:** Log dbt menampilkan status `OK` untuk keempat view staging (`main.stg_orders`, `main.stg_customers`, `main.stg_order_items`, `main.stg_products`) dan kedua tabel mart (`main.dim_customers`, `main.fct_order_items`) tanpa syntax error.

## @part Kepercayaan dan perubahan

## @lesson Pengujian otomatis dan dokumentasi: membangun kepercayaan data
Fitur testing dbt mengubah harapan verbal "data ini seharusnya tidak boleh duplikat" menjadi kode program teruji yang otomatis dievaluasi pada setiap proses build. Terdapat dua kategori pengujian:

**Generic Tests**, dideklarasikan di dalam file YAML tepat di samping model bersangkutan, adalah pengujian berparameter yang disediakan bawaan oleh dbt:

```yaml
models:
  - name: stg_orders
    columns:
      - name: order_id
        data_tests: [unique, not_null]
      - name: status
        data_tests:
          - accepted_values:
              arguments:
                values: [paid, shipped, delivered, cancelled, refunded]
  - name: fct_order_items
    columns:
      - name: customer_id
        data_tests:
          - relationships:
              arguments: { to: ref('dim_customers'), field: customer_id }
              config: { severity: warn }
```

:::talk Tes hijau, angka salah
@teacher Semua tes dbt Anda hijau: `unique` dan `not_null` pada `order_id`, `accepted_values` pada `status`. Namun sang pendiri berkata pendapatan di dasbor 12% terlalu tinggi.
@ask Apa penjelasan yang paling mungkin?
@choice Tes yang hijau membuktikan seluruh model benar | Tidak ada tes yang membuktikan "semuanya benar": setiap tes hanya memeriksa aturan yang dinyatakannya. Coba lagi.
@choice * Tidak ada tes yang melihat jumlah uangnya: tes melindungi kunci dan nilai status, jadi join yang salah atau baris yang terduplikasi bisa lolos | Betul. Tambahkan tes untuk hal yang dipedulikan bisnis: pendapatan cocok dengan sumber, total tidak pernah negatif, dan jumlah baris tidak bertambah setelah join.
@choice dbt salah menghitung barisnya | dbt menjalankan persis SQL yang Anda tulis, tidak lebih. Coba lagi.
@teacher Tes hanya sebaik pertanyaan yang diajukannya. Setelah setiap bug, tambahkan tes yang akan menangkapnya.
:::

Tes `unique` dan `not_null` menguji integritas kunci utama; `accepted_values` memvalidasi himpunan status yang sah; `relationships` menguji integritas referensial foreign key (memastikan setiap pelanggan di tabel fakta benar-benar terdaftar di dimensi pelanggan). Secara teknis, setiap tes dbt adalah query SQL yang **mengembalikan baris-baris data yang melanggar aturan**; tes dinyatakan lolos (PASS) jika query tersebut mengembalikan 0 baris.

**Singular Tests** adalah query SQL kustom Anda sendiri yang disimpan di dalam folder `tests/`, yang juga bertugas mengembalikan baris data anomali:

```sql
-- tests/assert_line_total_matches_qty_times_price.sql
select order_id, line_no
from {{ ref('fct_order_items') }}
where line_total_idr <> qty * unit_price_idr
```

**Tingkat Keparahan (Severity)** adalah keputusan perancangan: level `error` (default) akan menggagalkan build dan melewati model-model hilirnya; level `warn` mencatat temuan peringatan dan tetap melanjutkan eksekusi. Gunakan `error` untuk pelanggaran fatal yang merusak integritas angka (seperti primary key duplikat), dan gunakan `warn` untuk anomali yang perlu **dipantau tanpa memblokir operasional bisnis**. Pada lab praktis, pengujian `relationships` memunculkan peringatan `WARN 32`: 32 baris pesanan milik pelanggan yatim yang belum terdaftar di master data pelanggan (kasus yang sama seperti di Modul 1.4). Menghentikan seluruh pipeline harian karena anomali minor ini akan merugikan bisnis; namun mendiamkannya tanpa pemantauan jauh lebih berbahaya. Konfigurasi `store_failures: true` dapat diaktifkan agar baris-baris yang gagal otomatis disimpan ke dalam tabel audit untuk diinvestigasi.

Pengujian penting lainnya: **Source Freshness** (`freshness: {warn_after: {count: 12, period: hour}}` dengan kolom `loaded_at_field` memicu alarm jika data mentah tidak diperbarui melebihi batas waktu), **Unit Tests** (sejak dbt 1.8: menguji logika transformasi model menggunakan mock data kecil independen), dan **Model Contracts** (`contract: {enforced: true}` yang menjamin skema kolom output model tidak berubah, melindungi konsumen hilir dari schema drift; dibahas mendalam di Modul 2.5).

**Dokumentasi Terintegrasi** hidup berdampingan dengan kode: atribut `description:` pada file YAML otomatis dirangkum oleh perintah `dbt docs generate` menjadi website dokumentasi interaktif lengkap dengan **lineage graph** yang memperlihatkan peta aliran data hulu ke hilir. Sebuah model yang tidak memiliki dokumentasi definisi grain dianggap belum selesai dikerjakan.

:::ask Tes dbt adalah query yang mencari baris buruk. Kapan tes itu lulus?
@options
* ketika ia mengembalikan nol baris
ketika ia mengembalikan setidaknya satu baris
ketika ia selesai dengan cepat
@why
Tes ditulis untuk **menemukan kegagalan**: `unique` mencari nilai terduplikasi, `not_null` mencari null, tes singular mencari aturan apa pun yang Anda tulis. Nol baris ditemukan berarti tidak ada yang melanggar aturan; baris yang dikembalikan adalah kegagalan yang harus diselidiki.
:::

> 💡 **Jeda Praktik 3 (Pengujian Kualitas Data & Singular Tests):**
> 1. Pastikan keempat model staging beserta `dim_customers.sql` dan `fct_order_items.sql` dari Jeda Praktik 2 sudah diimplementasikan sebelum menjalankan pengujian.
> 2. Di teks editor Anda, **tulis** definisi tes generic (mengikuti komentar `# TODO:` dan mengganti `models: []`) ke dalam `labs/mod-2-3/kopiku_dbt/models/staging/schema.yml` dan `labs/mod-2-3/kopiku_dbt/models/marts/schema.yml`, mencakup `unique`, `not_null`, `accepted_values`, serta aturan `relationships` dengan `config: { severity: warn }`.
> 3. Buat file `labs/mod-2-3/kopiku_dbt/tests/assert_line_total_matches_qty_times_price.sql` (folder `tests/` hanya berisi README) dengan singular test dari pelajaran, agar tidak ada item pesanan yang totalnya berbeda dari kuantitas kali harga satuan.
> 4. Build dan uji semuanya kecuali model inkremental yang belum dibuat:
>    `dbt build --exclude fct_daily_revenue --project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`
> 5. **Indikator Sukses:** semua pengujian lulus kecuali tepat satu `WARN`: tes `relationships` melaporkan 32 baris (item pesanan yang pelanggannya tidak ada di daftar pelanggan) dan build tetap selesai.

## @lesson Model inkremental: titik rawan hilangnya kebenaran data
Model berjenis tabel fisik membangun ulang seluruh isi data pada setiap kali dijalankan. Ketika tabel fakta telah mencapai miliaran baris transaksi, membangun ulang dari awal menjadi sangat lambat dan memboroskan biaya komputasi. **Model inkremental (incremental model)** hanya memproses data baru atau data yang berubah sejak proses terakhir dan menyisipkannya ke tabel yang sudah ada:

```sql
{{ config(materialized='incremental', unique_key='order_date', incremental_strategy='delete+insert') }}

select ...
from {{ ref('fct_order_items') }}
{% if is_incremental() %}
where <hanya data yang baru atau berubah sejak run terakhir>
{% endif %}
```

- Fungsi `is_incremental()` bernilai `true` saat tabel target sudah terbentuk di database dan perintah dijalankan tanpa flag `--full-refresh`.
- Objek `{{ this }}` merujuk langsung ke tabel target yang sedang dibangun, memungkinkan Anda mengecek "apa nilai timestamp tertinggi yang sudah tersimpan di tabel ini?" (konsep **watermark**).
- Atribut `unique_key` beserta **incremental strategy** menentukan cara baris baru diterapkan: strategi `append` (hanya insert; hanya valid jika data mustahil berubah atau berulang), `merge` (update baris yang cocok, insert baris baru), atau `delete+insert` (hapus partisi/kunci yang terdampak, lalu masukkan data baru).

Kesalahan paling klasik dalam model inkremental adalah **salah memilih kolom watermark**. Godaan terbesar engineer adalah memfilter "hanya proses tanggal transaksi yang lebih baru dari tanggal transaksi terbesar di tabel (`order_date > max(order_date)`)". Logika ini **keliru fatal** setiap kali data transaksi masa lalu dapat mengalami perubahan status. Pada lab praktis, muatan data batch kedua tiba membawa 50 pesanan baru di tanggal baru, **sekaligus** 20 transaksi refund dan pembatalan pesanan untuk tanggal 25 Januari yang sudah dimuat kemarin. Data perubahan tersebut masuk sebagai baris baru (dengan nilai `_loaded_at` yang lebih baru) di tabel mentah. Model naif yang hanya memfilter tanggal transaksi baru akan mengabaikan perubahan tanggal 25 Januari tersebut: dashboard tetap mencatat 106 pesanan senilai Rp 39.370.000, padahal angka riil setelah refund adalah **86 pesanan senilai Rp 32.585.000**, sebuah penggelembungan angka sebesar **20,8%** yang tidak akan pernah terkoreksi selamanya karena pipeline tidak pernah menengok tanggal tersebut lagi.

Logika inkremental yang benar wajib menghitung ulang **setiap tanggal yang tersentuh oleh baris data yang baru tiba sejak run terakhir**:

```sql
with orders as (
    select order_date, _loaded_at from {{ ref('stg_orders') }}
),
lines as (
    select * from {{ ref('fct_order_items') }}
    {% if is_incremental() %}
    where order_date in (
        select distinct order_date from orders
        where _loaded_at > (select max(max_loaded_at) from {{ this }})
    )
    {% endif %}
)
select order_date, count(distinct ...) as orders, sum(...) as revenue_idr, max(loaded_at) as max_loaded_at
from lines group by order_date
```

Tiga aturan emas yang akan Anda buktikan di lab:

- **Gunakan waktu ingestion (`_loaded_at`) sebagai watermark**, bukan waktu bisnis transaksi (`order_date`). Waktu bisnis menyatakan kapan transaksi terjadi di dunia nyata; waktu ingestion menyatakan kapan data tersebut tiba di sistem Anda. Data susulan dan pembatalan membawa tanggal bisnis masa lalu tetapi memiliki waktu ingestion terkini.
- **Deklarasikan `ref()` di luar blok `is_incremental()`.** dbt membaca seluruh pemanggilan `ref()` saat pertama kali menyusun grafik DAG, sebelum dbt mengetahui apakah proses tersebut berjalan secara inkremental atau full-refresh. Menaruh `ref()` di dalam blok kondisional akan memicu error "dbt was unable to infer all dependencies"; deklarasikan di CTE paling atas.
- **Buktikan dengan pengujian rekonsiliasi.** Unit test di lab membandingkan isi tabel inkremental dengan hasil hitung ulang penuh dari data mentah setelah muatan kedua tiba. Selalu sertakan tes rekonsiliasi semacam ini, karena model inkremental yang salah secara logika tetap terlihat normal dan berjalan tanpa error. Jalankan `dbt run --full-refresh` secara berkala sebagai jaring pengaman produksi. Itu juga menutup satu celah model ini: jika koreksi memindahkan pesanan ke **tanggal lain**, hanya tanggal baru yang dihitung ulang, dan tanggal lama masih memuat pesanan itu sampai full refresh berikutnya.

### Lihat sendiri: tanggal mana yang harus dihitung ulang?

:::talk Pembaruan yang terlambat
@teacher Sebuah model incremental hanya memuat tanggal yang lebih baru daripada tanggal terbaru yang sudah ada di tabel target. Tanggal terbaru tabel itu adalah 8 Januari. Pada 9 Januari sebuah pesanan bertanggal 5 Januari diubah menjadi `refunded` di sumbernya.
@ask Apakah perubahan itu sampai ke model pada putaran berikutnya?
@choice Ya: dbt memperhatikan setiap perubahan di sumber dengan sendirinya | dbt hanya menjalankan SQL yang Anda tulis. Ia tidak mengawasi perubahan di sumber. Coba lagi.
@choice Ya, karena dbt membangun ulang seluruh tabel setiap malam | Itu benar untuk model tabel, bukan untuk incremental: tujuan incremental justru melewati baris lama. Coba lagi.
@choice * Tidak: tanggal pesanan itu, 5 Januari, tidak lebih baru dari 8 Januari, sehingga filter melewatinya dan tabel menjadi basi | Betul. Model tidak pernah menengok ke belakang, sehingga refund terlewat dan pendapatan tetap terlalu tinggi. Perbaikan umum adalah memproses ulang jendela beberapa hari terakhir, dan sesekali merekonsiliasi dengan perhitungan ulang penuh.
@teacher Model incremental cepat karena melewati baris lama, dan berisiko karena alasan yang sama. Putuskan dengan sengaja seberapa terlambat sebuah perubahan boleh datang.
:::

Tabel harian dibangun setelah muatan pertama. Muatan kedua sudah tiba di tabel mentah yang append-only: satu pesanan **baru**, dan sebuah **refund** untuk pesanan 25 Januari yang sudah dihitung. Perhatikan apa yang ditemukan oleh setiap jenis watermark:

:::sqlsteps Dua watermark, dua jawaban
@data late_orders
@stage 1. Apa kata tabel harian setelah muatan pertama
SELECT order_date, orders, revenue_idr, max_loaded_at FROM daily_revenue ORDER BY order_date
@say
25 Januari: 3 pesanan, Rp 400.000 (pesanan 2, 3, dan 4).
@stage 2. Apa yang tiba sejak run terakhir (watermark: _loaded_at, waktu MASUK)
SELECT order_id, order_date, status, _loaded_at FROM raw_orders WHERE _loaded_at > (SELECT MAX(max_loaded_at) FROM daily_revenue)
@say
Dua baris baru: pesanan baru 5 **dan** refund pesanan 3, yang tanggal bisnisnya tanggal 25.
@stage 3. Watermark SALAH yang menggoda: hanya tanggal setelah tanggal terakhir di tabel
SELECT order_id, order_date, status, _loaded_at FROM raw_orders WHERE order_date > (SELECT MAX(order_date) FROM daily_revenue)
@say
Hanya pesanan baru yang muncul. Refund punya tanggal bisnis **lama** (25 Januari), jadi terlewat diam-diam dan tanggal 25 mempertahankan angka lamanya yang salah.
@stage 4. Logika yang benar: setiap tanggal yang punya baris dimuat sejak run terakhir
SELECT DISTINCT order_date FROM raw_orders WHERE _loaded_at > (SELECT MAX(max_loaded_at) FROM daily_revenue) ORDER BY order_date
@say
Dua tanggal ini dihitung ulang dari awal (tanggal 25 dan 26). Data yang terlambat dan yang diperbarui punya tanggal bisnis lama dan **waktu masuk baru**.
@stage 5. Hari-hari yang dihitung ulang (versi terbaru setiap pesanan; refund tidak dihitung)
WITH latest AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY _loaded_at DESC) AS rn FROM raw_orders) SELECT order_date, COUNT(*) AS orders, SUM(amount_idr) AS revenue_idr FROM latest WHERE rn = 1 AND status <> 'refunded' AND order_date IN ('2026-01-25', '2026-01-26') GROUP BY order_date ORDER BY order_date
@say
Tanggal 25 sekarang 2 pesanan dan Rp 250.000, bukan 3 dan Rp 400.000. Model incremental dengan watermark yang salah tidak akan pernah menyadarinya.
:::

:::ask Kolom mana yang harus dipakai watermark incremental: `order_date` (waktu bisnis) atau `_loaded_at` (waktu masuk)?
@options
`order_date`: itu kapan pesanan terjadi
* `_loaded_at`: baris telat dapat nilai baru
keduanya memberi hasil yang persis sama
@why
Waktu bisnis menyatakan kapan sesuatu terjadi; waktu masuk menyatakan apa yang *tiba*. Refund untuk pesanan lama datang terlambat: `order_date`-nya lama, `_loaded_at`-nya baru, sehingga hanya watermark waktu masuk yang melihatnya.
:::

:::drill sql Baris baru sejak run terakhir
Tampilkan `order_id` dan `order_date` baris mentah yang dimuat **setelah** `max_loaded_at` terbaru di `daily_revenue`.
@data late_orders
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/_loaded_at/ ## Saring pada _loaded_at (waktu masuk).
/max\s*\(/ ## Bandingkan dengan max_loaded_at terbaru dari daily_revenue: (SELECT MAX(max_loaded_at) FROM daily_revenue).
@hint
Bandingkan `_loaded_at` di `raw_orders` dengan subquery skalar yang mengembalikan `MAX(max_loaded_at)` dari `daily_revenue`.
@solution
SELECT order_id, order_date FROM raw_orders WHERE _loaded_at > (SELECT MAX(max_loaded_at) FROM daily_revenue);
:::

:::drill sql Tanggal yang dihitung ulang
Tampilkan nilai `order_date` yang **berbeda** yang punya baris dimuat setelah `max_loaded_at` terbaru di `daily_revenue`: ini hari-hari yang harus dihitung ulang model incremental. Urutkan.
@data late_orders
@names
@ordered
@starter
-- tulis query Anda di bawah baris ini

@check
/distinct/ ## Setiap tanggal sekali: DISTINCT.
/_loaded_at/ ## Saring pada _loaded_at, bukan order_date.
@hint
Gunakan `SELECT DISTINCT order_date` dengan filter `_loaded_at` yang sama seperti latihan sebelumnya, lalu tambahkan `ORDER BY` di akhir.
@solution
SELECT DISTINCT order_date FROM raw_orders WHERE _loaded_at > (SELECT MAX(max_loaded_at) FROM daily_revenue) ORDER BY order_date;
:::

:::drill sql Berapa baris yang terlewat watermark yang salah?
Tampilkan satu angka, `missed_rows`: jumlah baris yang ditemukan watermark yang benar (`_loaded_at` setelah `max_loaded_at` terbaru) **dikurangi** jumlah yang ditemukan yang salah (`order_date` setelah `order_date` terbaru di `daily_revenue`).
@data late_orders
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/_loaded_at/ ## Hitung baris watermark yang benar (_loaded_at).
/order_date\s*>/ ## Dan baris watermark yang salah (order_date > ...).
@hint
Tulis dua subquery `SELECT COUNT(*)` pada `raw_orders`, satu disaring menurut `_loaded_at` dan satu menurut `order_date`, lalu kurangkan yang kedua dari yang pertama dengan alias `AS missed_rows`.
@solution
SELECT (SELECT COUNT(*) FROM raw_orders WHERE _loaded_at > (SELECT MAX(max_loaded_at) FROM daily_revenue)) - (SELECT COUNT(*) FROM raw_orders WHERE order_date > (SELECT MAX(order_date) FROM daily_revenue)) AS missed_rows;
:::

> 💡 **Jeda Praktik 4 (Model Inkremental dengan Watermark Ingestion):**
> 1. Buka teks editor Anda, buka file `labs/mod-2-3/kopiku_dbt/models/marts/fct_daily_revenue.sql`.
> 2. Konfigurasikan header model: `{{ config(materialized='incremental', unique_key='order_date', incremental_strategy='delete+insert') }}`.
> 3. Deklarasikan `ref('stg_orders')` dan `ref('fct_order_items')` di luar blok `{% if is_incremental() %}` lalu saring tanggal yang terdampak oleh `_loaded_at > (select max(max_loaded_at) from {{ this }})` (bukan memfilter `order_date`).
> 4. Uji eksekusi awal di terminal (dengan model staging, `dim_customers`, dan `fct_order_items` sudah terbangun):
>    `dbt run --select +fct_daily_revenue --project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`
> 5. **Indikator Sukses:** `OK created sql incremental model main.fct_daily_revenue`. Perintah itu memilih model tersebut beserta semua yang menjadi dependensinya. Setelah Anda menambahkan snapshot di Materi 6 dan seluruh 13 tes `pytest` lulus, catat bukti penyelesaian Anda dengan `python3 scripts/prove.py mod-2-3`.

## @lesson Snapshots, macros, dan integrasi CI/CD
:::talk Dua putaran di antara dua snapshot
@teacher Sebuah snapshot dbt mencatat riwayat tabel `customers`. Ia berjalan sekali setiap malam. Dalam satu hari, tier seorang pelanggan berubah dari Bronze ke Silver pada pagi hari dan ke Gold pada sore hari.
@ask Berapa versi pelanggan ini yang dipegang snapshot setelah putaran malam?
@choice Tiga: Bronze, Silver, dan Gold | Snapshot hanya melihat tabel saat ia berjalan. Ia tidak bisa melihat perubahan di antara dua putaran. Coba lagi.
@choice * Dua: baris Bronze yang lama, dan satu baris baru yang berkata Gold; Silver di antaranya tidak pernah terlihat | Betul. Snapshot membandingkan tabel dengan salinan tersimpannya pada setiap putaran. Perubahan di antara putaran tidak terlihat, jadi jalankan sesering riwayat itu perlu rinci, atau tangkap perubahan di sumber.
@choice Satu: snapshot hanya menyimpan versi terbaru | Menyimpan versi lama adalah inti snapshot. Coba lagi.
@teacher Snapshot sedetail jadwalnya. Untuk riwayat penuh, tangkap setiap perubahan di sumber.
:::

**dbt Snapshots** menangkap histori perubahan dari tabel sumber yang ditimpa di tempat (in-place update), menghasilkan dimensi **Slowly Changing Dimension (SCD) Tipe 2** (Modul 1.4) secara otomatis tanpa penulisan query merge manual:

```sql
{% snapshot customers_snapshot %}
{{ config(target_schema='snapshots', unique_key='customer_id', strategy='check', check_cols=['city', 'tier']) }}
select customer_id, city, tier from {{ ref('stg_customers') }}
{% endsnapshot %}
```

Setiap kali dijalankan, dbt membandingkan data aktif saat ini dengan histori yang tersimpan. Pada strategi `check`, jika kolom `city` atau `tier` mengalami perubahan nilai, dbt secara otomatis menutup baris lama (mengisi timestamp `dbt_valid_to`) dan menyisipkan baris versi baru (mengisi `dbt_valid_from`, dengan `dbt_valid_to` bernilai NULL). (Strategi `timestamp` menggunakan kolom `updated_at` bawaan sumber dan lebih hemat komputasi jika kolom tersebut tersedia). Pada lab praktis, setelah muatan data kedua di mana 5 pelanggan berpindah domisili, tabel snapshot mencatat **1.005 baris**: 1.000 pelanggan aktif ditambah 5 baris histori versi lama. Catatan penting: snapshot hanya merekam apa yang ia *lihat* pada saat dieksekusi (perubahan di antara dua jadwal eksekusi tidak tertangkap), dan tabel snapshot sulit dibangun ulang dari nol jika rusak, sehingga perlakukan tabel ini dengan proteksi tinggi.

**Macros** adalah fungsi Jinja yang menghasilkan potongan sintaks SQL untuk logika yang sering digunakan berulang:

```sql
{% macro parse_rupiah(column) -%}
    try_cast(replace(regexp_replace({{ column }}, '^\s*[Rr][Pp]\s*', ''), '.', '') as bigint)
{%- endmacro %}

-- Digunakan di model sebagai:   {{ parse_rupiah('total_idr') }} as total_idr
```

Paket-paket dbt eksternal (**dbt packages** seperti `dbt_utils` dan `dbt_expectations`) menyediakan kumpulan macro dan pengujian siap pakai; pasang melalui konfigurasi file `packages.yml` dan jalankan perintah `dbt deps`. Hindari penggunaan Jinja berlebihan: kode SQL yang mudah dibaca selalu lebih baik daripada template yang terlalu rumit.

**Integrasi CI/CD (Slim CI).** Karena kode dbt tersimpan murni sebagai file teks di repositori Git, setiap pull request dapat memicu automated testing di GitHub Actions: membangun model-model yang diubah ke dalam skema sandbox sementara dan menjalankan seluruh pengujian terkait. Membangun seluruh isi proyek pada setiap pull request sangat lambat dan boros biaya, sehingga terapkan **State Comparison (Slim CI)**. Simpan file `manifest.json` dari proses build produksi; pada pull request jalankan `dbt build --select state:modified+ --defer --state path/to/prod-state`. Argumen `state:modified+` berarti "bangun hanya model yang kodenya berubah beserta seluruh model hilirnya"; argumen `--defer` memerintahkan dbt membaca tabel hulu yang tidak berubah langsung dari skema produksi alih-alih membangunnya ulang. Pada proyek lab, mengubah file `stg_order_items` hanya akan menyeleksi model tersebut dan model-model hilirnya (`fct_order_items` dan `fct_daily_revenue`) beserta pengujiannya, sementara `dim_customers` dan `stg_customers` tidak akan tersentuh sama sekali.

Alur kerja profesional yang sehat: kembangkan fitur di skema pribadi lokal, buka pull request, biarkan Slim CI memvalidasi kebenaran data dan tes, lakukan peer review kode, merge ke cabang main, dan biarkan orchestrator menjalankan pipeline produksi secara terjadwal (Modul 2.4). Perlakukan pengujian yang gagal sebagai insiden produksi, bukan sekadar kebisingan notifikasi.

> 💡 **Jeda Praktik 5 (Snapshot SCD Tipe 2 untuk Mutasi Pelanggan):**
> 1. Buka teks editor Anda, buat file `labs/mod-2-3/kopiku_dbt/snapshots/customers_snapshot.sql` (folder `snapshots/` hanya berisi README).
> 2. Deklarasikan blok `{% snapshot customers_snapshot %}` dengan konfigurasi `strategy='check'` dan `check_cols=['city', 'tier']` serta sumber data `{{ ref('stg_customers') }}`.
> 3. Jalankan perintah snapshot di terminal:
>    `dbt snapshot --project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`
> 4. **Indikator Sukses:** `OK snapshotted snapshots.customers_snapshot`, siap mendeteksi perubahan domisili kota dan tier pelanggan ketika data batch kedua dimuat.

:::ask Seorang pelanggan pindah dari Jakarta ke Bandung. Dengan snapshot dbt (strategi check pada `city`), apa yang terjadi pada run berikutnya?
@options
baris lama ditimpa dengan nama Bandung
run gagal karena kota sudah berubah
* baris lama ditutup dan baris baru ditambahkan
@why
Snapshot membangun riwayat Type 2: versi sebelumnya tetap ada dengan waktu berakhir, dan versi baru dimulai. Menimpa akan menghilangkan fakta bahwa pelanggan pernah tinggal di Jakarta.
:::

## @lesson dbt di perusahaan besar: bangun ulang hanya yang berubah {optional}
Proyek dbt Anda punya beberapa model dan berjalan dalam hitungan detik. Di tempat kerja mungkin ada 300 model di atas data terabyte, dan setiap run berbiaya. Tiga kebiasaan membuatnya cepat, murah, dan aman. Ini materi tambahan: boleh dilewati pada putaran pertama.

### Kebiasaan 1. Pilih cara baris baru masuk

Model incremental hanya menambah hari-hari baru. Tetapi **bagaimana**? Dengan `merge`, warehouse harus mencari setiap pesanan di tabel lama lebih dulu. Pada tabel besar tanpa batas, ia membaca **semuanya**, dan Anda membayarnya, padahal hanya mengubah tiga hari.

| Strategi | Dalam kata sederhana | Cocok ketika |
|---|---|---|
| `merge` | cari setiap baris, lalu ubah atau tambahkan | perubahan tersebar di banyak hari. Beri batas tanggal dengan `incremental_predicates` |
| `insert_overwrite` | buang hari itu, masukkan hari yang baru | tabel per hari di BigQuery atau Spark. Sering jauh lebih murah |
| `delete+insert` | hapus key ini, lalu masukkan lagi | Redshift, Snowflake |
| `microbatch` | banyak run kecil, satu per hari (dbt 1.9 ke atas) | setahun harus diisi ulang: hanya hari yang gagal diulang |

### Kebiasaan 2. Sebuah janji, dan tes tanpa data asli

Anda mengenal tes data seperti `not_null`: tes itu berjalan **setelah** tabel dibuat. Dua yang lain datang **sebelumnya**:

- **Contract** adalah janji tentang nama dan tipe kolom. Kalau model melanggar janji itu, dbt menolak membuatnya, dan dashboard tetap memakai tabel lama yang benar.
- **Unit test** memberi SQL dua atau tiga baris karangan dan menyebutkan hasil yang harus keluar. Ia memeriksa logika Anda dalam hitungan detik dan tidak membaca data asli.

```yaml
version: 2

models:
  - name: fct_orders
    config:
      contract:
        enforced: true        # Langsung menggagalkan build jika nama atau tipe data kolom berubah!
    columns:
      - name: order_id
        data_type: string
        constraints:
          - type: not_null
      - name: net_revenue_idr
        data_type: int64

unit_tests:
  - name: test_net_revenue_excludes_refunded_and_subtracts_tax
    model: fct_orders
    given:
      - input: ref('stg_orders')
        rows:
          - {order_id: 'O-1', status: 'paid',     gross_idr: 100000, discount_idr: 10000, tax_idr: 9000}
          - {order_id: 'O-2', status: 'refunded', gross_idr: 250000, discount_idr: 0,     tax_idr: 25000}
    expect:
      rows:
        - {order_id: 'O-1', net_revenue_idr: 81000}
        - {order_id: 'O-2', net_revenue_idr: 0}
```

### Kebiasaan 3. Slim CI: periksa hanya bagian yang berubah

Anda mengubah 2 dari 400 model lalu membuka pull request. Membangun semua 400 untuk memeriksanya lambat dan mahal. **Slim CI** membangun model yang berubah **dan semua yang membaca darinya**, karena itu juga bisa rusak. Untuk yang lainnya, ia melihat tabel yang sudah ada di produksi (`--defer`).

```bash
# Dijalankan di dalam pemeriksaan PR GitHub Actions: hanya membangun & menguji model yang diubah + turunannya!
dbt build \
  --select state:modified+ \
  --defer \
  --state ./prod-manifest-artifacts \
  --target ci_pr_${GITHUB_PR_NUMBER}
```

Tanda `+` setelah `modified` berarti "dan semua turunannya". Folder itu berisi `manifest.json` dari run produksi terakhir: dari situlah dbt tahu apa yang berubah.

:::drill python Apa yang harus dibangun ulang?
Lakukan apa yang dilakukan `state:modified+`. Tulis `to_build(children, changed)`. `children` menyebutkan model mana yang membaca dari sebuah model, misalnya `{"stg_orders": ["fct_orders"]}`. `changed` adalah daftar model yang berubah. Kembalikan daftar **terurut** berisi model yang berubah dan semua yang ada di bawahnya, masing-masing satu kali saja.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("to_build") ## Definisikan to_build(children, changed).
to_build({"stg": ["fct"], "fct": ["mart"]}, ["fct"]) == ["fct", "mart"] ## Model di atasnya (stg) tidak dibangun ulang.
to_build({"stg": ["fct"], "fct": ["mart"]}, ["stg"]) == ["fct", "mart", "stg"] ## Turunan dari turunan juga.
to_build({"a": ["c"], "b": ["c"]}, ["a", "b"]) == ["a", "b", "c"] ## Dua jalan menuju c, tetapi dibangun sekali.
to_build({}, ["mart"]) == ["mart"] ## Tidak ada yang membaca darinya.
to_build({"stg": ["fct"]}, []) == [] ## Tidak ada yang berubah, tidak ada pekerjaan.
@hint
Simpan set `done` dan daftar `todo`. Ambil satu model dari `todo`; kalau belum ada di `done`, tambahkan dan taruh turunannya (`children.get(model, [])`) di `todo`.
@solution
def to_build(children, changed):
    done, todo = set(), list(changed)
    while todo:
        model = todo.pop()
        if model not in done:
            done.add(model)
            todo.extend(children.get(model, []))
    return sorted(done)
:::

> 🛠 **Coba sendiri (20 menit, project dbt Lab 2.3 Anda).** Setelah `dbt build` lulus, tambahkan `models/marts/unit_tests.yml` berisi unit test untuk `fct_daily_revenue`: beri `ref('stg_orders')` satu baris (sebuah `order_date` dan `_loaded_at`) dan `ref('fct_order_items')` empat baris pada tanggal itu: dua baris `delivered` dari satu pesanan (50.000 dan 20.000), satu pesanan `cancelled` (90.000), dan satu pesanan `refunded` (40.000). Harapkan satu baris dengan `orders: 1` dan `revenue_idr: 70000`. Jalankan `dbt test --select test_type:unit --profiles-dir .` dari folder `labs/mod-2-3/kopiku_dbt` (dengan `KOPIKU_DB` sudah di-export). Lalu hapus `'refunded'` dari filter model dan jalankan lagi. Kembalikan filternya sesudahnya.
>
> **Seharusnya Anda melihat:** pertama sebuah parsing error, karena modelnya incremental: dbt ingin tahu cabang mana yang diuji, jadi tambahkan `overrides: {macros: {is_incremental: false}}` ke test-nya. Lalu `PASS`. Dengan filter yang rusak, test gagal dan dbt mencetak selisihnya, `orders 1→2` dan `revenue_idr 70000→110000`, tanpa membaca satu baris pun dari data asli Anda. Diukur dengan dbt-core 1.12.7 dan dbt-duckdb 1.11.1.

:::ask Sebuah pull request mengubah `stg_orders`. Mengapa CI juga harus membangun `fct_orders`, yang tidak diedit siapa pun?
@options
* ia membaca dari model yang berubah, jadi bisa rusak
dbt selalu membangun semua model yang ada di proyek
tabel fakta harus dibangun ulang pada setiap harinya
@why
Kolom yang berganti nama di `stg_orders` merusak model yang membacanya. Itulah arti tanda `+` di `state:modified+`. Model di atas atau di sampingnya tidak disentuh dan diambil dari produksi.
:::

## @lab Lab: membangun proyek dbt teruji dengan dua siklus eksekusi
Anda dibekali database DuckDB berisi tabel-tabel mentah KopiKu (append-only, tidak rapi, dengan duplikasi data) dan proyek dbt dengan konfigurasi sumber yang sudah disiapkan serta kerangka model awal. Tugas Anda adalah melengkapi lapisan staging, data marts, model inkremental, rangkaian tes data, dan dbt snapshot. Unit test lab akan menjalankan perintah `dbt build`, lalu mensimulasikan **muatan data kedua (second load)** yang membawa pesanan baru, pembatalan pesanan masa lalu, dan mutasi pelanggan, kemudian menjalankan build kembali untuk memverifikasi bahwa tabel inkremental Anda menghasilkan angka yang identik dengan kalkulasi ulang penuh.

### @steps
> **Sudah menyelesaikan Jeda Praktik 1–5?** Model, tes, dan snapshot Anda sudah siap, langsung lompat ke Langkah 6 untuk mensimulasikan pemuatan data kedua dan menjalankan rangkaian pengujian otomatis.

1. Di terminal, masuk ke folder kursus dan aktifkan venv Anda (`cd ~/projects/DECourse`, lalu `source venv/bin/activate`; prompt diawali `(venv)`). Pasang dependensi yang diperlukan dan muat dataset mentah awal:

```bash
python -m pip install -r labs/mod-2-3/requirements.txt
python3 labs/shared/shopgen.py --out data
export KOPIKU_DB=$PWD/kopiku.duckdb
python3 labs/mod-2-3/load_raw.py data $KOPIKU_DB
```

   `export` hanya berlaku di jendela terminal ini. **Di setiap terminal baru**, kembali ke folder kursus, aktifkan venv, dan jalankan lagi baris `export` itu sebelum perintah `dbt` apa pun. Tanpanya dbt tidak langsung mengeluh: ia diam-diam membuat `kopiku.duckdb` kosong di dalam `kopiku_dbt/`, dan begitu sebuah model membaca data mentah, ia gagal dengan `Catalog Error: Table with name "raw.orders" does not exist because schema "raw" does not exist.`
2. Eksplorasi tabel-tabel mentah dengan DuckDB dari Python (`pip install duckdb` memasang library Python, bukan perintah `duckdb`, jadi mengetik `duckdb` di terminal menghasilkan `command not found`). Dari folder kursus:

```bash
python3 -c "import duckdb; duckdb.connect('kopiku.duckdb').sql('select count(*), count(distinct order_id) from raw.orders').show()"
```

   Dengan data bawaan Anda melihat `3634` baris tetapi hanya `3599` order yang berbeda. Lanjutkan eksplorasi dengan cara yang sama, atau di file dalam folder `~/practice/`. Temukan anomali yang ada: baris duplikat, dua format timestamp berbeda, nominal berawalan `Rp`, dan status dengan huruf besar-kecil tidak seragam.
3. Buka folder kerja `labs/mod-2-3/kopiku_dbt/`. Setiap kerangka file model telah dilengkapi komentar spesifikasi teknis. Bangun **lapisan staging terlebih dahulu** (`stg_customers`, `stg_products`, `stg_orders`, `stg_order_items`) dan uji secara bertahap:

```bash
cd labs/mod-2-3/kopiku_dbt
dbt run --select staging --profiles-dir .
```

4. Bangun lapisan data marts: `dim_customers`, `fct_order_items` (grain: satu baris per item pesanan), lalu `fct_daily_revenue` sebagai **model inkremental**. Baca ulang materi watermark sebelum menulis filter kondisionalnya.
5. Tambahkan deklarasi pengujian pada kedua file `schema.yml` (komentar TODO merincikan daftar tes yang dibutuhkan), satu singular test di folder `tests/`, dan file snapshot di folder `snapshots/`. Jalankan pengujian menyeluruh:

```bash
dbt build --profiles-dir .
```

   Pastikan seluruh tes berstatus PASS dengan tepat satu peringatan WARN untuk pelanggan yatim.
6. Simulasikan pemuatan berikutnya. Pertama, lihat angka yang Anda punya sekarang, masih di dalam `labs/mod-2-3/kopiku_dbt/`:

```bash
python3 -c "import duckdb, os; duckdb.connect(os.environ['KOPIKU_DB']).sql(\"select order_date, orders, revenue_idr from fct_daily_revenue where order_date in ('2026-01-25', '2026-01-31') order by 1\").show()"
```

   Seharusnya Anda melihat satu baris: 25 Januari dengan `106` pesanan dan `39370000`. Sekarang muat batch kedua, jalankan build lagi, lalu jalankan query yang sama sekali lagi:

```bash
python3 ../load_raw.py ../../../data $KOPIKU_DB --next
dbt build --profiles-dir .
```

   Tanggal 25 sekarang harus menunjukkan `86` pesanan dan `32585000` (refund dan pembatalan yang terlambat sudah masuk), dan 31 Januari muncul dengan `50` pesanan dan `6225000`. Jika tanggal 25 masih 106, watermark Anda melewatkan perubahan yang terlambat. Terakhir, buktikan dengan membangun ulang dari nol, lalu jalankan query itu untuk ketiga kalinya:

```bash
dbt run --select fct_daily_revenue --full-refresh --profiles-dir .
```

   Angkanya tidak boleh berubah: tabel inkremental Anda sama dengan perhitungan ulang penuh.

7. Kembali ke folder kursus lalu jalankan rangkaian pengujian otomatis pytest yang akan menguji seluruh skenario di atas di dalam database isolasi sementara yang bersih:

```bash
cd ../../..
pytest labs/mod-2-3 -v
```

> 💡 **Jeda Praktik 6 (Verifikasi Dua Siklus & Uji Rekonsiliasi):**
> 1. Jalankan pengujian menyeluruh di terminal (dari folder kursus):
>    `pytest labs/mod-2-3 -v`
> 2. Pytest akan mengeksekusi build awal, memuat batch kedua (`load_raw.py --next`), menjalankan build kedua, dan memvalidasi rekonsiliasi angka revenue serta riwayat snapshot.
> 3. **Indikator Sukses:** Seluruh 13 pengujian pytest berstatus `PASSED` (`TestFirstBuild` dan `TestSecondLoad` 100% lulus).

8. Eksplorasi mandiri: dari folder `labs/mod-2-3/kopiku_dbt` (atau dengan menambahkan `--project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`), simpan file `target/manifest.json` ke folder terpisah, modifikasi satu model staging, dan jalankan perintah `dbt ls --select state:modified+ --state <folder> --profiles-dir .` untuk melihat cara kerja seleksi Slim CI. Kemudian, coba sengaja rusak logika inkremental (filter pada `order_date` alih-alih `_loaded_at`), kembali ke folder kursus, jalankan `pytest labs/mod-2-3 -v` kembali, dan amati unit test mana yang berhasil menangkap anomali tersebut.

### @files
- labs/mod-2-3/kopiku_dbt/dbt_project.yml :: Konfigurasi proyek dbt (disediakan) :: config
- labs/mod-2-3/kopiku_dbt/models/sources.yml :: Deklarasi tabel sumber mentah (disediakan) :: config
- labs/mod-2-3/kopiku_dbt/models/staging/stg_orders.sql :: Kerangka model staging orders (lengkapi pembersihan data) :: starter
- labs/mod-2-3/kopiku_dbt/models/staging/stg_customers.sql :: Kerangka model staging customers (lengkapi) :: starter
- labs/mod-2-3/kopiku_dbt/models/staging/stg_order_items.sql :: Kerangka model staging order items (lengkapi) :: starter
- labs/mod-2-3/kopiku_dbt/models/staging/stg_products.sql :: Kerangka model staging products (lengkapi) :: starter
- labs/mod-2-3/kopiku_dbt/models/marts/dim_customers.sql :: Kerangka model dimensi pelanggan dengan 'Unknown' untuk kota NULL :: starter
- labs/mod-2-3/kopiku_dbt/models/marts/fct_order_items.sql :: Kerangka model mart order items: satu baris per item pesanan :: starter
- labs/mod-2-3/kopiku_dbt/models/marts/fct_daily_revenue.sql :: Kerangka model inkremental harian (bagian inti logika) :: starter
- labs/mod-2-3/kopiku_dbt/models/staging/schema.yml :: File konfigurasi pengujian generic untuk staging :: starter
- labs/mod-2-3/kopiku_dbt/models/marts/schema.yml :: File konfigurasi pengujian generic untuk marts :: starter
- labs/mod-2-3/load_raw.py :: Script pembuat data mentah dan simulator muatan batch kedua :: data
- labs/mod-2-3/test_lab.py :: Pengujian komprehensif pytest: build awal, batch kedua, perbandingan nilai :: test
- labs/mod-2-3/reference/kopiku_dbt/models/marts/fct_daily_revenue.sql :: Solusi referensi model inkremental (coba kerjakan sendiri dulu!) :: reference
- labs/mod-2-3/reference/kopiku_dbt/models/staging/stg_orders.sql :: Solusi referensi staging orders :: reference
- labs/mod-2-3/reference/kopiku_dbt/snapshots/customers_snapshot.sql :: Solusi referensi snapshot SCD Tipe 2 :: reference

### @deliverables
- Seluruh 13 pengujian pytest di `test_lab.py` berhasil lolos (PASS), termasuk pengujian rekonsiliasi yang membandingkan tabel inkremental dengan kalkulasi ulang penuh setelah muatan data kedua
- Perintah `dbt build` menunjukkan seluruh tes berhasil lolos dengan tepat satu peringatan WARN (pelanggan yatim)
- Anda mampu menjelaskan mengapa filter inkremental wajib menggunakan kolom `_loaded_at` dan mengapa pemanggilan `ref()` harus berada di luar blok `is_incremental()`

### @verify
```bash
pytest labs/mod-2-3 -v        # Berlangsung sekitar 30 detik: mengeksekusi dua siklus build dbt
python3 scripts/prove.py mod-2-3
```

Jalankan pengujian terhadap solusi referensi pembanding: `LAB_DIR=reference pytest labs/mod-2-3 -v`.

## @chaos Angka pendapatan yang tidak pernah terkoreksi
### @scenario
Tabel pendapatan harian KopiKu dibangun menggunakan model inkremental: "setiap malam, proses dan tambahkan tanggal transaksi yang lebih baru dari tanggal transaksi terbaru yang sudah ada di tabel". Dashboard berjalan lancar, seluruh tes generic bernilai PASS, dan tidak ada engineer yang menyentuh model tersebut selama berbulan-bulan.

Saat proses tutup buku akhir bulan, tim keuangan mencocokkan laporan dengan payment gateway dan menemukan bahwa pendapatan di dashboard untuk tanggal 25 Januari 20,8% lebih tinggi daripada mutasi rekening asli: tercatat 106 transaksi senilai Rp 39,4 juta, padahal data bank mencatat 86 transaksi senilai Rp 32,6 juta. Setelah ditelusuri, pada tanggal 26 Januari terdapat 20 pesanan dari tanggal 25 yang dibatalkan dan direfund. Setiap transaksi refund yang pernah diterbitkan memiliki efek serupa: angka omset harian membeku permanen pada nilai saat hari itu pertama kali dimuat.

### @cause
Kolom watermark yang digunakan adalah waktu bisnis transaksi (`order_date`). Perubahan status atau pembatalan transaksi masa lalu membawa nilai `order_date` lama, sehingga jatuh di luar syarat "lebih baru dari tanggal terakhir", dan model tidak pernah menghitung ulang tanggal tersebut. Tabel mentah sebenarnya mencatat transaksi refund dengan benar sebagai baris baru dengan waktu ingestion yang lebih baru; logika model inkremental-lah yang tidak pernah menanyakan "data apa saja yang berubah sejak proses terakhir?".

Model tersebut lolos seluruh pengujian dbt karena pengujian yang dipasang hanya menguji struktur (tanggal unik, nilai tidak null), bukan menguji apakah angka tersebut sama dengan hasil rekonsiliasi data mentah.

### @fix
1. Ubah kolom watermark menjadi **waktu ingestion** (`_loaded_at`), dan hitung ulang **setiap tanggal yang tersentuh oleh baris data yang dimuat sejak run terakhir**, menggunakan strategi `delete+insert` pada kunci tanggal sehingga data baru menggantikan data lama.
2. Perbaiki histori data: jalankan `dbt run --select fct_daily_revenue --full-refresh` untuk merekonstruksi seluruh tanggal dari data mentah yang sudah bersih; informasikan ke tim keuangan bahwa data telah direvisi secara resmi.
3. Tambahkan **tes rekonsiliasi otomatis** yang membandingkan output tabel inkremental dengan hasil kalkulasi ulang data mentah (atau sampel tanggal) dan jalankan pada setiap proses build pipeline.
4. Jadwalkan eksekusi full refresh berkala sebagai jaring pengaman otomatis, dan pasang alert pemantauan jika terjadi perubahan nilai signifikan pada periode buku yang sudah ditutup.
5. Dokumentasikan logika inkremental model beserta asumsinya terhadap keterlambatan data secara transparan.

### @pattern
Sebuah model inkremental hanya dapat dinyatakan benar jika mampu menangani data yang mengalami perubahan setelah pertama kali tiba. Pilihlah watermark berdasarkan waktu data *tiba* di sistem, dan selalu buktikan kebenaran kalkulasinya terhadap hasil rebuild penuh.

## @quiz
### Di dalam proyek dbt, apa fungsi utama dari pemanggilan `{{ ref('stg_orders') }}`?
- [ ] Menyalin data model tersebut langsung ke file saat ini agar query dapat berjalan tanpa operasi join
- [x] Menentukan nama tabel sesuai lingkungan aktif dan mencatat dependensinya di grafik DAG
- [ ] Memuat ulang data sumber dari sistem aplikasi operasional setiap kali query dieksekusi
- [ ] Menandai model tersebut sebagai model privat sehingga tidak dapat dibaca oleh model lain di proyek

> Fungsi `ref()` memastikan dbt membangun model yang dirujuk terlebih dahulu dan mengganti nama skema/tabel yang sesuai dengan lingkungan aktif (developer lokal, CI, atau produksi).

### Pernyataan manakah yang paling tepat mengenai perintah `dbt build`?
- [ ] Hanya membuat model tabel di database dan membiarkan pengguna menjalankan pengujian secara terpisah
- [ ] Memuat data mentah dari sistem sumber ke dalam data warehouse sebelum melakukan transformasi
- [x] Menjalankan model, tes, dan snapshot sesuai urutan DAG, serta melewati node hilir dari yang gagal
- [ ] Menghapus dan membuat ulang seluruh database warehouse agar setiap eksekusi dimulai dari kondisi kosong

> Perintah `build` menyatukan run, test, snapshot, dan seed dalam urutan grafik DAG. Jika sebuah model atau tesnya gagal, model-model di hilirnya otomatis di-skip agar data rusak tidak mencemari lapisan marts.

### Mengapa pengujian `relationships` antara tabel pesanan dan tabel pelanggan di lab dikonfigurasi dengan `severity: warn`?
- [ ] Tingkat peringatan berjalan lebih cepat daripada tingkat error sehingga menghemat waktu build proyek
- [ ] Pengujian tersebut akan otomatis menghapus baris yatim dari tabel fakta agar data tetap konsisten
- [x] Pelanggan yatim dipantau dan dilaporkan secara terbuka, tetapi tidak boleh menghentikan seluruh pipeline
- [ ] Pengujian relationships tidak memiliki kapabilitas melempar error sehingga hanya bisa menghasilkan warning

> Tingkat keparahan (severity) adalah keputusan desain arsitektur. Level error menghentikan pipeline untuk anomali data fatal; level warning memantau anomali yang dapat ditoleransi tanpa memblokir operasional bisnis.

### Sebuah model inkremental memfilter "tanggal transaksi yang lebih baru dari tanggal transaksi terbesar di tabel". Di mana letak kelemahan fatalnya?
- [ ] Query berjalan terlalu lambat karena harus memindai seluruh tabel untuk mencari nilai tanggal terbesar
- [ ] Tidak dapat bekerja dengan strategi delete+insert yang mewajibkan keunikan primary key di seluruh baris
- [x] Perubahan status transaksi lama datang terlambat dan tak pernah diproses ulang, sehingga data usang
- [ ] Model akan membuat tabel baru pada setiap eksekusi sehingga memutus referensi dari model-model lain

> Watermark berbasis waktu bisnis mengabaikan data yang diperbarui terlambat. Gunakan waktu ingestion untuk mendeteksi data baru dan hitung ulang seluruh tanggal bisnis yang terdampak.

### Mengapa dbt memunculkan error "unable to infer all dependencies" jika pemanggilan `ref()` diletakkan di dalam blok `{% if is_incremental() %}`?
- [ ] Fungsi `is_incremental()` hanya tersedia di dbt Cloud dan tidak didukung oleh dbt Core CLI
- [ ] Sintaks Jinja melarang kata kunci SQL berada di dalam blok kondisional pada file model
- [x] dbt membaca semua ref saat menyusun grafik DAG, sebelum tahu apakah proses berjalan inkremental
- [ ] Model yang dirujuk tidak dimaterialisasikan sebagai tabel fisik sehingga tidak dapat digunakan di model inkremental

> Seluruh pemanggilan ref dikumpulkan pada fase parsing awal grafik DAG. Deklarasikan ref di luar blok kondisional (misalnya di dalam blok CTE teratas) atau gunakan komentar petunjuk depends_on.

### Apa yang dilakukan oleh dbt snapshot dengan konfigurasi `strategy='check'` pada setiap kali dijalankan?
- [ ] Menghapus isi tabel dan membangunnya ulang dari awal sehingga hanya versi terkini yang tersimpan
- [x] Membandingkan kolom terpilih dengan baris tersimpan dan menambah versi baru jika nilainya berubah
- [ ] Memeriksa apakah tabel sumber memiliki baris duplikat dan menghentikan proses jika duplikasi ditemukan
- [ ] Menyalin seluruh tabel sumber ke skema baru dengan menyematkan timestamp pada penamaan tabel

> Strategi check menutup versi lama (mengisi `dbt_valid_to`) dan menyisipkan baris versi baru (`dbt_valid_from`) setiap kali nilai kolom yang dipantau berubah, menghasilkan tabel SCD Tipe 2.

### Manfaat apa yang dicapai oleh perintah `dbt build --select state:modified+ --defer --state prod-state` pada lingkungan CI?
- [ ] Membangun seluruh model di proyek lalu membandingkan hasilnya dengan tabel di database produksi
- [ ] Membangun model yang dimodifikasi di produksi untuk mengujinya terhadap data baru yang masuk
- [x] Membangun hanya model yang berubah beserta hilirnya, dengan model hulu dibaca dari produksi
- [ ] Melewati seluruh pengujian data agar eksekusi pull request dapat selesai secepat mungkin

> Argumen `state:modified+` menyeleksi model yang berubah beserta seluruh dependensi hilirnya. Argumen `--defer` memungkinkan model tersebut membaca tabel hulu yang tidak berubah langsung dari kondisi produksi, menghemat waktu dan biaya.

### Seluruh pengujian struktur pada model inkremental bernilai PASS, namun angka laporan keuangan terbukti salah. Pengujian apa yang paling efektif ditambahkan?
- [ ] Pengujian not_null pada setiap kolom tabel agar nilai yang hilang dapat terdeteksi sejak awal build
- [ ] Pengujian bahwa jumlah baris tabel hari ini selalu lebih banyak daripada jumlah baris kemarin
- [x] Tes rekonsiliasi yang membandingkan tabel inkremental dengan hitung ulang penuh dari data mentah
- [ ] Pengujian keunikan pada kolom tanggal untuk membuktikan bahwa model tidak memuat baris duplikat

> Pengujian struktur tidak dapat mendeteksi pembaruan data yang hilang atau usang. Membandingkan output secara langsung dengan hasil kalkulasi ulang dari data mentah menangkap kekeliruan logika inkremental secara presisi.

## @resources
- [dbt documentation](https://docs.getdbt.com/)
- [dbt: incremental models](https://docs.getdbt.com/docs/build/incremental-models)
- [dbt: data tests](https://docs.getdbt.com/docs/build/data-tests)
- [dbt: snapshots](https://docs.getdbt.com/docs/build/snapshots)
- [dbt-duckdb adapter](https://github.com/duckdb/dbt-duckdb)
