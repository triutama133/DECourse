---
title: SQL Lanjut: Window Function, Rekursi, dan Execution Plan
duration: 3 minggu
summary: Selesaikan masalah analitik nyata dengan window function (total berjalan, top-N, gaps and islands, sesi), query rekursif, dan belajar membaca execution plan serta merancang index agar query cepat pada 500.000 baris, bukan hanya pada sepuluh.
why: Tutorial menguji SELECT dan WHERE pada beberapa baris. Di produksi, query yang instan saat development memindai 100 juta baris karena tidak ada yang melihat plan-nya, dan logikanya butuh window function yang tidak pernah diajarkan.
---

## @outcomes
- Memilih antara ROW_NUMBER, RANK, dan DENSE_RANK, serta menjelaskan apa itu window frame dan mengapa frame bawaannya mengejutkan orang
- Menulis total berjalan, rata-rata bergerak, top-N per kelompok, record terbaru per kunci, dan perbandingan dengan baris sebelumnya memakai window function
- Menyelesaikan masalah gaps-and-islands dan sessionization dengan pola row-number dan jumlah kumulatif
- Menulis CTE rekursif untuk hierarki dan tahu bagaimana ia berhenti
- Membaca plan EXPLAIN ANALYZE PostgreSQL, menemukan langkah yang lambat, dan merancang index sesedikit mungkin yang memperbaikinya
- Menerjemahkan query antara SQLite, PostgreSQL, DuckDB, dan warehouse cloud, serta mengenali perbedaan dialek yang diam-diam mengubah jawaban
- Menjelaskan apa yang salah ketika dua orang mengubah baris yang sama, dan mencegahnya dengan transaksi, lock, dan isolation level yang tepat
- Mendengar pola mana dari tujuh pola yang tersembunyi dalam pertanyaan wawancara, dan menyebutkan grain, nilai seri, serta hari yang kosong sebelum mengetik
- Mendiagnosis query lambat dari rencananya (loops, tebakan salah, pembacaan sia-sia), dan membuktikan dengan pengukuran bahwa obat Anda bekerja

## @prereq
Modul 0.3 (join, GROUP BY, NULL, CTE). Anda dapat membuat prototipe Bagian A di SQL Sandbox browser; untuk menyelesaikan modul dan menghasilkan kode bukti penyelesaian, simpan kesepuluh query Bagian A di `labs/mod-1-3/answers.sql` (diperiksa dengan SQLite bawaan Python), selesaikan Bagian B di PostgreSQL (salinan tertanam dipasang oleh `pip`, jadi Docker opsional), lalu jalankan `python3 scripts/prove.py mod-1-3`.

## @part Window function dan rekursi

## @lesson Window function: menghitung lintas baris tanpa meleburnya
`GROUP BY` meleburkan banyak baris menjadi satu. **Window function** menghitung nilai atas sekumpulan baris yang berkaitan dan **mempertahankan setiap baris**. Sintaksnya `function(...) OVER (PARTITION BY ... ORDER BY ... frame)`:

- `PARTITION BY` membagi baris menjadi kelompok independen (seperti GROUP BY, tetapi barisnya tetap ada). Hilangkan dan seluruh hasil menjadi satu partisi.
- `ORDER BY` menentukan urutan *di dalam* tiap partisi. Banyak fungsi membutuhkannya.
- **Frame** opsional menyatakan baris-baris di sekitar baris saat ini yang terlihat oleh fungsi.

Contoh pada KopiKu: porsi tiap pesanan terhadap total pelanggannya, sesuatu yang tidak bisa dilakukan GROUP BY sendirian karena kita ingin satu baris keluaran per pesanan:

```sql
WITH t AS (
  SELECT order_id, SUM(qty * unit_price_idr) AS order_total
  FROM order_items GROUP BY order_id
)
SELECT o.order_id,
       ROUND(100.0 * t.order_total / SUM(t.order_total) OVER (PARTITION BY o.customer_id), 1) AS pct_of_customer
FROM orders o JOIN t ON t.order_id = o.order_id;
```

**Fungsi peringkat** memberi nomor pada baris dalam partisi. Perbedaannya hanya pada cara mereka memperlakukan **nilai kembar (tie)**. Pada pesanan bertotal 85.000 (tiga pesanan), 90.000 (dua), dan 95.000 (dua), diurutkan menurut total:

| order_total | ROW_NUMBER | RANK | DENSE_RANK |
|---|---|---|---|
| 85.000 | 1 | 1 | 1 |
| 85.000 | 2 | 1 | 1 |
| 85.000 | 3 | 1 | 1 |
| 90.000 | 4 | 4 | 2 |
| 90.000 | 5 | 4 | 2 |
| 95.000 | 6 | 6 | 3 |
| 95.000 | 7 | 6 | 3 |

- `ROW_NUMBER()` memberi setiap baris nomor unik, memutus seri secara acak kecuali `ORDER BY` Anda unik. Tambahkan pemutus seri (`ORDER BY order_total, order_id`) agar hasilnya deterministik.
- `RANK()` memberi peringkat sama pada baris kembar lalu **melompat** (1, 1, 1, 4).
- `DENSE_RANK()` memberi peringkat sama pada baris kembar tanpa melompat (1, 1, 1, 2).
- `NTILE(4)` membagi baris terurut menjadi 4 keranjang berukuran hampir sama (kuartil); bila baris tidak habis dibagi, keranjang awal mendapat satu baris ekstra.

Pilih sesuai pertanyaan: "3 *pesanan* teratas" adalah ROW_NUMBER; "pesanan dengan tiga *total berbeda* tertinggi" adalah DENSE_RANK.

### Lihat sendiri: GROUP BY menggabungkan, window menyimpan setiap baris

:::talk Pertahankan barisnya, atau lebur?
@teacher KopiKu punya 18 pesanan. Sang pendiri ingin daftar setiap pesanan, dengan total belanja pelanggan dicetak di sebelah tiap pesanan, supaya ia bisa melihat pesanan mana yang porsinya besar dalam belanja pelanggan itu.
@ask Alat mana yang memberi satu baris per pesanan, dengan total pelanggan di sebelahnya?
@choice `GROUP BY customer_id` dengan `SUM(amount)` | `GROUP BY` meleburkan: Anda mendapat satu baris per pelanggan, dan pesanan satu per satu hilang. Coba lagi.
@choice * `SUM(amount) OVER (PARTITION BY customer_id)` | Betul. Window function menghitung lintas sekelompok baris tetapi mempertahankan setiap baris, jadi setiap pesanan tetap ada dengan total pelanggan di sampingnya.
@choice Query kedua yang angkanya Anda tempel ke query pertama dengan tangan | Mungkin berhasil sekali, tetapi rusak begitu datanya berubah. Database bisa mengerjakan keduanya dalam satu langkah. Coba lagi.
@teacher Ingat perbedaannya dalam satu kalimat: `GROUP BY` **meleburkan** baris menjadi satu per kelompok, window function **mempertahankan** setiap baris dan menambahkan perhitungan di sampingnya.
:::

:::sqlsteps Satu baris per pelanggan, atau satu baris per pesanan?
@data kopiku
@stage 1. Pesanan: 18 baris, satu per pesanan
SELECT order_id, customer_id FROM orders ORDER BY customer_id, order_id
@say
Beberapa pelanggan punya lebih dari satu pesanan.
@stage 2. GROUP BY menggabungkannya: satu baris per pelanggan
SELECT customer_id, COUNT(*) AS orders_of_customer FROM orders GROUP BY customer_id ORDER BY customer_id
@say
Pesanan individual hilang. Anda tidak bisa lagi melihat pesanan *yang mana*.
@stage 3. Window function menyimpan setiap pesanan dan menambahkan angka yang sama pada setiap barisnya
SELECT order_id, customer_id, COUNT(*) OVER (PARTITION BY customer_id) AS orders_of_customer FROM orders ORDER BY customer_id, order_id
@say
Semua 18 baris masih ada. `PARTITION BY customer_id` membuat kelompok kecil per pelanggan, dan setiap baris dalam kelompok itu mendapat hitungan kelompoknya.
:::

:::ask Tiga pesanan seri untuk total terendah, lalu datang total yang lebih besar. Berapa RANK() yang lebih besar itu (diurutkan dari terkecil)?
@options
2
* 4
3
@why
`RANK()` memberi peringkat sama pada yang seri lalu **melompat**: 1, 1, 1, lalu 4. `DENSE_RANK()` tidak melompat (1, 1, 1, 2), dan `ROW_NUMBER()` akan menomori baris 1, 2, 3, 4 dan memutus seri secara acak.
:::

