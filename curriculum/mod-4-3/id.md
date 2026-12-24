---
title: Capstone: Real-Time Event Streaming, Watermark & Penanganan Late Data
duration: 3 minggu
summary: Bangun mesin pemrosesan streaming real-time yang tangguh terhadap kegagalan pada data telemetri armada kendaraan: baca event kontinu dengan simulasi jitter jaringan seluler, hitung agregasi event time menggunakan tumbling dan sliding window, lacak high watermark monotonik dengan toleransi keterlambatan (allowed lateness), karantina data terlambat (late data) ke Dead-Letter Queue (DLQ), commit consumer offset secara atomik bersama akumulator window in-memory, dan pancarkan metrik secara idempoten ke DuckDB.
why: Dalam rekayasa data produksi modern, data tidak datang dalam file CSV bulanan yang rapi. Data tiba sebagai aliran kontinu dan tidak berurutan dari perangkat seluler, armada terhubung, dan sensor IoT. Desinkronisasi jam, sinyal lemah di terowongan, dan retry jaringan memastikan data tiba tidak berurutan (out of order). Jika pipeline Anda mengelompokkan data berdasarkan processing time (saat server menerima paket), metrik bisnis akan terdistorsi saat koneksi pulih, memicu lonjakan tarif semu dan keputusan operasional yang keliru. Capstone ini menantang Anda membangun mesin streaming event time murni dari nol yang menangani watermark, late data, dan pemulihan crash tanpa duplikasi.
---

## @outcomes
- Membedakan semantik event time, ingestion time, dan processing time di bawah latensi jaringan seluler dan variasi sinyal nyata
- Mengimplementasikan algoritma windowing tumbling dan sliding berbasis event time dengan batas matematis yang presisi
- Melacak high watermark yang monotonik dan menerapkan kebijakan toleransi lateness untuk memproses event stream yang out of order
- Mengisolasi event terlambat yang melanggar batas watermark ke dalam Dead-Letter Queue (DLQ) yang dapat diaudit lengkap dengan metadata diagnostik
- Menjamin checkpointing stream yang tahan crash melalui commit offset atomik dan penyimpanan analitis DuckDB yang idempoten

## @prereq
Modul 0.1 (terminal dan virtual environment), 1.2 (idempotensi, retry, dan operasi atomik), 2.1 (DuckDB dan penyimpanan analitis), 3.2 (Kafka, Redpanda, dan log event), serta 3.3 (Stream processing, windowing, dan watermark). Anda memerlukan Python 3.10+, ruang disk kosong sekitar 1 GB, dan DuckDB terpasang.

## @lesson Cara kerja capstone ini
> **Modul Sebelumnya yang Digabung:** Capstone ini menyatukan **Modul 0.1** (terminal & venv), **Modul 1.2** (tukar file atomik & idempotensi), **Modul 2.1** (upsert tabel DuckDB), **Modul 3.2** (consumer offset & partisi), dan **Modul 3.3** (tumbling/sliding window & watermark monotonik). Materi 2–6 selaras 1-banding-1 dengan `check.py --step 1` sampai `--step 5`.

Setiap lab di modul-modul sebelumnya memberi Anda fungsi bawaan, file pengujian unit yang terstruktur, dan kode kerangka yang terarah. Pada capstone ini, pendekatannya sengaja berbeda: **Anda menerima kontrak arsitektur teknis, data streaming telemetri realistis, dan suite pengujian otomatis yang menguji ketahanan kode Anda secara mendalam.**

Pemeriksa otomatis tidak menilai keindahan gaya penulisan kode Anda; sistem memeriksa **perilaku nyata, kontrak state, dan hasil yang dapat diobservasi**:
- Apakah engine streaming Anda menghasilkan metrik window event time yang akurat (perjalanan, penumpang, total tarif, dan rata-rata tarif) di DuckDB?
- Ketika event tiba tidak berurutan akibat jitter jaringan seluler, apakah event valid tetap dimasukkan ke dalam window terbuka yang sesuai?
- Ketika event yang sangat terlambat tiba setelah batas toleransi window berakhir, apakah data tersebut ditolak dari database dan dialihkan ke Dead-Letter Queue (`dlq/late_events.jsonl`)?
- Ketika proses dihentikan mendadak di tengah pemrosesan stream, apakah engine mampu melanjutkan dari offset terakhir dan memulihkan akumulator window terbuka dengan **nol duplikasi data** dan **nol data hilang**?
- Ketika dikonfigurasi untuk sliding window (`--window-slide 60`), apakah setiap event yang masuk memperbarui seluruh bucket window yang saling tumpang-tindih dengan benar?

Aturan pengerjaan:
1. **Bangun sendiri secara mandiri.** Kerjakan di direktori terisolasi Anda sendiri (misalnya `~/fleet`) di dalam virtual environment. Ruang kerja Anda memuat file kode dan profil utama (`stream_processor.py` dan `profile.json`) bersama dokumen desain dan catatan Anda (`DESIGN.md` dan `NOTES.md`).
2. **Lakukan verifikasi secara bertahap setelah setiap langkah:**
   ```bash
   python3 labs/mod-4-3/check.py ~/fleet --step 1
   python3 labs/mod-4-3/check.py ~/fleet --step 2
   python3 labs/mod-4-3/check.py ~/fleet --step 3
   python3 labs/mod-4-3/check.py ~/fleet --step 4
   python3 labs/mod-4-3/check.py ~/fleet --step 5
   python3 labs/mod-4-3/check.py ~/fleet --step all
   ```
3. **Gunakan petunjuk bertingkat jika mengalami kebuntuan:** Anda dapat meminta `--hint 1` (petunjuk halus), `--hint 2` (penjelasan konseptual), atau `--hint 3` (bocoran teknis mendalam). Usahakan menganalisis masalah sendiri minimal 30 menit sebelum meminta petunjuk.
4. **Pemeriksa akan menyerang ketahanan engine Anda.** Pada langkah 3, 4, dan 5, rangkaian uji coba menginjeksikan event buatan yang terlambat, memutus proses secara mendadak, dan menguji matematika sliding window terhadap tolok ukur kebenaran data.

**Saat sebuah pemeriksaan gagal, cari tahu siapa yang salah.** Jalankan dulu `python3 scripts/doctor.py mod-4-3`: ia memeriksa komputer Anda (Python, alat, paket), bukan kode Anda. Jika semua lolos, jalankan ulang hanya langkah yang gagal, misalnya `python3 labs/mod-4-3/check.py ~/fleet --step 3`, dan baca baris pertama pesannya: ia menyebut file, angka, atau perilaku yang salah. Kegagalan yang menyebut perintah yang hilang, port yang sibuk, atau ruang yang habis adalah urusan laptop Anda; kegagalan yang menyebut angka atau file yang Anda tulis adalah urusan kode Anda.

Langkah persiapan workspace Anda:
```bash
cd ~/projects/DECourse          # contoh path: ganti dengan folder tempat Anda meng-clone kursus
mkdir -p ~/fleet
python3 -m venv ~/fleet/venv && source ~/fleet/venv/bin/activate
pip install -r labs/mod-4-3/requirements.txt
python3 labs/mod-4-3/fetch_data.py
cp labs/mod-4-3/starter/stream_processor.py ~/fleet/stream_processor.py
```