:::drill sql Peringkat dengan seri
Tampilkan `order_id` dan `shipping_fee_idr` setiap pesanan, dan peringkatnya menurut ongkos kirim, **ongkos tertinggi dulu**, sebagai `fee_rank`. Pesanan dengan ongkos sama harus berbagi peringkat yang sama (dan peringkat berikutnya melompat).
@data kopiku
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/over\s*\(/ ## Pakai window function: RANK() OVER (ORDER BY ...).
/rank\s*\(/ ## Pakai RANK(): yang seri berbagi peringkat dan berikutnya melompat.
@hint
`RANK() OVER (ORDER BY shipping_fee_idr DESC) AS fee_rank`
@solution
SELECT order_id, shipping_fee_idr, RANK() OVER (ORDER BY shipping_fee_idr DESC) AS fee_rank FROM orders;
:::

:::drill sql Nomori pesanan setiap pelanggan
Tampilkan `order_id`, `customer_id`, dan `nth_order`: 1 untuk pesanan pertama pelanggan, 2 untuk yang kedua, dan seterusnya (menurut `order_date`, lalu `order_id`). Penomoran dimulai ulang untuk setiap pelanggan.
@data kopiku
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/partition\s+by/ ## Mulai ulang penomoran untuk setiap pelanggan: PARTITION BY customer_id.
/row_number/ ## Pakai ROW_NUMBER().
@hint
`ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date, order_id) AS nth_order`
@solution
SELECT order_id, customer_id, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date, order_id) AS nth_order FROM orders;
:::

:::drill sql Simpan setiap baris, tambahkan hitungan
Tampilkan setiap pesanan (`order_id`, `customer_id`) dan, pada baris yang sama, berapa total pesanan pelanggannya, sebagai `customer_orders`. **Jangan** pakai GROUP BY: 18 baris harus tetap ada.
@data kopiku
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/over\s*\(/ ## Pakai window function: COUNT(*) OVER (PARTITION BY ...).
!/group\s+by/ ## Jangan pakai GROUP BY di sini (ia akan menggabungkan baris).
@hint
`COUNT(*) OVER (PARTITION BY customer_id) AS customer_orders`
@solution
SELECT order_id, customer_id, COUNT(*) OVER (PARTITION BY customer_id) AS customer_orders FROM orders;
:::

> 💡 **Jeda Praktik 1 (Peringkat Window & Pembagian Partisi):**
> Saatnya mencoba window function ranking dan agregasi tanpa GROUP BY:
> 1. Buka file `labs/mod-1-3/answers.sql` di Text Editor Anda (atau buka SQL Sandbox di web browser!).
> 2. Kerjakan 3 tantangan berikut di bawah penandanya:
>    - `w-4`: Hitung persentase pesanan terhadap total pesanan pelanggan (`SUM(order_total) OVER (PARTITION BY customer_id)` tanpa ORDER BY).
>    - `w-5`: Beri peringkat pesanan berdasarkan `order_total` terbesar tanpa ada angka lompat saat seri (`DENSE_RANK() OVER (ORDER BY order_total DESC)`).
>    - `w-7`: Bagi seluruh pesanan menjadi 4 kuartil seimbang (`NTILE(4) OVER (ORDER BY order_total, order_id)`).
> 3. Uji di terminal:
> `python3 labs/mod-1-3/check.py`
> Ketika w-4, w-5, dan w-7 berstatus PASS, lanjut ke Materi 2 untuk memahami frame dan running total!

## @lesson Frame, total berjalan, dan jebakan frame bawaan
Untuk agregat yang dipakai sebagai window function (`SUM`, `AVG`, `COUNT`, `MIN`, `MAX`), **frame** menyatakan baris mana yang disertakan. Bentuknya:

```sql
ROWS  BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW   -- dari baris pertama sampai baris ini
ROWS  BETWEEN 6 PRECEDING AND CURRENT ROW           -- baris ini dan 6 sebelumnya (7 baris)
RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW   -- menurut NILAI: menyertakan semua baris yang kembar dengan ini
```

`ROWS` menghitung baris fisik. `RANGE` bekerja pada *nilai* kolom ORDER BY dan memperlakukan nilai yang sama sebagai satu kesatuan (disebut peer). PostgreSQL juga punya `GROUPS`.

**Jebakannya:** ketika Anda menulis `ORDER BY` di dalam OVER dan **tanpa frame**, bawaannya adalah `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`. Dengan nilai kembar ini memberi total berjalan yang mengejutkan. Data sama, dua frame:

| order_id | order_total | frame bawaan | frame `ROWS` |
|---|---|---|---|
| 103 | 85.000 | 255.000 | 85.000 |
| 109 | 85.000 | 255.000 | 170.000 |
| 117 | 85.000 | 255.000 | 255.000 |
| 102 | 90.000 | 435.000 | 345.000 |
| 111 | 90.000 | 435.000 | 435.000 |

Dengan frame bawaan, tiga baris kembar semuanya menampilkan 255.000 karena masing-masing menyertakan semua peer-nya. Jika Anda ingin total berjalan sungguhan baris demi baris, **tulis frame secara eksplisit** (`ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`) dan pakai ORDER BY yang unik. Jebakan terkait: `LAST_VALUE(x) OVER (ORDER BY x)` dengan frame bawaan mengembalikan nilai baris *saat ini* (baris terakhir frame-nya), bukan nilai terakhir partisi; tambahkan `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING`.

**Rata-rata bergerak** 7 hari terakhir per toko: `AVG(revenue) OVER (PARTITION BY store ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)`. Perhatikan enam hari pertama dirata-ratakan atas baris yang lebih sedikit; putuskan apakah Anda menginginkannya atau `NULL` sampai jendela penuh ada. Perhatikan juga `ROWS` mengasumsikan satu baris per hari: bila ada hari yang hilang, "6 baris sebelumnya" bukan "6 hari sebelumnya". Buat **date spine** lengkap (CTE rekursif di bawah) lebih dulu, atau pakai `RANGE` dengan interval bila database Anda mendukungnya.

Agregat atas partisi **tanpa** ORDER BY memakai seluruh partisi (total pada setiap baris), yang dipakai contoh porsi-terhadap-total tadi.

### Lihat sendiri: total berjalan dan rata-rata bergerak

:::talk Dua pesanan dengan total yang sama
@teacher Tiga pesanan punya total 10, 10, dan 20, dan Anda menulis `SUM(total) OVER (ORDER BY total)` untuk mendapat total berjalan.
@ask Apa yang ditampilkan dua baris pertama sebagai total berjalan?
@choice 10 untuk yang pertama dan 20 untuk yang kedua | Itulah yang Anda harapkan baris demi baris, tetapi bukan yang dilakukan default pada nilai kembar. Coba lagi.
@choice * 20 untuk keduanya: baris dengan nilai sama adalah "peer", dan frame bawaan menghitung semua peer bersama | Betul. Frame bawaan adalah `RANGE`, yang menyertakan setiap baris yang kembar dengan baris saat ini. Untuk total baris-demi-baris yang sebenarnya, tulis `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`.
@choice 10 untuk keduanya, karena baris pertama berulang | Kembaran membuat kedua baris masuk ke frame satu sama lain, jadi keduanya melihat 20. Coba lagi.
@teacher Ketika total berjalan tampak salah hanya pada nilai kembar, curigai frame bawaan.
:::

Omset harian toko Jakarta selama dua minggu. Perhatikan dua kolom ditambahkan, masing-masing melihat sekumpulan baris yang berbeda:

:::sqlsteps Frame: baris mana yang dilihat setiap baris?
@data daily_sales
@stage 1. Hari-harinya, berurutan
SELECT day, revenue FROM daily_sales WHERE store = 'jakarta' ORDER BY day
@say
14 hari, satu baris per hari.
@stage 2. Total berjalan: baris ini dan setiap baris sebelumnya
SELECT day, revenue, SUM(revenue) OVER (ORDER BY day ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running FROM daily_sales WHERE store = 'jakarta' ORDER BY day
@say
`UNBOUNDED PRECEDING` berarti "dari baris yang paling pertama". Total hanya terus bertambah.
@stage 3. Rata-rata bergerak 3 hari: baris ini dan 2 baris sebelumnya
SELECT day, revenue, ROUND(AVG(revenue) OVER (ORDER BY day ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0) AS avg_3d FROM daily_sales WHERE store = 'jakarta' ORDER BY day
@say
Jendelanya bergeser. Dua hari pertama dirata-ratakan atas lebih sedikit baris, karena belum ada 2 baris sebelum mereka.
:::

:::ask Tiga pesanan seri di 85.000 dan diurutkan hanya berdasarkan total. Dengan frame BAWAAN (tanpa ROWS), berapa total berjalan yang ditampilkan yang pertama dari ketiganya?
@options
* 255.000
85.000
170.000
@why
Dengan `ORDER BY` dan tanpa frame, bawaannya `RANGE ...`, yang memperlakukan baris seri sebagai **peer**: setiap baris seri menyertakan semua peer-nya, jadi ketiganya menampilkan 85.000 x 3 = 255.000. Tulis `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` (dan ORDER BY yang unik) untuk total berjalan baris demi baris yang sebenarnya.
:::

:::drill sql Total berjalan
Untuk toko `'jakarta'`, tampilkan `day`, `revenue`, dan total berjalan omset sejauh ini sebagai `running`, berurutan menurut hari. Tulis frame secara eksplisit dengan `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`.
@data daily_sales
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/rows\s+between\s+unbounded\s+preceding\s+and\s+current\s+row/ ## Tulis frame secara eksplisit: ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW.
/where/ ## Hanya toko 'jakarta'.
@hint
`SUM(revenue) OVER (ORDER BY day ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running` dan `WHERE store = 'jakarta'`
@solution
SELECT day, revenue, SUM(revenue) OVER (ORDER BY day ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running FROM daily_sales WHERE store = 'jakarta';
:::

:::drill sql Rata-rata bergerak per toko
Untuk **setiap** toko, tampilkan `store`, `day`, dan rata-rata omset hari ini dan 2 hari sebelumnya, **di dalam toko itu**, sebagai `avg_3d`. Pakai `PARTITION BY store`.
@data daily_sales
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/partition\s+by\s+(?:\w+\.)?store/ ## Pisahkan tokonya: PARTITION BY store.
/rows\s+between\s+2\s+preceding/ ## Pakai ROWS BETWEEN 2 PRECEDING AND CURRENT ROW.
@hint
`AVG(revenue) OVER (PARTITION BY store ORDER BY day ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS avg_3d`
@solution
SELECT store, day, AVG(revenue) OVER (PARTITION BY store ORDER BY day ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS avg_3d FROM daily_sales;
:::

> 💡 **Jeda Praktik 2 (Frame & Moving Average):**
> Kuasai spesifikasi frame baris untuk akumulasi dan rata-rata berjalan:
> 1. Di `labs/mod-1-3/answers.sql` (atau SQL Sandbox), kerjakan 2 tantangan frame:
>    - `w-1`: Akumulasi total belanja pelanggan (running total) dari waktu ke waktu (`SUM(...) OVER (PARTITION BY customer_id ORDER BY order_date, order_id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`).
>    - `w-6`: Rata-rata bergerak 7 hari per toko (`AVG(revenue) OVER (PARTITION BY store ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)`).
> 2. Uji di terminal:
> `python3 labs/mod-1-3/check.py`
> Ketika w-1 dan w-6 PASS, lanjut ke Materi 3 untuk melihat data tetangga dengan LAG/LEAD!

## @lesson Melihat ke samping: LAG, LEAD, terbaru-per-kunci, dan top-N
`LAG(x, n)` mengembalikan nilai dari `n` baris sebelumnya dalam partisi, `LEAD(x, n)` dari `n` baris sesudahnya; keduanya mengembalikan NULL di tepi (atau nilai bawaan yang Anda berikan). Keduanya menjawab "dibanding baris sebelumnya":

```sql
SELECT customer_id, order_id,
       CAST(julianday(order_date)
            - julianday(LAG(order_date) OVER (PARTITION BY customer_id ORDER BY order_date, order_id))
            AS INTEGER) AS days_since_prev
FROM orders;
```

(`julianday` adalah SQLite; di PostgreSQL Anda mengurangkan tanggal langsung: `order_date - LAG(order_date) OVER (...)`.) `FIRST_VALUE` dan `LAST_VALUE` mengembalikan baris pertama atau terakhir dari frame.

**Pola record-terbaru-per-kunci** adalah trik window paling berguna dalam data engineering. Setiap kali tabel menyimpan beberapa versi entitas yang sama (banyak perubahan alamat per pelanggan, event berulang, baris CDC, *Change Data Capture*, dari log perubahan database), simpan satu:

```sql
WITH ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY effective_ts DESC) AS rn
  FROM customer_changes
)
SELECT * FROM ranked WHERE rn = 1;
```

Anda tidak bisa menaruh window function langsung di `WHERE`, karena window dihitung *setelah* WHERE, jadi hitung di CTE atau subquery dan filter di luarnya. Snowflake, BigQuery, dan DuckDB menyediakan `QUALIFY` sebagai jalan pintas (`... QUALIFY ROW_NUMBER() OVER (...) = 1`); PostgreSQL dan SQLite tidak, jadi ketahui bentuk portabelnya. Pola yang sama dengan `rn <= 3` menghasilkan **top-N per kelompok**, dan mengurutkan menurut stempel waktu update menjadikannya langkah **deduplikasi** standar di pipeline. Buat ORDER BY unik (tambah pemutus seri seperti id) atau baris yang bertahan akan acak.

### Lihat sendiri: LAG melihat baris sebelumnya

:::sqlsteps Bandingkan setiap hari dengan hari sebelumnya
@data daily_sales
@stage 1. Hari-harinya
SELECT day, revenue FROM daily_sales WHERE store = 'jakarta' ORDER BY day
@say
Satu omset per hari.
@stage 2. LAG membawa nilai baris sebelumnya ke baris ini
SELECT day, revenue, LAG(revenue) OVER (ORDER BY day) AS yesterday FROM daily_sales WHERE store = 'jakarta' ORDER BY day
@say
Hari pertama tidak punya baris sebelumnya, jadi `yesterday` adalah NULL.
@stage 3. Kurangkan: perubahan sejak kemarin
SELECT day, revenue, revenue - LAG(revenue) OVER (ORDER BY day) AS change FROM daily_sales WHERE store = 'jakarta' ORDER BY day
@say
Angka dikurangi NULL adalah NULL, jadi perubahan baris pertama juga NULL: perbandingan yang hilang, bukan nol.
:::

:::drill sql Perubahan sejak hari sebelumnya
Untuk toko `'jakarta'`, tampilkan `day`, `revenue`, dan perubahan sejak hari sebelumnya sebagai `change` (hari pertama tidak punya perubahan: NULL). Urutkan menurut hari.
@data daily_sales
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/lag\s*\(/ ## Pakai LAG(revenue) OVER (ORDER BY day).
@hint
`revenue - LAG(revenue) OVER (ORDER BY day) AS change`
@solution
SELECT day, revenue, revenue - LAG(revenue) OVER (ORDER BY day) AS change FROM daily_sales WHERE store = 'jakarta' ORDER BY day;
:::

:::ask Bisakah Anda menulis `WHERE ROW_NUMBER() OVER (PARTITION BY k ORDER BY t DESC) = 1` langsung?
@options
ya, itu cara standar untuk menyaring
* tidak: WHERE jalan dulu, pakai CTE
hanya di SQLite, engine lain menolaknya
@why
`WHERE` berjalan sebelum window function ada. Jadi pola portabelnya dua langkah: `WITH ranked AS (SELECT *, ROW_NUMBER() OVER (...) AS rn FROM t) SELECT * FROM ranked WHERE rn = 1`. Snowflake, BigQuery, dan DuckDB punya pintasan `QUALIFY`; PostgreSQL dan SQLite tidak.
:::

:::drill sql Yang termurah per roast
Tampilkan, untuk setiap `roast`, satu produk termurah: `roast` dan `name`. Pakai `ROW_NUMBER()` dalam CTE dan simpan peringkat 1 di luar.
@data kopiku
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/row_number\s*\(/ ## Pakai ROW_NUMBER() OVER (PARTITION BY roast ORDER BY price_idr).
/with\s/ ## Hitung nomornya dalam CTE (WITH ...), lalu saring di luar.
@hint
Hitung `ROW_NUMBER() OVER (PARTITION BY roast ORDER BY price_idr) AS rn` di dalam CTE atas `products`, lalu pilih `roast` dan `name` dari CTE tersebut dengan `WHERE rn = 1`.
@solution
WITH ranked AS (SELECT roast, name, ROW_NUMBER() OVER (PARTITION BY roast ORDER BY price_idr) AS rn FROM products) SELECT roast, name FROM ranked WHERE rn = 1;
:::

> 💡 **Jeda Praktik 3 (Melihat Baris Lain & Deduplikasi):**
> Ambil baris terbaru dan bandingkan jarak antar-event:
> 1. Di `labs/mod-1-3/answers.sql` (atau SQL Sandbox), kerjakan tantangan berikut:
>    - `w-2`: Ambil pesanan paling baru per pelanggan menggunakan `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date DESC, order_id DESC)` (memakai `order_id DESC` sebagai pemutus seri) lalu filter rank 1 di CTE.
>    - `w-3`: Hitung jeda hari sejak pesanan sebelumnya menggunakan `LAG(order_date)` dan selisih `julianday`.
> 2. Uji di terminal:
> `python3 labs/mod-1-3/check.py`
> Ketika w-2 dan w-3 PASS, Anda telah menguasai pola deduplikasi inti data engineering! Lanjut ke Materi 4 tentang gaps & islands.

## @lesson Gaps, islands, dan sesi
Dua masalah klasik menunjukkan bagaimana window function digabungkan.

**Gaps and islands**: temukan deretan nilai berurutan, seperti hari login berturut-turut. Triknya: untuk urutan terurut tanpa pengulangan, `tanggal - row_number` bernilai **konstan di dalam satu deretan** dan berubah saat ada celah.

```sql
WITH grouped AS (
  SELECT user_id, login_date,
         julianday(login_date) - ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY login_date) AS grp
  FROM logins
)
SELECT user_id, MIN(login_date) AS streak_start, MAX(login_date) AS streak_end, COUNT(*) AS days
FROM grouped GROUP BY user_id, grp;
```

Untuk user 1 (login 1, 2, 3 Maret, lalu 5, 6, 7, 8) ini menghasilkan dua pulau: 3 hari dan 4 hari. Jika tanggal bisa berulang, deduplikasi dulu, atau `ROW_NUMBER` akan merusak konstanta itu.

**Sessionization**: kelompokkan aliran klik menjadi sesi, di mana sesi baru dimulai setelah 30 menit tidak aktif. Tandai setiap baris yang *memulai* sesi, lalu ambil jumlah berjalan dari tanda-tanda itu:

```sql
WITH flagged AS (
  SELECT user_id, event_time,
         CASE WHEN LAG(event_time) OVER (PARTITION BY user_id ORDER BY event_time) IS NULL
                OR strftime('%s', event_time)
                   - strftime('%s', LAG(event_time) OVER (PARTITION BY user_id ORDER BY event_time)) > 1800
              THEN 1 ELSE 0 END AS is_new
  FROM user_clickstream
)
SELECT user_id, event_time,
       SUM(is_new) OVER (PARTITION BY user_id ORDER BY event_time ROWS UNBOUNDED PRECEDING) AS session_id
FROM flagged;
```

(`ROWS UNBOUNDED PRECEDING` adalah bentuk singkat dari `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`.) Bentuknya selalu sama: **tandai batasnya, lalu jumlahkan kumulatif tanda itu untuk mendapat id kelompok.** Ia muncul lagi dalam pemrosesan event (Modul 3.3) dan dalam slowly changing dimension (Modul 1.4).

### Lihat sendiri: tanggal dikurangi nomor baris

:::talk Apa yang dikatakan angka-angka ini?
@teacher Seorang pelanggan login pada tanggal 10, 11, 12, 14, dan 15. Beri nomor hari-hari itu 1, 2, 3, 4, 5, lalu kurangkan setiap nomor dari harinya: 10 - 1 = 9, 11 - 2 = 9, 12 - 3 = 9, 14 - 4 = 10, 15 - 5 = 10.
@ask Apa yang dikatakan hasil 9, 9, 9, 10, 10 kepada Anda?
@choice Tidak ada: itu hanya sisa dari pengurangan | Perhatikan baik-baik: angkanya tidak acak. Ia berubah tepat di tempat sesuatu berubah pada tanggalnya. Coba lagi.
@choice Pelanggan itu login sebanyak 9 kali | Hasilnya adalah label, bukan hitungan. Lihat di mana nilainya berubah. Coba lagi.
@choice * Hari dengan hasil yang sama berada dalam rangkaian yang sama, dan hasilnya berubah ketika ada hari yang terlewat | Betul! Di dalam satu rangkaian, hari dan nomor baris sama-sama naik satu, jadi selisihnya tetap. Hari yang terlewat membuat tanggal melompat tetapi nomor baris tidak, sehingga selisihnya berubah.
@teacher Konstanta itu adalah penanda "pulau". Kelompokkan berdasarkan penanda itu, dan Anda mendapat satu baris per rangkaian: hari pertamanya, hari terakhirnya, dan panjangnya.
:::

Untuk pengguna 1 (login 1, 2, 3 dan 5, 6, 7, 8 Maret) trik island mengubah setiap rangkaian menjadi sebuah konstanta:

:::sqlsteps Gaps and islands: tanggal dikurangi nomor baris
@data logins
@stage 1. Hari login pengguna 1
SELECT login_date FROM logins WHERE user_id = 1 ORDER BY login_date
@say
Tujuh hari, dengan celah pada 4 Maret.
@stage 2. Beri nomor baris 1, 2, 3...
SELECT login_date, ROW_NUMBER() OVER (ORDER BY login_date) AS rn FROM logins WHERE user_id = 1 ORDER BY login_date
@say
Nomor baris naik satu setiap baris.
@stage 3. Kurangkan nomor baris dari tanggal
SELECT login_date, ROW_NUMBER() OVER (ORDER BY login_date) AS rn, julianday(login_date) - ROW_NUMBER() OVER (ORDER BY login_date) AS grp FROM logins WHERE user_id = 1 ORDER BY login_date
@say
Dalam sebuah rangkaian, tanggal dan nomor baris sama-sama naik satu, sehingga selisihnya tetap **konstan**. Setelah celah, tanggal melompat 2 sementara nomor baris naik 1, sehingga konstanta berubah. Konstanta sama = island sama.
@stage 4. Kelompokkan menurut konstanta: satu baris per island
WITH g AS (SELECT login_date, julianday(login_date) - ROW_NUMBER() OVER (ORDER BY login_date) AS grp FROM logins WHERE user_id = 1) SELECT MIN(login_date) AS streak_start, MAX(login_date) AS streak_end, COUNT(*) AS days FROM g GROUP BY grp ORDER BY streak_start
@say
Dua island: 3 hari dan 4 hari.
:::

Ada cara kedua untuk mendapat kelompok yang sama, yang dipakai contoh clickstream: **tandai** baris tempat kelompok baru dimulai, lalu ambil **jumlah berjalan** dari penandanya.

:::ask Mengapa `date - row_number` sama untuk setiap hari dalam satu rangkaian?
@options
tanggal dan nomor baris adalah angka yang tidak berhubungan
database menyimpan setiap rangkaian secara internal
* keduanya naik satu per hari, jadi selisihnya tetap konstan
@why
Dalam sebuah rangkaian setiap baris tepat satu hari setelah baris sebelumnya, jadi tanggal dan nomor baris tumbuh selaras. Celah membuat tanggal melompat lebih dari nomor baris, dan selisihnya berubah: island baru dimulai. Jika tanggal bisa berulang, deduplikasi dulu.
:::

:::drill sql Hari mana yang memulai rangkaian?
Untuk setiap login, tampilkan `user_id`, `login_date`, dan `starts`: `1` ketika login ini **memulai rangkaian baru** (login pertama pengguna, atau lebih dari 1 hari setelah login sebelumnya), selain itu `0`. Pakai `LAG` dan `julianday`.
@data logins
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/lag\s*\(/ ## Pakai LAG(login_date) OVER (PARTITION BY user_id ORDER BY login_date) untuk melihat login sebelumnya.
/case/ ## Pakai CASE WHEN ... THEN 1 ELSE 0 END.
@hint
Pakai `LAG(login_date) OVER (PARTITION BY user_id ORDER BY login_date)` untuk hari sebelumnya. Di dalam `CASE`, kembalikan `1` jika tanggal sebelumnya `IS NULL` atau selisih `julianday()`-nya `> 1`, selain itu `0`.
@solution
SELECT user_id, login_date, CASE WHEN LAG(login_date) OVER (PARTITION BY user_id ORDER BY login_date) IS NULL OR julianday(login_date) - julianday(LAG(login_date) OVER (PARTITION BY user_id ORDER BY login_date)) > 1 THEN 1 ELSE 0 END AS starts FROM logins;
:::

:::drill sql Berapa rangkaian yang dimiliki setiap pengguna?
Tampilkan `user_id` dan jumlah rangkaian terpisah, sebagai `streaks`. Tandai awal rangkaian dalam CTE, lalu jumlahkan penanda per pengguna.
@data logins
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/with\s/ ## Tandai awal dalam CTE (WITH ...), lalu jumlahkan penandanya.
/sum\s*\(/ ## SUM penanda per pengguna.
@hint
`WITH flagged AS (SELECT user_id, CASE WHEN ... THEN 1 ELSE 0 END AS starts FROM logins) SELECT user_id, SUM(starts) AS streaks FROM flagged GROUP BY user_id;`
@solution
WITH flagged AS (SELECT user_id, CASE WHEN LAG(login_date) OVER (PARTITION BY user_id ORDER BY login_date) IS NULL OR julianday(login_date) - julianday(LAG(login_date) OVER (PARTITION BY user_id ORDER BY login_date)) > 1 THEN 1 ELSE 0 END AS starts FROM logins) SELECT user_id, SUM(starts) AS streaks FROM flagged GROUP BY user_id;
:::

:::drill sql Beri nomor setiap rangkaian
Tampilkan `user_id`, `login_date`, dan `streak_no`: nomor rangkaian tempat login itu berada (1 untuk rangkaian pertama pengguna, 2 untuk yang kedua...). Tandai awal dalam CTE, lalu ambil **jumlah berjalan** penanda dengan window.
@data logins
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/over\s*\(/ ## Pakai SUM(starts) OVER (PARTITION BY user_id ORDER BY login_date) berjalan.
@hint
`SUM(starts) OVER (PARTITION BY user_id ORDER BY login_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS streak_no`
@solution
WITH flagged AS (SELECT user_id, login_date, CASE WHEN LAG(login_date) OVER (PARTITION BY user_id ORDER BY login_date) IS NULL OR julianday(login_date) - julianday(LAG(login_date) OVER (PARTITION BY user_id ORDER BY login_date)) > 1 THEN 1 ELSE 0 END AS starts FROM logins) SELECT user_id, login_date, SUM(starts) OVER (PARTITION BY user_id ORDER BY login_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS streak_no FROM flagged;
:::

> 💡 **Jeda Praktik 4 (Gaps, Islands, & Sessionization):**
> Gabungkan window function untuk memecahkan pola analitik tingkat lanjut:
> 1. Di `labs/mod-1-3/answers.sql` (atau SQL Sandbox), selesaikan tantangan pulau dan sesi:
>    - `ch-3`: Cari rekor streak hari login terpanjang menggunakan trik pulau `julianday(login_date) - ROW_NUMBER()`.
>    - `ch-4`: Analisis sesi klik web (sessionization) dengan menandai jarak > 30 menit lewat `LAG` lalu akumulasikan session ID dengan `SUM()`.
> 2. Uji di terminal:
> `python3 labs/mod-1-3/check.py`
> Ketika ch-3 dan ch-4 PASS, lanjut ke Materi 5 untuk menelusuri hierarki dengan CTE rekursif!

## @lesson CTE rekursif: hierarki dan urutan
Sebagian data berupa pohon atau graf: pohon kategori, bagan organisasi, bill of materials. Kedalamannya tidak diketahui, sehingga self-join dalam jumlah tetap tidak bisa menelusurinya. **CTE rekursif** bisa:

```sql
WITH RECURSIVE tree AS (
  SELECT id, name, 0 AS depth, name AS path          -- anchor: akar-akarnya
  FROM categories WHERE parent_id IS NULL
  UNION ALL
  SELECT c.id, c.name, tree.depth + 1, tree.path || ' > ' || c.name   -- langkah: anak dari baris sebelumnya
  FROM categories c JOIN tree ON c.parent_id = tree.id
)
SELECT id, depth, path FROM tree;
```

Ia berjalan dalam putaran. Query **anchor** menghasilkan baris pertama; lalu query **rekursif** diterapkan pada baris yang dihasilkan putaran sebelumnya, berulang kali, sampai satu putaran tidak mengembalikan apa-apa. Hasilnya adalah gabungan semua putaran. Untuk kategori KopiKu ini menghasilkan path seperti `Coffee > Beans > Single Origin > Gayo` pada kedalaman 3.

Dua aturan keselamatan. **Ia harus berhenti**: bila data memuat siklus (induk A adalah B dan induk B adalah A) query tidak pernah selesai; lindungi dengan batas kedalaman (`WHERE depth < 20`) dan, di PostgreSQL, deteksi `CYCLE`. Dan jaga tetap murah: setiap putaran sebaiknya melakukan join kecil yang ber-index.

Pemakaian sehari-hari lainnya adalah **membangkitkan urutan**, seperti **date spine** (satu baris per hari, bahkan hari tanpa data), yang kemudian Anda LEFT JOIN-kan dengan fakta sehingga hari sepi tampil sebagai nol alih-alih lenyap:

```sql
WITH RECURSIVE days(d) AS (
  SELECT date('2026-01-01') UNION ALL SELECT date(d, '+1 day') FROM days WHERE d < '2026-01-31'
)
SELECT d FROM days;
```

(PostgreSQL punya `generate_series` untuk ini; rekursi adalah cadangan yang portabel.)

### Lihat sendiri: query rekursif berjalan dalam putaran

:::sqlsteps Pohon ditelusuri satu tingkat per putaran
@data categories
@stage 1. Putaran 0, anchor: akar (tanpa parent)
WITH RECURSIVE tree AS (SELECT id, name, 0 AS depth FROM categories WHERE parent_id IS NULL UNION ALL SELECT c.id, c.name, tree.depth + 1 FROM categories c JOIN tree ON c.parent_id = tree.id) SELECT id, name, depth FROM tree WHERE depth <= 0
@say
Query anchor menemukan akar: Coffee.
@stage 2. Putaran 1: anak dari putaran sebelumnya
WITH RECURSIVE tree AS (SELECT id, name, 0 AS depth FROM categories WHERE parent_id IS NULL UNION ALL SELECT c.id, c.name, tree.depth + 1 FROM categories c JOIN tree ON c.parent_id = tree.id) SELECT id, name, depth FROM tree WHERE depth <= 1
@say
Bagian rekursif diterapkan pada baris putaran sebelumnya: Beans dan Gear muncul.
@stage 3. Putaran 2: anak-anak mereka
WITH RECURSIVE tree AS (SELECT id, name, 0 AS depth FROM categories WHERE parent_id IS NULL UNION ALL SELECT c.id, c.name, tree.depth + 1 FROM categories c JOIN tree ON c.parent_id = tree.id) SELECT id, name, depth FROM tree WHERE depth <= 2
@say
Single Origin, Blends, Grinders, dan Brewers.
@stage 4. Sampai sebuah putaran tidak menghasilkan apa-apa
WITH RECURSIVE tree AS (SELECT id, name, 0 AS depth FROM categories WHERE parent_id IS NULL UNION ALL SELECT c.id, c.name, tree.depth + 1 FROM categories c JOIN tree ON c.parent_id = tree.id) SELECT id, name, depth FROM tree
@say
Hasilnya adalah gabungan semua putaran: 12 baris. Query berhenti ketika sebuah putaran tidak menemukan anak baru.
:::

:::ask Di data, parent kategori A adalah B dan parent B adalah A. Apa yang dilakukan `WITH RECURSIVE` yang tidak dilindungi?
@options
mengembalikan dua baris pertama lalu berhenti
* berulang terus tanpa batas kedalaman
langsung memunculkan error tentang siklus
@why
Sebuah siklus berarti setiap putaran menghasilkan baris baru selamanya. Selalu batasi rekursinya: kondisi kedalaman di bagian rekursif (dan deteksi `CYCLE` di PostgreSQL).
:::

:::drill sql Membuat date spine
Hasilkan setiap hari dari `'2026-02-01'` sampai `'2026-02-07'` (inklusif) dengan CTE rekursif: satu kolom `d`, satu baris per hari.
@data categories
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/with\s+recursive/ ## Pakai WITH RECURSIVE.
/date\s*\(/ ## Langkahnya menambah satu hari memakai date(...).
@hint
Mulai `WITH RECURSIVE days(d) AS (...)` dengan anchor yang memilih `date('2026-02-01')`, lalu `UNION ALL` langkah rekursif yang menambah `'+1 day'` selama `d < '2026-02-07'`, lalu pilih `d`.
@solution
WITH RECURSIVE days(d) AS (SELECT date('2026-02-01') UNION ALL SELECT date(d, '+1 day') FROM days WHERE d < '2026-02-07') SELECT d FROM days;
:::

:::drill sql Semua yang ada di bawah Gear
Tampilkan berapa kategori yang berada **di bawah** `Gear` (id 3) pada kedalaman berapa pun, sebagai `descendants` (jangan hitung Gear sendiri). Mulai rekursi dari Gear.
@data categories
@names
@starter
-- tulis query Anda di bawah baris ini

@check
/with\s+recursive/ ## Pakai WITH RECURSIVE.
@hint
Jangkarkan CTE rekursif pada `categories WHERE id = 3`, sambungkan anak lewat `c.parent_id = sub.id` di langkah rekursif, lalu kurangi 1 dari `COUNT(*)` agar Gear sendiri tidak ikut terhitung.
@solution
WITH RECURSIVE sub AS (SELECT id FROM categories WHERE id = 3 UNION ALL SELECT c.id FROM categories c JOIN sub ON c.parent_id = sub.id) SELECT COUNT(*) - 1 AS descendants FROM sub;
:::

> 💡 **Jeda Praktik 5 (CTE Rekursif Pohon Hierarki - Bagian A Tuntas):**
> Telusuri relasi berjenjang tak terbatas tanpa batasan tingkat kedalaman:
> 1. Di `labs/mod-1-3/answers.sql` (atau SQL Sandbox), selesaikan tantangan terakhir Bagian A:
>    - `w-8`: Bangun pohon kategori produk KopiKu dengan `WITH RECURSIVE`: tentukan anchor akar (`parent_id IS NULL`), sambungkan ke node turunan, hitung kedalaman `depth`, dan rangkai string `path`.
> 2. Uji seluruh Bagian A di terminal:
> `python3 labs/mod-1-3/check.py`
> Ketika Anda melihat pesan `10/10 answers correct`, Bagian A lab ini 100% tuntas! Lanjut ke Materi 6 & 7 untuk membedah query plan dan index database.

## @part Performa: plan dan index

## @lesson Bagaimana database menjalankan query Anda: membaca EXPLAIN
SQL menyatakan *apa* yang Anda mau; **planner** database memutuskan *bagaimana*: index mana yang dipakai, urutan join, algoritma apa. Ia memperkirakan biaya berbagai alternatif dari **statistik** (jumlah baris dan sebaran nilai per kolom, diperbarui oleh `ANALYZE`) lalu memilih yang termurah. Tugas Anda adalah memeriksa bahwa pilihannya masuk akal. `EXPLAIN` menampilkan plan; `EXPLAIN ANALYZE` juga **menjalankan** query dan menambahkan waktu serta jumlah baris aktual (jadi bungkus penulisan dalam transaksi yang Anda rollback). Di PostgreSQL bentuk yang berguna adalah `EXPLAIN (ANALYZE, BUFFERS)`.

Plan asli dari tabel `events` 500.000 baris di lab, sebelum ada index:

```text
Gather  (cost=1000.00..7776.17 rows=50 width=35) (actual time=0.748..21.027 rows=40 loops=1)
  ->  Parallel Seq Scan on events  (cost=0.00..6771.17 rows=21 width=35) (actual time=1.094..13.300 rows=13 loops=3)
        Filter: (customer_id = 4242)
        Rows Removed by Filter: 166653
        Buffers: shared hit=4167
Execution Time: 21.043 ms
```

Bacalah dari node **paling dalam dan paling menjorok** ke luar. PostgreSQL menyimpan tabel dalam **halaman (page)** berukuran tetap 8 kB, dan `Buffers:` melaporkan berapa halaman yang dibaca dari cache RAM (`shared hit`) dibanding yang diambil dari disk (`read`). `Seq Scan` membaca seluruh tabel (4.167 halaman di sini) dan membuang 166.653 baris per worker untuk menyimpan 13: kerja berat untuk 40 baris hasil. Tambahkan index yang tepat dan query sejenis menjadi:

```text
Limit  (cost=0.42..41.40 rows=10 width=35) (actual time=0.028..0.036 rows=10 loops=1)
  ->  Index Scan using idx_events_customer_time on events  (actual time=0.027..0.035 rows=10 loops=1)
        Index Cond: (customer_id = 4242)
        Buffers: shared hit=10 read=3
Execution Time: 0.045 ms
```

Tiga belas halaman alih-alih 4.167, dan 0,045 ms alih-alih 21 ms: hampir 500 kali lebih cepat, pada tabel yang masih kecil. Hal yang perlu dicari:

- **Jenis scan**: `Seq Scan` (seluruh tabel), `Index Scan` (ikuti index, ambil baris), `Index Only Scan` (jawab dari index saja), `Bitmap Index/Heap Scan` (kumpulkan banyak kecocokan, lalu baca halaman berurutan). Seq Scan itu *benar* bila Anda butuh sebagian besar tabel; ia tanda bahaya bila Anda butuh sedikit baris.
- **Algoritma join**: `Nested Loop` (untuk tiap baris luar, cari yang dalam; bagus bila sisi luar kecil dan sisi dalam ber-index), `Hash Join` (bangun hash table dari satu sisi; pilihan lazim untuk masukan besar tak terurut), `Merge Join` (kedua sisi sudah terurut).
- Node **`Sort`** dan **`Rows Removed by Filter`**: tanda kerja yang bisa dihindari oleh index.
- **Baris perkiraan vs aktual** (`rows=` di kurung pertama dibanding kurung kedua). Bila keduanya berbeda berorde-orde besar, planner memilih tanpa statistik yang akurat. Contoh: pada tabel di mana kolom `a` dan `b` selalu sama, `WHERE a = 7 AND b = 7` diperkirakan **15 baris** dan mengembalikan **2.000**, karena planner mengasumsikan dua kondisi itu independen. Perbaikannya termasuk `ANALYZE` baru, statistik tambahan (extended statistics), atau menulis ulang query. Selalu bandingkan angka-angka ini sebelum menyetel hal lain.
- **`loops`**: baris dan waktu aktual dihitung *per loop*; kalikan.
- Satuan **cost** bersifat sembarang dan hanya bisa dibandingkan dalam satu plan.

> **Tip:** Uji pada volume yang realistis. Pada 1.000 baris setiap plan cepat dan tidak memberi tahu apa-apa. Bangkitkan data pada skala produksi (lab melakukannya) sebelum menilai sebuah query.

> 🛠 **Coba sendiri (12 menit, Python dan SQLite).** Muat `data/orders.csv` ke SQLite (jika folder `data/` belum ada, bangkitkan dulu dengan `python3 labs/shared/shopgen.py --out data`):
> ```python
> import csv, sqlite3
> con = sqlite3.connect(":memory:")
> con.execute("CREATE TABLE orders(order_id, customer_id, order_ts, status, payment_method, total_idr)")
> con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?)", list(csv.reader(open("data/orders.csv")))[1:])
> ```
> Untuk setiap query, cetak `EXPLAIN QUERY PLAN` (kolom terakhir): (1) `WHERE customer_id = '479'`; (2) yang sama setelah `CREATE INDEX ix_cust ON orders(customer_id)`; (3) `WHERE lower(customer_id) = '479'` dengan index sudah ada; (4) `WHERE order_ts >= '2026-01-10' AND order_ts < '2026-01-11'` sebelum dan sesudah `CREATE INDEX ix_ts ON orders(order_ts)`.
>
> **Seharusnya Anda melihat:** `SCAN orders` untuk (1); `SEARCH orders USING INDEX ix_cust (customer_id=?)` untuk (2); `SCAN orders` lagi untuk (3), karena fungsi pada kolom membuat index tidak terpakai (sargability); dan untuk (4) sebuah `SCAN` yang berubah menjadi `SEARCH orders USING INDEX ix_ts (order_ts>? AND order_ts<?)`.

### Lihat sendiri: scan, search, dan fungsi yang mengalahkan index

:::talk Mengapa index diabaikan?
@teacher Ada index pada `event_time`: seperti indeks di belakang buku, ia mendaftar waktu secara berurutan, sehingga database bisa langsung melompat ke satu hari. Satu query berbunyi `WHERE event_time >= '2026-01-10' AND event_time < '2026-01-11'`. Yang lain berbunyi `WHERE date(event_time) = '2026-01-10'`. Keduanya mengembalikan baris yang sama.
@ask Mana yang bisa memakai index untuk langsung melompat ke hari itu?
@choice * Versi rentang, karena membandingkan kolom apa adanya | Betul. Dengan fungsi membungkus kolom, database harus menghitung `date(...)` untuk setiap baris agar tahu, yang berarti membaca seluruh tabel. Kolom apa adanya bisa dicari di index yang terurut.
@choice Keduanya, karena meminta baris yang sama | Barisnya sama, tetapi pekerjaannya tidak. Index diurutkan menurut `event_time` mentah, bukan menurut `date(event_time)`. Coba lagi.
@choice Hanya yang kedua, karena `date()` membuat pencarian lebih sederhana | `date()` justru yang menyembunyikan kolom dari index. Coba lagi.
@teacher Kebiasaannya: biarkan kolom apa adanya di satu sisi perbandingan dan taruh perhitungan di sisi lain. Itulah arti "sargable".
:::

Gagasan yang sama dalam plan milik SQLite sendiri (`EXPLAIN QUERY PLAN`, kolom terakhir): tanpa index database memindai seluruh tabel; dengan index ia mencari.

:::sqlsteps Scan, search, scan lagi
@data kopiku
@stage 1. Tanpa index: plan memindai seluruh tabel
EXPLAIN QUERY PLAN SELECT * FROM orders WHERE customer_id = 3
@say
`SCAN orders`: setiap baris dibaca untuk menemukan beberapa baris milik pelanggan 3.
@stage 2. Setelah CREATE INDEX: plan mencari
CREATE INDEX ix_cust ON orders(customer_id); EXPLAIN QUERY PLAN SELECT * FROM orders WHERE customer_id = 3
@say
`SEARCH orders USING INDEX ix_cust (customer_id=?)`: ia langsung menuju baris yang cocok.
@stage 3. Fungsi pada kolom mengalahkan index
EXPLAIN QUERY PLAN SELECT * FROM orders WHERE customer_id + 0 = 3
@say
Index-nya ada pada `customer_id`, bukan `customer_id + 0`, jadi database memindai lagi. Kondisi yang tidak bisa memakai index tidak **sargable**: biarkan kolom polos dan tulis ulang sisanya.
:::

:::ask Tabel punya index pada `order_date`. Filter mana yang bisa memakainya?
@options
`WHERE strftime('%Y-%m', order_date) = '2026-01'`
`WHERE substr(order_date, 1, 7) = '2026-01'`
* `WHERE order_date >= '2026-01-01' AND order_date < '2026-02-01'`
@why
Membungkus kolom ber-index dengan fungsi (`strftime`, `substr`) menyembunyikannya dari index, jadi database memindai setiap baris. Rentang setengah terbuka pada kolom polos itu sargable dan mencari lewat index.
:::

:::drill sql Jadikan sargable
Query ini benar tetapi tidak bisa memakai index pada `order_date`: ia menghitung pesanan Januari 2026 dengan `strftime`. Tulis ulang dengan rentang setengah terbuka pada kolom polos (tanpa fungsi di sekitar `order_date`). Satu angka, `orders`.
@data kopiku
@names
@starter
SELECT COUNT(*) AS orders FROM orders WHERE strftime('%Y-%m', order_date) = '2026-01';
@check
!/strftime\s*\([^)]*order_date|substr\s*\([^)]*order_date|date\s*\(\s*order_date/ ## Jangan bungkus order_date dengan fungsi.
/>=/ ## Mulai rentangnya: order_date >= '2026-01-01'.
@hint
`WHERE order_date >= '2026-01-01' AND order_date < '2026-02-01'`
@solution
SELECT COUNT(*) AS orders FROM orders WHERE order_date >= '2026-01-01' AND order_date < '2026-02-01';
:::

:::drill sql Tambahkan index
Buat index pada `orders(customer_id)` sehingga pencarian pesanan satu pelanggan mencari alih-alih memindai. (Beri nama apa saja.)
@data kopiku
@verify
SELECT COUNT(*) AS indexes_on_customer_id FROM pragma_index_list('orders') il JOIN pragma_index_info(il.name) ii WHERE ii.seqno = 0 AND ii.name = 'customer_id'
@starter
-- tulis pernyataan Anda di bawah baris ini

@check
/create\s+index/ ## Pakai CREATE INDEX nama ON orders(customer_id).
@hint
Pakai `CREATE INDEX <nama_index> ON <tabel>(<kolom>);`, pilih nama index apa saja, arahkan ke `orders`, dan index kolom `customer_id`.
@solution
CREATE INDEX ix_orders_customer ON orders(customer_id);
:::

## @lesson Index: apa itu, mana yang dibangun, apa biayanya
**Index** adalah struktur terurut terpisah yang memetakan nilai kolom ke lokasi baris, seperti indeks di belakang buku. Bawaannya adalah **B-tree**: mendukung kesamaan (`=`), rentang (`<`, `BETWEEN`), dan pengurutan (`ORDER BY`), karena menjaga kunci tetap terurut. Memilih index adalah keterampilan desain dengan beberapa aturan.

**Index komposit dan urutan kolom.** Index pada `(customer_id, event_time DESC)` terurut menurut pelanggan, lalu menurut waktu di dalam tiap pelanggan. Ia bisa melayani query yang memfilter `customer_id` (**prefiks paling kiri**) dan, dalam index yang sama, menyerahkan baris yang sudah berurutan waktu, sehingga `WHERE customer_id = 4242 ORDER BY event_time DESC LIMIT 10` membaca tepat 10 entri index dan **tidak butuh Sort**. Ia **tidak bisa** membantu query yang hanya memfilter `event_time`. Aturan praktisnya: kolom kesamaan dulu, lalu kolom rentang atau pengurutan. Di lab, tiga rancangan index memberi tiga plan untuk query itu:

| Index | Plan untuk `WHERE customer_id = 4242 ORDER BY event_time DESC LIMIT 10` |
|---|---|
| tanpa index | Parallel Seq Scan + Sort, 20 ms |
| `(customer_id)` | Bitmap Heap Scan + **Sort**, 0,10 ms |
| `(customer_id, event_type, event_time DESC)` | Bitmap Heap Scan + **Sort**, 0,08 ms (kolom tambahan di tengah merusak urutan) |
| `(customer_id, event_time DESC)` | **Index Scan**, tanpa Sort, 0,06 ms |

**Sargability.** Sebuah kondisi *sargable* (search-argument-able) bila database bisa memakai index untuknya. Membungkus kolom ber-index dengan fungsi menghancurkannya: `WHERE date(event_time) = '2026-01-10'` memaksa Seq Scan (30 ms di lab) karena index ada pada `event_time`, bukan pada `date(event_time)`. Tulis ulang sebagai rentang pada kolom polos, `event_time >= '2026-01-10' AND event_time < '2026-01-11'`, yang mengembalikan 14.400 baris yang sama lewat index dalam sekitar 3 ms. Hal yang sama berlaku untuk `LOWER(name) = ...`, aritmetika pada kolom, dan wildcard di depan `LIKE '%abc'`. (Alternatifnya buat *expression index* pada ekspresi itu.)

**Selektivitas.** Index bermanfaat bila predikat memilih bagian kecil tabel. Di lab `status = 'done'` cocok dengan 99,8% baris, sehingga bahkan dengan index planner dengan benar memilih Seq Scan; `status = 'pending'` cocok dengan 0,2% dan memakai index. **Partial index** (`CREATE INDEX ... WHERE status = 'pending'`) hanya meng-index baris langka, sehingga sangat kecil.

**Jenis lain.** **Covering index** (`INCLUDE (...)`) menyimpan kolom tambahan sehingga `Index Only Scan` tidak perlu menyentuh tabel. Index **BRIN** hanya menyimpan nilai min dan max per blok halaman; pada tabel append-only yang sangat besar dengan kolom yang berkorelasi dengan urutan fisik (waktu event), ia bekerja hampir seperti B-tree pada sebagian kecil ukurannya: di lab, **24 kB** dibanding **11 MB** untuk B-tree pada `event_time`, dengan waktu query yang sama (sekitar 3 ms). Index Hash, GIN (array, JSON, full text), dan GiST (geospasial) melayani kasus khusus.

**Sisi biayanya.** Setiap index harus diperbarui pada setiap INSERT, UPDATE, dan DELETE, memakan ruang disk (index `(customer_id, event_time)` berukuran 15 MB pada tabel 33 MB) dan memperlambat bulk load. Jadi tujuannya adalah index **sesedikit mungkin** yang membuat query nyata Anda cepat. Lab menegakkannya: paling banyak tiga, dan masing-masing harus dipakai. Warehouse kolumnar dan lakehouse (Modul 2.1 dan seterusnya) sebagian besar menggantikan index dengan pengurutan, partisi, dan statistik; cara berpikirnya tetap berlaku.

Terakhir, beberapa kebiasaan query yang menghindari masalah sebelum index dibutuhkan: pilih hanya kolom yang Anda perlukan (bukan `*`), filter lebih awal, hindari `DISTINCT` sebagai tambalan untuk fan-out join yang tidak disengaja (perbaiki join-nya), pilih `EXISTS` daripada `IN (subquery)` untuk uji keberadaan, hati-hati dengan `OR` lintas kolom berbeda, dan hindari menjalankan query per baris dari kode aplikasi (pola "N+1"): satu query berbasis himpunan mengalahkan seribu query kecil.

:::ask Index ada pada `(customer_id, order_date)`. Query mana yang bisa memakainya DAN mendapat baris yang sudah berurutan menurut tanggal, tanpa pengurutan terpisah?
@options
* `WHERE customer_id = 3 ORDER BY order_date DESC LIMIT 10`
`WHERE order_date = '2026-01-10' ORDER BY customer_id`
`WHERE order_date > '2026-01-01'`
@why
Index komposit diurutkan menurut kolom **paling kiri** dulu, lalu berikutnya. Filter pada `customer_id` memakai prefiks paling kiri, dan di dalam satu pelanggan baris sudah terurut menurut tanggal. Filter pada `order_date` saja tidak bisa memakai index dengan efisien: tanggal hanya terurut di dalam setiap pelanggan.
:::

:::ask `status = 'done'` cocok dengan 99,8% baris. Apakah index pada `status` membantu query itu?
@options
ya: index selalu mempercepat filter apa pun
hanya jika index-nya BRIN
* tidak: scan lebih cepat di 99,8% baris
@why
Selektivitas penting. Index pada kolom yang satu nilainya mencakup hampir seluruh tabel tidak menghemat apa pun. Index parsial pada nilai yang jarang (`WHERE status = 'pending'`) adalah yang berguna.
:::

:::drill sql Index komposit
Buat index bernama `ix_cust_date` pada `orders` dengan kolom `customer_id` lalu `order_date` (dalam urutan itu).
@data kopiku
@ordered
@verify
SELECT name FROM pragma_index_info('ix_cust_date') ORDER BY seqno
@starter
-- tulis pernyataan Anda di bawah baris ini

@check
/ix_cust_date/ ## Beri nama index ix_cust_date.
@hint
Cantumkan kedua kolom di dalam tanda kurung `CREATE INDEX ix_cust_date ON orders(...)`, dengan `customer_id` di depan dan `order_date` di belakang.
@solution
CREATE INDEX ix_cust_date ON orders(customer_id, order_date);
:::

> 💡 **Jeda Praktik 6 (Tuning Query & Optimalisasi Index PostgreSQL - Bagian B):**
> Terapkan seni tuning index pada PostgreSQL tabel 500.000 baris:
> 1. Buka file `labs/mod-1-3/explain/indexes.sql` dan `labs/mod-1-3/explain/queries.sql` di text editor.
> 2. Definisikan maksimal 3 index di `indexes.sql` untuk menghapus seluruh Sequential Scan dan meniadakan operasi Sort pada Q3. Tulis ulang Q4 di `queries.sql` agar sargable (gunakan rentang tanggal alih-alih fungsi `date()`).
> 3. Pasang dependensi Bagian B (PostgreSQL tertanam sudah termasuk; di Python 3.14 atau jika memilih Docker, lihat alternatif Docker `DATABASE_URL` di Langkah 4 bagian Lab) lalu jalankan pengujian plan di terminal:
> `python -m pip install -r labs/mod-1-3/explain/requirements.txt`
> `pytest labs/mod-1-3/explain -v`
> Ketika semua tes Bagian B berwarna HIJAU (PASSED), Anda telah menguasai optimasi query planner di tingkat profesional! Lanjut ke Materi 8 untuk melihat ragam dialek SQL.

## @part Dialek, subtotal, dan JSON

## @lesson Satu pertanyaan, banyak dialek: SQLite, PostgreSQL, DuckDB, dan warehouse
SQL adalah standar, tetapi setiap engine berbicara dalam dialeknya sendiri, dan dalam data engineering Anda akan bertemu beberapa: SQLite di sandbox, PostgreSQL di database aplikasi, DuckDB di laptop, BigQuery atau Snowflake di warehouse (Modul 2.6), Spark SQL di lakehouse. Standar mendefinisikan inti (SELECT, join, GROUP BY, window function, CTE), dan setiap engine menambah fungsi, tipe, dan aturan di sekelilingnya. Perbedaan datang dalam dua jenis, dan jenis kedua adalah yang berbahaya.

**Perbedaan yang gagal dengan keras.** Query error, Anda mencari tahu, Anda memperbaikinya. Kami menjalankan pernyataan yang sama di SQLite 3.45, PostgreSQL 16, dan DuckDB 1.5 (dicek ulang di 2.0.1):

| Tugas | SQLite | PostgreSQL | DuckDB |
|---|---|---|---|
| Tanggal ditambah 7 hari | `date(d, '+7 days')` | `d + 7` | `d + 7` |
| Selisih hari antar tanggal | `julianday(b) - julianday(a)` | `b - a` | `b - a` |
| Potong ke bulan | `strftime('%Y-%m-01', d)` | `date_trunc('month', d)` | `date_trunc('month', d)` |
| Hari dalam minggu (Sabtu = 6) | `strftime('%w', d)` | `EXTRACT(dow FROM d)` | `EXTRACT(dow FROM d)` |
| Menyambung teks per kelompok | `group_concat(x, ',')` | `string_agg(x, ',')` | keduanya bisa |
| Posisi teks | `instr(x, 'p')` | `strpos(x, 'p')` | keduanya bisa |
| Pencocokan tak peka huruf | `LIKE` (ASCII) | `ILIKE` | `ILIKE` |
| `QUALIFY` (filter atas window) | syntax error | syntax error | berfungsi |
| Deret angka | CTE rekursif | `generate_series(1, 5)` | `generate_series(1, 5)` |

Di SQL Sandbox Anda karena itu menulis `group_concat`, `julianday`, dan `strftime`, dan pola portabel untuk `QUALIFY` adalah window function di dalam CTE diikuti filter (challenge w-11). Warehouse, dari dokumentasinya dan tidak dijalankan di kursus ini: BigQuery memakai `DATE_DIFF(b, a, DAY)`, `DATE_TRUNC(d, MONTH)`, `STRING_AGG`, dan backtick untuk nama; Snowflake memakai `DATEDIFF('day', a, b)`, `DATEADD(day, 7, d)`, `LISTAGG`; keduanya mendukung `QUALIFY`. Alat seperti **sqlglot** menerjemahkan antar dialek: ia mengubah `GROUP_CONCAT(name, ',')` SQLite menjadi `STRING_AGG(name, ',')` untuk PostgreSQL dan `DATEDIFF('day', a, b)` Snowflake menjadi `CAST(b AS DATE) - CAST(a AS DATE)`. Perlakukan penerjemah sebagai draf pertama untuk diuji, bukan jaminan.

**Perbedaan yang mengubah jawaban secara diam-diam.** Query berjalan dan angkanya berbeda. Ini memakan biaya nyata, jadi pelajari:

| Pernyataan | SQLite | PostgreSQL | DuckDB |
|---|---|---|---|
| `SELECT 7 / 2` | **3** | **3** | **3,5** |
| `ORDER BY x` dengan NULL (menaik) | NULL **di awal** | NULL **di akhir** | NULL **di akhir** |
| `'abc' LIKE 'ABC'` | benar | salah | salah |
| `x, y ... GROUP BY x` (y tidak diagregasi) | mengembalikan satu `y` sembarang | **error** | **error** |
| `INSERT 'abc'` ke kolom `INTEGER` | **disimpan sebagai teks** | error | error |
| `CAST('12abc' AS INTEGER)` | **12** | error | error |
| `SELECT "hello"` (tanda kutip ganda) | teks `hello` bila tak ada kolom itu | error | error |
| `SELECT 1 = 1` | `1` | `true` | `true` |

Baca baris kedua dan keempat dua kali. Laporan yang mengurutkan menurut kolom nullable menaruh yang tak diketahui di atas di SQLite dan di bawah di tempat lain, dan memindahkan query dari satu engine ke engine lain mengubah urutan hasil tanpa error: bila urutan penting, tulis `NULLS FIRST` atau `NULLS LAST` (PostgreSQL, DuckDB, Snowflake, BigQuery, dan SQLite 3.30+). Baris ketiga juga mengarah pada **collation**, aturan yang menentukan apakah perbandingan teks mengabaikan huruf besar-kecil. Collation default SQL Server tidak peka huruf besar-kecil, sehingga `WHERE status <> 'cancelled'` juga membuang baris `'CANCELLED'`, sedangkan PostgreSQL, DuckDB, Spark, dan Snowflake membandingkan secara peka huruf secara default sehingga baris itu tetap dipertahankan; normalkan teks (misalnya `lower(trim(status))`) sebelum membandingkan lintas engine. `GROUP BY` yang memilih kolom tak ter-grup adalah *error* di PostgreSQL karena jawabannya ambigu; SQLite mengembalikan nilai dari satu baris tanpa memberi tahu, sehingga bug yang akan ditangkap PostgreSQL lolos diam-diam di prototipe. Ketika sqlglot memindahkan `QUALIFY ROW_NUMBER() OVER (ORDER BY x)` dari Snowflake ke BigQuery ia menambahkan `NULLS LAST`, yaitu penerjemah menjaga urutan NULL tetap sama. Dan dialek yang *memaafkan* (menyimpan `'abc'` di kolom integer, membaca `'12abc'` sebagai 12) mengubah masalah kualitas data menjadi angka yang salah alih-alih error. Jebakan pandas di Modul 1.5 tentang menebak tipe adalah keluarga yang sama.

**Strategi kerja.**

1. **Kenali engine target Anda** dan uji di sana. Query yang lolos di sandbox belum terbukti untuk warehouse.
2. **Tulis subset portabel bila bisa**: CTE, window function, `CASE`, `COALESCE`, `CAST`, join standar, `||`, `NULLS FIRST/LAST` eksplisit, rentang tanggal setengah terbuka.
3. **Eksplisit alih-alih mengandalkan default**: desimal untuk rasio, `ORDER BY` dengan pemutus seri lengkap, daftar kolom di `INSERT`, dan `GROUP BY` pada setiap kolom yang tidak diagregasi.
4. **Bungkus perbedaannya**: di dbt (Modul 2.3) makro lintas database seperti `dbt.date_trunc` dan `dbt.datediff` menyembunyikannya, sehingga model berjalan di DuckDB saat pengembangan dan di warehouse saat produksi.
5. **Saat bertemu engine baru**, jawab ini sebelum menulis query: bagaimana tanggal dan zona waktu disimpan? apa yang dilakukan `/` pada bilangan bulat? di mana NULL terurut? bagaimana nama dikutip dan dibandingkan (huruf besar-kecil, spasi)? apakah constraint dan foreign key ditegakkan? bagaimana string diagregasi? apakah ada `QUALIFY`? bagaimana `LIMIT`/`OFFSET` (atau `TOP`, `FETCH FIRST`) ditulis? apa yang terjadi pada `CAST` yang buruk?

Challenge latihan sandbox **k-16 sampai k-23** (fungsi teks, angka, tanggal dan DDL, Modul 0.3) dan **w-11 sampai w-14** (QUALIFY, FILTER, pengelompokan tanggal, median tanpa `MEDIAN()`) memakai persis gagasan-gagasan ini.

> 🛠 **Coba sendiri (10 menit, pratinjau opsional DuckDB).** Ingin melihat perbedaan dialek secara langsung sebelum Modul 2.1 membahas DuckDB secara sistematis? Jalankan `pip install duckdb` lalu eksekusi setiap pernyataan di SQLite (`sqlite3`) dan di DuckDB, lalu cetak kedua hasilnya berdampingan: `SELECT 7/2`; `SELECT 'abc' LIKE 'ABC'`; `SELECT x FROM (SELECT 1 AS x UNION ALL SELECT NULL UNION ALL SELECT 2) ORDER BY x`; `SELECT x, y FROM (SELECT 1 AS x, 2 AS y UNION ALL SELECT 1, 3) GROUP BY x` (tangkap error-nya).
>
> **Seharusnya Anda melihat:** `3` dibanding `3.5`; `1` dibanding `False`; NULL di awal dibanding NULL di akhir; sebuah baris sembarang `(1, 2)` dibanding `Binder Error`. Empat perbedaan diam-diam dalam empat baris: mana yang akan menipu Anda?

:::ask Sebuah laporan mengurutkan pelanggan menurut `city`, yang punya beberapa NULL. Anda memindahkan query dari SQLite ke PostgreSQL. Apa yang terjadi?
@options
PostgreSQL menolak mengurutkan kolom yang punya NULL
tidak ada perubahan: semua engine mengurutkan NULL sama
* baris NULL pindah dari atas ke bawah, tanpa error
@why
SQLite menaruh NULL di awal pada urutan naik; PostgreSQL, DuckDB, dan warehouse menaruhnya di akhir. Query berjalan di keduanya dan urutannya berbeda diam-diam, jadi tulis NULLS FIRST atau NULLS LAST saat urutan penting.
:::

## @lesson Subtotal dan total akhir: GROUPING SETS, ROLLUP, dan CUBE
Sebuah laporan sering butuh baris detail, subtotal, dan total akhir dalam satu tabel. Dengan `GROUP BY` biasa itu memerlukan satu query per tingkat, disambung dengan `UNION ALL` (tantangan k-29 melakukannya untuk satu baris total). SQL punya perluasan `GROUP BY` yang menghitung beberapa pengelompokan dalam **satu kali lewat** data:

- `GROUPING SETS ((a), (b), ())` mendaftar persis pengelompokan yang Anda mau: per `a`, per `b`, dan total akhir `()`.
- `ROLLUP (a, b)` adalah hierarki detail, subtotal, total: pengelompokan `(a, b)`, `(a)`, dan `()`. Pakai bila `b` berada di dalam `a` (sebuah kota, lalu metode bayar).
- `CUBE (a, b)` adalah semua kombinasi: `(a, b)`, `(a)`, `(b)`, dan `()`. Pakai untuk tabel silang di mana salah satu dimensi bisa menjadi subtotal.

Pada setiap baris hasil, kolom yang *dirangkum (rolled up)* menampilkan NULL. Pada enam produk KopiKu:

```sql
SELECT roast, origin, COUNT(*) AS products
FROM products
GROUP BY GROUPING SETS ((roast), (origin), ());
-- dark 2, light 2, medium 2  |  enam origin masing-masing 1  |  total 6   (10 baris)
```

:::talk Kota NULL: subtotal atau tidak diketahui?
@teacher Laporan `ROLLUP` per kota punya satu baris dengan `city` tampil NULL dan pendapatan 250.000. Dua pelanggan tidak punya kota di data. Laporan itu juga punya baris subtotal yang dibuat ROLLUP sendiri.
@ask Bagaimana Anda tahu apakah baris NULL itu subtotal atau pelanggan tanpa kota?
@choice Dari posisinya: subtotal selalu di akhir | Posisi bukan aturan yang bisa diandalkan, dan total keseluruhan juga ada di sana. Coba lagi.
@choice * Dengan `GROUPING(city)`: bernilai 1 bila kota digulung menjadi subtotal dan 0 bila NULL itu data nyata | Betul. ROLLUP menandai kolom yang digulung dengan NULL, yang bertabrakan dengan NULL nyata. `GROUPING` adalah satu-satunya cara andal untuk membedakannya.
@choice Tidak bisa dibedakan, jadi hapus dulu pelanggan tanpa kota | Menghapus data demi memperbaiki laporan akan menyembunyikan masalah sebenarnya. `GROUPING` menyelesaikannya tanpa kehilangan apa pun. Coba lagi.
@teacher Ketika satu simbol bisa berarti dua hal, tambahkan kolom yang menyatakan yang mana.
:::

**Masalah NULL.** Baris subtotal punya NULL di kolom yang dirangkum (rolled up), tetapi data Anda juga bisa berisi NULL sungguhan. Dua pelanggan KopiKu tidak punya kota, jadi `ROLLUP (tier, city)` mengembalikan, untuk tier Bronze, dua baris yang tampak identik:

```sql
SELECT tier, city, COUNT(*) AS customers, GROUPING(city) AS city_rolled_up
FROM customers
GROUP BY ROLLUP (tier, city);
-- Bronze  NULL  1  0   <- satu pelanggan Bronze tanpa kota: NULL sungguhan
-- Bronze  NULL  5  1   <- subtotal kelima pelanggan Bronze
-- ... 14 baris seluruhnya, yang terakhir   NULL  NULL  10  1   adalah total akhir
```

`GROUPING(kolom)` mengembalikan 1 bila NULL itu hanyalah penanda hasil rangkuman (rolled up) dan 0 bila kolom itu ikut dalam pengelompokan. Jangan pernah memakai `city IS NULL` untuk mengenali subtotal: ia juga cocok dengan NULL sungguhan, dan laporan akan menampilkan jumlah pelanggan sebagai "subtotal". Beri label baris dengan `GROUPING`, baru kemudian percantik labelnya (misalnya `CASE WHEN GROUPING(city) = 1 THEN 'Semua kota' ELSE COALESCE(city, 'Unknown') END`). Perhatikan bahwa `GROUPING(a, b)` dengan beberapa kolom mengembalikan bit mask (0, 1, 3), bukan hitungan.

**Di mana ia berjalan.** PostgreSQL dan DuckDB menjalankan ketiganya dan mengembalikan baris yang identik untuk setiap query di halaman ini. Gudang data juga mendukungnya (dari dokumentasi mereka, tidak dijalankan di kursus ini). SQLite tidak: `GROUP BY ROLLUP (...)` gagal di sana dengan `no such function: rollup`. Karena itu SQL Sandbox di browser tidak bisa melatihnya dan latihan di bawah memakai DuckDB di komputer Anda. Pada mesin tanpa fitur ini, kembalilah ke beberapa query `GROUP BY` yang digabung dengan `UNION ALL`.

> 🛠 **Coba sendiri (25 menit, pratinjau opsional DuckDB lokal sebelum Modul 2.1).** Jika Anda sudah memasang `duckdb` di atas (`pip install duckdb`), muat dataset KopiKu di `labs/mod-1-3/datasets/kopiku.sql` dengan `con = duckdb.connect(); con.execute(open("labs/mod-1-3/datasets/kopiku.sql").read())` untuk mencoba query berikut di komputer Anda (Modul 2.1 membahas DuckDB dan engine kolumnar secara menyeluruh). Di file `rollup.py`, definisikan tiga variabel yang berisi teks SQL:
> 1. `REVENUE_ROLLUP` mengembalikan `city`, `payment_method`, `revenue_idr`, dan `level`. Omzet adalah jumlah `qty * unit_price_idr` dari item pesanan **delivered**. Berikan baris detail per kota dan metode bayar, subtotal per kota, dan total akhir, memakai `ROLLUP`. `level` bernilai 0 untuk baris detail, 1 untuk subtotal kota, dan 2 untuk total akhir (bangun dengan `GROUPING`, bukan dengan `IS NULL`).
> 2. `STATUS_CUBE` mengembalikan `status`, `payment_method`, dan `orders`: jumlah pesanan untuk setiap status dan metode bayar, untuk setiap status saja, untuk setiap metode saja, dan totalnya, memakai `CUBE`.
> 3. `TIER_OR_METHOD` mengembalikan `tier`, `payment_method`, dan `orders`: jumlah pesanan per tier pelanggan dan, dalam hasil yang sama, per metode bayar, dan tidak ada yang lain, memakai `GROUPING SETS`.
>
> **Seharusnya Anda melihat:** 15 baris untuk yang pertama, di antaranya Jakarta 760000 pada level 1, total akhir 2000000 pada level 2, dan, untuk pelanggan tanpa kota, satu baris detail (bank_transfer, 250000, level 0) diikuti subtotalnya (250000, level 1), yang hanya bisa dibedakan dari baris detail lewat `level`; 19 baris untuk yang kedua, berakhir dengan total 18; 7 baris untuk yang ketiga: Bronze 6, Gold 6, Silver 6, lalu bank_transfer 3, card 7, cod 3, dan ewallet 5.
>
> **Periksa:** `python3 labs/tryit/check.py 1.3-9 ~/practice` (file `rollup.py` Anda di `~/practice`). Ia menjalankan ketiga query Anda pada data KopiKu dan pada salinan yang diubah dengan kota baru, pelanggan tanpa kota, dan pesanan tanpa metode bayar, sehingga query yang hanya berhasil pada data hari ini akan gagal.

:::ask `GROUP BY ROLLUP (tier, city)` menghasilkan pengelompokan apa saja?
@options
* (tier, city), lalu (tier), lalu total keseluruhan
hanya (tier, city) dan (city), tanpa total
semua kombinasi yang mungkin, seperti CUBE
@why
ROLLUP adalah hierarki detail, subtotal, total. Untuk (a, b) itu (a, b), (a), dan (). CUBE akan menambah (b) juga, dan GROUPING SETS memungkinkan Anda menyebut persis pengelompokan yang diinginkan.
:::

:::ask Di hasil ROLLUP sebuah baris punya NULL di `city`. Bagaimana membedakan baris subtotal dari pelanggan yang kotanya memang kosong?
@options
uji city IS NULL: itu hanya cocok dengan subtotal
* pakai GROUPING(city): 1 berarti penanda rollup
hitung NULL dan anggap yang pertama adalah asli
@why
NULL asli dan penanda rollup sama-sama tampil sebagai NULL. `GROUPING(kolom)` bernilai 1 untuk penanda dan 0 jika kolom ikut dikelompokkan. `IS NULL` cocok dengan keduanya.
:::

## @lesson JSON di dalam SQL: membaca dan membangun data semi-terstruktur
API, pelacak event, dan database aplikasi menyimpan JSON: kolom teks (atau JSON) yang tiap barisnya punya bentuk sendiri. Anda tidak perlu meninggalkan SQL untuk memakainya: SQLite, PostgreSQL, dan DuckDB semuanya bisa membaca dan membangun JSON. SQL Sandbox punya dataset untuk ini, `app_events`: tujuh event aplikasi, masing-masing dengan `payload` seperti `{"user": {"id": 7, "plan": "pro"}, "action": "checkout", "items": [{"sku": "A1", "qty": 2, "price": 50000}], "device": "ios"}`.

**Membaca field.** Sebuah *path* dimulai dari `$`, memakai titik untuk objek dan `[0]` untuk posisi array. Operator `->>` mengembalikan nilainya sebagai nilai SQL, jadi bisa difilter, dikelompokkan, dan dijumlahkan. Kunci yang hilang dan kunci yang berisi JSON `null` sama-sama kembali sebagai NULL SQL (pakai `json_type` bila harus membedakannya), jadi bungkus field opsional dengan `COALESCE`. **Memecah array:** `json_each` mengembalikan satu baris per elemen, lalu `->>` membaca field tiap elemen:

```sql
SELECT payload ->> '$.action' AS action, COUNT(*) AS events FROM events GROUP BY 1;     -- checkout 4, view 3

SELECT e.event_id, COUNT(i.key) AS n_items                                              -- 2, 0, 1, 0, 0, 0, 1
FROM events e LEFT JOIN json_each(e.payload, '$.items') i GROUP BY e.event_id;
```

(`GROUP BY 1` adalah singkatan posisional untuk mengelompokkan berdasarkan kolom pertama di daftar `SELECT`, di sini, `action`.) Perhatikan `LEFT JOIN` pada query kedua. Dengan join biasa (`FROM events e, json_each(...)`) event dengan array kosong atau tanpa `items` sama sekali menghasilkan **nol baris**, sehingga ia hilang diam-diam dari hasil. Itu benar bila Anda menginginkan item pesanan, dan salah bila Anda sedang menghitung event.

**Membangun JSON** berjalan ke arah sebaliknya, untuk API dan untuk menyimpan satu record bersarang dalam satu kolom:

```sql
SELECT payload ->> '$.user.id' AS user_id, json_group_array(event_id) AS event_ids FROM events GROUP BY 1;   -- 7: [1,3]   8: [2,7]   9: [4,5]   10: [6]
SELECT json_object('event', event_id, 'user', payload ->> '$.user.id') FROM events WHERE event_id = 1;   -- {"event":1,"user":7}
```

**Dialek.** Kami menjalankan pertanyaan yang sama di SQLite 3.39 (sandbox), PostgreSQL 16 (kolom `jsonb`), dan DuckDB 1.5 (dicek ulang di 2.0.1):

| Tugas | SQLite | PostgreSQL | DuckDB |
|---|---|---|---|
| Field teks | `payload ->> '$.user.plan'` | `payload -> 'user' ->> 'plan'` | `payload ->> '$.user.plan'` |
| Field angka | `->>` mengembalikan **integer** | mengembalikan **teks**: cast dengan `::int` | mengembalikan **teks**: cast dengan `::INT` |
| Satu baris per elemen array | `json_each(payload, '$.items')` | `jsonb_array_elements(payload -> 'items')` | `json_each(payload, '$.items')` |
| Membangun objek | `json_object('a', 1)` | `jsonb_build_object('a', 1)` | `json_object('a', 1)` |
| Mengumpulkan nilai ke array | `json_group_array(x)` | `jsonb_agg(x)` | `json_group_array(x)` |
| Kunci hilang atau JSON `null` | NULL | NULL | NULL |

Dua perbedaan layak dilihat dua kali. `qty * price` berjalan di SQLite karena `->>` mempertahankan angkanya, tetapi di PostgreSQL dan DuckDB ia gagal dengan `text * text` sampai Anda melakukan cast: kegagalan yang jelas dan mudah diperbaiki. Yang diam-diam: di PostgreSQL, `payload ->> '$.user.id'` mengembalikan **NULL untuk setiap baris**, tanpa error, karena sintaks path `$.user.id` bukan milik PostgreSQL (ia mencari kunci yang namanya persis `$.user.id`). Query yang dipindahkan antar mesin bisa mengembalikan kolom kosong dan lolos semua pemeriksaan sintaks.

**Kebiasaan.** Periksa `json_valid(payload)` sebelum mengurai: satu baris yang rusak membuat seluruh query gagal (`malformed JSON` di SQLite). Di PostgreSQL pilih `jsonb`, yang diurai sekali dan bisa di-index, daripada `json`, yang disimpan sebagai teks. Terutama, **urai sekali, lalu pakai kolom bertipe**: model staging (Modul 2.3) mengubah JSON menjadi kolom dengan tipe sebenarnya, dan semua yang di hilir menanyakan kolom itu, bukan teksnya.

> 🛠 **Coba sendiri (25 menit, SQL Sandbox dengan dataset app_events).** Pilih dataset *Event aplikasi (payload JSON)* dan selesaikan **j-1** (ambil `user.id` dan `user.plan` dari payload), **j-2** (event per perangkat, dengan perangkat yang hilang ditampilkan sebagai `unknown`), **j-3** (satu baris per item beserta total barisnya), dan **j-4** (omzet per paket). Untuk j-3, pakai dulu join biasa lalu `LEFT JOIN`, dan hitung baris yang dikembalikan tiap versi. Lalu, di editor, coba `SELECT typeof(payload ->> '$.user.id') AS id_type, typeof(payload ->> '$.user.plan') AS plan_type FROM events` untuk membandingkan tipe hasil ekstraksinya (seharusnya Anda melihat `integer` dibanding `text`, dan `null` saat `plan` kosong).
>
> **Seharusnya Anda melihat:** j-1 mengembalikan 7 baris dengan plan NULL untuk event 6; j-2 mengembalikan android 2, ios 2, unknown 2, web 1; j-3 mengembalikan 4 baris (event 1, 1, 3, dan 7), karena event 2, 4, 5, dan 6 tidak punya item; j-4 mengembalikan free 50000 dan pro 310000. Join biasa memberi 4 baris untuk j-3 dan `LEFT JOIN` memberi 8: 4 baris yang sama ditambah satu baris bernilai kosong untuk tiap event 2, 4, 5, dan 6.

:::ask Anda menghitung event dengan `FROM events e, json_each(e.payload, '$.items')` dan sebagian event hilang dari hasil. Mengapa?
@options
json_each menghapus baris yang sudah selesai dibacanya
event yang punya item dihitung dua kali menurut definisi
* event ber-array kosong menghasilkan nol baris
@why
Join biasa dengan json_each menghasilkan satu baris per elemen array, jadi event tanpa item tidak punya pasangan dan menghilang. Pakai LEFT JOIN saat menghitung event, bukan item.
:::

## @part Performa: cara join berjalan

## @lesson Bagaimana join benar-benar berjalan, dan mengapa statistik lama berbahaya {optional}
Anda menulis `JOIN`. Database lalu memilih **cara** mengerjakannya. Hanya ada tiga cara, dan setelah Anda mengenalnya, rencana query yang lambat mulai masuk akal. Ini materi tambahan: lewati pada putaran pertama kalau Anda mau.

### Tiga cara mencocokkan dua daftar

Anda punya daftar pesanan dan daftar pelanggan di kertas. Anda harus menulis nama pelanggan di setiap pesanan. Bagaimana caranya?

- **Cari satu per satu (nested loop).** Ambil satu pesanan, cari pelanggannya, ambil pesanan berikutnya. Sempurna untuk 5 pesanan. Buruk untuk 5 juta, kecuali daftar pelanggan punya index, dan itu pun masih berupa banyak perjalanan kecil.
- **Buat daftar cepat dulu (hash join).** Taruh daftar yang lebih kecil di memori, dalam kotak menurut nomor pelanggan. Lalu lewati daftar besar satu kali, dan buka kotak yang tepat setiap kali. Ini cara yang biasa untuk dua tabel besar.
- **Urutkan keduanya lalu berjalan bersama (sort-merge join).** Urutkan kedua daftar menurut nomor pelanggan lalu telusuri keduanya dengan dua jari. Bagus kalau sudah terurut, atau kalau tidak ada yang muat di memori.

| Nama di rencana query | Baik ketika | Menjadi masalah ketika |
|---|---|---|
| Nested Loop | satu sisi punya sedikit baris dan sisi lain punya index | database **mengira** ada 10 baris, padahal ada 5 juta |
| Hash Join | dua tabel besar, digabung dengan `=` | sisi yang lebih kecil tidak muat di memori: ia **spill** ke disk (`Batches: 16` di rencana PostgreSQL) |
| Merge Join | kedua sisi sudah terurut | keduanya harus diurutkan dulu, hanya untuk query ini |

### Database menebak, dan tebakannya bisa basi

Cara mana yang paling murah tergantung pada jumlah baris. Database tidak bisa menghitungnya untuk setiap query, jadi ia menyimpan catatan: **statistik**. Bagian yang membaca catatan itu dan memilih rencana termurah disebut **cost-based optimizer**.

Setelah pemuatan besar, catatannya basi. Database masih percaya tabelnya berisi 10 baris, memilih "cari satu per satu", dan query dua detik Anda berjalan satu jam. Perbaikannya satu kata:

```sql
ANALYZE orders;     -- hitung lagi dan tulis catatan baru
```

Di `EXPLAIN ANALYZE`, bandingkan `rows=` pada tebakan dengan `rows=` pada bagian actual. Kalau bedanya 1.000 kali, mulailah dengan `ANALYZE`. (Di Materi 15 Anda melakukannya dengan query lambat sungguhan.)

### Versi lama sebuah baris: VACUUM

PostgreSQL tidak menimpa baris saat `UPDATE`. Ia menulis versi baru dan menyimpan yang lama untuk sementara, supaya orang yang masih membaca melihat gambaran yang tetap (ini disebut **MVCC**). Versi lama itu adalah **baris mati (dead row)**. `VACUUM` membebaskan ruangnya lagi. PostgreSQL melakukannya sendiri (`autovacuum`), tetapi tabel yang menerima ratusan ribu update sehari bisa tumbuh lebih cepat daripada pembersihannya. Akibatnya setiap full scan lebih banyak membaca baris mati.

:::ask Sebuah query cepat kemarin. Tadi malam Anda memuat 5 juta baris. Hari ini butuh satu jam, dan rencananya menunjukkan nested loop yang memperkirakan 10 baris. Apa yang Anda coba dulu?
@options
tulis ulang seluruh query dengan join baru
* jalankan `ANALYZE` agar tebakannya baru lagi
beli server database dengan memori lebih
@why
Rencananya memperkirakan 10 baris dan mendapat jutaan: statistiknya berasal dari sebelum pemuatan. `ANALYZE` memperbaruinya, lalu optimizer dapat memilih hash join sendiri.
:::

### Satu query lambat, diperbaiki

Anda tahu dari Materi 7 bahwa fungsi di sekeliling kolom menyembunyikan index. Pewawancara memakai kata **sargable** untuk kondisi yang **bisa** memakai index. Di sini kesalahan yang sama tersembunyi di dalam subquery yang berjalan lagi untuk setiap pelanggan:

```sql
-- LAMBAT: sekitar 32 detik pada 300.000 pesanan di SQLite
SELECT c.customer_id, c.city,
       (SELECT SUM(o.total_idr) FROM orders o
        WHERE o.customer_id = c.customer_id
          AND strftime('%Y-%m', o.order_ts) = '2026-01'
          AND LOWER(o.status) = 'paid') AS jan_paid_idr
FROM customers c;

-- CEPAT: sekitar 19 ms pada data yang sama
WITH jan_paid AS (
    SELECT customer_id, SUM(total_idr) AS jan_paid_idr
    FROM orders
    WHERE status = 'paid'
      AND order_ts >= '2026-01-01T00:00:00'
      AND order_ts <  '2026-02-01T00:00:00'
    GROUP BY customer_id
)
SELECT c.customer_id, c.city, COALESCE(j.jan_paid_idr, 0) AS jan_paid_idr
FROM customers c
LEFT JOIN jan_paid j ON j.customer_id = c.customer_id;
```

Dua perubahan yang membuatnya cepat: kolom berdiri **sendiri** di `WHERE` (jadi index pada `status, order_ts, customer_id` bisa dipakai), dan pesanan dijumlahkan **satu kali**, bukan sekali per pelanggan.

> 🛠 **Coba sendiri (20 menit, Python dengan `sqlite3`).** Bangun tabel uji: 2.000 pelanggan dan 300.000 pesanan dengan `order_ts` acak antara 2025-07-01 dan 2026-06-30 (teks ISO), status acak (`paid` tiga kali lebih mungkin daripada `cancelled` atau `refunded`) dan nominal acak, lalu buat index `(status, order_ts, customer_id)` sebelum menjalankan `ANALYZE`. Jalankan `EXPLAIN QUERY PLAN` pada query lambat dan cepat di atas, lalu temukan baris untuk `orders` di masing-masing. Setelah itu ukur waktu keduanya dan pastikan totalnya sama.
>
> **Seharusnya Anda melihat:** plan yang lambat berbunyi `CORRELATED SCALAR SUBQUERY` dan `SCAN o`: scan penuh atas pesanan untuk setiap 2.000 pelanggan, karena fungsi pada `order_ts` dan `status` menyembunyikan kolomnya dari index. Plan yang cepat berbunyi `SEARCH orders USING INDEX ix_orders (status=? AND order_ts>? AND order_ts<?)`. Keduanya memberi total yang sama (`3192691000` pada data yang diukur di sini, `random.seed(7)`), dalam sekitar `31` sampai `33` detik versus `18` sampai `19` ms. Angka Anda akan sedikit berbeda dengan data acak Anda sendiri; selisihnya tidak. Diukur dengan SQLite 3.46.

:::ask Klausa WHERE mana yang memungkinkan database memakai index pada `order_date`?
@options
* order_date >= '2026-01-01' AND order_date < '2027-01-01'
strftime('%Y', order_date) = '2026'
substr(order_date, 1, 4) = '2026'
@why
Predikat bersifat sargable jika mesin bisa langsung mencari di index. Fungsi yang membungkus kolom memaksanya menghitung fungsi itu untuk setiap baris. Rentang biasa pada kolom polos menjaga index tetap berguna.
:::

## @part SQL Server dan T-SQL

## @lesson SQL Server dan T-SQL: dialek yang diharapkan banyak lowongan {optional}
Alat data Microsoft ada di mana-mana di pasar kerja ini: dari 1.134 lowongan data engineering di TalentHub (2026-07-23 sampai 2026-11-21), **53,9%** menyebut setidaknya satu dari Azure, SQL Server, SSIS (*SQL Server Integration Services*, alat ETL milik Microsoft), Power BI, Fabric, atau Synapse, dan **10,8%** meminta SQL Server atau T-SQL secara eksplisit. Bank dan perusahaan lama sering menyimpan logika bisnis bertahun-tahun di **stored procedure** SQL Server dan paket SSIS, dan data engineer baru diharapkan bisa membacanya, memperbaikinya, dan suatu saat memindahkannya. Anda sudah menguasai SQL: `SELECT`, join, `GROUP BY`, dan window function bekerja sama di **T-SQL** (Transact-SQL, dialek SQL Server, Azure SQL, Synapse, dan Fabric Warehouse). Pelajaran ini adalah daftar pendek perbedaan yang sering menjebak.

**Jalankan di laptop Anda, gratis.** Edisi Developer SQL Server berjalan di Docker:

```bash
docker run -d --name mssql -e "ACCEPT_EULA=Y" -e "MSSQL_SA_PASSWORD=Kopiku#Dev2026" \
  -p 1433:1433 mcr.microsoft.com/mssql/server:2025-latest
docker exec -it mssql /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P 'Kopiku#Dev2026' -C
```

Microsoft meminta RAM minimal 2 GB, dan password harus minimal delapan karakter dari tiga kelompok: huruf besar, huruf kecil, angka, simbol (jika tidak, container berhenti). `-C` mempercayai sertifikat self-signed server, karena tool ODBC 18 mengenkripsi koneksi secara default. Di dalam `sqlcmd`, perintah dijalankan saat Anda mengetik `GO` di barisnya sendiri: `GO` mengakhiri sebuah **batch**, dan ia perintah milik tool, bukan bagian T-SQL. Diukur: image-nya 2,2 GB, diterbitkan untuk amd64 (prosesor Intel dan AMD), dan container baru menjawab query setelah sekitar 7 detik, memakai sekitar 640 MB memori saat diam.

**Perbedaan yang penting:**

| Yang Anda kenal (PostgreSQL, DuckDB, SQLite) | T-SQL | Catatan |
|---|---|---|
| `LIMIT 10` | `TOP (10)`, atau `ORDER BY ... OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY` | `LIMIT` adalah syntax error |
| `QUALIFY ROW_NUMBER() OVER (...) = 1` (DuckDB) | beri nomor baris di CTE, lalu `WHERE rn = 1` | tidak ada `QUALIFY` (sama seperti PostgreSQL/SQLite) |
| `'a' \|\| 'b'` | `'a' + 'b'` atau `CONCAT('a', 'b')` | `'a' + NULL` hasilnya `NULL`; `CONCAT` melewati `NULL`. `\|\|` berlaku mulai SQL Server 2025 |
| `COALESCE(x, 0)` | sama, atau `ISNULL(x, 0)` | |
| `7 / 2` | `3` | pembagian integer, seperti PostgreSQL dan SQLite; DuckDB memberi `3.5` |
| `to_date(s, 'DD/MM/YYYY')` (PostgreSQL) / `strptime(s, '%d/%m/%Y')` (DuckDB) | `TRY_CONVERT(date, s, 103)` | nomor style: `126` adalah ISO 8601, `103` adalah dd/mm/yyyy; `TRY_` mengembalikan `NULL` alih-alih gagal |
| `NOW()`, `d + INTERVAL '1 day'` (PostgreSQL/DuckDB) / `date(d, '+1 day')` (SQLite) | `GETDATE()`, `DATEADD(day, 1, d)`, `DATEDIFF(day, a, b)` | |
| `"order"` | `[order]` | kurung siku mengutip nama |
| `CREATE TEMP TABLE t` | `#t` (sesi Anda), `##t` (semua orang) | |
| `string_agg(x, ',' ORDER BY x)` (PostgreSQL/DuckDB) / `group_concat(x, ',')` (SQLite) | `STRING_AGG(x, ',') WITHIN GROUP (ORDER BY x)` | |
| `TEXT` | `NVARCHAR(n)` dengan literal `N'...'` | `N` berarti Unicode: `DATALENGTH(N'abc')` adalah 6 byte |
| `CREATE OR REPLACE` (PostgreSQL/DuckDB) | `CREATE OR ALTER` | untuk procedure, view, dan function |

**Collation: perbedaan yang mengubah angka diam-diam.** **Collation** menentukan cara teks dibandingkan. Default SQL Server (`SQL_Latin1_General_CP1_CI_AS`, diukur) **tidak peka huruf besar-kecil** (`CI`) dan peka aksen (`AS`), sehingga `status <> 'cancelled'` juga mengecualikan `CANCELLED` dan `Cancelled`. DuckDB, PostgreSQL, Spark, dan Snowflake membandingkan dengan peka huruf besar-kecil secara default, sehingga `WHERE` yang sama tetap menyimpan baris itu. Pada data kursus, query yang sama memberi Rp 100.360.000 di SQL Server dan Rp 101.925.000 di DuckDB untuk 10 sampai 12 Januari. Saat Anda memindahkan job SQL Server ke lakehouse, normalkan teks (`lower(trim(status))`) sebelum membandingkan, atau angka hasil migrasi tidak akan cocok dan tidak ada yang tahu sebabnya.

**Stored procedure.** Procedure adalah T-SQL bernama dengan parameter, disimpan di database dan dijalankan dengan `EXEC`. Pipeline lama sering berupa rangkaian procedure yang dijadwalkan SQL Server Agent, SSIS, atau Data Factory (Materi 12 Modul 2.6). Procedure pemuatan yang aman terlihat seperti ini:

```sql
CREATE OR ALTER PROCEDURE dbo.usp_load_daily_revenue @day DATE
AS
BEGIN
    SET NOCOUNT ON;      -- tanpa pesan "(1 row affected)"
    SET XACT_ABORT ON;   -- error apa pun membatalkan seluruh transaksi
    BEGIN TRAN;
    MERGE daily_revenue AS t
    USING (SELECT ... WHERE order_ts >= @day AND order_ts < DATEADD(day, 1, @day) ...) AS s
    ON t.order_date = s.order_date
    WHEN MATCHED THEN UPDATE SET orders = s.orders, revenue_idr = s.revenue_idr
    WHEN NOT MATCHED BY TARGET THEN INSERT (order_date, orders, revenue_idr)
        VALUES (s.order_date, s.orders, s.revenue_idr);   -- MERGE wajib diakhiri titik koma
    COMMIT;
END;
```

**DDL, DML, DCL, dan TCL.** *Fundamentals of Data Engineering* membagi perintah SQL menjadi empat jenis, dan T-SQL punya keempatnya: **DDL** mendefinisikan objek (`CREATE`, `ALTER`, `DROP`), **DML** membaca dan mengubah baris (`SELECT`, `INSERT`, `UPDATE`, `DELETE`, `MERGE`), **DCL** mengatur akses (`GRANT`, `REVOKE`, dan di SQL Server juga `DENY`, yang mengalahkan grant apa pun), dan **TCL** mengatur transaksi (`BEGIN TRAN`, `COMMIT`, `ROLLBACK`). Procedure di atas memakai DML di dalam TCL; Modul 2.6 akan membahas DCL untuk role warehouse.

> 🛠 **Coba sendiri (30 menit, Docker dan `sqlcmd`).** Jalankan SQL Server seperti di atas dan salin datanya: `docker cp data/orders.csv mssql:/tmp/orders.csv`. Buat database `kopiku` dan tabel `raw_orders` dengan enam kolom file itu, semuanya `NVARCHAR(50)`, lalu muat dengan `BULK INSERT raw_orders FROM '/tmp/orders.csv' WITH (FORMAT = 'CSV', FIRSTROW = 2)`. Hitung baris yang `total_idr`-nya hanya angka (`NOT LIKE '%[^0-9]%'`) dan `order_ts`-nya bisa dikonversi dengan style 126. Jika jawabannya mengejutkan, cari tahu sebabnya sebelum lanjut. Lalu buat `daily_revenue (order_date DATE PRIMARY KEY, orders INT, revenue_idr BIGINT)`, lengkapi procedure di atas untuk pesanan yang tidak dibatalkan, dan jalankan untuk 10, 11, dan 12 Januari, dua kali. Terakhir, coba `LIMIT` dan `QUALIFY` pada `raw_orders`.
>
> **Seharusnya Anda melihat:** `3634` baris dimuat, tetapi `0` yang bersih: file-nya mengakhiri baris dengan `\r\n`, sehingga setiap `total_idr` menyimpan `\r` yang tak terlihat dan tidak ada total yang "hanya angka". Tambahkan `ROWTERMINATOR = '0x0d0a'`, muat ulang, dan Anda mendapat `3539`. Style 126 membaca `3593` timestamp dan style 103 sisanya, `41`. Setelah kedua run, `daily_revenue` berisi `3` hari dan `100360000` (`109`, `108`, dan `93` pesanan): menjalankan dua kali tidak mengubah apa pun. `LIMIT 3` gagal dengan `Incorrect syntax near '3'`, `QUALIFY` dengan `Incorrect syntax near 'ROW_NUMBER'`. Diukur pada SQL Server 2025 (17.0) di Docker. Hentikan sesudahnya dengan `docker rm -f mssql`; image-nya tetap ada sampai Anda menjalankan `docker rmi`.

:::ask Di SQL Server dengan collation bawaan, `WHERE status <> 'cancelled'` dijalankan pada baris berisi 'Cancelled' dan 'CANCELLED'. Apa yang terjadi?
@options
keduanya dipertahankan, karena teksnya tidak persis sama
* keduanya dikeluarkan: collation tak peka huruf besar
query gagal dengan error collation
@why
Collation bawaan SQL Server tidak peka huruf besar-kecil (CI), jadi 'cancelled', 'Cancelled', dan 'CANCELLED' dianggap sama. PostgreSQL dan DuckDB membandingkan secara peka huruf, sehingga query yang sama menghitung berbeda di sana.
:::

## @part Dua orang sekaligus, dan wawancara

## @lesson Dua orang, satu baris: transaksi dan lock
Sampai sekarang Anda sendirian di database. Di perusahaan sungguhan, seorang kasir, sebuah aplikasi, dan pipeline Anda menyentuh tabel yang sama di detik yang sama. Beberapa kesalahan data yang paling mahal terjadi tepat di situ, dan **tidak ada pesan error**. Materi ini membuatnya terjadi di depan Anda.

### Transaksi: semuanya, atau tidak sama sekali

**Transaksi** adalah sekelompok perubahan yang menjadi satu. Sebuah penjualan mengubah dua tabel: pesanan ditulis dan stok berkurang. Kalau komputer mati di antara keduanya, Anda punya pesanan tanpa kopi.

```sql
BEGIN;
INSERT INTO orders (order_id, product, qty) VALUES (501, 'Gayo', 1);
UPDATE stock SET qty = qty - 1 WHERE product = 'Gayo';
COMMIT;      -- kedua perubahan menjadi nyata, bersama-sama
```

- `COMMIT` membuat semua perubahan final.
- `ROLLBACK` membuang semuanya, seolah tidak terjadi apa-apa. Database melakukannya sendiri kalau koneksi putus sebelum `COMMIT`.

Pewawancara menyebut empat janji transaksi sebagai **ACID**. Dalam kata sederhana:

| Huruf | Nama | Janjinya |
|---|---|---|
| A | Atomicity | Semua perubahan, atau tidak satu pun |
| C | Consistency | Aturan tabel (key, NOT NULL, CHECK) berlaku sebelum dan sesudahnya |
| I | Isolation | Orang lain tidak melihat pekerjaan Anda yang setengah jadi |
| D | Durability | Setelah `COMMIT`, data selamat dari mati listrik |

### Update yang hilang

:::talk Sepuluh kantong kopi
@teacher Stok Gayo ada 10. Ani dan Budi masing-masing menjual satu kantong, pada saat yang sama. Program mereka membaca stok, menguranginya satu di Python, lalu menulis hasilnya kembali.
@ask Keduanya membaca 10 sebelum salah satunya menulis. Berapa stok sesudahnya?
@choice 8, karena dua kantong terjual | Itu kenyataannya, tetapi bukan isi tabelnya. Lihat apa yang ditulis masing-masing: keduanya menghitung dari 10. Coba lagi.
@choice * 9: keduanya menulis 9, dan satu penjualan hilang | Ya. Tulisan kedua menutupi yang pertama. Database melakukan persis yang diperintahkan, jadi tidak ada error. Ini disebut lost update.
@choice 10, karena kedua tulisan saling membatalkan | Keduanya menulis 9, jadi angkanya memang turun, tetapi hanya satu. Coba lagi.
@teacher Lihat baris demi baris di bawah. Hal yang sama terjadi pada dua pipeline yang membaca sebuah total lalu menulisnya kembali.
:::

:::trace Satu penjualan hilang
@code
stock = 10
ani_read = stock
budi_read = stock
stock = ani_read - 1
stock = budi_read - 1
print(stock)
@notes
3 | Budi membaca **sebelum** Ani menulis. Ia juga melihat 10.
5 | Budi menulis jawabannya sendiri, dihitung dari 10 yang lama. Penjualan Ani tertutup.
6 | Dua kantong hilang dari rak. Komputer bilang satu.
:::

### Tiga cara memperbaikinya

**1. Biarkan database yang menghitung.** Satu perintah membaca dan menulis dalam satu gerakan, dan database hanya mengizinkan satu orang mengubah sebuah baris pada satu waktu. Ini pilihan pertama setiap kali memungkinkan:

```sql
UPDATE stock SET qty = qty - 1 WHERE product = 'Gayo';
```

**2. Kunci barisnya selama Anda berpikir.** Kadang Python harus memutuskan sesuatu di antara membaca dan menulis. Kalau begitu, katakan saat membaca:

```sql
BEGIN;
SELECT qty FROM stock WHERE product = 'Gayo' FOR UPDATE;   -- sekarang orang lain tidak bisa mengubah baris ini
-- ... putuskan ...
UPDATE stock SET qty = 9 WHERE product = 'Gayo';
COMMIT;                                                     -- kuncinya dilepas
```

`SELECT ... FOR UPDATE` milik Budi sekarang **menunggu** sampai Ani commit, lalu membaca 9, bukan 10.

**3. Biarkan database menolak, lalu coba lagi.** Dengan isolation level yang lebih ketat (di bawah), PostgreSQL menghentikan tulisan kedua dengan `could not serialize access due to concurrent update`. Program Anda harus menjalankan seluruh transaksi itu lagi.

:::drill sql Biarkan database yang menghitung
Harga produk `1` naik 5000 rupiah. Tulis satu `UPDATE` pada `products` yang aman saat dua orang melakukannya bersamaan: hitung dari kolomnya sendiri, jangan menulis angka jadinya.
@data kopiku
@verify
SELECT product_id, price_idr FROM products ORDER BY product_id
@starter
-- tulis perintah Anda di bawah baris ini

@check
/price_idr\s*=\s*price_idr\s*\+/ ## Hitung dari kolomnya: `price_idr = price_idr + ...`.
/where/ ## Ubah hanya produk 1: Anda butuh WHERE.
@hint
`UPDATE products SET price_idr = price_idr + 5000 WHERE ...`
@solution
UPDATE products SET price_idr = price_idr + 5000 WHERE product_id = 1;
:::

### Deadlock: saling menunggu

Ani sudah mengubah baris Gayo dan sekarang ingin Toraja. Budi sudah mengubah Toraja dan sekarang ingin Gayo. Keduanya menunggu, selamanya. PostgreSQL menyadarinya setelah sekitar satu detik dan menghentikan salah satunya dengan `deadlock detected`; yang lain berjalan terus.

Dua kebiasaan mencegah sebagian besar deadlock: selalu ubah baris **dalam urutan yang sama** (misalnya diurutkan menurut key), dan buat transaksi yang **singkat**. Karena tetap bisa terjadi, program yang dihentikan harus mencoba lagi.

:::ask Dua job mengubah banyak produk bersamaan, dan kadang satu berhenti dengan `deadlock detected`. Apa yang membantu?
@options
beri server database lebih banyak memori
* buat kedua job mengubah menurut urutan id
beri jeda satu detik di antara setiap update
@why
Deadlock butuh dua job yang mengambil lock yang sama dalam urutan berbeda. Dengan urutan yang sama, job kedua hanya menunggu sebentar lalu berjalan. Jeda membuat lock bertahan lebih lama, dan itu lebih buruk.
:::

### Dua kali membaca, dua jawaban

Laporan Anda membaca tabel stok dua kali dalam satu transaksi: sekali untuk total, sekali untuk rincian. Di antara keduanya, seseorang melakukan commit. Apakah kedua bacaan itu cocok? Itu tergantung **isolation level**:

| Level di PostgreSQL | Apa yang Anda lihat | Dipakai untuk |
|---|---|---|
| `READ COMMITTED` (bawaan) | Setiap perintah melihat data commit terbaru. Dua bacaan bisa berbeda. | Pekerjaan singkat dan biasa |
| `REPEATABLE READ` | Sebuah foto dari perintah pertama: setiap bacaan melihat saat yang sama. | Laporan, dan menyalin beberapa tabel yang harus cocok |
| `SERIALIZABLE` | Hasilnya seolah transaksi berjalan satu per satu. Sebagian ditolak dan harus diulang. | Aturan uang yang melibatkan beberapa baris |

Namanya sama di database lain, tetapi rinciannya berbeda. Periksa manual database yang Anda pakai.

### Artinya untuk pipeline Anda

- **Salin tabel yang saling terkait dalam satu transaksi `REPEATABLE READ`.** Kalau tidak, Anda menyalin `orders` pukul 01.00 dan `order_items` pukul 01.05, dan sebagian item milik pesanan yang tidak Anda punya.
- **Muat dalam satu transaksi.** Hapus satu hari dan masukkan satu hari di antara satu `BEGIN` dan `COMMIT`. Pembaca melihat hari yang lama atau yang baru, tidak pernah hari yang kosong.
- **Jangan pernah membiarkan transaksi terbuka.** `SELECT` pun memegang lock ringan sampai transaksinya selesai. `ALTER TABLE` harus menunggunya, dan semua yang datang setelah `ALTER TABLE` ikut menunggu: seluruh toko berhenti karena satu notebook dibiarkan terbuka. Cari `idle in transaction` di `pg_stat_activity`.
- **Atur `lock_timeout` sebelum mengubah tabel yang sibuk.** `SET lock_timeout = '2s';` membuat `ALTER TABLE` Anda menyerah, bukan menghentikan semua orang.

> 🛠 **Coba (20 menit, PostgreSQL).** Jadilah dua orang sekaligus. Jalankan PostgreSQL di Docker (container yang sama dengan lab modul ini), lalu jalankan skrip `labs/tryit/two_people.py`. Kalau Docker bilang nama `kopiku-pg` sudah dipakai, Anda sudah punya container-nya: `docker start kopiku-pg`. Skrip itu membuka dua koneksi, Ani dan Budi, dan menunjukkan lima situasi di materi ini. **Sebelum menjalankannya**, buka filenya, baca setiap bagian, dan tulis angka yang Anda perkirakan.
> ```bash
> docker run -d --name kopiku-pg -e POSTGRES_PASSWORD=dev -p 5432:5432 pgvector/pgvector:pg16 -c wal_level=logical
> export DATABASE_URL=postgresql://postgres:dev@localhost:5432/postgres
> pip install "psycopg[binary]"
> python3 labs/tryit/two_people.py
> ```
>
> **Seharusnya Anda melihat:** stok `9` di bagian 1 (satu penjualan hilang) dan `8` di bagian 2. Di bagian 3 Budi menunggu `1.0 s` dan melihat `9`. Di bagian 4 salah satunya mendapat `deadlock detected`, dan stoknya `9 and 9`: hanya satu dari dua transaksi yang terhitung, secara utuh. Di bagian 5 `READ COMMITTED` membaca `20` lalu `10`, dan `REPEATABLE READ` membaca `20` dua kali. Diukur dengan PostgreSQL 16 dan psycopg 3.3.

:::ask Anda menyalin `orders` dan `order_items` dari database toko setiap malam. Sebagian item tidak punya pesanan. Apa perbaikannya?
@options
salin kedua tabel bersamaan dalam dua job
hapus item tanpa pesanan setelah data dimuat
* baca keduanya dalam satu transaksi `REPEATABLE READ`
@why
Toko tetap berjualan saat Anda menyalin. Satu transaksi `REPEATABLE READ` memberi Anda foto dari satu saat, jadi kedua tabel cocok. Menghapus item hanya menyembunyikan penjualan yang nyata.
:::

## @lesson Wawancara SQL: dengarkan polanya dalam pertanyaan
Wawancara SQL terlihat seperti pertanyaan yang tidak ada habisnya. Sebenarnya tidak. Sebagian besar adalah satu dari tujuh pola dengan baju yang berbeda, dan tiga di antaranya sudah Anda kenal dari modul ini. Satu lagi datang di Modul 1.4. Di materi ini Anda belajar **mendengar** polanya, dan melatih tiga sisanya.

| Kalau Anda mendengar... | Polanya | Di mana |
|---|---|---|
| "status terbaru setiap pesanan", "hapus duplikat" | `ROW_NUMBER()` per key, ambil nomor 1. Urutkan menurut waktu **dan** id yang unik, atau waktu yang sama memberi pemenang acak | Materi 3 |
| "kunjungan, baru lagi setelah 30 menit diam" | `LAG`, tandai awal baru, jumlah berjalan | Materi 4 |
| "deretan terpanjang", "hari berturut-turut" | hari yang `DISTINCT` dulu, lalu tanggal dikurangi nomor baris | Materi 4 |
| "harga atau tier pada saat itu" | join dengan rentang tanggal (as-of) | Modul 1.4, Materi 5 |
| "setiap hari", "juga hari tanpa penjualan" | kalender dulu, lalu `LEFT JOIN` | di sini, 1 |
| "berapa yang kembali?" | hari pertama per orang, lalu selisih hari | di sini, 2 |
| "total dari dua tabel rincian" | jumlahkan masing-masing dulu, lalu join | di sini, 3 |

### Sebelum mengetik: tiga kalimat dengan suara

Pewawancara mendengarkan cara Anda berpikir. Ucapkan tiga kalimat ini dulu. Kalimat itu juga menyelamatkan Anda dari query yang salah:

1. "Hasilnya punya **satu baris per** ..."
2. "Kalau dua baris sama, saya memilih menurut ..."
3. "Nilai yang kosong atau hari yang kosong menjadi ..."

### 1. Setiap hari, juga yang kosong

:::talk Selasa yang hilang
@teacher Manajer Anda meminta jumlah pesanan per hari dari 10 sampai 16 Januari. Anda menulis `GROUP BY order_date`, dan hasilnya hanya 3 baris.
@ask Di mana empat hari lainnya?
@choice Database mengalami error pada hari-hari itu | Tidak ada yang salah dengan datanya. Pikirkan dari apa `GROUP BY` membuat kelompok. Coba lagi.
@choice * Tidak ada pesanan, jadi tidak ada baris untuk dikelompokkan | Ya. `GROUP BY` tidak bisa mengarang hari yang tidak ada di tabel. Anda harus membawa harinya sendiri.
@choice `GROUP BY` menampilkan paling banyak tiga kelompok | Tidak ada batas seperti itu. Coba lagi.
@teacher Kalender berisi semua hari diletakkan di sisi kiri, dan pesanan digabungkan kepadanya. Rata-rata "7 hari" juga salah tanpa ini: pembaginya menjadi 3.
:::

:::sqlsteps Kalender dulu
@data kopiku
@stage 1. Hanya hari yang punya pesanan
SELECT order_date AS day, COUNT(*) AS orders FROM orders WHERE order_date BETWEEN '2026-01-10' AND '2026-01-16' GROUP BY order_date ORDER BY day
@say
Tiga baris. Empat hari yang sepi tidak terlihat.
@stage 2. Kalender: CTE rekursif membuat setiap hari
WITH RECURSIVE cal(day) AS (SELECT '2026-01-10' UNION ALL SELECT date(day, '+1 day') FROM cal WHERE day < '2026-01-16') SELECT day FROM cal
@say
Tujuh baris, satu per hari. Tidak perlu ada pesanan.
@stage 3. Gabungkan pesanan ke kalender, lalu hitung
WITH RECURSIVE cal(day) AS (SELECT '2026-01-10' UNION ALL SELECT date(day, '+1 day') FROM cal WHERE day < '2026-01-16') SELECT cal.day, COUNT(o.order_id) AS orders FROM cal LEFT JOIN orders o ON o.order_date = cal.day GROUP BY cal.day ORDER BY cal.day
@say
`COUNT(o.order_id)` hanya menghitung pesanan yang nyata, jadi hari kosong memberi 0. `COUNT(*)` akan memberi 1, karena baris kalendernya sendiri ada.
:::

:::drill sql Omzet setiap hari
Tampilkan `day` dan `revenue_idr` untuk **setiap** hari dari `2026-01-15` sampai `2026-01-20`, urut tanggal. Omzet adalah `SUM(qty * unit_price_idr)` dari semua pesanan hari itu, apa pun statusnya. Hari tanpa pesanan menampilkan `0`, bukan NULL.
@data kopiku
@names
@ordered
@starter
WITH RECURSIVE cal(day) AS (
  SELECT '2026-01-15'
  UNION ALL
  SELECT date(day, '+1 day') FROM cal WHERE day < '2026-01-20'
)
-- tulis SELECT Anda di bawah baris ini

@check
/left\s+join/ ## Mulai dari kalender dan pakai `LEFT JOIN`, supaya hari kosong tetap ada.
/coalesce|ifnull/ ## Ubah NULL di hari kosong menjadi 0 dengan `COALESCE`.
@hint
`FROM cal LEFT JOIN orders o ON ... LEFT JOIN order_items i ON ...`, lalu `COALESCE(SUM(...), 0)` dan `GROUP BY cal.day`.
@solution
WITH RECURSIVE cal(day) AS (
  SELECT '2026-01-15'
  UNION ALL
  SELECT date(day, '+1 day') FROM cal WHERE day < '2026-01-20'
)
SELECT cal.day, COALESCE(SUM(i.qty * i.unit_price_idr), 0) AS revenue_idr
FROM cal
LEFT JOIN orders o ON o.order_date = cal.day
LEFT JOIN order_items i ON i.order_id = o.order_id
GROUP BY cal.day
ORDER BY cal.day;
:::

### 2. Siapa yang kembali?

**Retention** bertanya: dari orang-orang yang mulai bersama, berapa yang masih ada di hari ke-1, ke-2, ke-3? Kelompok yang mulai bersama disebut **cohort**. Dua langkah kecil: cari hari pertama setiap orang, lalu hitung selisih hari sejak hari itu.

:::drill sql Hitung siapa yang masih ada
Tabel `logins` berisi `user_id` dan `login_date`. Tampilkan `day_num` (jumlah hari sejak login **pertama** pengguna itu, bilangan bulat) dan `users` (berapa pengguna **berbeda** yang login pada nomor hari itu), urut menurut `day_num`. Hari 0 adalah login pertama itu sendiri.
@data logins
@names
@ordered
@starter
-- tulis query Anda di bawah baris ini

@check
/min\s*\(/ ## Cari hari pertama setiap pengguna dengan `MIN(login_date)`.
/count\s*\(\s*distinct/ ## Hitung pengguna yang berbeda: `COUNT(DISTINCT user_id)`.
@hint
Pertama sebuah CTE dengan `MIN(login_date)` per pengguna. Gabungkan kembali ke `logins`. Selisih hari dua tanggal: `CAST(julianday(a) - julianday(b) AS INTEGER)`.
@solution
WITH first_day AS (
  SELECT user_id, MIN(login_date) AS d0 FROM logins GROUP BY user_id
)
SELECT CAST(julianday(l.login_date) - julianday(f.d0) AS INTEGER) AS day_num,
       COUNT(DISTINCT l.user_id) AS users
FROM logins l JOIN first_day f ON f.user_id = l.user_id
GROUP BY day_num
ORDER BY day_num;
:::

Di wawancara, sebutkan juga langkah berikutnya: bagi dengan jumlah pengguna di hari 0 untuk mendapat persentase. Dan ingatkan soal cohort terbaru: orang yang mulai kemarin **belum mungkin** punya hari ke-7, jadi jangan tampilkan mereka sebagai 0%.

### 3. Total dari dua tabel rincian

Untuk setiap pelanggan Anda ingin uang untuk barang (di `order_items`, satu baris per item) dan ongkos kirim (di `orders`, satu baris per pesanan). Kalau join dulu lalu dijumlahkan, satu ongkir terhitung sekali **per item**. Jumlahkan dulu setiap tabel ke ukuran yang Anda butuhkan, baru join:

:::drill sql Barang dan ongkir, keduanya benar
Tampilkan `customer_id`, `goods_idr`, dan `shipping_idr` untuk setiap pelanggan yang punya pesanan (semua status), urut menurut `customer_id`. `goods_idr` adalah jumlah `qty * unit_price_idr`; `shipping_idr` adalah jumlah `shipping_fee_idr`, setiap pesanan dihitung sekali.
@data kopiku
@names
@ordered
@starter
-- tulis query Anda di bawah baris ini

@check
/group\s+by[\s\S]*group\s+by/ ## Anda butuh dua penjumlahan di dua ukuran: per pesanan dulu, lalu per pelanggan.
@hint
Buat CTE dengan satu baris per pesanan: `SELECT order_id, SUM(qty * unit_price_idr) AS goods FROM order_items GROUP BY order_id`. Gabungkan ke `orders` (sekarang satu baris ke satu baris), lalu kelompokkan per pelanggan.
@solution
WITH per_order AS (
  SELECT order_id, SUM(qty * unit_price_idr) AS goods FROM order_items GROUP BY order_id
)
SELECT o.customer_id, SUM(p.goods) AS goods_idr, SUM(o.shipping_fee_idr) AS shipping_idr
FROM orders o JOIN per_order p ON p.order_id = o.order_id
GROUP BY o.customer_id
ORDER BY o.customer_id;
:::

> 🛠 **Coba (30 menit, kertas dan SQL Sandbox).** Mainkan wawancaranya dengan diri sendiri, atau lebih baik dengan teman. Untuk setiap pertanyaan: ucapkan tiga kalimat itu, sebutkan polanya, dan baru setelah itu mengetik. Sepuluh menit per pertanyaan. (1) "Untuk setiap pelanggan, pesanan terakhir dan statusnya." (2) "Untuk pengguna 1 di `logins`, deretan hari berturut-turut terpanjang." (3) "Pesanan per hari di bulan Januari, juga hari tanpa pesanan, dan rata-rata per hari."
>
> **Seharusnya Anda melihat:** (1) 8 baris, satu per pelanggan yang pernah memesan; pelanggan 1 punya pesanan `115`, `shipped`. (2) `4` hari, dari 5 sampai 8 Maret. (3) 31 baris; rata-ratanya 18 / 31, sekitar `0.58` pesanan per hari. Kalau Anda mendapat 1,0, Anda membagi dengan hari yang punya pesanan.

:::ask "Tampilkan rata-rata pesanan per hari di bulan Januari." Beberapa hari tidak ada pesanan. Apa yang Anda lakukan dulu?
@options
* buat kalender dengan semua 31 hari Januari
kelompokkan pesanan per tanggal lalu ambil rata-rata
buang hari yang jumlahnya tidak biasa
@why
`GROUP BY` hanya mengembalikan hari yang ada di tabel, jadi rata-ratanya mengabaikan angka nol dan terlalu tinggi. Kalender mengembalikan hari-hari yang kosong.
:::

## @part Latihan dengan rencana yang lambat

## @lesson Klinik: lima query lambat dan rencananya
Di Materi 7 Anda belajar kata-kata dalam sebuah rencana. Seorang dokter tidak belajar dari kata-kata saja, tetapi dari pasien. Di sini ada lima. Masing-masing lambat karena alasan yang berbeda, dan bersama-sama mereka mewakili sebagian besar yang akan Anda temui di tempat kerja.

### Tiga pertanyaan untuk setiap rencana

Jangan membaca rencana dari baris pertama sampai terakhir. Ajukan tiga pertanyaan:

1. **Ke mana waktunya pergi?** Pada `actual time=6.1..24.1`, angka kedua adalah saat langkah itu selesai, dalam milidetik. Itu waktu **satu** putaran, jadi kalikan dengan `loops`. Di dalamnya juga ada waktu langkah-langkah di bawahnya.
2. **Di mana tebakannya salah?** Bandingkan `rows=` di kurung pertama (tebakan) dengan `rows=` di kurung kedua (kenyataan). Dua kali lipat itu wajar. Seribu kali lipat adalah jawaban Anda.
3. **Apa yang dibaca dengan sia-sia?** Cari `Rows Removed by Filter`, angka besar di `Buffers`, dan kata `Disk`.

:::talk 24 milidetik itu cepat, bukan?
@teacher Sebuah query butuh 1,3 detik. Anda mencari langkah yang lambat, dan di tengah rencana ada baris ini: `Seq Scan on orders o (actual time=6.118..24.058 rows=2 loops=60)`.
@ask Berapa lama langkah ini seluruhnya?
@choice 24 milidetik, jadi masalahnya ada di tempat lain | Itu satu putaran. Lihat kata terakhir di baris itu. Coba lagi.
@choice 60 milidetik, karena `loops=60` | `loops` bukan waktu. Ia mengatakan berapa kali langkah itu diulang. Coba lagi.
@choice * Sekitar 1,4 detik: 24 milidetik, 60 kali | Betul, itu hampir seluruh query. Tabelnya dibaca dari awal sampai akhir 60 kali. (Jamnya sendiri makan sedikit waktu, jadi jumlahnya bisa lebih besar dari total.)
@teacher Waktu kecil dengan banyak putaran adalah hal yang paling mudah terlewat dalam sebuah rencana. Selalu kalikan.
:::

:::drill python Temukan langkah dengan tebakan yang salah
Tulis `worst_guess(steps)`. `steps` adalah daftar `(name, guessed_rows, real_rows)`. Kembalikan nama langkah yang tebakan dan kenyataannya paling jauh berbeda, ke arah mana pun: ditebak 1 dan nyatanya 1000 sama buruknya dengan ditebak 1000 dan nyatanya 1. Hitung 0 sebagai 1, supaya Anda tidak pernah membagi dengan nol.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("worst_guess") ## Definisikan worst_guess(steps).
worst_guess([("scan", 200000, 200000), ("join", 1, 300000)]) == "join" ## Ditebak 1, dapat 300.000.
worst_guess([("scan", 1000, 1), ("join", 50, 100)]) == "scan" ## Terlalu tinggi juga salah: 1000 kali melawan 2 kali.
worst_guess([("scan", 100000, 300000), ("filter", 1, 50)]) == "filter" ## Bandingkan berapa kali lipat, bukan berapa baris.
worst_guess([("empty", 5, 0), ("scan", 10, 20)]) == "empty" ## Nol baris dihitung sebagai 1.
@hint
Untuk setiap langkah: `a, b = max(guess, 1), max(real, 1)`. Jaraknya `max(a, b) / min(a, b)`. Pakai itu sebagai `key` dari `max(steps, key=...)`.
@solution
def worst_guess(steps):
    def times_off(step):
        a, b = max(step[1], 1), max(step[2], 1)
        return max(a, b) / min(a, b)
    return max(steps, key=times_off)[0]
:::

### Buka kliniknya

Sekarang di komputer Anda sendiri, dengan PostgreSQL sungguhan. Skrip `labs/tryit/slow_clinic.py` membuat tabelnya (200.000 pelanggan, 400.000 pesanan) dan menunjukkan satu pasien setiap kali. Anda boleh mencoba obat apa pun: sesudahnya semuanya di-rollback, jadi Anda tidak bisa merusak apa-apa.

> 🛠 **Coba sendiri (40 menit, PostgreSQL).** Jalankan container yang sama seperti di Materi 13 (`docker start kopiku-pg`, atau baris `docker run` di sana), atur `DATABASE_URL`, lalu buka kliniknya:
> ```bash
> export DATABASE_URL=postgresql://postgres:dev@localhost:5432/postgres
> python3 labs/tryit/slow_clinic.py                    # ruang tunggu
> python3 labs/tryit/slow_clinic.py 1                  # pasien 1: query dan rencananya
> python3 labs/tryit/slow_clinic.py 1 "ANALYZE"        # coba obat: SQL apa pun, atau SELECT yang ditulis ulang
> ```
> Untuk kelimanya: ajukan tiga pertanyaan, tulis **satu kalimat** ("ini lambat karena ..."), lalu coba obat Anda. Baru sesudah itu baca terus. `python3 labs/tryit/slow_clinic.py --clean` menghapus semuanya.
>
> **Seharusnya Anda melihat:** setelah setiap obat, rencana yang baru dan baris seperti `before 71.8 ms, after 0.0 ms. Same answer: yes`. Empat dari lima bisa menjadi setidaknya dua kali lebih cepat. `ANALYZE` tidak berpengaruh untuk pasien 1. Waktu Anda akan berbeda dari kami; jumlah barisnya tidak. Diukur dengan PostgreSQL 16.

### Pasien 1: kotak pencarian

```text
Seq Scan on customers  (cost=0.00..4664.00 rows=1000 width=26) (actual time=0.415..93.429 rows=1 loops=1)
  Filter: (lower(email) = 'user777@example.com'::text)
  Rows Removed by Filter: 199999
```

Pertanyaan 3 menemukannya: 199.999 baris dibaca dengan sia-sia. **Ada** index pada `email`, tetapi query-nya meminta `lower(email)`. Di Materi 7 Anda memperbaikinya dengan membiarkan kolomnya polos. Di sini tidak bisa: pelanggan memang sering mengetik alamatnya dengan huruf besar. Jadi buat index untuk apa yang diminta query:

```sql
CREATE INDEX ON customers (lower(email));     -- 72 ms menjadi 0,05 ms
```

### Pasien 2: pagi setelah impor

```text
->  Nested Loop  (cost=0.84..12.88 rows=1 width=11) (actual time=0.041..401.626 rows=300000 loops=1)
      ->  Index Scan using imported_batch_idx on imported i  (... rows=1 ...) (... rows=300000 loops=1)
      ->  Index Scan using customers_pkey on customers c  (... rows=1 ...) (... rows=1 loops=300000)
```

:::ask Apa yang salah dengan pasien 2?
@options
tidak ada index pada kolom `batch`
* database mengira 1 baris dan mendapat 300.000
tabel pelanggan terlalu besar untuk di-join
@why
Pertanyaan 2 menemukannya. Untuk satu baris, mencari satu pelanggan adalah rencana terbaik. Untuk 300.000 baris artinya 300.000 perjalanan. Statistiknya berasal dari sebelum impor semalam. Index pada `batch` ada dan dipakai.
:::

Obatnya `ANALYZE imported`. Anda tidak menyuruh database melakukan apa; Anda memberinya angka yang benar, dan ia memilih hash join sendiri: 525 ms menjadi 212 ms. PostgreSQL melakukannya sendiri setelah beberapa waktu, tetapi laporan Anda mulai tepat setelah pemuatan. Jadi jadikan `ANALYZE` **baris terakhir dari setiap pemuatan besar**.

### Pasien 3: ekspor

```text
Sort  (cost=65203.78..66203.78 rows=400000 width=73) (actual time=224.321..277.766 rows=400000 loops=1)
  Sort Method: external merge  Disk: 35256kB
```

Kata `Disk` langsung mencolok. Pengurutannya tidak muat di memorinya (`work_mem`, bawaannya 4 MB), jadi PostgreSQL memakai disk. Semua buku berkata: beri memori lebih banyak. Cobalah:

```sql
SET LOCAL work_mem = '100MB';                 -- 262 ms menjadi 271 ms
```

Kata `Disk` hilang, di sana tertulis `quicksort Memory: 52914kB`, dan query-nya **tidak lebih cepat**. Komputer ini punya disk yang cepat, dan mengurutkan 400.000 baris tetap pekerjaan berat di memori. Di disk yang lambat, atau ketika lima puluh orang mengurutkan bersamaan, hasilnya bisa sangat berbeda.

Itulah pelajaran terpenting dari klinik ini: **obat dari buku hanyalah sebuah ide. Ukurlah.** Lalu apa yang membantu? Index dengan urutan yang tepat (`total_idr DESC, order_id`) membuatnya 162 ms. Tetapi pertanyaan terbaik ditujukan kepada orang, bukan database: "Apakah Anda benar-benar membaca semua 400.000 baris?" Kalau jawabannya "hanya 100 teratas", `LIMIT 100` membuatnya 84 ms. Skripnya lalu berkata `Same answer: NO`, dan itu benar: itu pertanyaan yang lain, jadi tanyakan dulu sebelum mengubahnya.

### Pasien 4: enam puluh kali baca penuh

Yang ini sudah Anda temui di awal: `Seq Scan on orders ... loops=60`. Untuk setiap 60 pelanggan di halaman itu, subquery membaca semua 400.000 pesanan. Ada dua obat, dan ada baiknya mengenal keduanya:

| Obat | Sebelum | Sesudah |
|---|---|---|
| `CREATE INDEX ON orders (customer_id)` | 1,270 ms | 0.2 ms |
| Tulis ulang: `LEFT JOIN` dan `GROUP BY`, sekali baca untuk semua | 1,270 ms | 49 ms |

Untuk halaman dengan 60 pelanggan, index menang. Untuk laporan tentang **semua** pelanggan, query yang ditulis ulang adalah yang tepat, karena Anda toh butuh setiap pesanan. Latih yang kedua:

:::drill sql Sekali baca untuk semua
Query ini menjalankan subquery-nya sekali per pelanggan. Tulis ulang dengan **satu** join dan `GROUP BY`, tanpa subquery. Hasilnya sama: `customer_id` dan `last_order` untuk **setiap** pelanggan, diurutkan menurut `customer_id`. Pelanggan tanpa pesanan menampilkan NULL.
@data kopiku
@names
@ordered
@starter
SELECT c.customer_id,
       (SELECT MAX(o.order_date) FROM orders o WHERE o.customer_id = c.customer_id) AS last_order
FROM customers c
ORDER BY c.customer_id;
@check
!/\(\s*select/ ## Tanpa subquery: baca pesanan hanya sekali.
/left\s+(outer\s+)?join/ ## LEFT JOIN mempertahankan pelanggan yang belum pernah memesan.
/group\s+by/ ## Satu baris per pelanggan: GROUP BY.
@hint
`FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id GROUP BY c.customer_id`
@solution
SELECT c.customer_id, MAX(o.order_date) AS last_order
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
:::

### Pasien 5: halaman 15.001

```text
Limit  (cost=12455.67..12456.50 rows=20 width=12) (actual time=57.733..57.737 rows=20 loops=1)
  ->  Index Scan using orders_pkey on orders  (... rows=400000 ...) (actual time=0.046..49.435 rows=300020 loops=1)
```

Ada index, dan index itu dipakai. Tetapi lihat `rows=300020`: `OFFSET 300000` tidak bisa melompat. Database berjalan melewati 300.000 baris, membuangnya, lalu memberi Anda 20. Halaman 1 cepat, halaman 15.001 lambat, dan setiap halaman sedikit lebih lambat dari sebelumnya.

Obatnya: ingat **id terakhir** yang dilihat pembaca, dan mulai dari sana. Ini disebut **keyset pagination**. Sekarang 4 page dibaca, bukan 5.438, dan query-nya butuh 0,03 ms:

```sql
SELECT order_id, total_idr FROM orders WHERE order_id > 300000 ORDER BY order_id LIMIT 20;
```

Ada harganya: Anda bisa pergi ke halaman **berikutnya**, tetapi tidak lagi melompat ke halaman 15.001. Hampir tidak ada orang yang melakukannya. Bagi Anda sebagai data engineer ini penting setiap hari: banyak API (Modul 1.6) dan penyalinan besar bekerja persis seperti ini.

:::drill sql Halaman berikutnya
Pembaca melihat pesanan yang diurutkan menurut `order_id`, empat per halaman. Yang terakhir dilihatnya adalah pesanan `108`. Tampilkan empat berikutnya: `order_id` dan `status`, tanpa `OFFSET`.
@data kopiku
@names
@ordered
@starter
-- tulis query Anda di bawah baris ini

@check
!/offset/ ## Jangan berjalan melewati baris lama: tanpa OFFSET.
/order_id\s*>\s*108/ ## Mulai setelah id terakhir yang dilihat.
/order\s+by/ ## Tanpa ORDER BY, "empat berikutnya" tidak punya arti.
@hint
`WHERE order_id > 108 ORDER BY order_id LIMIT 4`
@solution
SELECT order_id, status FROM orders WHERE order_id > 108 ORDER BY order_id LIMIT 4;
:::

### Kartu untuk dinding Anda

| Anda melihat | Pikirkan | Coba dulu |
|---|---|---|
| `Rows Removed by Filter` sangat besar, sedikit baris kembali | tidak ada index yang cocok dengan syaratnya | kolom polos, atau index pada ekspresinya |
| tebakan 1, nyatanya 300.000 | statistik lama | `ANALYZE` |
| `Disk` pada sebuah sort | terlalu banyak yang diurutkan | lebih sedikit baris; lalu index; lalu memori, dan ukur |
| waktu kecil, `loops` besar | query di dalam query | index untuk sedikit baris, join untuk banyak |
| `Limit` di atas langkah dengan sangat banyak baris | `OFFSET` | mulai setelah id terakhir |

:::ask Sebuah rencana berkata `Sort Method: external merge Disk: 35256kB`. Seorang rekan ingin menaikkan `work_mem` untuk seluruh server. Apa yang Anda lakukan?
@options
setuju, karena sort di disk selalu menjadi langkah yang lambat
* mencobanya dulu untuk query ini saja, dan membandingkan waktunya
menolak, karena pengaturan memori tidak boleh diubah
@why
`SET LOCAL work_mem` mengubahnya untuk satu transaksi saja, jadi Anda bisa mengukur tanpa risiko. Untuk seluruh server, memori itu dihitung per sort dan per koneksi: 100 MB kali 50 koneksi yang sibuk adalah 5 GB, dan server bisa kehabisan memori.
:::

## @lab Lab: teka-teki window function dan latihan tuning PostgreSQL
Bagian A: sepuluh pertanyaan analitik yang dijawab dengan window function dan CTE rekursif, diperiksa otomatis. Bagian B: diberi empat query lambat pada tabel 500.000 baris di PostgreSQL, buat index sesedikit mungkin yang membuatnya cepat, dan tulis ulang satu query agar bisa memakai index. Bagian B diperiksa dengan membaca execution plan yang sebenarnya.

> 💡 **Sudah menyelesaikan Jeda Praktik 1–6?** Jika kesepuluh query Bagian A di `labs/mod-1-3/answers.sql` lulus `python3 labs/mod-1-3/check.py` dan kesepuluh tes Bagian B lulus `pytest labs/mod-1-3/explain -v`, Anda bisa langsung menjalankan `python3 scripts/prove.py mod-1-3` pada bagian verifikasi di bawah untuk menghasilkan kode bukti penyelesaian.

### @steps
1. **Bagian A: buat prototipe di browser, simpan secara lokal.** Anda bisa membuat prototipe dan menguji query Bagian A mana pun di **SQL Sandbox** browser (pilih tantangan bertanda untuk modul ini, `ch-3`, `ch-4`, dan `w-1`..`w-8`: total berjalan, pesanan terbaru, hari sejak pesanan sebelumnya, porsi terhadap total, peringkat dengan nilai kembar, rata-rata bergerak, kuartil, pohon kategori, gaps-and-islands, dan sessionization, lalu klik "Periksa jawaban"; setiap tantangan otomatis berpindah ke dataset yang tepat). Untuk menyelesaikan modul dan menghasilkan kode bukti penyelesaian, simpan kesepuluh query Bagian A (`ch-3`, `ch-4`, `w-1`..`w-8`) di bawah penandanya di `labs/mod-1-3/answers.sql`.
2. **Bagian A: verifikasi secara lokal.** Jalankan `python3 labs/mod-1-3/check.py`. Pemeriksa ini membandingkan hasil Anda di `labs/mod-1-3/answers.sql` dengan referensi memakai SQLite bawaan Python (tanpa instalasi tambahan).
3. Jangan lewatkan *mengapa*-nya: untuk total berjalan, coba frame bawaan dan frame `ROWS` eksplisit dan lihat bedanya pada baris kembar; untuk peringkat, coba ketiga fungsi peringkat.
4. **Bagian B, persiapan.** Pasang requirement (PostgreSQL tertanam sudah termasuk; tidak perlu Docker, **kecuali `python --version` menampilkan 3.14**: kalau begitu jalankan dulu `python3 scripts/doctor.py mod-1-3` dan ikuti baris FIX-nya, yang menyalakan PostgreSQL di Docker):

```bash
python -m pip install -r labs/mod-1-3/explain/requirements.txt
pytest labs/mod-1-3/explain -v
```

   Sebagian besar tes gagal pada awalnya (6 dari 10 dengan starter). Itulah titik awalnya. (Untuk memakai PostgreSQL Anda sendiri, misalnya dari Docker, set `DATABASE_URL` ke database sementara yang kosong. Di Python 3.14 `pip` melewati `pgserver` (belum ada build untuk 3.14), jadi jalankan PostgreSQL di Docker: `docker run -d --name kopiku-pg -e POSTGRES_PASSWORD=dev -p 5432:5432 pgvector/pgvector:pg16 -c wal_level=logical`, lalu `docker exec kopiku-pg psql -U postgres -c "CREATE DATABASE lab13"` dan `export DATABASE_URL=postgresql://postgres:dev@localhost:5432/lab13`. Satu container itu melayani Modul 1.3, 3.2, dan 3.5 (ada pgvector dan logical decoding); diukur di Python 3.14, referensinya lulus 10 tes dengan cara ini.)
5. **Bagian B, tuning.** Buka `labs/mod-1-3/explain/queries.sql` dan `indexes.sql`. Lihat keempat query dan tentukan kolom mana yang difilter dan diurutkan masing-masing. Tulis pernyataan `CREATE INDEX` **sesedikit mungkin** di `indexes.sql` sehingga tidak ada query yang melakukan Seq Scan, dan Q3 tidak butuh Sort. Tulis ulang Q4 di `queries.sql` agar memberi jawaban sama tetapi bisa memakai index.
6. Untuk melihat apa yang dilihat tes, muat tabel ke PostgreSQL mana pun dan jalankan `EXPLAIN (ANALYZE, BUFFERS)` pada tiap query sebelum dan sesudah perubahan Anda; bandingkan baris perkiraan dan aktual, halaman yang dibaca, dan waktu.
7. Jalankan ulang tes sampai kesepuluh query Bagian A dan kesepuluh tes Bagian B lulus (jika ada yang gagal, pesannya menyebut aturan mana yang Anda langgar), lalu buat kode bukti penyelesaian Anda dengan `python3 scripts/prove.py mod-1-3`.

### @files
- labs/mod-1-3/answers.sql :: File kerja Bagian A: satu query per penanda :: starter
- labs/mod-1-3/check.py :: Pemeriksa Bagian A (memakai dataset di bawah) :: test
- labs/mod-1-3/datasets/kopiku.sql :: Dataset untuk sebagian besar pertanyaan Bagian A :: data
- labs/mod-1-3/datasets/daily_sales.sql :: Dataset untuk rata-rata bergerak :: data
- labs/mod-1-3/datasets/categories.sql :: Dataset untuk CTE rekursif :: data
- labs/mod-1-3/datasets/logins.sql :: Dataset untuk tantangan gaps-and-islands (ch-3) :: data
- labs/mod-1-3/datasets/clickstream.sql :: Dataset untuk tantangan sessionization (ch-4) :: data
- labs/tryit/check.py :: Pemeriksa latihan Try it, misalnya: python3 labs/tryit/check.py 1.3-9 ~/practice :: config
- labs/mod-1-3/reference/answers.sql :: Jawaban referensi Bagian A (coba sendiri dulu!) :: reference
- labs/mod-1-3/explain/requirements.txt :: Dependensi Python Bagian B (pytest, psycopg, pgserver tertanam) :: config
- labs/mod-1-3/explain/queries.sql :: Bagian B: keempat query (tulis ulang Q4) :: starter
- labs/mod-1-3/explain/indexes.sql :: Bagian B: taruh pernyataan CREATE INDEX Anda di sini :: starter
- labs/mod-1-3/explain/test_lab.py :: Tes Bagian B yang memeriksa execution plan asli :: test
- labs/mod-1-3/explain/reference/indexes.sql :: Index referensi Bagian B :: reference
- labs/mod-1-3/explain/reference/queries.sql :: Query referensi Bagian B :: reference

### @deliverables
- Kesepuluh query Bagian A (`ch-3`, `ch-4`, `w-1`..`w-8`) yang disimpan di `labs/mod-1-3/answers.sql` lulus `python3 labs/mod-1-3/check.py`
- Kesepuluh tes Bagian B di `labs/mod-1-3/explain/` lulus `pytest labs/mod-1-3/explain -v` (dan `python3 scripts/prove.py mod-1-3` menghasilkan kode bukti penyelesaian Anda)
- Untuk Bagian B Anda bisa menjelaskan, dengan plan di depan Anda, mengapa `(customer_id, event_time DESC)` menghilangkan Sort tetapi `(customer_id, event_type, event_time DESC)` tidak

### @verify
Anda bisa membuat prototipe query Bagian A di **SQL Sandbox** browser ("Periksa jawaban"), lalu simpan kesepuluh query (`ch-3`, `ch-4`, `w-1`..`w-8`) ke `labs/mod-1-3/answers.sql`, selesaikan Bagian B (`labs/mod-1-3/explain/`), dan verifikasi secara lokal untuk menghasilkan kode bukti penyelesaian:

```bash
python3 labs/mod-1-3/check.py
pytest labs/mod-1-3/explain -v
python3 scripts/prove.py mod-1-3
```

Bandingkan dengan referensi: `python3 labs/mod-1-3/check.py reference` dan `LAB_DIR=reference pytest labs/mod-1-3/explain -v`.

## @chaos Query dashboard yang cepat sampai bulan Maret
### @scenario
Halaman aktivitas pelanggan menjalankan `SELECT * FROM events WHERE date(event_time) = CURRENT_DATE - 1 AND customer_id = 4242` pada tabel events. Ditambahkan di bulan Januari saat tabel berisi 200.000 baris dan merespons dalam 40 ms. Pada bulan Maret tabel berisi 60 juta baris, halaman butuh 25 detik, CPU database 100% pukul 09.00 saat semua orang membuka dashboard, dan tim sudah dua kali mencoba menambah server yang lebih besar.

Seseorang memastikan index ada: `CREATE INDEX ON events (event_time)`.

### @cause
Dua masalah yang saling memperparah. Pertama, filter membungkus kolom ber-index dengan fungsi, `date(event_time)`, sehingga index pada `event_time` **tidak bisa dipakai** (kondisinya tidak sargable), dan planner kembali ke sequential scan atas seluruh 60 juta baris. Kedua, satu-satunya kolom ber-index, `event_time`, bahkan bukan yang selektif untuk pertanyaan ini: beberapa baris milik satu pelanggan adalah sasaran sebenarnya, jadi index yang tepat dimulai dengan `customer_id`.

Biaya query tumbuh seiring tabel, itulah sebabnya ia baik pada 200.000 baris dan bencana pada 60 juta: Seq Scan adalah O(n). Server yang lebih besar hanya menunda kegagalan berikutnya.

### @fix
1. Tulis ulang filter sebagai rentang pada kolom polos: `event_time >= CURRENT_DATE - 1 AND event_time < CURRENT_DATE`.
2. Buat index yang cocok dengan jalur akses: `CREATE INDEX ON events (customer_id, event_time)`, sehingga database menemukan satu pelanggan lalu rentang waktu secara langsung.
3. Periksa dengan `EXPLAIN (ANALYZE, BUFFERS)` pada data berukuran produksi: harapkan Index Scan, segelintir halaman, dan respons dalam milidetik.
4. Pakai desain yang ramah index untuk jangka panjang (partisi atau BRIN pada waktu, retensi data lama), dan tambahkan alert query lambat agar regresi berikutnya ditemukan oleh ambang batas, bukan oleh pengguna.

### @pattern
Lihat plan-nya, bukan ukuran servernya. Fungsi pada kolom ber-index menyembunyikannya dari index, dan index pada kolom yang salah sama saja dengan tidak ada.

## @quiz
### Tiga pesanan punya total yang sama dan pesanan berikutnya lebih besar. Fungsi mana yang memberi pesanan lebih besar itu peringkat 2?
- [ ] `RANK()`, karena ia selalu menghitung berapa baris yang ada sebelum baris saat ini dalam urutan
- [ ] `ROW_NUMBER()`, karena ia menomori baris persis menurut urutan baris itu dikembalikan
- [x] `DENSE_RANK()`, karena nilai kembar berbagi peringkat dan nilai berikutnya lanjut tanpa celah
- [ ] `NTILE(2)`, karena ia membagi baris terurut menjadi dua keranjang yang hampir sama besar

> RANK akan memberi 4 (melompat setelah nilai kembar), ROW_NUMBER juga 4, dan NTILE untuk keranjang. DENSE_RANK memberi peringkat sama pada nilai kembar dan melanjutkan dengan bilangan bulat berikutnya.

### Anda menulis `SUM(x) OVER (ORDER BY x)` dan baris dengan x sama semuanya menampilkan total berjalan yang sama. Mengapa?
- [ ] Database menyimpan cache hasil pertama untuk nilai yang sama agar tidak menghitung ulang setiap kali
- [ ] `SUM` mengabaikan klausa ORDER BY ketika dua baris punya nilai yang sama di kolom itu
- [x] Frame bawaannya adalah RANGE, yang menyertakan semua baris yang kembar dengan baris saat ini
- [ ] Window function dievaluasi sebelum WHERE, yang menggabungkan baris yang sama menjadi satu

> Dengan ORDER BY tanpa frame, bawaannya adalah RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW, di mana baris kembar adalah peer dan semuanya dihitung. Tulis `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` untuk total baris demi baris.

### Bagaimana menyimpan hanya baris terbaru per pelanggan dari tabel yang menyimpan banyak versi per pelanggan?
- [ ] `SELECT DISTINCT customer_id, MAX(effective_ts)` lalu join hasilnya kembali hanya dengan stempel waktu
- [x] `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY effective_ts DESC)` di CTE, lalu simpan `rn = 1`
- [ ] `GROUP BY customer_id` dan memilih setiap kolom lain tanpa fungsi agregat apa pun sama sekali
- [ ] `ORDER BY effective_ts DESC LIMIT 1`, yang mengembalikan satu baris terbaru untuk tiap pelanggan terpisah

> Window function menomori versi per pelanggan, terbaru dulu; memfilter rn = 1 menyimpan satu baris masing-masing. LIMIT biasa mengembalikan satu baris secara keseluruhan, dan join hanya dengan stempel waktu bisa mencocokkan pelanggan lain.

### Dalam query gaps-and-islands, mengapa `tanggal - ROW_NUMBER()` sama untuk semua baris dalam satu deretan tanggal berurutan?
- [ ] Keduanya direset ke nol oleh database setiap kali partisi baru dimulai dalam hasil query
- [ ] ROW_NUMBER dihitung dari nilai tanggalnya sendiri, sehingga selisihnya selalu persis nol
- [x] Tanggal dan nomor baris sama-sama naik satu per baris, jadi selisihnya konstan hingga celah
- [ ] Database mengurutkan baris menurut selisihnya, yang menempatkan tanggal berurutan berdampingan

> Dalam satu deretan, setiap baris berikutnya bertanggal sehari kemudian dan bernomor satu lebih tinggi, sehingga pengurangan saling meniadakan. Setelah celah, tanggal melompat tetapi nomor baris tidak, sehingga selisihnya berubah.

### Apa yang menghentikan CTE rekursif agar tidak berjalan selamanya pada sebuah hierarki?
- [ ] Database otomatis berhenti setelah sejumlah putaran tetap, bagaimanapun bentuk datanya sebenarnya di tabel
- [ ] Kata kunci `UNION ALL` membuang setiap baris yang sudah dihasilkan sebelumnya dalam query itu
- [x] Rekursi berakhir ketika satu putaran tidak menghasilkan baris baru, sehingga siklus berputar selamanya
- [ ] Query anchor membatasi jumlah hasil yang bisa ditambahkan oleh bagian rekursif pada tiap putaran berikutnya

> Setiap putaran memakai baris putaran sebelumnya dan berhenti ketika tidak menghasilkan apa-apa. Siklus dalam data (A induk B dan B induk A) tidak pernah mencapai keadaan itu kecuali Anda menambah batas kedalaman atau deteksi siklus.

### Sebuah query memfilter `WHERE date(event_time) = '2026-01-10'` dan ada index pada `event_time`, tetapi plan menunjukkan sequential scan. Apa perbaikan terbaiknya?
- [ ] Menambah index kedua pada kolom `event_time` yang sama agar planner punya lebih banyak pilihan untuk dipilih
- [ ] Menjalankan `VACUUM FULL` pada tabel agar planner kembali memercayai index yang ada sesudahnya
- [x] Menulis ulang sebagai rentang pada kolom polos: `event_time >= '2026-01-10' AND event_time < '2026-01-11'`
- [ ] Memaksa index scan dengan hint planner, karena planner selalu memilih jalur akses yang salah

> Membungkus kolom dengan fungsi berarti index pada kolom mentah tidak bisa dicari. Membandingkan kolom polos dengan rentang itu sargable dan mengembalikan baris yang sama.

### Anda punya `WHERE customer_id = ? ORDER BY event_time DESC LIMIT 10`. Index mana yang memungkinkan PostgreSQL mengembalikan baris tanpa langkah Sort?
- [ ] `(event_time DESC, customer_id)` karena kolom yang diurutkan berada pertama di kunci
- [ ] Index kolom tunggal terpisah pada `customer_id` dan pada `event_time`, yang lalu digabungkan
- [ ] `(customer_id, event_type, event_time DESC)` karena memuat setiap kolom yang disentuh query
- [x] `(customer_id, event_time DESC)`: kolom kesamaan dulu, lalu kolom yang dipakai mengurutkan

> Index terurut menurut pelanggan lalu menurut waktu di dalam tiap pelanggan, sehingga baris satu pelanggan sudah dalam urutan yang diinginkan. Kolom tengah yang berbeda merusak urutan, dan kolom pengurutan di depan tidak bisa dicari menurut pelanggan.

### `EXPLAIN ANALYZE` menunjukkan sebuah node dengan perkiraan `rows=15` dan aktual `rows=2000`. Apa artinya, dan apa yang dilakukan pertama kali?
- [ ] Query mengembalikan terlalu banyak baris, jadi tambahkan klausa LIMIT untuk mengurangi jumlahnya
- [ ] Perkiraan itu tidak relevan, karena hanya waktu eksekusi akhir query yang benar-benar penting
- [x] Statistik planner menyesatkannya, jadi jalankan ANALYZE dan periksa kolom yang berkorelasi
- [ ] Index rusak dan harus dibangun ulang sebelum query bisa berjalan dengan benar kembali

> Selisih besar antara baris perkiraan dan aktual berarti planner memilih plan berdasarkan asumsi yang salah (statistik usang, predikat berkorelasi). Perbaiki perkiraannya lebih dulu; plan biasanya ikut membaik.

### Query yang sama dipindah dari SQLite ke PostgreSQL dan kolom nullable yang diurutkannya kini muncul di posisi berbeda, tanpa error. Mengapa?
- [ ] PostgreSQL mengurutkan semua kolom teks terbalik secara default, sehingga setiap kolom berakhir di tempat sebaliknya
- [x] Kedua engine menaruh NULL berbeda secara default, sehingga urutan sebaiknya diatur dengan NULLS FIRST atau LAST
- [ ] SQLite mengabaikan `ORDER BY` untuk kolom yang berisi NULL, sehingga ia mengembalikan baris dalam urutan apa pun
- [ ] PostgreSQL membuang baris NULL sebelum mengurutkan, sehingga mereka tidak muncul di posisi mana pun pada hasil

> Pada proses kami, pengurutan menaik menaruh NULL di awal pada SQLite dan di akhir pada PostgreSQL dan DuckDB. Tulis `NULLS FIRST` atau `NULLS LAST` bila urutan penting, alih-alih memercayai default.

### Mengapa `SELECT x, y FROM t GROUP BY x` bisa berbahaya ketika query yang sama berjalan di SQLite dan di PostgreSQL?
- [ ] SQLite menghitung jawabannya dengan benar, sedangkan PostgreSQL memberi jumlah tak tepat atas baris tiap kelompok
- [ ] Ia aman di kedua engine, karena kolom yang tidak diagregasi selalu diambil dari baris pertama
- [x] PostgreSQL menolak query itu karena ambigu, tetapi SQLite mengembalikan `y` sembarang tanpa peringatan
- [ ] SQLite menolaknya dengan error, sedangkan PostgreSQL diam-diam menambahkan `y` ke daftar `GROUP BY`

> SQLite mengembalikan `y` dari satu baris, sedangkan PostgreSQL dan DuckDB memunculkan error. Bug yang akan ditangkap engine ketat bisa lolos diam-diam di prototipe, jadi cantumkan setiap kolom tak teragregasi di `GROUP BY`.

### Hasil `GROUP BY ROLLUP (city, payment_method)` punya baris dengan `city` NULL. Bagaimana membedakan baris subtotal dari pelanggan yang kotanya memang tidak diketahui?
- [ ] Baris subtotal selalu muncul paling akhir, jadi posisi baris memberi tahu Anda yang mana
- [ ] Subtotal menampilkan teks `'ALL'` alih-alih NULL, jadi NULL selalu berarti kota yang benar-benar tidak diketahui
- [x] `GROUPING(city)` bernilai 1 di baris tempat city dirangkum (rolled up) menjadi subtotal, dan 0 jika NULL-nya data asli
- [ ] Keduanya tidak bisa dibedakan, jadi ganti kota NULL dengan penanda sebelum setiap query ROLLUP

> ROLLUP menandai kolom yang dirangkum (rolled up) dengan NULL, yang bertabrakan dengan NULL asli. `GROUPING(col)` mengembalikan 1 untuk level subtotal dan 0 untuk nilai asli, termasuk NULL asli.

### Di PostgreSQL, `SUM(payload->>'amount')` gagal padahal setiap `amount` di JSON berupa angka. Mengapa?
- [ ] `->>` hanya bekerja pada key tingkat atas, dan `amount` disimpan satu tingkat lebih dalam di payload
- [x] `->>` mengembalikan teks, jadi nilainya harus di-cast (misalnya `::numeric`) sebelum dijumlahkan
- [ ] SUM sama sekali tidak bisa membaca kolom JSON; nilainya harus disalin ke tabel lebih dulu
- [ ] Key-nya harus ditulis sebagai path, `'$.amount'`, atau PostgreSQL tidak menemukannya

> `->>` mengambil teks; `->` mengambil JSON. Aritmetika butuh cast. (String JSONPath seperti `'$.amount'` setelah `->>` bukan path di PostgreSQL: hasilnya diam-diam NULL.)

### Job SQL Server memfilter `WHERE status <> 'cancelled'`. Dipindah ke DuckDB tanpa diubah, pendapatannya jadi lebih tinggi. Apa penyebab yang paling mungkin?
- [ ] DuckDB membulatkan setiap total BIGINT ke atas ke ribuan rupiah terdekat
- [x] Collation default SQL Server tidak peka huruf besar-kecil, jadi CANCELLED juga terbuang
- [ ] DuckDB membaca CSV dua kali ketika sebuah filter membandingkan nilai teks
- [ ] Operator `<>` SQL Server melewati NULL, sedangkan DuckDB menghitungnya sebagai cancelled

> Collation default SQL Server (`..._CI_AS`) tidak peka huruf besar-kecil, sehingga `'CANCELLED' <> 'cancelled'` bernilai false di sana dan true di DuckDB, PostgreSQL, Spark, dan Snowflake. Normalkan teks sebelum membandingkan.

### Dua program membaca `qty = 10`, masing-masing mengurangi 1 di Python lalu menulis 9. Apa perbaikan paling sederhana?
- [ ] Jalankan kedua program di server yang lebih cepat, supaya waktunya tidak bertabrakan
- [x] Tulis `UPDATE stock SET qty = qty - 1`, supaya database yang menghitungnya sendiri
- [ ] Baca nilainya dua kali di setiap program, dan lanjutkan hanya kalau keduanya sama
- [ ] Tambahkan index pada kolom produk, supaya setiap program menemukan barisnya segera

> Kesalahannya ada pada jeda antara membaca dan menulis. Satu UPDATE yang menghitung dari kolomnya tidak punya jeda: yang kedua menunggu yang pertama dan mulai dari 9.

### Laporan Anda membaca dua tabel yang berubah sepanjang hari, dan totalnya harus cocok. Apa yang Anda pakai?
- [ ] Dua transaksi terpisah, satu untuk setiap tabel, yang dimulai pada detik yang sama
- [ ] `READ COMMITTED`, karena selalu menampilkan data terbaru yang di-commit
- [ ] `FOR UPDATE` pada setiap baris kedua tabel, supaya tidak ada yang bisa berjualan
- [x] Satu transaksi `REPEATABLE READ`, supaya kedua bacaan melihat saat yang sama

> READ COMMITTED memberi setiap perintah saatnya sendiri, jadi dua bacaan bisa berbeda. Mengunci semua baris akan menghentikan toko. Satu transaksi REPEATABLE READ membaca dari satu foto dan tidak menghalangi orang yang berjualan.

## @resources
- [Dokumen PostgreSQL: tutorial window function](https://www.postgresql.org/docs/current/tutorial-window.html)
- [Dokumen PostgreSQL: memakai EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)
- [Dokumen PostgreSQL: index](https://www.postgresql.org/docs/current/indexes.html)
- [Dokumen PostgreSQL: query WITH (rekursif)](https://www.postgresql.org/docs/current/queries-with.html)
- [SQLite: window function](https://www.sqlite.org/windowfunctions.html)