> 🛠 **Coba sendiri (20 menit, terminal).** Kerjakan persiapan di atas di `~/fleet`. Sebelum menulis prosesornya, jalankan pemeriksa untuk langkah 1 pada starter yang belum disentuh: `python3 labs/mod-4-3/check.py ~/fleet --step 1`, lalu `--hint 1`. Tulis dalam satu kalimat apa yang menurut Anda dimaksud "tidak berurutan" untuk data di `events_seed.jsonl`, lalu buka `labs/mod-4-3/data/events_seed.jsonl` dan cocokkan tebakan Anda dengan dua puluh baris pertamanya.
>
> **Seharusnya Anda melihat:** `fetch_data.py` melaporkan `events_seed.jsonl` dengan hash yang cocok. Pemeriksa mencetak `--- Step 1: Raw stream profiling (profile.json) ---`, `FAIL  profile.json exists in workspace`, dan `Summary: 0 passed, 1 failed`. Di file itu, baris kedua sudah punya `event_time` yang lebih awal daripada baris pertama. Itulah yang harus ditangani watermark di capstone ini.

:::ask Apa yang diverifikasi checker stream tentang event yang tak berurutan?
@options
bahwa event diproses sesuai urutan kedatangannya
* bahwa window event-time benar walau event terlambat
bahwa event tak berurutan semuanya dibuang
@why
Jitter seluler mengacak urutan event, jadi checker menguji hasil: agregat event-time yang benar, watermark yang tak pernah mundur, dead-letter queue untuk data yang terlalu terlambat, dan pemulihan yang bersih.
:::

## @lesson Semantik waktu: Event time, processing time & aliran data tidak berurutan
Dalam pemrosesan batch tradisional, waktu bersifat statis: file memuat data historis kemarin, dan Anda menjalankan kueri SQL atas seluruh snapshot tersebut. Dalam pemrosesan stream, waktu bersifat mengalir dan memiliki banyak dimensi. Terdapat tiga konsep waktu yang fundamental:

```
[Kejadian di Kendaraan Armada] ───> [Gateway Ingestion Jaringan] ───> [Engine Stream Processor]
          Event Time                          Ingestion Time                      Processing Time
     (t = 1704067250 UTC)                  (t = 1704067275 UTC)                 (t = 1704067282 UTC)
```

1. **Event Time:** Saat fisik ketika kejadian nyata berlangsung di lapangan, dicatat oleh jam sensor atau perangkat klien (contohnya saat penumpang menempelkan kartu pembayaran di armada `taxi_12`).
2. **Ingestion Time:** Saat ketika paket data menembus firewall backend dan dicatat ke dalam log terdistribusi (misalnya partisi Kafka atau Redpanda).
3. **Processing Time:** Waktu lokal jam dinding (wall-clock) dari node komputasi yang sedang mengeksekusi kode agregasi window.

### Jebakan Penggunaan Processing Time:
Mengapa kita tidak menyederhanakan arsitektur dengan hanya memakai processing time? Cara tersebut memang tidak membutuhkan watermark, tidak perlu melacak late data, dan bebas buffer memori.
Namun, bayangkan skenario armada kendaraan yang melintasi terowongan bawah tanah kota tanpa sinyal seluler:
- Seribu taksi masing-masing menyelesaikan satu perjalanan penumpang antara pukul 08:00 dan 08:05.
- Karena berada di terowongan, modem seluler tidak dapat memancarkan paket data.
- Pada pukul 08:15, seluruh armada keluar dari terowongan dan kembali memperoleh sinyal 5G.
- Buffer telemetri lokal langsung mengirimkan 1.000 event perjalanan itu secara serentak ke gateway dalam rentang dua detik.

Jika Anda mengelompokkan data berdasarkan **processing time**, pipeline Anda akan mencatat 0 perjalanan pada pukul 08:00-08:05, lalu mencatat lonjakan ekstrem sebesar 1.000 perjalanan pada pukul 08:15-08:16! Algoritma penetapan harga dinamis (surge pricing) akan menyimpulkan terjadi lonjakan permintaan darurat di terowongan pada 08:15 dan menaikkan tarif penumpang berkali-kali lipat, sementara menganggap pukul 08:00 tidak ada aktivitas pelanggan sama sekali.

Hanya **event-time windowing** yang mampu menyajikan kebenaran analitis. Tidak peduli kapan data tiba di server pengolah, event dari 08:02:30 harus secara akurat dimasukkan ke dalam window `[08:00:00, 08:05:00)`.

### Mengenal Dataset Seed:
**Catatan jujur: aliran ini sintetis.** `fetch_data.py` membuatnya dari random seed tetap untuk meniru kendaraan dengan pengiriman tertunda dan tidak berurutan; ini bukan telemetri taksi sungguhan (untuk data nyata, lihat Modul 4.1 dan 4.2). Yang nyata adalah masalahnya: setiap angka di bawah ini diukur pada 1.000 event tersebut.

Dataset seed kita (`labs/mod-4-3/data/events_seed.jsonl`) berisi 1.000 event telemetri armada deterministik dari 50 kendaraan di berbagai zona taksi perkotaan:
```json
{
  "event_id": "evt_0001",
  "vehicle_id": "taxi_08",
  "event_time": 1704067318,
  "zone_id": 161,
  "fare_amount": 49.49,
  "trip_distance": 3.32,
  "passenger_count": 1
}
```
Karena perangkat seluler mengalami fluktuasi latensi jaringan (network jitter), **346 event dalam dataset ini tiba tidak berurutan** (di mana `event_time < previous_event_time`). Engine streaming Anda harus menata keteraturan data ini secara matematis.

> 💡 **Jeda Praktik 1 (Langkah 1: Profiling Stream Mentah & Pembuatan profile.json):**
> 1. Buat file `profile.json` di folder workspace Anda (`~/fleet/profile.json`) menggunakan teks editor.
> 2. Hitung 7 metrik statistik dari file `events_seed.jsonl`: `total_stream_events`, `min_event_time`, `max_event_time`, `distinct_vehicles`, `out_of_order_count`, `busiest_zone_id`, dan `busiest_zone_event_count`.
> 3. Jalankan pemeriksaan langkah 1 di terminal:
>    `python3 labs/mod-4-3/check.py ~/fleet --step 1`
> 4. **Indikator Sukses:** Seluruh 7 metrik berstatus `PASS`, memvalidasi ekstraksi profiling event stream Anda cocok 100% dengan data acuan.

:::ask Sebuah taksi menempelkan kartu pukul 08.02.30, tetapi event tiba di server pukul 08.15. Dengan window 5 menit menurut event time, di mana ia berada?
@options
di window [08.15, 08.20), saat server melihatnya
di window baru yang dibuat khusus untuk event terlambat
* di window [08.00, 08.05), saat kejadian sebenarnya
@why
Event time adalah saat kejadian itu terjadi. Hanya pengelompokan dengannya yang memberi metrik benar; pengelompokan menurut waktu tiba akan menampilkan lonjakan palsu pukul 08.15 dan kosong pukul 08.00.
:::

## @lesson Tumbling event-time window & penyimpanan analitik DuckDB
Saat aliran event masuk secara kontinu, langkah struktural pertama adalah mengelompokkan timestamp ke dalam interval berbatas dan mendefinisikan tabel target di warehouse.

```
Tumbling Window (Size = 300s, Slide = 300s): Blok tetap, berdampingan, tanpa tumpang-tindih
[00:00 - 05:00)        [05:00 - 10:00)        [10:00 - 15:00)
```

### 1. Perataan Tumbling Window:

:::talk Di window mana 10:07:30 berada?
@teacher Window tumbling berlebar 5 menit, selaras dengan jam: [10:00, 10:05), [10:05, 10:10), dan seterusnya. Sebuah event tiba dengan event time 10:07:30.
@ask Ke window mana ia termasuk?
@choice [10:07, 10:12), karena window dimulai pada event | Window tetap pada jam dan tidak dimulai pada event. Coba lagi.
@choice * [10:05, 10:10): event time dibulatkan ke bawah ke kelipatan 5 menit memberi awal window | Betul. Awal window tumbling adalah timestamp dibagi ukuran window, dibulatkan ke bawah, dikali ukuran. Setiap event mendarat di tepat satu window.
@choice [10:00, 10:05), karena 10:07 lebih dekat ke 10:00 | Pembulatan selalu ke bawah, bukan ke yang terdekat. Coba lagi.
@teacher Selaraskan window dengan jam memakai pembagian lantai, dan event yang sama selalu mendarat di window yang sama, pada setiap pengulangan.
:::

Tumbling window mempartisi aliran waktu menjadi blok-blok tetap yang tidak saling tumpang-tindih. Untuk ukuran window `L`, sebuah event pada timestamp `t` dimasukkan tepat ke **satu** window yang dimulai pada:
`t_start = floor(t / L) * L`
`t_end = t_start + L`
Tumbling window sangat ideal untuk penyelesaian transaksi finansial periodik (misalnya rekonsiliasi pendapatan per jam, rekap komisi harian pengemudi).

### 2. Skema Target Idempoten di DuckDB:
Setiap baris `(window_start, window_end, zone_id)` yang dipancarkan wajib memiliki primary key komposit agar pengulangan atau pemancaran ulang menimpa lewat staging sementara secara bersih tanpa menciptakan metrik ganda. Konversikan setiap timestamp epoch detik ke UTC naive (`datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None)`) agar cocok dengan kolom `TIMESTAMP` DuckDB lintas zona waktu mesin:
```sql
CREATE TABLE IF NOT EXISTS windowed_metrics (
    window_start TIMESTAMP,
    window_end TIMESTAMP,
    zone_id INTEGER,
    total_trips BIGINT,
    total_passengers BIGINT,
    total_fare DOUBLE,
    avg_fare DOUBLE,
    emitted_at TIMESTAMP,
    PRIMARY KEY (window_start, window_end, zone_id)
);
```

> 💡 **Jeda Praktik 2 (Langkah 2: Kontrak Tumbling Event-Time Window & Penyimpanan DuckDB):**
> 1. Buka file `stream_processor.py` di workspace Anda (`~/fleet/stream_processor.py`) menggunakan teks editor.
> 2. Implementasikan argumen CLI (`--input-stream`, `--output-dir`, `--state-file`, `--window-size`, `--watermark-delay`), kalkulasi tumbling window (`start = floor(ts / size) * size`), konversi UTC untuk `window_start`/`window_end`, flush akhir file (EOF) untuk window yang masih terbuka ke DuckDB, dan buat tabel `windowed_metrics` di DuckDB secara idempoten.
> 3. Jalankan pemeriksaan langkah 2 di terminal:
>    `python3 labs/mod-4-3/check.py ~/fleet --step 2`
> 4. **Indikator Sukses:** Seluruh pengujian langkah 2 berstatus `PASS`, memvalidasi skema DuckDB, pengelompokan tumbling window, dan pemancaran metrik agregasi.

:::drill python Window lima menit yang mana?
Window tumbling berukuran `size` detik mulai di setiap kelipatan `size`. Tulis `tumbling_start(ts, size)`: kembalikan awal window yang memuat detik `ts`.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("tumbling_start") ## Definisikan tumbling_start(ts, size).
tumbling_start(150, 300) == 0 ## 150 dtk ada di window pertama [0, 300).
tumbling_start(300, 300) == 300 ## Event tepat di batas memulai window berikutnya.
tumbling_start(1704067250, 300) == 1704067200 ## Timestamp Unix nyata dibulatkan ke bawah ke tanda 5 menit.
tumbling_start(59, 60) == 0 ## Window satu menit.
@hint
Bagi bulat `ts` dengan `size` untuk mendapatkan indeks window, lalu kalikan kembali dengan `size` (atau kurangkan sisa baginya).
@solution
def tumbling_start(ts, size):
    return ts // size * size
:::

:::ask Mengapa tabel windowed_metrics menyimpan window_start dan window_end sekaligus?
@options
* agar tiap baris menyebut irisan waktunya
karena database mewajibkan dua kolom waktu
untuk membuat tabel dua kali lebih besar
@why
Sebuah metrik baru bermakna bersama irisan waktunya. Menyimpan kedua ujung membuat tiap baris menjelaskan dirinya sendiri dan memudahkan memeriksa bahwa window tidak tumpang tindih atau berlubang.
:::

## @lesson Watermark, toleransi keterlambatan & DLQ Late Data
Jika kita mengelompokkan data berdasarkan event time, muncul dilema arsitektur kritis: **berapa lama engine streaming harus menunggu sebelum menyatakan sebuah window selesai dan memancarkan hasilnya?**
Jika modem kendaraan baru terhubung kembali tiga hari kemudian, apakah kita harus membiarkan seluruh window masa lalu tetap terbuka di memori? Tentu tidak. Mempertahankan jutaan window terbuka di memori RAM akan memicu crash Out Of Memory (OOM).

:::talk Tidak berurutan, atau terlambat?
@teacher Window berlebar 5 menit. Watermark ada di 10:05, jadi window [10:00, 10:05) sudah tertutup dan [10:05, 10:10) masih terbuka. Dua event tiba sekarang: satu dengan event time 10:06, satu dengan event time 10:02.
@ask Mana yang terlambat, dan apa yang terjadi padanya?
@choice Keduanya terlambat, karena keduanya tiba setelah watermark | Event 10:06 tidak lebih lama dari watermark: ia termasuk window yang masih terbuka. Coba lagi.
@choice * Event 10:02: window-nya sudah tertutup, jadi ia terlambat dan masuk ke dead-letter queue data terlambat | Betul. Event 10:06 hanya tidak berurutan dan dihitung seperti biasa. Hanya event untuk window yang sudah ditutup yang terlambat.
@choice Tidak ada: dalam event time tidak ada yang pernah terlambat | Watermark justru yang menentukan kapan sebuah window ditutup. Coba lagi.
@teacher Tidak berurutan itu normal dan ditangani dengan menunggu. Terlambat adalah keputusan yang Anda ambil saat menutup window, jadi biarkan event terlambat tetap terlihat di dead-letter queue.
:::

Di sinilah konsep **watermark** hadir (pertama kali diformalkan oleh Tyler Akidau dkk. dalam model Google MillWheel dan Apache Beam).

```
Event Stream:  [e1: t=100] ──> [e2: t=250] ──> [e3: t=190] ──> [e4: t=400]
                                                                     │
                                                 Delay = 120s        ▼
                                          Watermark = 400 - 120 = 280
                                          Window dengan end <= 280 DITUTUP!
```

### 1. Definisi Watermark:
Watermark adalah metrik temporal yang monotonik dan tidak pernah mundur, yang mewakili tingkat kelengkapan aliran data. Ketika nilai watermark `W = t`, sistem menyatakan jaminan:
`"Kami memperkirakan tidak ada lagi event dengan event_time <= t yang akan tiba di masa mendatang."`

Dalam engine streaming kita, kita menerapkan **bounded out-of-orderness watermark** dengan jeda toleransi keterlambatan (allowed lateness delay) sebesar `D`:
`W_kandidat = t_event - D`
`W = max(W_sebelumnya, W_kandidat)`

Nilai watermark **tidak boleh bergerak mundur**, bahkan ketika event yang out of order tiba dengan timestamp yang lebih tua dari timestamp terbaru yang pernah dicatat.

### 2. Siklus Hidup dan Penggusuran Window (Eviction):
Sebuah window didefinisikan oleh interval setengah terbuka `[t_start, t_end)`.
- **Window Terbuka:** Selama `t_end > W`, window berstatus terbuka di memori RAM. Setiap event yang berada di rentang waktu tersebut ditambahkan ke akumulator window.
- **Penggusuran / Penutupan Window:** Begitu watermark bergerak maju hingga `t_end <= W`, window dinyatakan ditutup. Hasil agregasi final dipancarkan ke database analitik (DuckDB), dan akumulator di memori dihapus untuk menghemat RAM. Di akhir file stream (EOF), pancarkan juga hasil sementara dari window yang masih terbuka ke DuckDB agar total agregasi batch lengkap, sambil tetap menyimpan akumulator terbuka tersebut di `open_windows` pada `offsets.json` jika proses dilanjutkan lagi dengan baris tambahan.

### 3. Out-of-Order vs. Late Data & Karantina Dead-Letter Queue (DLQ):
Sangat penting membedakan **event yang out of order** dengan **event yang late (terlambat)**:
- **Out-of-order event:** Event yang memiliki `t_event < t_terbaru_dilihat`, namun window tempatnya berada masih berstatus terbuka (`t_end > W`). Event ini **valid dan diterima**; metriknya langsung diakumulasikan ke window yang bersangkutan.
- **Late event:** Event yang window tujuannya sudah ditutup dan digusur dari memori (`t_end <= W`). Agregasi window tersebut sudah terlanjur dipancarkan ke konsumen hilir. Membuang data secara diam-diam menghilangkan jejak audit keuangan; memasukkannya ke window tertutup merusak integritas laporan historis. Solusi standar industri adalah mencatat event terlambat ke dalam **Dead-Letter Queue (DLQ)** (`<output-dir>/dlq/late_events.jsonl`) beserta metadata audit (`error_code: "LATE_EVENT"`, `event_id`, `event_time`, `current_watermark`, `dropped_at`, `raw_payload`):
```json
{
  "error_code": "LATE_EVENT",
  "event_id": "evt_0842",
  "event_time": 1704067280,
  "current_watermark": 1704067830,
  "dropped_at": "2024-01-08T12:00:00Z",
  "raw_payload": { ... }
}
```
Baris yang **bukan event yang sah** (terpotong, atau ada field yang hilang) masuk ke file yang sama dengan `error_code: "MALFORMED_EVENT"`, `event_id: null`, dan baris mentahnya sebagai `raw_payload`. Stream tetap berjalan, dan tidak ada yang hilang diam-diam.

Tim keandalan sistem (SRE) dapat memantau laju data yang masuk ke DLQ, memicu peringatan jika menara seluler tertentu mengalami keterlambatan paket parah, dan memproses ulang data tersebut di pipeline rekonsiliasi batch offline.

> 💡 **Jeda Praktik 3 (Langkah 3: Watermark Monotonik & Karantina DLQ Late Data):**
> 1. Buka file `stream_processor.py` di workspace Anda menggunakan teks editor.
> 2. Terapkan bounded watermark monotonik (`W = max(W, ts - delay)`), gusur dan pancarkan window saat `window_end <= W`, dan salurkan event terlambat ke `<output-dir>/dlq/late_events.jsonl` dengan `error_code: "LATE_EVENT"`.
> 3. Jalankan pemeriksaan langkah 3 di terminal:
>    `python3 labs/mod-4-3/check.py ~/fleet --step 3`
> 4. **Indikator Sukses:** Seluruh pengujian langkah 3 berstatus `PASS`, memvalidasi penanganan event out-of-order berjalan benar dan event late dikarantina tanpa merusak metrik window.

:::drill python Majukan watermark
Watermark out-of-orderness terbatas tertinggal dari event terbaru sebesar jeda `D`, dan **tidak pernah mundur**. Tulis `advance_watermark(w, event_time, delay)`: `w` adalah watermark saat ini (atau `None` di awal). Kembalikan `max(w, event_time - delay)`; bila `w` adalah `None`, kembalikan `event_time - delay`.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("advance_watermark") ## Definisikan advance_watermark(w, event_time, delay).
advance_watermark(None, 100, 30) == 70 ## Event pertama menetapkan watermark.
advance_watermark(70, 250, 30) == 220 ## Event yang lebih baru memajukannya.
advance_watermark(220, 190, 30) == 220 ## Event lebih lama (tak berurutan) tidak boleh memundurkannya.
advance_watermark(220, 250, 30) == 220 ## Kandidat yang sama memberi watermark yang sama.
@hint
Hitung nilai kandidat watermark dari `event_time` dikurangi `delay`. Jika watermark sebelumnya masih `None`, pakai kandidat itu; selain itu ambil nilai yang lebih besar antara watermark lama dan kandidat.
@solution
def advance_watermark(w, event_time, delay):
    candidate = event_time - delay
    if w is None:
        return candidate
    return max(w, candidate)
:::

:::drill python Terlambat untuk window-nya?
Window tumbling **tertutup** begitu watermark mencapai ujungnya. Event yang window-nya sudah tertutup terlalu terlambat dan masuk dead-letter queue. Tulis `is_too_late(event_time, size, watermark)`: kembalikan `True` bila ujung window event itu sama dengan atau sebelum watermark.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("is_too_late") ## Definisikan is_too_late(event_time, size, watermark).
is_too_late(150, 300, 100) == False ## Window [0, 300) masih terbuka: watermark 100.
is_too_late(150, 300, 300) == True ## Watermark mencapai ujung window.
is_too_late(450, 300, 300) == False ## Event ini milik [300, 600), yang terbuka.
is_too_late(299, 300, 1000) == True ## Window yang sudah lama tertutup.
@hint
Cari batas awal window tumbling milik `event_time` lalu tambahkan `size` untuk mendapatkan ujung window-nya, kemudian periksa apakah ujung tersebut tidak lebih besar daripada `watermark`.
@solution
def is_too_late(event_time, size, watermark):
    end = (event_time // size + 1) * size
    return end <= watermark
:::

:::ask Sebuah event tak berurutan tiba dengan timestamp lebih lama dari event terbaru sejauh ini. Apa yang terjadi pada watermark?
@options
ia mundur ke timestamp yang lebih lama
* tidak ada, watermark hanya bergerak maju
ia diatur ulang ke nol dan mulai lagi
@why
W = max(W_sebelumnya, t_event - D), jadi kandidat yang lebih kecil tidak mengubah apa pun. Jika watermark bisa mundur, window yang sudah dinyatakan lengkap akan terbuka lagi.
:::

## @lesson Consumer offset, checkpointing & idempotensi analitik
Engine streaming beroperasi terus-menerus tanpa henti. Gangguan perangkat keras, restart kontainer, dan pembaruan sistem operasi adalah keniscayaan di lingkungan produksi. Engine yang tangguh harus mampu bertahan dari crash dengan semantik **exactly-once processing** di lapisan database.

:::talk Menyimpan posisi saja tidak cukup
@teacher Pemroses stream Anda menjumlahkan perjalanan per window 5 menit di memori, dan menyimpan posisinya dalam stream, yaitu offset, setiap menit. Pukul 10:03 ia mogok di tengah window [10:00, 10:05) lalu dijalankan ulang.
@ask Apa yang harus sudah disimpan checkpoint, selain offset?
@choice Tidak ada lagi: event bisa dibaca ulang saja | Pembacaan dimulai lagi di offset yang tersimpan, jadi event sebelumnya tidak dibaca ulang, dan bagiannya dalam total window itu hilang. Coba lagi.
@choice Waktu jam dinding saat mogok | Waktu mogok tidak memberi tahu apa yang sudah terhitung. Coba lagi.
@choice * Total parsial window yang ada di memori, disimpan bersama offset | Betul. Posisi dan jumlah parsial harus disimpan sebagai satu kesatuan. Kalau tidak, window mulai dari tengah dan memancarkan total yang tidak lengkap.
@teacher Checkpoint adalah potret dari semua yang dibutuhkan pekerjaan untuk melanjutkan seolah tidak ada yang terjadi: di mana ia berada, dan apa yang sudah dihitungnya.
:::

```
Aliran Data Masuk (JSONL / Kafka)
           │
           ▼
┌───────────────────────┐
│ Stream Processor      │ ──[Simpan Checkpoint]──> offsets.json.tmp ──> [os.replace] ──> offsets.json
│ • Membaca baris N     │
│ • Update akumulator   │
└──────────┬────────────┘
           │
           ▼ [Pancarkan Window via Tabel Staging Sementara]
┌───────────────────────┐
│ DuckDB Warehouse      │ (DELETE WHERE pk IN staging; INSERT SELECT * FROM staging;)
│ PRIMARY KEY:          │
│ (start, end, zone_id) │
└───────────────────────┘
```

### 1. Kontrak Checkpoint (`offsets.json`):
Untuk melanjutkan pemrosesan tanpa harus mengulang pembacaan dari baris pertama, engine mencatat progres konsumsinya ke file checkpoint state (`last_offset` menggunakan hitungan baris berbasis 1, misalnya `enumerate(lines, start=1)` sehingga 200 baris pertama menghasilkan `last_offset: 200`):
```json
{
  "last_offset": 200,
  "high_watermark": 1704071270,
  "total_events_processed": 200,
  "total_late_events_dropped": 0,
  "total_windows_emitted": 118,
  "open_windows": {
    "1704071100_1704071400_186": {
      "trips": 4,
      "passengers": 7,
      "total_fare": 112.50
    }
  }
}
```

### 2. Aturan Pelestarian Akumulator In-Flight:
Kesalahan fatal yang sering dilakukan pemula adalah *hanya* menyimpan angka offset (`last_offset: 200`) dan melupakan akumulator window yang sedang berjalan di memori.
Jika proses terhenti saat window 5 menit baru terisi separuh, proses yang dimulai ulang dengan memori kosong akan memecah window tersebut menjadi dua fragmen: perjalanan sebelum crash dipancarkan dengan angka yang belum lengkap, dan perjalanan pasca-crash membentuk window terpisah yang cacat!
Untuk menjamin kontinuitas stream yang sempurna, checkpoint state wajib menyimpan angka offset berbasis 1 **sekaligus data akumulator window yang masih terbuka (`open_windows`)**. Saat akhir file tercapai (EOF), pancarkan juga hasil window terbuka ke DuckDB agar laporan lengkap, tetapi jangan hapus `open_windows` dari `offsets.json`, sehingga jika proses dilanjutkan lagi pada file yang lebih panjang, akumulator terbuka dipulihkan utuh dan upsert DuckDB menimpa baris yang sama secara idempoten.

### 3. Commit State Atomik via Rename POSIX:
Menulis langsung ke file `offsets.json` sangat berbahaya jika sistem operasi mati mendadak saat operasi tulis berlangsung:
```python
tmp_file = state_path.with_suffix(state_path.suffix + ".tmp")
tmp_file.write_text(json.dumps(state_data, indent=2))
tmp_file.replace(state_path)  # Atomik pada filesystem POSIX via syscall rename(2)
```
Proses lain atau prosedur pemulihan crash akan selalu membaca file JSON lama yang valid atau file JSON baru yang lengkap, tidak akan pernah menemukan file dengan isi terpotong separuh.

### 4. Idempotensi Penyimpanan di DuckDB:
Ketika engine pulih dari kegagalan, sistem biasanya membaca ulang beberapa event dari titik checkpoint terakhir. Jika operasi penulisan database adalah `INSERT` biasa, baris ganda akan merusak metrik analitik. Memakai primary key komposit `windowed_metrics` `(window_start, window_end, zone_id)` di atas, pancarkan agregat baru lewat tabel staging sementara, hapus key yang cocok, lalu sisipkan baris terbaru secara bersih.

:::ask Consumer stream memproses sebuah batch dan harus menyimpan offset-nya. Urutan mana yang paling selamat dari crash?
@options
simpan offset dulu, lalu proses batch-nya
* tulis hasil dulu, lalu simpan offsetnya
urutannya bebas, konsumen akan retry
@why
Jika Anda menyimpan offset dulu dan crash saat memproses, batch itu terlewat selamanya. Menyimpannya setelah hasil ditulis berarti crash hanya memutar ulang batch, yang diserap oleh penulisan yang idempoten. Aturan yang sama dengan checkpoint di capstone ingesti.
:::

> 💡 **Jeda Praktik 4 (Langkah 4: Checkpointing Consumer Offset & Crash Recovery):**
> 1. Buka file `stream_processor.py` di workspace Anda menggunakan teks editor.
> 2. Simpan `last_offset` dan akumulator in-flight `open_windows` secara atomik (`.tmp` + `os.replace`), serta baca offset pada awal eksekusi untuk melewati event yang sudah terproses.
> 3. Jalankan pemeriksaan langkah 4 di terminal:
>    `python3 labs/mod-4-3/check.py ~/fleet --step 4`
> 4. **Indikator Sukses:** Seluruh pengujian langkah 4 berstatus `PASS`, memverifikasi bahwa crash mendadak di tengah pemrosesan dapat dipulihkan tanpa duplikasi dan tanpa kehilangan event.

:::ask Bagaimana pemroses stream menyimpan checkpoint agar crash tidak pernah meninggalkan file setengah tertulis?
@options
menimpa offsets.json langsung, baris demi baris
menyimpan offset hanya di memori
* tulis file .tmp, lalu rename menimpa yang lama
@why
Rename bersifat atomik: pembaca atau proses pemulihan melihat checkpoint lama yang lengkap atau yang baru yang lengkap, tidak pernah buffer yang setengah tertulis.
:::

## @lesson Sliding window (`k_min .. k_max`) & penggusuran parsial
Arsitektur streaming real-time juga membutuhkan metrik yang diperhalus secara kontinu seiring berjalannya waktu (misalnya rata-rata tarif 5 menit terakhir yang diperbarui setiap 60 detik):

```
Sliding Window (Size = 300s, Slide = 60s): Blok bergerak, saling tumpang-tindih
[00:00 - 05:00)
   [01:00 - 06:00)
      [02:00 - 07:00)
         [03:00 - 08:00)
            [04:00 - 09:00)
```

Dengan durasi window `L` dan interval pergeseran `S` (di mana `S < L`), sebuah event pada timestamp `t` berada di beberapa window tumpang-tindih yang dimulai pada kelipatan bulat `k * S` sehingga:
`k * S <= t < k * S + L`
Maka batas indeks bilangan bulat `k` adalah:
`t - L < k * S <= t`, sehingga `(t - L) / S < k <= t / S`
Rentang nilai integer `k` bergerak dari:
`k_min = floor((t - L + S) / S)` hingga `k_max = floor(t / S)`
Untuk `L = 300 detik` dan `S = 60 detik`, setiap event masuk ke tepat `(300 / 60) = 5` window yang saling tumpang-tindih! Logika akumulator Anda harus memperbarui kelima bucket tersebut secara simultan.

- **Sliding window (keterbatasan yang diketahui):** sebuah event baru dikirim ke dead-letter hanya jika *semua* window-nya sudah tertutup. Jika sebagian tertutup dan sebagian masih terbuka, event memperbarui yang terbuka dan window yang sudah tertutup diam-diam tidak memilikinya. Engine sungguhan menghitung penjatuhan sebagian data seperti ini dalam sebuah metrik; ingat hal ini saat membandingkan hasil sliding dengan hitung ulang batch.

:::ask Dengan window 300 detik yang bergeser tiap 60 detik, dalam berapa window satu event biasa berada?
@options
* 5: ukuran window dibagi langkah geser
1: setiap event punya satu timestamp
300: satu untuk tiap detik dari window
@why
Event pada waktu t berada di setiap window yang mulai pada kelipatan slide S dengan k*S <= t < k*S + L. Untuk L = 300 dan S = 60 itu 300 / 60 = 5 window.
:::

## @lab Lab: lima langkah membangun engine streaming produksi
Bangun file `stream_processor.py` dan `profile.json` di ruang kerja Anda secara bertahap, dan jalankan modul pemeriksa setelah menyelesaikan setiap langkah. Pemeriksa memakai aliran seed (sintetis, lihat Materi 2) dan aliran pendek yang dibuatnya sendiri, lengkap dengan event out-of-order dan terlambat, menguji jitter jaringan, memutus proses secara mendadak, memverifikasi routing DLQ late data, dan memastikan kebenaran kalkulasi sliding window.

### @steps
1. **Persiapan.** Ikuti instruksi persiapan di Materi 1 (buat direktori `~/fleet`, aktifkan virtual environment, pasang dependensi, jalankan `fetch_data.py`, salin template `starter/stream_processor.py`). Teliti struktur `events_seed.jsonl` menggunakan Python atau DuckDB.
2. **Langkah 1: Profiling data stream.** Lakukan profiling terhadap 1.000 event seed dan tuliskan hasilnya ke `profile.json` dengan 7 kunci utama: `total_stream_events`, `min_event_time`, `max_event_time`, `distinct_vehicles`, `out_of_order_count`, `busiest_zone_id`, dan `busiest_zone_event_count`. Uji dengan opsi `--step 1`.
3. **Langkah 2: Kontrak dasar tumbling event-time window.** Bangun penguraian argumen CLI dan kalkulasi tumbling window (`--window-size 300`, `--watermark-delay 120`). Konversikan epoch detik ke UTC naive (`datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None)`), agregasikan `total_trips`, `total_passengers`, `total_fare`, dan `avg_fare` ke file `<output-dir>/warehouse.duckdb` (tabel `windowed_metrics`), termasuk flush window yang masih terbuka saat EOF. Pastikan eksekusi ulang menghasilkan nol duplikasi data. Uji dengan `--step 2`.
4. **Langkah 3: Perkembangan watermark & DLQ data terlambat.** Lacak high watermark monotonik (`W = max(W, t - delay)`). Gusur window yang telah tertutup ketika `t_end <= W`. Karantina event terlambat yang berada di luar window terbuka ke file `<output-dir>/dlq/late_events.jsonl` dengan kode kesalahan `error_code: "LATE_EVENT"`. Pemeriksa juga memberi aliran di mana event out-of-order akan menurunkan watermark yang ceroboh, dan aliran di mana watermark jatuh tepat di akhir sebuah window (window ditutup ketika `t_end <= W`, sama dengan termasuk). Uji dengan `--step 3`.
5. **Langkah 4: Checkpointing consumer offset & pemulihan crash.** Simpan `last_offset` (berbasis 1, mis. `enumerate(lines, start=1)`) dan akumulator window terbuka (`open_windows`) secara atomik ke `--state-file` (`.tmp` + `os.replace`), sambil tetap mem-flush window terbuka ke DuckDB saat EOF tanpa menghapusnya dari `open_windows`. Penguji akan menyimulasikan proses mati mendadak setelah 150 event, melanjutkan kembali dengan stream penuh, dan memastikan engine berhasil menyelesaikan tugas tanpa ada data ganda atau hilang. Uji dengan `--step 4`.
6. **Langkah 5: Sliding window.** Tambahkan dukungan untuk argumen `--window-slide` (misalnya ukuran 300 detik dengan pergeseran 60 detik). Salurkan setiap event masuk ke seluruh bucket window tumpang-tindih yang aktif. Buktikan total perjalanan dan tarif teragregasi cocok dengan rasio perkalian teoritis (`(size / slide) * raw`). Uji dengan `--step 5` dan `--step all`.
7. **Bukti kelulusan.** Setelah opsi `--step all` berhasil lolos tanpa kegagalan, jalankan perintah `python3 scripts/prove.py mod-4-3 ~/fleet` untuk memperoleh kode verifikasi yang dapat dimasukkan ke aplikasi kursus.

> 💡 **Jeda Praktik 5 (Langkah 5: Sliding Windows, Verifikasi Menyeluruh & Bukti Kelulusan):**
> 1. Di `stream_processor.py`, tambahkan dukungan sliding window (`--window-slide`) dengan menyalurkan setiap event ke seluruh interval tumpang-tindih `[k * S, k * S + L)`.
> 2. Jalankan pemeriksaan menyeluruh di terminal:
>    `python3 labs/mod-4-3/check.py ~/fleet --step all`
> 3. Hasilkan kode bukti verifikasi Capstone:
>    `python3 scripts/prove.py mod-4-3 ~/fleet`
> 4. **Indikator Sukses:** Seluruh tahapan pengujian berstatus `PASS` dan token bukti kelulusan dicetak ke terminal untuk verifikasi.

### @files
- labs/mod-4-3/starter/stream_processor.py :: Template awal: salin ke ruang kerja Anda dan kembangkan engine streaming di sana :: starter
- labs/mod-4-3/check.py :: Skrip pemeriksa otomatis: lima langkah, petunjuk bertingkat, dan pengujian kegagalan sistem :: test
- labs/mod-4-3/fetch_data.py :: Menghasilkan dan memverifikasi integritas hash SHA-256 dataset stream seed :: config
- labs/mod-4-3/requirements.txt :: duckdb, pyarrow :: config

### @deliverables
- Perintah `python3 labs/mod-4-3/check.py ~/fleet --step all` berhasil lulus 100% di komputer Anda di dalam virtual environment
- Anda mampu menjelaskan mengapa processing time memicu lonjakan metrik palsu saat koneksi perangkat seluler mengalami gangguan
- Anda mampu menguraikan bagaimana bounded watermark memfasilitasi data out of order sekaligus membatasi penggunaan memori RAM
- Anda mampu menjelaskan mengapa checkpointing stream wajib menyimpan akumulator in-flight bersamaan dengan nilai consumer offset
- File `NOTES.md` Anda mencatat analisis arsitektur mengenai kompromi antara latensi rendah dan kelengkapan data terlambat
- Sebelum menulis kode: `DESIGN.md` satu halaman di workspace Anda (template: `labs/shared/writing/design_doc_template_id.md`) yang lulus `python3 scripts/check_writing.py design ~/fleet/DESIGN.md`, lalu diperbarui setiap kali sebuah keputusan berubah

### @verify
```bash
python3 labs/mod-4-3/check.py ~/fleet --step all
python3 scripts/prove.py mod-4-3 ~/fleet
```

## @chaos Lonjakan data pasca-terowongan & distorsi penagihan tarif
### @scenario
Pada pukul 08:30 di hari Senin yang hujan, arus kendaraan komuter memasuki terowongan tol bawah laut sepanjang 3 kilometer. Koneksi jaringan seluler terputus total bagi ribuan kendaraan. Ketika armada keluar dari terowongan 12 menit kemudian, perangkat telematika di dalam kendaraan memancarkan 45.000 event penyelesaian perjalanan GPS yang tertimbun ke klaster Kafka pusat dalam durasi kurang dari lima detik.

Aplikasi streaming lama milik tim data mengelompokkan data berdasarkan **processing time** (menggunakan fungsi `datetime.now()` saat data tiba di server penampung). Hanya dalam lima detik, window processing time 08:42 mencatat 45.000 perjalanan selesai, sedangkan window antara pukul 08:30 hingga 08:41 tercatat kosong melompong dengan 0 perjalanan. Algoritma otomatis membaca terjadi lonjakan permintaan tak terduga, melipatgandakan tarif penumpang sebesar 4,5x dan mengirimkan armada kosong darurat ke mulut terowongan. Di saat bersamaan, laporan pendapatan pengemudi mencatat nol pemasukan selama 12 menit di terowongan, memicu ratusan tiket komplain ke layanan bantuan.

### @cause
Aplikasi lama mencampuradukkan waktu kedatangan paket di jaringan dengan waktu kejadian fisik di lapangan. Karena tidak menggunakan windowing berbasis event time dan tidak melacak watermark, fluktuasi latensi jaringan disalahartikan sebagai perubahan permintaan nyata di dunia fisik.

### @fix
1. **Beralih ke event time murni:** Batas interval window wajib dihitung secara ketat dari timestamp GPS sensor armada (`event_time`).
2. **Terapkan bounded watermark:** Majukan watermark secara monotonik dengan jeda toleransi keterlambatan yang memadai (misalnya 15 menit untuk perjalanan lintas terowongan).
3. **Karantina data yang benar-benar kedaluwarsa:** Jika event baru tiba setelah batas toleransi 15 menit berakhir, tolak event tersebut dari window operasional aktif dan salurkan ke Dead-Letter Queue untuk diaudit di luar alur transaksi utama.

### @pattern
Pisahkan secara mutlak antara event time dan waktu kedatangan jaringan dalam seluruh arsitektur data real-time. Terima data yang out of order selama masih dalam batas toleransi watermark, pertahankan akumulator aktif saat terjadi restart sistem, dan isolasi data yang terlambat ke dalam DLQ tanpa mencemari window analitik produksi yang telah diterbitkan.

## @quiz
### Mengapa pengelompokan telemetri streaming berdasarkan processing time menimbulkan bias analitik yang fatal saat terjadi gangguan sinyal seluler?
- [ ] Processing time membutuhkan akselerasi perangkat keras khusus yang menguras daya baterai perangkat seluler pelacak armada kendaraan
- [ ] Processing time memaksa database analitik mengunci seluruh tabel transaksi dan menolak koneksi pembacaan concurrent dari dasbor
- [x] Lonjakan latensi jaringan memusatkan data tertunda menjadi lonjakan semu dan mengabaikan waktu kejadian fisik sebenarnya di lapangan
- [ ] Format serialisasi JSON secara ketat melarang timestamp yang diproduksi oleh jam sistem operasi internal pada kontainer Linux

> Ketika klien seluler melintasi area tanpa sinyal, perangkat menyimpan data di buffer lokal dan memancarkannya secara serentak begitu sinyal pulih. Jika dihitung berdasarkan processing time, seluruh data tertimbun masuk ke satu window penerimaan yang sama, memicu lonjakan semu dan menggambarkan periode sebelumnya seolah-olah kosong.

### Bagaimana perilaku bounded out-of-orderness watermark ketika menerima event yang memiliki timestamp lebih kecil daripada timestamp tertinggi yang pernah dilihat?
- [x] Watermark tidak berubah sama sekali karena nilai watermark bersifat monotonik dan hanya diperbolehkan bergerak maju ke waktu yang lebih baru
- [ ] Watermark langsung mundur ke belakang mengikuti timestamp yang lebih kecil tersebut dan membuka kembali bucket window yang telah ditutup sebelumnya
- [ ] Processor langsung mengalami crash fatal dan menghapus seluruh riwayat consumer offset yang tersimpan pada klaster broker streaming
- [ ] Watermark menghentikan sementara seluruh pemrosesan pipeline terdistribusi sampai administrator manusia mengonfirmasi status jaringan

> Watermark memberikan jaminan kelengkapan data temporal dan bersifat monotonik murni (tidak pernah bergerak mundur). Ketika event out of order tiba, watermark mempertahankan nilai tertingginya: `W = max(W_sebelumnya, ts - delay)`. Nilainya tidak akan pernah surut.

### Dalam pemrosesan streaming berbasis event time, apa perbedaan mendasar antara out-of-order event dan late event?
- [ ] Out-of-order event berasal dari modem seluler sedangkan late event dihasilkan secara eksklusif oleh sensor IoT berbasis kabel serat optik
- [ ] Out-of-order event dialihkan menuju Dead-Letter Queue sedangkan late event langsung dibuang tanpa meninggalkan catatan log audit sama sekali
- [ ] Out-of-order event tidak memiliki primary key yang valid sedangkan late event memiliki nilai nominal transaksi keuangan yang bernilai negatif
- [x] Out-of-order event jatuh ke window terbuka yang batas akhirnya melebihi watermark, sedangkan late event masuk ke window yang sudah ditutup

> Event berstatus out of order jika tiba setelah event lain dengan timestamp lebih baru, tetapi window tujuannya masih terbuka (`t_end > W`). Event ini berhasil diakumulasikan. Event berstatus late (terlambat) jika window tujuannya sudah ditutup (`t_end <= W`); karena metrik window tersebut sudah terlanjur dipancarkan, data terlambat dikarantina ke DLQ.

### Untuk sliding window dengan durasi 300 detik dan slide step 60 detik, ke dalam berapa window yang tumpang-tindih sebuah event pada timestamp 1704067250 akan dimasukkan?
- [ ] Tepat satu window karena engine streaming selalu membatasi setiap baris data agar hanya berkontribusi pada satu bucket agregasi data
- [x] Tepat lima window yang tumpang-tindih karena panjang durasi window dibagi dengan interval pergeseran menghasilkan lima periode 60 detik
- [ ] Tepat sepuluh window tumpang-tindih karena setiap bucket sliding window mewajibkan pasangan dua arah dengan batas interval di sebelahnya
- [ ] Tepat nol window sampai high watermark bergerak melampaui batas atas seluruh blok partisi analitik per jam pada database target

> Pada sliding window, jumlah window tumpang-tindih yang mencakup suatu timestamp adalah `(durasi / slide)`. Dengan durasi 300 detik dan slide 60 detik, didapat `(300 / 60) = 5`. Event tersebut masuk ke lima window mulai dari `[1704066960, 1704067260)` hingga `[1704067200, 1704067500)`.

### Mengapa stream processor wajib menyimpan akumulator window di memori bersamaan dengan consumer offset ke dalam offsets.json?
- [x] Untuk mencegah pemecahan window yang sedang berjalan menjadi fragmen parsial jika processor mengalami crash sebelum window tertutup
- [ ] Karena storage engine DuckDB membutuhkan file state JSON eksternal untuk merekonstruksi tabel kamus kompresi data berbasis kolom
- [ ] Karena kernel Linux POSIX secara otomatis mengosongkan seluruh tabel analitik database saat skrip Python berhenti mendadak tanpa izin
- [ ] Untuk mengenkripsi angka consumer offset dengan tanda tangan kriptografi guna mencegah serangan replay data pada jaringan cloud publik

> Jika sistem hanya mencatat angka offset, crash di tengah-tengah window akan menghapus state akumulasi di memori. Saat proses hidup kembali, data sebelum crash tidak dapat digabungkan dengan data setelah crash, menghasilkan window terfragmentasi dengan hitungan parsial. Menyimpan `open_windows` menjamin kontinuitas pemulihan yang mulus.

### Bagaimana analytical warehouse menjamin idempotensi saat stream processor memancarkan ulang metrik window setelah pulih dari crash?
- [ ] Dengan menolak setiap batch baru yang memuat timestamp serupa dengan data yang telah diproses sebelumnya melalui kode respon error
- [ ] Dengan mematikan seluruh pipeline pemrosesan data secara otomatis begitu ditemukan data dengan identitas zona wilayah yang serupa
- [x] Dengan menetapkan primary key gabungan pada batas window dan zone ID, menghapus baris lama yang cocok, lalu menyisipkan data terbaru
- [ ] Dengan menyimpan seluruh metrik ke file log teks tanpa versi dan menyerahkan proses pembersihan duplikasi kepada analis bisnis di dasbor

> Operasi tulis yang idempoten menjamin bahwa pemutaran ulang batch event yang sama akan menghasilkan kondisi database yang identik. Dengan menetapkan primary key komposit pada `(window_start, window_end, zone_id)` dan menjalankan upsert (staging lalu replace atomik), penulisan ulang window akan memperbarui data tanpa menambah baris ganda.

### Mengapa pola pertukaran file atomik (menulis ke .tmp lalu memanggil os.replace) diwajibkan saat menyimpan checkpoint stream ke disk?
- [ ] Karena fungsi penulisan file bawaan Python tidak mampu memproses objek dictionary kompleks yang memuat nilai pecahan desimal presisi tinggi
- [ ] Karena sistem operasi POSIX mewajibkan ekstensi file sementara sebelum mengizinkan hak akses tulis bagi proses aplikasi pengguna biasa
- [ ] Karena penggantian nama secara atomik secara otomatis menyinkronkan isi file ke berbagai server fisik pada klaster terdistribusi cloud
- [x] Karena menulis langsung ke file target dapat meninggalkan data JSON yang rusak dan terpotong separuh jika proses terhenti di tengah jalan

> Jika server kehilangan daya atau sistem operasi mematikan proses di tengah operasi simpan, menulis langsung ke `offsets.json` akan meninggalkan file yang korup dan terpotong separuh, memusnahkan riwayat checkpoint. Menulis ke file `.tmp` lalu memanggil `os.replace` menjamin file selalu dalam kondisi versi lama yang utuh atau versi baru yang lengkap.

### Apa fungsi operasional utama dari Dead-Letter Queue (DLQ) dalam arsitektur real-time event streaming produksi?
- [ ] Menyimpan event prioritas tinggi agar dapat diproses mendahului lalu lintas data reguler saat terjadi lonjakan beban sistem produksi
- [x] Mengarantina event yang kedaluwarsa atau rusak beserta metadata audit sehingga pipeline tetap berjalan tanpa menghilangkan jejak data
- [ ] Berfungsi sebagai lapisan memori cache penampung sementara guna mempercepat kueri analitik SQL pada tabel dimensi yang sering diakses
- [ ] Memperbaiki timestamp yang rusak secara otomatis menggunakan algoritma kecerdasan buatan sebelum dimasukkan kembali ke tabel warehouse

> Dead-Letter Queue memberikan isolasi kegagalan tanpa menghilangkan rekaman data. Jika sebuah event terlambat atau rusak, menghentikan seluruh pipeline akan melumpuhkan operasional data bersih lainnya, sedangkan membuangnya secara diam-diam menghilangkan jejak audit. DLQ mengarantina data bermasalah beserta metadata error untuk investigasi dan pemutaran ulang offline.

## @resources
- [The Dataflow Model: A Practical Approach to Balancing Correctness, Latency, and Cost (Akidau et al., VLDB 2015)](https://www.vldb.org/pvldb/vol8/p1792-Akidau.pdf)
- [Streaming Systems: What, Where, When, and How of Large-Scale Data Processing (O'Reilly)](https://www.oreilly.com/library/view/streaming-systems/9781491983867/)
- [Apache Flink Documentation: Timely Stream Processing & Watermarks](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/time/)
- [DuckDB Documentation: Window Functions and Upsert Statements](https://duckdb.org/docs/sql/statements/insert#insert-on-conflict)

