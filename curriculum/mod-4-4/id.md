---
title: Capstone: Mengorkestrasi Pipeline Harian dengan Apache Airflow
duration: 3 minggu
summary: Bangun pipeline harian Apache Airflow untuk pemrosesan data lowongan kerja secara mandiri: lima task dalam satu rantai dependensi, jadwal yang berjalan sekali per hari, retry yang memulihkan keterlambatan file, quality gate yang menolak data rusak, serta pemuatan data yang dapat diulang atau dijalankan acak tanpa menduplikasi satu baris pun. Anda menerima kontrak teknis dan tujuh file kiriman harian; sistem penguji otomatis akan menjalankan DAG Anda dan memverifikasi hasilnya secara independen.
why: Banyak tutorial di internet hanya mengajarkan pembuatan DAG dengan tiga perintah print sederhana. Di dunia kerja nyata, Anda bertanggung jawab atas pipeline yang wajib beroperasi setiap malam, mampu bertahan saat file kiriman datang terlambat, menolak pengiriman yang mayoritas memuat data sampah, dan aman dijalankan ulang untuk tanggal masa lalu mana pun tanpa merusak konsistensi angka analitik. Airflow disyaratkan di sekitar sepertiga lowongan kerja data engineering yang kami survei, dan hampir setiap wawancara teknis menguji pemahaman Anda tentang apa yang terjadi pada data saat sebuah task mengalami kegagalan dan di-retry.
---

## @outcomes
- Menulis DAG Airflow 3 menggunakan TaskFlow API: jadwal harian (@daily), start date tetap yang timezone-aware, konfigurasi retry, rantai dependensi task, dan pertukaran nilai kecil antar-task
- Menggunakan logical date (`ds`) agar setiap eksekusi task murni merupakan fungsi deterministik dari tanggalnya, serta memahami prinsip catchup, backfill, dan data interval
- Menjamin pemuatan data ke analytical warehouse bersifat idempoten: tanggal yang sama dapat dijalankan dua kali, atau dengan urutan acak, dan menghasilkan data yang persis sama
- Mengubah file yang belum tiba menjadi percobaan retry otomatis dan kiriman data yang rusak menjadi penolakan yang tidak memodifikasi kondisi data di warehouse
- Menguji DAG secara lokal tanpa scheduler aktif menggunakan fungsi `dag.test()`, serta membaca status task dan riwayat percobaan (attempt)
- Memimpin wawancara system design 45 menit: bertanya, menghitung, menggambar, merusak rancangan sendiri, dan menyebut harga setiap pilihan
- Membuat Airflow menghasilkan satu task per file saat DAG berjalan, serta menangani tanpa file, terlalu banyak file, dan satu file rusak

## @prereq
Modul 0.1 (virtual environment), 1.2 (idempotensi, retry), 1.6 (ingesti, checkpoint), 2.1 (DuckDB), dan 2.4 (konsep orkestrasi; labnya memakai Dagster, di sini Anda mempelajari Airflow). Anda memerlukan Python 3.10 hingga 3.13, ruang disk kosong sekitar 1 GB (instalasi Airflow sendiri membutuhkan sekitar 450 MB), dan beberapa menit untuk mengunduh paket dependensi. Jika Python sistem Anda lebih baru (misalnya Python 3.14), biarkan `uv` mengambil Python 3.12 terpisah tanpa menyentuh Python sistem: dengan venv mana pun aktif jalankan `pip install uv`, lalu `uv venv --python 3.12 .venv-airflow`, `source .venv-airflow/bin/activate`, dan `uv pip install -r labs/mod-4-4/requirements.txt --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.1.8/constraints-3.12.txt`. Diukur di mesin yang hanya punya Python 3.14: Python 3.12 siap dalam 4 detik, Airflow 3.1.8 terpasang dalam 10 detik, dan DAG referensi lulus ke-43 pemeriksaan.

## @lesson Cara kerja capstone ini
> **Modul Sebelumnya yang Digabung:** Capstone ini menyatukan **Modul 0.1** (virtual environment terisolasi), **Modul 1.2** (retry & idempotensi), **Modul 1.6** (checkpoint ingesti & karantina), **Modul 2.1** (penyimpanan analitik DuckDB), serta **Modul 2.4** (penjadwalan DAG & semantik backfill, diterapkan di Apache Airflow 3).

Anda menerima sebuah **kontrak arsitektur**, **tujuh file pengiriman harian** berisi postingan lowongan kerja, serta **skrip pemeriksa otomatis**. Anda memiliki kebebasan penuh dalam merancang implementasi kode DAG Anda. Skrip pemeriksa hanya mengevaluasi hasil akhir yang dapat diamati: bagaimana parser Airflow membaca file DAG Anda, apa yang dituliskan oleh task ke database warehouse, serta bagaimana pipeline merespons saat file datang terlambat atau saat pengiriman data mengalami kerusakan parah. Sebagaimana halnya modul capstone lain dalam kursus ini, **Anda mengerjakannya sendiri secara mandiri**: tanpa menyalin solusi referensi dan tanpa membiarkan AI menulis seluruh kode untuk Anda. Kode bukti kelulusan di akhir capstone ini hanya memiliki arti jika dicapai melalui kerja keras Anda sendiri.

Dataset yang digunakan merupakan **data sintetis terarah**: skrip `fetch_data.py` menghasilkan data dari seed angka tetap untuk meniru karakteristik postingan lowongan kerja yang dikumpulkan dari empat portal karier (pekerjaan yang sama tercantum di beberapa portal, penulisan gaji dengan berbagai gaya teks, penulisan nama skill yang beragam, serta baris teks yang terpotong). Data ini tidak di-scrape dari situs mana pun. Namun, ragam kekacauan datanya mencerminkan kondisi lapangan yang sebenarnya.

Cara kerja skrip pemeriksa agar Anda memahami alur pengujiannya:

1. Sistem menyalin file `.py` di root direktori ruang kerja Anda ke dalam **folder privat sementara** dan membuat folder Airflow home khusus di sana (`<workspace>/.check/`, yang dihapus otomatis di akhir pengujian). Pengaturan dan database Airflow lokal Anda sendiri tidak akan tersentuh.
2. Sistem mengimpor file DAG Anda menggunakan parser internal Airflow untuk menginspeksi konfigurasinya: jadwal, start date, catchup, daftar task, urutan dependensi, dan pengaturan retry.
3. Sistem mengeksekusi DAG Anda menggunakan method **`dag.test()`** untuk serangkaian tanggal yang dipilih. Fungsi ini menjalankan seluruh task dalam satu proses Python lokal, tanpa memerlukan daemon scheduler yang berjalan di background, serta mematuhi konfigurasi retry. Sistem juga menetapkan variabel lingkungan `JOBS_INBOX`, `JOBS_WAREHOUSE`, dan `JOBS_QUARANTINE`.
4. Sistem membandingkan data di warehouse dengan nilai kebenaran yang dihitung secara independen dari file mentah, kemudian menyerang ketahanan pipeline Anda: pengujian rerun, eksekusi tanggal dengan urutan terbalik, file yang sengaja dibuat terlambat beberapa detik, serta kiriman data yang 60% isinya berupa teks sampah.

**Saat sebuah pemeriksaan gagal, cari tahu siapa yang salah.** Jalankan dulu `python3 scripts/doctor.py mod-4-4`: ia memeriksa komputer Anda (Python, alat, paket), bukan kode Anda. Jika semua lolos, jalankan ulang hanya langkah yang gagal, misalnya `python3 labs/mod-4-4/check.py ~/airflow-lab --step 3`, dan baca baris pertama pesannya: ia menyebut file, angka, atau perilaku yang salah. Tambahkan `--keep` agar folder `.check/` pribadi milik checker tetap ada, sehingga Anda bisa membaca log dan keluaran sebenarnya dari langkah yang gagal. Kegagalan yang menyebut perintah yang hilang, port yang sibuk, atau ruang yang habis adalah urusan laptop Anda; kegagalan yang menyebut angka atau file yang Anda tulis adalah urusan kode Anda.

Langkah persiapan workspace (hanya perlu dijalankan sekali):

```bash
cd ~/projects/DECourse                           # contoh path: ganti dengan folder tempat Anda meng-clone kursus
python3 -m venv ~/airflow-lab/venv && source ~/airflow-lab/venv/bin/activate
PYV=$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
pip install -r labs/mod-4-4/requirements.txt \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.1.8/constraints-$PYV.txt"
python3 labs/mod-4-4/fetch_data.py            # menghasilkan tujuh file pengiriman dan memeriksa hash-nya
cp labs/mod-4-4/starter/jobs_pipeline.py ~/airflow-lab/jobs_pipeline.py
```

**Python Anda 3.14 atau lebih baru?** Airflow versi ini tidak bisa dipasang di sana, dan blok di atas berhenti dengan `404 Client Error`. Buat environment dengan Python 3.12 (Python Anda sendiri tidak berubah), lalu lanjutkan dari baris `PYV=`:

```bash
# hanya jika python3 --version menampilkan 3.14 atau lebih baru: pakai ini SEBAGAI PENGGANTI baris "python3 -m venv ..." di atas
source venv/bin/activate && python -m pip install uv
uv venv --clear --seed --python 3.12 ~/airflow-lab/venv
deactivate; source ~/airflow-lab/venv/bin/activate
```

Argumen `--constraint` mengunci versi dependensi yang telah teruji kompatibel secara resmi dengan Airflow; menginstal Airflow tanpa constraint file sering kali menimbulkan konflik versi library di Python. Proses instalasi memerlukan waktu sekitar 2 hingga 5 menit. Pemeriksaan penuh atas seluruh langkah memerlukan waktu sekitar dua menit, karena engine Airflow memerlukan beberapa detik untuk melakukan bootstrapping internal pada setiap pengujian run.

Bantuan petunjuk tersedia dalam tiga level bertingkat (`--hint 1`, `2`, `3`). Luangkan waktu minimal 30 menit untuk menganalisis masalah sebelum meminta petunjuk. Menghadapi pesan error secara mandiri adalah cara terbaik melatih kemampuan membaca pesan diagnostik Airflow, keterampilan yang akan sangat sering Anda gunakan di lingkungan kerja produksi.

> 🛠 **Coba sendiri (30 menit, terminal).** Kerjakan persiapan di atas di `~/airflow-lab` (instalasi Airflow butuh beberapa menit; pertahankan constraint file-nya). Sebelum menulis DAG, jalankan `python3 labs/mod-4-4/check.py ~/airflow-lab --step 1`, lalu `--step 1 --hint 1`. Lalu lihat isi `labs/mod-4-4/data/inbox/`: ada berapa file, dan seperti apa satu baris dari satu file?
>
> **Seharusnya Anda melihat:** `fetch_data.py` melaporkan `wrote 7 delivery files into .../labs/mod-4-4/data/inbox`. Pemeriksa mencetak `== Step 1: profile the seven deliveries (profile.json)`, `FAIL  profile.json exists in your workspace`, dan `0 passed, 1 failed`. Petunjuk 1 menyarankan membaca ketujuh file dengan `json` dan `collections`, menghitung lebih dulu, dan melihat baris-baris yang aneh dengan mata. Inbox berisi tujuh file, satu per hari, dan setiap baris adalah satu objek JSON.

:::ask Bagaimana checker melihat DAG Anda?
@options
ia membaca file sebagai teks dan menghitung kata kunci
* ia mengimpor DAG, memeriksanya, lalu menjalankannya
ia hanya melihat tangkapan layar yang Anda unggah
@why
Checker memberi workspace Anda Airflow home pribadi, mengimpor file DAG, memeriksa jadwal, tanggal mulai, tugas, urutan, dan retry, lalu menjalankannya, termasuk kiriman terlambat dan rusak.
:::

## @lesson Mengenal data pengiriman
Setiap hari, tepat satu file pengiriman tiba di folder inbox: mulai dari `jobs_2026-03-01.jsonl` hingga `jobs_2026-03-07.jsonl`. Setiap baris mewakili satu postingan lowongan kerja dalam format objek JSON:

```json
{"source": "glints", "source_job_id": "gl-164", "title": "qa engineer", "company": "Rajawali Energi", "location": "Jakarta",
 "salary_text": "Rp 12-15jt", "posted_at": "2026-03-02", "skills": ["Power BI", "SQL", " Communication ", "leadership"]}
```

Kekacauan yang sengaja disematkan ke dalam file-file data ini:

- **Baris data rusak.** Beberapa baris terpotong di tengah jalan sehingga menghasilkan JSON tidak valid, beberapa baris tidak memuat field wajib atau bernilai string kosong setelah di-trim, dan beberapa baris mencantumkan format tanggal `posted_at` yang tidak valid (misalnya `31/02/2026` atau teks `yesterday`).
- **Satu hari memuat data yang mayoritas sampah.** Perhatikan rasio baris yang tidak dapat digunakan per file pengiriman: pengiriman pada salah satu hari memiliki rasio kegagalan yang jauh lebih buruk daripada hari-hari lainnya. Pipeline produksi wajib mampu mendeteksi anomali ini.
- **Pekerjaan yang sama di beberapa portal.** Posisi dari perusahaan, judul, dan lokasi yang sama dapat muncul di dua, tiga, atau empat portal kerja sekaligus, di mana setiap baris memiliki `source_job_id` uniknya masing-masing. Judul dan nama perusahaan ditulis dengan kombinasi huruf kapital yang berbeda serta spasi tambahan.
- **Teks rentang gaji dalam berbagai variasi format**: misalnya `Rp 8.000.000 - 12.000.000/Bulan`, `IDR 7,000,000 - 9,000,000 per month`, `Rp 5-10jt`, `Rp 6,5-8,5jt`, `Rp 9.000.000/Bulan`, teks tanpa angka seperti `Negotiable`, atau tidak ada data gaji sama sekali (null/kosong).
- **Variasi penulisan skill**: misalnya `SQL`, `sql`, ` Sql `, `powerbi`, `Power-BI`, `postgres`, dan `gcp`.
- **Postingan ulang (reposts).** Suatu pekerjaan dapat diposting kembali pada hari berikutnya. Dalam pemodelan data harian, kemunculan tersebut dihitung sebagai postingan baru yang aktif pada hari itu.

Pertanyaan yang wajib Anda selesaikan sebelum mulai menulis kode (langkah 1 pada skrip penguji meminta Anda menghitung sembilan angka profil data): berapa total baris teks yang ada, berapa baris yang tidak dapat digunakan dan apa rincian alasan kegagalannya untuk masing-masing dari ketiga kategori, berapa portal sumber data yang tercatat, portal mana yang paling banyak memuat postingan, berapa baris yang mencantumkan informasi gaji, dan hari mana yang memiliki kualitas data terburuk. Hitung angka-angka ini menggunakan skrip Python sederhana. Jangan melewati langkah ini: angka-angka tersebut merupakan tolok ukur rekonsiliasi data pertama Anda yang akan dicocokkan dengan hasil pipeline nantinya.

> 💡 **Jeda Praktik 1 (Langkah 1: Profiling File Pengiriman & Pembuatan profile.json):**
> 1. Buat file `profile.json` di folder workspace Anda (`~/airflow-lab/profile.json`) menggunakan teks editor.
> 2. Hitung 9 metrik statistik dari ketujuh file pengiriman di folder inbox: `files`, `lines_total`, `invalid_json_lines`, `lines_missing_required`, `lines_bad_date`, `distinct_sources`, `busiest_source`, `lines_with_salary`, dan `worst_day`.
> 3. Jalankan pemeriksaan langkah 1 di terminal:
>    `python3 labs/mod-4-4/check.py ~/airflow-lab --step 1`
> 4. **Indikator Sukses:** Seluruh 9 metrik berstatus `PASS`, membuktikan profiling kualitas data pengiriman Anda cocok 100% dengan nilai acuan.

:::drill python Mengapa baris ini tak bisa dipakai?
Tiap file harian berisi satu objek JSON per baris. (Latihan pemanasan pada file sensor karangan, bukan data capstone.) Tulis `line_status(line)`: kembalikan `"invalid_json"` jika baris bukan objek JSON; `"missing_field"` jika `sensor` atau `value` tidak ada atau kosong setelah di-trim; `"bad_date"` jika `day` bukan tanggal ISO `YYYY-MM-DD`; selain itu `"ok"`. Periksa dalam urutan itu.
@starter
import json
from datetime import date
# tulis fungsi Anda di bawah baris ini

@check
defines("line_status") ## Definisikan line_status(line).
line_status('{"sensor": "a1", "value": "5", "day": "2026-03-01"}') == "ok" ## Baris yang baik.
line_status('{"sensor": "a1", "val') == "invalid_json" ## Terpotong di tengah.
line_status('[1, 2]') == "invalid_json" ## JSON valid, tetapi bukan objek.
line_status('{"sensor": "  ", "value": "5", "day": "2026-03-01"}') == "missing_field" ## Kosong setelah di-trim.
line_status('{"sensor": "a1", "day": "2026-03-01"}') == "missing_field" ## Tidak ada value sama sekali.
line_status('{"sensor": "a1", "value": "5", "day": "31/02/2026"}') == "bad_date" ## Bukan tanggal ISO.
@hint
Periksa aturan secara berurutan: pertama parse JSON di dalam blok `try/except` dan pastikan hasilnya berupa dictionary; berikutnya periksa kedua field wajib ada dan tidak kosong setelah spasi tepinya dibuang; terakhir parse `"day"` menggunakan `date.fromisoformat` di dalam `try/except`.
@solution
import json
from datetime import date
def line_status(line):
    try:
        obj = json.loads(line)
    except ValueError:
        return "invalid_json"
    if not isinstance(obj, dict):
        return "invalid_json"
    for field in ("sensor", "value"):
        if not str(obj.get(field) or "").strip():
            return "missing_field"
    try:
        date.fromisoformat(str(obj.get("day")))
    except ValueError:
        return "bad_date"
    return "ok"
:::

:::ask Kiriman satu hari sebagian besar sampah (lebih dari separuh tak bisa dipakai). Apa yang sebaiknya dilakukan pipeline pada hari itu?
@options
memuat baris yang bisa di-parse dan diam saja
menghapus semua hari sebelumnya agar konsisten
* menolaknya dengan jelas tanpa memuat apa pun
@why
Kiriman dengan lebih dari separuh baris gagal menandakan masalah di hulu. Menggagalkan `validate` sebelum apa pun ditulis membuatnya terlihat dan membiarkan hari-hari sebelumnya tetap utuh; karantina baris rusak hanya dipakai pada hari yang lolos batas kualitas 50%.
:::

## @lesson Airflow dalam lima belas menit
**Apache Airflow** adalah platform orkestrasi untuk mendefinisikan, menjadwalkan, dan memantau alur kerja data secara terprogram menggunakan bahasa Python. Anda merancang dependensi alur kerja; Airflow mengelola penjadwalannya, mengeksekusi task sesuai urutan, menangani retry otomatis saat terjadi error, mencatat setiap riwayat percobaan eksekusi, serta menyajikan visualisasinya melalui antarmuka web.

- **DAG** (directed acyclic graph) adalah representasi alur kerja: sekumpulan task beserta hubungan ketergantungan antar-task tanpa adanya perulangan siklis (loop). DAG didefinisikan dalam file Python biasa yang **diimpor berulang kali secara berkala oleh scheduler Airflow** untuk mendeteksi apakah terjadi perubahan konfigurasi. Oleh karena itu, level teratas (top-level) file DAG harus sangat ringan dan terbebas dari side-effect: dilarang membuka koneksi database, dilarang membaca isi file, dilarang memanggil request jaringan, dan dilarang menggunakan `datetime.now()` di pengaturan. Pekerjaan pemrosesan data nyata wajib diletakkan *di dalam* fungsi task, yang hanya dieksekusi saat dijadwalkan.
- **Task** adalah satu unit kerja terisolasi. Dalam TaskFlow API modern, Anda cukup menulis fungsi Python biasa dan membubuhkan dekorator `@task`; nama fungsi tersebut secara otomatis menjadi ID task. Memanggil fungsi task layaknya fungsi biasa (`validate(extract())`) mendefinisikan urutan eksekusi sekaligus jalur pertukaran data antar-task.
- **Pertukaran data.** Nilai yang di-return oleh sebuah task diteruskan ke task berikutnya melalui database metadata Airflow (mekanisme *XCom*). Fitur ini dirancang khusus untuk memindahkan data **berukuran kecil**: path file, angka ringkasan baris, atau tanggal. Jangan pernah me-return dataset berisi ribuan baris data; simpan data tersebut ke dalam file staging atau tabel database dan kembalikan lokasi path penyimpanannya.
- **Jadwal dan tanggal logis (logical date).** Konfigurasi `schedule="@daily"` membuat satu jadwal eksekusi per hari. Setiap run memiliki *logical date* unik, dan fungsi task dapat menerima nilai ini dalam format string `ds` (misalnya `"2026-03-02"`) cukup dengan menambahkan parameter `ds` pada fungsi. **Gunakan parameter `ds` ini alih-alih tanggal hari ini**: run untuk tanggal 2 Maret harus selalu memproses file kiriman 2 Maret baik saat dieksekusi tepat pada 2 Maret, pada 9 Maret (karena terlambat), maupun saat proses backfill historis.
- **Start date dan catchup.** Pengaturan `start_date` menentukan titik awal jadwal alur kerja; nilai ini wajib berupa tanggal tetap yang timezone-aware, bukan `datetime.now()` (start date yang berubah setiap kali file diimpor akan merusak konsistensi penjadwal). Opsi `catchup=True` akan memicu eksekusi massal untuk setiap hari yang terlewat sejak `start_date` begitu DAG diaktifkan; sedangkan dengan `catchup=False`, sistem hanya menjadwalkan eksekusi untuk periode baru dan membiarkan periode masa lalu dieksekusi secara manual bila diperlukan (*backfill*).
- **Retry.** Parameter `retries` dan `retry_delay` (di dalam `default_args`) menentukan berapa kali dan berapa lama jeda tunggu saat sebuah task yang gagal dicoba kembali. Task yang *melempar exception* dianggap gagal dan akan dijadwalkan untuk retry. Task yang diam-diam mengembalikan hasil yang salah akan dianggap sukses oleh Airflow, dan kerusakan data tidak akan terdeteksi. Di lingkungan produksi nyata jeda retry biasanya berdurasi beberapa menit; dalam lab capstone ini jeda retry dibatasi maksimal 5 detik agar pemeriksa otomatis tidak menunggu terlalu lama.
- **Status (States).** Task dapat berstatus `success`, `failed`, `up_for_retry`, atau `upstream_failed` (tidak dijalankan karena task sebelumnya mengalami kegagalan). Sebuah run berstatus `success` atau `failed`.
- **`max_active_runs=1`** membatasi agar hanya ada satu run aktif dari DAG ini pada satu waktu, mencegah dua hari pemrosesan menulis ke tabel database yang sama secara bersamaan.

Dekorator `@dag` menerima parameter `dag_id`, `schedule`, `start_date`, `catchup`, `max_active_runs`, `default_args`, dan `tags`. Anda mengimpor dekorator ini melalui `from airflow.sdk import dag, task`. Untuk mencoba secara mandiri: perintah `airflow standalone` menjalankan seluruh sistem lengkap dengan server web (terminal akan menampilkan kredensial login); fungsi `dag.test(logical_date=...)` mengeksekusi satu run penuh di dalam proses terminal Anda sendiri, yang merupakan mekanisme yang dipakai oleh skrip penguji dan sangat disarankan untuk Anda gunakan selama pengembangan. Pengujian kami mencatat waktu eksekusi sekitar 10 detik untuk satu run penuh DAG lima task, di mana sebagian besar waktu dipakai untuk inisialisasi internal Airflow.

Dua prinsip utama yang jauh lebih krusial daripada sekadar operator Airflow: **jadikan setiap task sebagai fungsi murni dari tanggal dan inputnya saja**, serta **jadikan setiap operasi penyimpanan menggantikan (replace) data lama alih-alih menambahkan (append)**. Seluruh materi berikutnya dalam modul ini berfokus pada penerapan kedua prinsip tersebut.

> 💡 **Jeda Praktik 2 (Langkah 2: Struktur DAG & Pengaturan Kontrak Rantai Task):**
> 1. Buka file `jobs_pipeline.py` di workspace Anda (`~/airflow-lab/jobs_pipeline.py`) menggunakan teks editor.
> 2. Definisikan DAG `@dag` dengan `dag_id="jobs_pipeline"`, `schedule="@daily"`, `catchup=False`, `max_active_runs=1`, `start_date` tetap (misalnya 2026-03-01 UTC), dan lima fungsi `@task` yang dirangkai berurutan: `extract` → `validate` → `transform` → `load` → `publish_mart` dengan retries minimal 2 dan retry_delay <= 5s.
> 3. Jalankan pemeriksaan langkah 2 di terminal:
>    `python3 labs/mod-4-4/check.py ~/airflow-lab --step 2`
> 4. **Indikator Sukses:** Seluruh pemeriksaan konfigurasi DAG berstatus `PASS`, memastikan file DAG diimpor tanpa error dan top-level parsing tuntas dalam tempo cepat.

:::ask Airflow mengimpor file DAG Anda berulang kali. Apa yang cocok berada di tingkat atas file itu?
@options
* hanya kode ringan: import dan DAG-nya sendiri
koneksi database, dibuka sekali untuk semua task
loop yang membaca seluruh inbox
@why
Tingkat atas berjalan setiap kali Airflow mem-parse file, bukan hanya saat task berjalan. Membuka koneksi atau membaca file di sana memperlambat scheduler dan bermasalah aneh; kerjakan itu di dalam task.
:::

## @lesson Kontrak arsitektur teknis
Pelajaran ini merupakan spesifikasi formal alur kerja. Skrip pemeriksa otomatis menguji kepatuhan kode Anda terhadap kontrak ini secara ketat.

**File dan lingkungan kerja.** Direktori ruang kerja Anda memuat file `jobs_pipeline.py` (file utama DAG; modul pembantu diizinkan asalkan berupa file `.py` yang berada di direktori yang sama, bukan di subfolder) dan file `profile.json`. Skrip penguji menyediakan tiga variabel lingkungan; baca variabel-variabel ini **di dalam fungsi task** saat dieksekusi, bukan di level teratas file saat modul diimpor: `JOBS_INBOX` (folder penyedia file `jobs_YYYY-MM-DD.jsonl`), `JOBS_WAREHOUSE` (lokasi path file database DuckDB), dan `JOBS_QUARANTINE` (folder penampung baris data yang ditolak). File staging untuk pertukaran data antar-task dapat diletakkan di dalam subfolder dari direktori warehouse.

:::talk Menyalakan DAG lama
@teacher DAG Airflow Anda punya `start_date` tiga bulan lalu dan `catchup=True`. Anda menyalakannya hari ini, dengan jadwal harian.
@ask Apa yang langsung dilakukan Airflow?
@choice Hanya menjalankan hari ini | Itu yang dilakukan `catchup=False`. Dengan `catchup=True` masa lalu ikut dihitung. Coba lagi.
@choice * Menjadwalkan satu putaran untuk setiap hari sejak tanggal mulai, sekitar sembilan puluh putaran sekaligus, yang bisa membebani sumber | Betul. Mengejar ketertinggalan berguna untuk backfill yang disengaja, dan berbahaya sebagai kejutan. Atur `catchup=False` dan backfill hari yang Anda inginkan dengan sengaja, dalam batch terkendali.
@choice Tidak ada, sampai Anda memicunya dengan tangan | Jadwal mulai membuat putaran begitu DAG menyala. Coba lagi.
@teacher Jadikan backfill sebuah keputusan, bukan efek samping.
:::

**Konfigurasi DAG.** Menggunakan `dag_id` bernama `jobs_pipeline`; frekuensi satu run per hari (`@daily`); konfigurasi `start_date` tetap yang timezone-aware tidak lebih lambat dari 2026-03-01; opsi `catchup=False`; konfigurasi `max_active_runs=1`; setiap task memiliki `retries` minimal 2 serta `retry_delay` lebih dari 0 dan maksimal 5 detik. Terdiri dari lima task yang terhubung dalam satu rantai dependensi sekuensial dengan ID persis seperti ini: `extract` → `validate` → `transform` → `load` → `publish_mart`.

**Operasi yang dijalankan masing-masing task untuk tanggal `ds`:**

1. `extract`: mencari keberadaan file `jobs_<ds>.jsonl` di dalam folder inbox. Jika file belum ditemukan, **lemparkan exception** (karena pengiriman file mungkin hanya terlambat beberapa detik; Airflow akan menangani kondisi ini melalui retry otomatis).
2. `validate`: membaca baris data (abaikan baris kosong) dan menolak baris data berdasarkan urutan validasi berikut: baris bukan berupa objek JSON yang valid (`invalid_json`); salah satu dari kolom `source`, `source_job_id`, `title`, atau `company` hilang atau bernilai kosong setelah di-trim (`missing_field`); kolom `posted_at` bukan merupakan format tanggal ISO `YYYY-MM-DD` (`bad_date`). Jika **lebih dari 50%** dari total baris data dinyatakan tidak valid, **lemparkan exception**: kiriman data pada hari tersebut ditolak sepenuhnya. Jika tidak melampaui ambang batas kegagalan, tuliskan baris-baris yang ditolak ke file `JOBS_QUARANTINE/rejected_<ds>.jsonl` (satu objek JSON per baris memuat alasan `reason` dan teks asli `line`), lalu teruskan baris data yang valid ke task berikutnya.
3. `transform`: untuk setiap baris data yang valid, susun nilai `job_key` = `company|title|location`, di mana setiap komponen di-trim, spasi berlebih dirapatkan menjadi satu spasi, dan diubah menjadi huruf kecil. Baris data dengan `job_key` yang identik dianggap sebagai **satu pekerjaan yang sama** (postingan yang terdaftar di beberapa portal kerja sekaligus): pertahankan nilai atribut dari baris yang pertama kali muncul di file, dan hitung jumlah portal uniknya sebagai `n_sources`. Kolom `title`, `company`, dan `location` disimpan dalam format bersih tersebut. Parsing teks `salary_text` menjadi batas minimum dan maksimum **dalam mata uang IDR per bulan**: ekstrak angka dari teks; jika teks memuat kata `jt`, kalikan dengan satu juta dengan koma sebagai pemisah desimal, jika tidak, tanda titik dan koma berfungsi sebagai pemisah ribuan; jika hanya ada satu angka maka nilai minimum sama dengan maksimum; jika tidak memuat angka maka kedua batas bernilai NULL.

   | Format `salary_text` | min | max |
   |---|---|---|
   | `Rp 8.000.000 - 12.000.000/Bulan` | 8000000 | 12000000 |
   | `IDR 7,000,000 - 9,000,000 per month` | 7000000 | 9000000 |
   | `Rp 5-10jt` | 5000000 | 10000000 |
   | `Rp 6,5-8,5jt` | 6500000 | 8500000 |
   | `Rp 9.000.000/Bulan` | 9000000 | 9000000 |
   | `Negotiable`, string kosong, atau tidak ada | NULL | NULL |

   Normalisasi setiap skill: lakukan trim, rapatkan spasi, ubah ke huruf kecil, lalu terapkan pemetaan alias berikut: `postgres` → `postgresql`, `powerbi` → `power bi`, `power-bi` → `power bi`, `py` → `python`, `gcp` → `google cloud`, `amazon s3` → `s3`. Setiap pekerjaan mencatat setiap skill maksimal satu kali.
4. `load`: menulis data ke dalam tabel di bawah ini **khusus untuk tanggal `ds` yang sedang diproses**, menggantikan data apa pun yang sebelumnya ada untuk tanggal tersebut, dan dilakukan secara atomik (seluruhnya tersimpan atau tidak sama sekali).
5. `publish_mart`: membangun ulang tabel mart analitik `mart_skill_demand(skill, job_postings, share_pct)` dari tabel-tabel utama untuk seluruh tanggal yang telah termuat: `job_postings` adalah jumlah baris pada tabel `job_skills` untuk skill tersebut, dan `share_pct` dihitung dengan rumus `100 * job_postings / (total baris di tabel jobs)` dibulatkan hingga 1 angka desimal.

**Struktur tabel** di dalam `JOBS_WAREHOUSE`: tabel `jobs(ds DATE, job_key, title, company, location, salary_min_idr BIGINT, salary_max_idr BIGINT, n_sources INTEGER)` dengan satu baris per kombinasi `ds` dan `job_key`, serta tabel relasi `job_skills(ds DATE, job_key, skill)`.

> 💡 **Jeda Praktik 3 (Langkah 3: Eksekusi Penuh Satu Hari: Validasi, Transformasi & Warehouse):**
> 1. Buka file `jobs_pipeline.py` di workspace Anda menggunakan teks editor.
> 2. Lengkapi logika kelima task untuk memproses data berdasarkan parameter `ds`: validasi baris rusak ke karantina, normalisasi gaji dan alias skill, muat ke tabel `jobs` dan `job_skills` di DuckDB, serta publikasikan `mart_skill_demand`.
> 3. Jalankan pemeriksaan langkah 3 di terminal:
>    `python3 labs/mod-4-4/check.py ~/airflow-lab --step 3`
> 4. **Indikator Sukses:** Seluruh pengujian langkah 3 berstatus `PASS`, membuktikan satu hari pemrosesan menghasilkan baris tabel dan metrik mart yang 100% akurat.

:::ask File kiriman hari itu belum tiba saat `extract` berjalan. Apa yang sebaiknya dilakukan task?
@options
mengembalikan hasil kosong dan membiarkan run menjadi hijau
* melempar exception, agar Airflow menunggu dan mencoba ulang
membuat file kosong agar task berikutnya bisa jalan
@why
File yang hilang mungkin hanya terlambat. Melempar membuat Airflow mencoba ulang setelah jeda, dan file yang tiba beberapa detik kemudian terambil. Mengembalikan kosong memberi run hijau dan hari yang kosong.
:::

## @lesson Merancang pipeline agar tahan banting
:::talk Putaran hari Senin, eksekusi hari Rabu
@teacher Putaran untuk logical date 2 Maret gagal pada malam hari karena file kiriman terlambat. Tidak ada yang menyadarinya sampai 9 Maret, ketika Anda mengosongkan putaran yang gagal agar Airflow menjalankannya lagi.
@ask File mana yang sekarang harus dibaca `extract`?
@choice File tanggal 9 Maret, karena itu hari ini | Putaran itu milik 2 Maret, apa pun kata jam. Membaca file hari ini akan memuat hari yang salah dengan nama 2 Maret. Coba lagi.
@choice * File tanggal 2 Maret, diambil dari logical date putaran itu (`ds`), karena putaran itu milik hari tersebut | Betul. Segala sesuatu adalah fungsi dari logical date, bukan dari jam. Itulah yang membuat Anda bisa menjalankan ulang atau backfill hari mana pun di masa lalu dan mendapat data yang benar.
@choice File terbaru di folder | "Terbaru" bergantung pada kapan Anda bertanya, jadi pengulangan akan memberi hasil berbeda. Coba lagi.
@teacher Tanyakan kepada putaran itu hari apa ia dimaksudkan. Jangan pernah bertanya pada jam.
:::

**Seluruh operasi merupakan fungsi deterministik dari tanggal.** Jika sebuah task menanyakan "hari apa sekarang?" alih-alih "tanggal berapa run ini ditujukan?", menjalankan ulang jadwal masa lalu akan menghasilkan data yang salah. Setiap nama file, filter `WHERE`, dan path output di pipeline ini wajib dibangun berdasarkan parameter `ds`.

:::talk Crash setelah 1.000 baris
@teacher Tugas Airflow Anda memasukkan pesanan hari itu ke sebuah tabel, satu transaksi per baris. Ia menulis 1.000 dari 3.000 baris lalu worker mati. Airflow mengulang tugas itu, sesuai konfigurasi.
@ask Apa yang harus dilakukan tugas itu agar pengulangan aman?
@choice Memasukkan lagi seluruh 3.000 baris | Maka 1.000 baris pertama ada dua kali, dan setiap total hari itu salah. Coba lagi.
@choice * Menghapus baris tanggal itu lalu memasukkannya lagi, semuanya dalam satu transaksi | Betul. Apa pun keadaan yang ditinggalkan percobaan sebelumnya, hasil pengulangan sama: tepat baris hari itu, sekali. Inilah "gantikan, jangan pernah menambah".
@choice Melewati tugas itu: sebagian data lebih baik daripada tidak ada | Hari yang parsial secara diam-diam tampak lengkap di setiap laporan. Coba lagi.
@teacher Pengulangan hanya aman bila menjalankan tugas dua kali menghasilkan hasil yang sama dengan sekali.
:::

**Gantikan data lama, jangan pernah menambah secara membabi buta (replace, never append).** Bug paling klasik di Airflow: task menyisipkan baris dengan append, task mengalami timeout lalu di-retry, dan seluruh baris data masuk dua kali lipat. Solusinya adalah menerapkan prinsip idempotensi dari Modul 1.2 pada partisi tanggal: di dalam satu transaksi database, *hapus baris data untuk tanggal tersebut, lalu sisipkan data yang baru*. Dijalankan satu kali maupun lima kali berturut-turut, isi tabel akan tetap sama persis. Eksekusi ini wajib dibungkus dalam satu transaksi agar kegagalan di tengah proses tidak meninggalkan kondisi tabel yang kosong atau terpotong. Tabel mart juga dibangun ulang secara total dari tabel fakta, bukan ditambahkan secara inkremental, dengan alasan ketahanan yang sama. Menjalankan ulang pipeline di tengah proses backfill, atau mengeksekusi tanggal 4 Maret mendahului 3 Maret, tidak akan pernah merusak akurasi data.

**Kegagalan adalah informasi; keheningan adalah bahaya.** File yang belum ada saat `extract` berjalan wajib memicu error exception: Airflow kemudian akan menunggu selama jeda `retry_delay` lalu mencoba kembali, sehingga file yang terlambat beberapa detik akan berhasil diproses pada percobaan berikutnya. Jika task `extract` justru diam dan mengembalikan hasil kosong, status DAG akan tetap hijau tetapi data hari tersebut hilang tanpa jejak. Logika yang sama berlaku untuk kiriman data yang mayoritas berupa data rusak: memuat 40% data yang tersisa secara diam-diam akan menyajikan laporan harian yang tidak lengkap ke manajemen. Lemparkan exception di task `validate` sebelum ada data yang ditulis ke database; Airflow akan menandai task gagal, task-task setelahnya berstatus `upstream_failed`, sementara data kemarin dan tabel mart analitik tetap terjaga aman. Tim engineering akan menerima notifikasi peringatan dan dapat mengambil keputusan yang tepat.

**Kirimkan nilai kecil antar-task, simpan data besar di storage.** Task hanya boleh me-return path file dan angka ringkasan baris. File staging sementara yang dinamai berdasarkan tanggal sangat aman digunakan, dan percobaan retry akan langsung menimpa file tersebut secara bersih.

**Jaga agar proses impor level teratas tetap ringan.** Airflow melakukan parsing terhadap file DAG secara terus-menerus. Mengimpor library seperti `os`, `json`, atau `duckdb` di awal file diperbolehkan; namun membuka koneksi database atau membaca isi folder inbox di level teratas file sangat dilarang.

**Lakukan pengujian dini menggunakan `dag.test()`.** Setelah selesai menulis sebuah fungsi task, jalankan DAG untuk satu tanggal tertentu secara lokal dan periksa isi tabel database DuckDB Anda. Skrip pemeriksa otomatis menggunakan mekanisme pengujian yang persis sama, sehingga apa yang Anda amati di terminal lokal adalah apa yang dinilai oleh sistem penguji.

:::ask DAG untuk logical date `2026-01-05` berjalan dua kali (rerun manual). Apa yang harus benar sesudahnya?
@options
* hasil identik dengan satu run
ada dua salinan hasil untuk hari itu
run kedua gagal dengan pesan error
@why
Orchestrator menjalankan ulang sesuatu: retry, backfill, clear manual. Setiap task harus **idempoten per logical date**, menulis ke path atau partisi untuk tanggal itu dan menggantinya, sehingga rerun tidak pernah menggandakan apa pun.
:::

> 💡 **Jeda Praktik 4 (Langkah 4: Idempotensi Rerun & Out-of-Order Backfill):**
> 1. Buka file `jobs_pipeline.py` di workspace Anda menggunakan teks editor.
> 2. Pastikan operasi pemuatan di `load` menggunakan prinsip replace (DELETE baris tanggal `ds` sebelum INSERT di dalam satu transaksi DuckDB) dan `publish_mart` selalu membangun ulang mart dari awal.
> 3. Jalankan pemeriksaan langkah 4 di terminal:
>    `python3 labs/mod-4-4/check.py ~/airflow-lab --step 4`
> 4. **Indikator Sukses:** Seluruh pengujian langkah 4 berstatus `PASS`, memverifikasi bahwa rerun berulang kali dan urutan backfill acak tidak pernah melipatgandakan baris data.

:::drill python Ganti harinya, jangan menambah
Sebuah tabel berisi baris dari banyak hari. Retry tidak boleh menggandakan sebuah hari. Tulis `replace_day(table, ds, new_rows)`: `table` adalah daftar tuple `(day, value)`. Kembalikan daftar baru yang semua baris hari `ds`-nya **dihapus** lalu `new_rows` (daftar nilai) ditambahkan sebagai `(ds, value)`. Baris hari lain tetap seperti semula.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("replace_day") ## Definisikan replace_day(table, ds, new_rows).
replace_day([], "d1", [1, 2]) == [("d1", 1), ("d1", 2)] ## Tabel kosong: hanya baris baru.
replace_day([("d1", 9)], "d1", [1]) == [("d1", 1)] ## Baris lama d1 diganti, tidak dipertahankan.
replace_day([("d0", 5), ("d1", 9)], "d1", [1]) == [("d0", 5), ("d1", 1)] ## Hari lain tidak disentuh.
replace_day(replace_day([], "d1", [1, 2]), "d1", [1, 2]) == [("d1", 1), ("d1", 2)] ## Dijalankan dua kali memberi tabel sama: idempoten.
@hint
Saring `table` terlebih dahulu agar hanya menyimpan tuple yang harinya bukan `ds`, lalu gabungkan dengan daftar tuple `(ds, nilai)` untuk setiap nilai di `new_rows`.
@solution
def replace_day(table, ds, new_rows):
    kept = [row for row in table if row[0] != ds]
    return kept + [(ds, value) for value in new_rows]
:::

:::ask Sebuah task bertanya 'tanggal berapa hari ini?' untuk menemukan file masukannya. Mengapa itu merusak run ulang hari-hari lama?
@options
tanggal tidak tersedia di dalam task Airflow
Airflow melarang membaca file apa pun di dalam task
* run ulang akan membaca file hari ini, bukan hari itu
@why
Setiap nama file, klausa WHERE, dan jalur keluaran harus dibangun dari tanggal run (`ds`), bukan dari jam. Maka menjalankan ulang 5 Maret memproses 5 Maret, selambat apa pun Anda menjalankannya.
:::

## @lesson Tugas take-home: apa yang dicari peninjau

Banyak perusahaan memberi Anda proyek kecil untuk dikerjakan di rumah, sering dengan waktu 48 jam. Orang yang membacanya punya sedikit waktu dan sepuluh kiriman lain. Jadi mereka tidak mencari kode yang pintar lebih dulu. Mereka mengajukan tiga pertanyaan sederhana: Apakah berjalan di komputer saya? Apakah ada tesnya? Apakah bisa saya jalankan dua kali?

:::talk Apa yang dibuka reviewer lebih dulu
@teacher Seorang manajer perekrutan punya 30 menit untuk masing-masing dari sepuluh tugas take-home. Mereka membuka milik Anda, sebuah repositori dengan pipeline, tes, dan Dockerfile.
@ask Apa yang mereka periksa sebelum yang lain?
@choice Alat paling canggih di stack Anda | Alat mewah tidak penting bila proyeknya tidak berjalan. Coba lagi.
@choice * Apakah ia berjalan dari clone baru dengan perintah di README, dan apakah README menjelaskan apa yang Anda putuskan dan mengapa | Betul. Proyek yang tidak berjalan, atau tidak bisa dipahami dalam lima menit, biasanya mengakhiri review. Setelah itu mereka mencari keamanan saat diulang, apa yang terjadi pada baris buruk, dan apa yang dilaporkan sebuah putaran.
@choice Jumlah commit | Beberapa commit bermakna membantu, tetapi tidak membuat proyek berjalan. Coba lagi.
@teacher Tulis README untuk orang asing yang punya tiga puluh menit dan tidak bisa bertanya kepada Anda.
:::

Berikut sepuluh hal yang diperiksa peninjau. Pakailah sebagai daftar periksa Anda sendiri, untuk tugas take-home dan portofolio. Semuanya sudah pernah Anda buat di kursus ini.

| # | Pertanyaan | Tanda buruk | Tanda baik |
|---|---|---|---|
| **1** | Apakah berjalan di salinan baru? | path seperti `/Users/budi/Desktop/data.csv` | satu perintah dari README, misalnya `make run` |
| **2** | Bisakah dijalankan dua kali? | run kedua menggandakan omzet | ia mengganti hari itu, dan sebuah tes membuktikannya |
| **3** | Ke mana baris rusak pergi? | hilang diam-diam, atau satu baris rusak menghentikan semuanya | ke file karantina, masing-masing dengan alasannya |
| **4** | Satu baris itu apa? | satu tabel lebar tanpa key | lapisan yang jelas, dan grain tertulis untuk setiap tabel |
| **5** | Apa yang dibaca sebuah query? | `SELECT *` atas semua tahun | tabel dipartisi menurut tanggal, hanya kolom yang perlu |
| **6** | Apa yang dicoba oleh tes? | tanpa tes, atau hanya tiga baris bersih | NULL, duplikat, nilai negatif, baris terlambat |
| **7** | Di mana password-nya? | di dalam kode | di environment, dengan `.env.example`; urusan cloud di Terraform |
| **8** | Siapa yang menjalankan tes? | tidak ada | GitHub Actions, di setiap push |
| **9** | Apa yang dikatakan sebuah run? | `print("done")` | baris dibaca, dimuat, ditolak, dan totalnya |
| **10** | Mengapa Anda membuatnya seperti ini? | README yang hanya berisi daftar alat | satu halaman `DESIGN.md` (Modul 2.5; sebagian tim menulis **ADR**, Architecture Decision Record, sebagai gantinya): masalahnya, sebuah gambar, apa yang Anda pilih dan apa harganya |

**Cara memakai 48 jam.** Buat dulu versi paling sederhana yang berjalan dari awal sampai akhir, walaupun hanya dengan satu tabel. Lalu baris 2, 3, dan 6, karena itu menunjukkan bahwa Anda mengenal dunia nyata. Tulis README paling akhir, tetapi sisakan dua jam untuknya. Kalau waktu habis dan ada yang belum selesai, tuliskan: "Dengan waktu lebih banyak saya akan ..." Itu juga tanda yang baik.

> 🛠 **Coba sendiri (15 menit, terminal).** Buat repositori yang sengaja lemah: `git init`, `README.md` yang hanya berisi judul, dan `pipeline.py` yang membaca `/Users/budi/Desktop/data.csv` lalu mencetak `done`, dalam satu commit. Jalankan `python3 scripts/verify_portfolio.py proj-1 <folder itu>`. Lalu telusuri sepuluh baris rubrik di atas dan tandai masing-masing: apakah verifier memeriksanya, atau perlu orang yang membaca kodenya?
>
> **Seharusnya Anda melihat:** `Not yet: 7 check(s) failed`: kurang dari 3 commit, tidak ada `.gitignore`, tidak ada catatan keputusan di README, tidak ada workflow CI, tidak ada tes untuk kode Anda sendiri, tidak ada alat lakehouse, dan tidak ada dashboard. Baris 6, 7, 8, dan 10 punya pemeriksaan mesin, baris 4 dan 5 sebagian. Baris 1 (apakah berjalan dari clone baru?), 2 (apakah aman dijalankan dua kali?), 3 (ke mana baris rusak pergi?), dan 9 (apa yang dilaporkan sebuah run?) butuh peninjau yang membaca dan menjalankan kode Anda, itulah sebabnya tugas take-home butuh README dan design doc yang menjelaskannya.

:::ask Seorang peninjau punya lima menit untuk proyek take-home Anda. Apa yang diperiksanya lebih dulu?
@options
* kerapian: README, tes, tanpa rahasia
seberapa cerdas dan rumit algoritmenya
berapa banyak alat yang dipakai stack-nya
@why
Peninjau punya sedikit waktu per kiriman, jadi mereka mencari tanda bahwa Anda bisa dipercaya dengan produksi: README yang jelas, tes, run ulang yang aman, dan tidak ada rahasia di repositori.
:::

## @lesson System design: menggambar pipeline dalam 45 menit

Di wawancara **system design** tidak ada yang meminta kode. Anda mendapat satu kalimat, seperti "Rancang platform data untuk aplikasi kedai kopi", dan sebuah papan tulis. Tidak ada satu jawaban yang benar. Mereka ingin melihat **cara Anda berpikir**: apakah Anda bertanya dulu, apakah Anda menghitung, apakah Anda tahu apa yang bisa rusak? Semua bagiannya sudah pernah Anda buat. Materi ini memberi Anda urutan untuk memakainya.

| Menit | Langkah | Yang Anda katakan atau gambar |
|---|---|---|
| 0–8 | **1. Bertanya** | Siapa yang memakai, seberapa segar, seberapa besar, seberapa tepat, apa yang rahasia? |
| 8–13 | **2. Menghitung** | Event per detik, GB per hari, TB per tahun |
| 13–28 | **3. Menggambar** | Sumber, mentah, bersih, model, sajian |
| 28–38 | **4. Merusaknya** | Terlambat, dobel, salah, terlalu banyak, diulang |
| 38–45 | **5. Menyebut harganya** | Apa yang dipilih, apa harganya, kapan Anda mengubahnya |

### Langkah 1. Bertanya sebelum menggambar

:::talk Lima menit pertama
@teacher Pewawancara berkata: "KopiKu sekarang punya 2 juta pesanan sehari. Rancang pelaporan penjualan kami."
@ask Apa yang Anda katakan lebih dulu?
@choice "Saya akan memakai Kafka, Spark, dan Snowflake" | Itu alat, padahal Anda belum tahu masalahnya. Mungkin satu job malam sudah cukup. Coba lagi.
@choice "Berapa komputer yang ingin Anda beli?" | Itu tugas Anda untuk mencari tahu, dari ukuran dan kesegarannya. Coba lagi.
@choice * "Siapa yang membacanya, dan berapa umur angkanya?" | Ya. Jawabannya menentukan hampir semua hal lain: file malam atau stream langsung, murah atau mahal.
@teacher Pewawancara menjawab: "Bagian keuangan butuh angka yang tepat setiap pagi pukul 7. Bagian operasional ingin layar langsung untuk satu jam terakhir, dan di situ sedikit salah tidak apa-apa." Sekarang Anda punya **dua** pembaca dengan dua kebutuhan berbeda.
:::

Lima pertanyaan cocok untuk hampir setiap kasus. Hafalkan:

1. **Siapa** yang memakainya, dan untuk memutuskan apa?
2. **Seberapa segar**: sehari, sejam, beberapa detik?
3. **Berapa banyak** datanya, hari ini dan dua tahun lagi?
4. **Seberapa tepat**: uang sampai rupiah terakhir, atau sebuah tren?
5. **Apa yang rahasia**, dan siapa yang tidak boleh melihatnya?

### Langkah 2. Hitung, kasar tetapi dengan suara

Sehari punya 86.400 detik; Anda boleh bilang "sekitar 100.000". Satu pesanan membuat sekitar 5 event (dibuat, dibayar, dikemas, dikirim, diterima), jadi 2 juta pesanan adalah 10 juta event. Misalkan satu event 1 KB.

:::drill python Dua angka untuk setiap rancangan
Tulis dua fungsi. `per_second(events_per_day, peak)` mengembalikan event per detik pada saat paling ramai: rata-rata (sehari 86.400 detik) dikali `peak`, dibulatkan menjadi bilangan bulat. `gb_per_day(events_per_day, kb_each)` mengembalikan ukuran satu hari dalam GB. Hitung 1 GB sebagai 1.000.000 KB.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("per_second") ## Definisikan per_second(events_per_day, peak).
defines("gb_per_day") ## Definisikan gb_per_day(events_per_day, kb_each).
per_second(10_000_000, 1) == 116 ## 10 juta event sehari adalah sekitar 116 per detik rata-rata.
per_second(10_000_000, 5) == 579 ## Lima kali lebih ramai saat makan siang: sekitar 579 per detik.
gb_per_day(10_000_000, 1) == 10 ## 10 juta event berukuran 1 KB adalah 10 GB.
gb_per_day(200_000, 5) == 1 ## 200.000 event berukuran 5 KB adalah 1 GB.
@hint
`round(events_per_day / 86_400 * peak)` dan `events_per_day * kb_each / 1_000_000`
@solution
def per_second(events_per_day, peak):
    return round(events_per_day / 86_400 * peak)

def gb_per_day(events_per_day, kb_each):
    return events_per_day * kb_each / 1_000_000
:::

Jadi: sekitar 580 event per detik pada saat paling ramai, 10 GB sehari, 3,65 TB setahun. Sekarang katakan apa **arti** angkanya: "Satu hari muat di satu komputer biasa. Kita tidak butuh cluster besar untuk job malam. Tiga tahun sekitar 11 TB, jadi tabelnya harus dipartisi per hari."

:::drill python Berapa biaya dashboard-nya?
Sebuah warehouse meminta bayaran per TB yang dibaca query. Tulis `monthly_cost(gb_read, runs_per_day, usd_per_tb)`: biaya untuk 30 hari, dibulatkan menjadi bilangan bulat. Hitung 1 TB sebagai 1.000 GB. Perhatikan beda kedua contohnya: yang satu membaca seluruh tahun, yang satu hanya hari ini.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("monthly_cost") ## Definisikan monthly_cost(gb_read, runs_per_day, usd_per_tb).
monthly_cost(3650, 96, 5) == 52560 ## Setiap 15 menit atas seluruh tahun: 52.560 dolar sebulan.
monthly_cost(10, 96, 5) == 144 ## Layar yang sama, hanya partisi hari ini: 144 dolar.
monthly_cost(1000, 1, 5) == 150 ## 1 TB sekali sehari: 150 dolar.
@hint
`gb_read / 1000 * runs_per_day * 30 * usd_per_tb`, di dalam `round(...)`.
@solution
def monthly_cost(gb_read, runs_per_day, usd_per_tb):
    return round(gb_read / 1000 * runs_per_day * 30 * usd_per_tb)
:::

### Langkah 3. Gambar lima kotak

Hampir semua platform data adalah lima kotak yang sama. Gambar dulu, dari kiri ke kanan, dan baru setelah itu tulis alat di setiap kotak:

```text
SOURCE  ->  RAW        ->  CLEAN      ->  MODEL      ->  SERVE
shop DB     as it came     checked,       facts and      dashboard,
app         never          no double      dimensions     live screen
            changed        rows
            --------- orchestrator, checks, alerts ---------
```

Lalu biarkan **kesegaran** memilih jalannya, satu jalan per pembaca:

| Umur angka boleh | Jalannya | Materi |
|---|---|---|
| satu hari | satu job per malam: sederhana, murah, mudah diulang | Modul 2.4 |
| 15 menit sampai satu jam | job yang sama, lebih sering, hanya baris baru | Modul 1.6 |
| beberapa detik | stream: lebih banyak bagian, lebih banyak kerja di malam hari | Modul 3.2 dan 3.3 |

Untuk KopiKu: change data capture mengambil setiap perubahan dari database toko ke sebuah log (Modul 3.2). Sebuah job stream menghitung satu jam terakhir untuk operasional. Log yang sama ditulis ke file mentah, dan job malam membangun tabel yang tepat untuk keuangan. Malam hari memperbaiki apa yang harus ditebak oleh stream.

:::ask Tim marketing membaca satu laporan setiap Senin pagi. Seorang kandidat menggambar Kafka dan Flink untuk itu. Apa masalahnya?
@options
Kafka terlalu lambat untuk laporan hari Senin
* stream itu mahal, dan tidak ada yang butuh
Flink tidak bisa menulis hasil ke sebuah tabel
@why
Laporannya boleh berumur satu hari, jadi satu job malam sudah cukup. Stream berjalan sepanjang hari, butuh lebih banyak perawatan, dan lebih mahal. Memilih jalan yang sederhana, dan mengatakan alasannya, adalah yang dilakukan engineer senior.
:::

### Langkah 4. Rusak gambar Anda sendiri

Jangan tunggu pewawancara menemukan lubangnya. Lewati enam hal ini dan jawab masing-masing dengan satu kalimat:

| Bagaimana kalau... | Jawaban yang baik |
|---|---|
| file atau event datang **terlambat**? | Job membangun ulang 3 hari terakhir setiap malam. Layar langsung menerima 10 menit, lalu malam memperbaikinya. |
| hal yang sama datang **dua kali**? | Setiap pesanan punya id. Pemuatan mengganti, bukan menambah. |
| datanya **salah**? | Pemeriksaan antara mentah dan bersih. Baris rusak masuk karantina; terlalu banyak baris rusak menghentikan run. |
| sebuah kolom **berubah**? | Kontrak dengan tim toko, dan pemeriksaan yang gagal dengan jelas di hari pertama. |
| kita harus **mengulang** bulan lalu? | File mentah tidak pernah diubah, jadi setiap hari bisa dibangun lagi darinya. |
| datanya **10 kali lebih banyak**? | 100 GB sehari. Partisi menjaga query tetap kecil; job malam pindah ke beberapa mesin. |

### Langkah 5. Sebutkan harga pilihan Anda

Setiap pilihan ada harganya. Katakan sendiri, dengan satu pola kalimat:

> "Saya memilih **X** karena **kebutuhannya**. Harganya **Y**. Saya akan mengubahnya kalau **Z**."

Contohnya: "Saya memilih satu job malam untuk keuangan, karena pukul 7 sudah cukup awal. Harganya, kesalahan baru terlihat keesokan paginya. Saya akan mengubahnya kalau keuangan butuh angka di siang hari."

> 🛠 **Coba (45 menit, kertas dan timer).** Pasang timer dan bicaralah dengan suara, seolah ada yang mendengarkan. Pertanyaannya: "Sebuah aplikasi pesan antar makanan punya 500.000 pesanan sehari. Selama pesanan di jalan, ponsel pengemudi mengirim posisinya setiap 10 detik, rata-rata selama 30 menit. Pelanggan ingin melihat pengemudi di peta. Bos ingin laporan waktu pengiriman setiap pagi. Rancanglah." Pakai lima langkah dan menit dari tabel. Lalu beri diri Anda satu poin untuk setiap baris di bawah.
>
> **Seharusnya Anda melihat:** (1) Anda mengajukan minimal empat pertanyaan sebelum menggambar. (2) Anda menghitung 180 posisi per pesanan, jadi 90 juta sehari, sekitar 1.042 per detik rata-rata, dan beberapa kali lipatnya saat makan malam. (3) Dengan 0,2 KB per posisi ini 18 GB sehari. (4) Peta dan laporan punya jalan yang berbeda: peta hanya butuh posisi **terbaru**, sebuah penyimpanan kecil dan cepat yang ditimpa, bukan warehouse. (5) Laporannya adalah accumulating snapshot, satu baris per pesanan (Modul 1.4, Materi 9). (6) Anda mengatakan apa yang terjadi kalau ponsel tidak ada sinyal dan mengirim posisi terlambat atau dua kali. (7) Anda mengatakan bahwa posisi orang bersifat pribadi, dan setelah berapa hari Anda menghapusnya. (8) Anda menyebut harga dari satu pilihan. Enam poin atau lebih: Anda siap untuk yang sungguhan pertama. Kurang dari itu: baca langkah yang terlewat, dan ulangi besok dengan aplikasi lain.

:::ask Pewawancara bertanya: "Dan kalau event yang sama datang dua kali?" Apa yang ingin mereka dengar?
@options
* pemuatan mengganti menurut id, jadi ulangan tak mengubah
jaringannya bagus, jadi hal ini tidak benar-benar terjadi
kita hitung barisnya tiap bulan dan hapus kelebihannya
@why
Pengulangan itu biasa: ponsel mengirim lagi, sebuah task diulang. Rancangan yang membuat pengulangan tidak berbahaya (idempotent) lebih berharga daripada janji bahwa itu tidak pernah terjadi.
:::

## @lesson Sebanyak file yang ada: dynamic task di Airflow
DAG Anda punya lima task, hari ini dan setiap hari. Kiriman sungguhan tidak sesopan itu: hari Senin tiga toko mengirim file, hari Selasa lima, hari Minggu tidak ada. Berapa task yang harus dimiliki DAG? Airflow bisa memutuskannya **saat berjalan**. Ini disebut **dynamic task mapping**, dan pewawancara untuk pekerjaan Airflow suka menanyakannya.

:::talk File ke-37 dari 40
@teacher Satu task, `load_all`, melewati 40 file dalam sebuah loop. Setiap file butuh satu menit. File ke-37 rusak, jadi task gagal setelah 36 menit. Toko mengirim file 37 yang baru, dan Anda menekan retry.
@ask Apa yang terjadi?
@choice Airflow melanjutkan dari file 37 | Airflow hanya tahu satu task, dan task itu gagal. Ia tidak tahu soal file. Coba lagi.
@choice * Semua 40 file dimuat lagi, dari yang pertama | Betul: 36 menit yang baik hilang. Dan di halaman web Anda hanya melihat satu kotak merah, bukan file mana yang rusak.
@choice Hanya file yang rusak yang dilewati | Tidak ada yang menyuruh task melewati apa pun, dan lubang diam-diam lebih buruk. Coba lagi.
@teacher Kita ingin satu kotak per file: 39 hijau, satu merah, dan retry hanya untuk yang merah.
:::

### expand: satu task untuk setiap benda dalam daftar

```python
from airflow.sdk import task

@task
def list_files(ds=None):
    return sorted(str(p) for p in (INBOX / ds).glob("*.json"))   # path, bukan data

@task(max_active_tis_per_dagrun=4)                               # maksimal 4 sekaligus
def load_file(path):
    return len(json.loads(Path(path).read_text(encoding="utf-8")))

@task(trigger_rule="none_failed")
def report(counts):
    print("rows loaded:", sum(counts or []))

report(load_file.expand(path=list_files()))
```

Baca baris terakhir pelan-pelan. `load_file(path=...)` akan membuat **satu** task. `load_file.expand(path=...)` membuat satu task **untuk setiap item** dalam daftar, dan `report` menerima semua jawabannya bersama-sama. Dalam Python biasa Anda sudah mengenal ide ini:

:::trace Apa yang dilakukan expand, dalam Python biasa
@code
files = ["shop_1", "shop_2", "shop_3"]
counts = []
for path in files:
    rows = len(path)
    counts.append(rows)
print(len(counts), sum(counts))
@notes
1 | `list_files` mencari tahu berapa jumlahnya. Tadi pagi belum ada yang tahu.
3 | Di Airflow setiap putaran adalah task sendiri, dengan log, retry, dan warnanya sendiri.
4 | Di sini kita hanya menghitung huruf. Task sungguhan akan memuat file-nya.
6 | `report` mulai ketika semuanya selesai.
:::

Salinannya bernomor: `load_file [0]`, `load_file [1]`, dan seterusnya. Di halaman web Anda membuka yang merah, membaca log-nya, dan menekan clear untuk **yang itu saja**.

**Mengapa bukan loop `for` biasa di atas file DAG?** Karena loop itu berjalan setiap kali Airflow membaca file-nya, bukan ketika run dimulai. Ia akan melihat inbox berulang-ulang, dan yang dilihatnya adalah inbox **sekarang**, bukan hari `ds`. Loop di sana baik untuk hal yang tidak berubah sendiri, misalnya tiga negara yang tetap.

### Nilai yang sama untuk semua: partial

```python
from airflow.sdk import task

@task
def load_file(table, path):
    print("loading", path, "into", table)

load_file.partial(table="orders").expand(path=list_files())      # table: sama untuk semua; path: masing-masing satu
```

:::ask Anda menulis `copy.expand(shop=["A", "B", "C"], day=["Mon", "Tue"])`. Berapa task yang dibuat Airflow?
@options
3, satu untuk setiap toko di daftar
5, satu untuk setiap nilai di keduanya
* 6, setiap toko dengan setiap hari
@why
Dua daftar dalam satu `expand` dikombinasikan: setiap toko dengan setiap hari, 3 kali 2. Itu berguna, dan berbahaya: 200 toko dan 365 hari adalah 73.000 task. Kalau pasangannya sudah pasti, berikan satu daftar dictionary ke `expand_kwargs`.
:::

### Empat hal yang bisa salah

1. **Tidak ada file sama sekali.** Daftar kosong membuat nol task. Airflow menandai `load_file` sebagai `skipped`, dan biasanya semua sesudahnya ikut dilewati. `trigger_rule="none_failed"` membuat `report` tetap berjalan. Lalu putuskan bersama orang: apakah hari tanpa file itu wajar, atau harus ada yang dihubungi?
2. **Terlalu banyak file.** Satu `expand` boleh membuat paling banyak 1.024 salinan (pengaturan `max_map_length`). Dan setiap task ada biayanya: dalam tes kami sekitar 1,5 detik per task, hanya untuk memulai dan menyimpan. Untuk 5.000 file kecil, beri setiap task satu **batch** berisi 100.
3. **Terlalu banyak sekaligus.** 300 task membuka 300 koneksi, dan sumbernya tumbang. `max_active_tis_per_dagrun=4` berkata: paling banyak 4 dari ini pada saat yang sama.
4. **Semua menulis ke satu tempat.** DuckDB hanya mengizinkan satu program menulis pada satu waktu, jadi task paralel yang menulis ke file DuckDB yang sama akan gagal. Biarkan setiap task menulis file **miliknya** atau bagiannya sendiri, dan satu task sesudahnya menggabungkan. Maka retry hanya mengganti bagiannya sendiri.

:::drill python Batch untuk para task
Tulis `batches(files, size)`: potong daftar menjadi potongan berisi paling banyak `size` file, dengan urutan yang sama. Setiap potongan menjadi satu task dengan `load_batch.expand(paths=batches(files, 100))`. Tanpa file berarti tanpa potongan.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("batches") ## Definisikan batches(files, size).
batches(["a", "b", "c", "d", "e"], 2) == [["a", "b"], ["c", "d"], ["e"]] ## Potongan terakhir boleh lebih kecil.
batches([], 100) == [] ## Tanpa file, tanpa task.
batches(["a", "b"], 100) == [["a", "b"]] ## File lebih sedikit dari satu batch.
len(batches(list(range(5000)), 100)) == 50 ## 5.000 file menjadi 50 task, jauh di bawah 1.024.
@hint
`range(0, len(files), size)` memberi awal setiap potongan; `files[start:start + size]` adalah potongannya.
@solution
def batches(files, size):
    return [files[start:start + size] for start in range(0, len(files), size)]
:::

> 🛠 **Coba sendiri (20 menit, Airflow).** Anda sudah punya Airflow dari modul ini. Buka `labs/tryit/many_files_dag.py` (itu DAG di atas) dan `labs/tryit/many_files.py`, yang menjalankannya untuk empat hari: 3 file, 5 file, tanpa file, dan 4 file dengan `shop_2` rusak. **Sebelum menjalankannya**, tulis untuk setiap hari: berapa task `load_file`, warnanya apa, dan apakah `report` berjalan?
> ```bash
> source ~/airflow-lab/venv/bin/activate
> python3 labs/tryit/many_files.py
> ```
> Lalu ubah DAG-nya dua kali. Hapus `trigger_rule="none_failed"` dan lihat 3 Maret. Kembalikan, beri `report` aturan `"all_done"`, dan lihat 4 Maret.
>
> **Seharusnya Anda melihat:** setelah sekitar setengah menit, `[0] success, [1] success, [2] success` untuk 1 Maret dan lima untuk 2 Maret. Pada 3 Maret `load_file` adalah `skipped`, `report` `success`, dan run-nya sukses. Pada 4 Maret hanya `[1] failed` (hitungannya mulai dari 0), tiga lainnya `success`, dan `report` `upstream_failed`. Tanpa aturan itu, `report` menjadi `skipped` pada 3 Maret. Dengan `all_done`, `report` berjalan pada 4 Maret dan **seluruh run hijau, padahal ada file yang hilang**. Itu jebakan: pakai `all_done` hanya kalau `report` sendiri menghitung apa yang kurang dan memunculkan error. Skrip ini menjalankan task satu per satu; Airflow sungguhan menjalankan sampai empat bersamaan. Diukur dengan Airflow 3.1.8.

:::ask Satu dari 40 mapped task gagal, karena toko mengirim file rusak. Toko sudah mengirim yang baru. Apa yang Anda lakukan?
@options
menjalankan ulang seluruh run hari itu
* menekan clear untuk satu salinan task itu
memuat file itu dengan tangan dari laptop
@why
39 lainnya hijau dan tetap hijau. Setelah clear, satu salinan itu berjalan lagi, lalu `report`, yang menunggunya. Pemuatan dengan tangan tidak meninggalkan jejak di Airflow, dan lain kali tidak ada yang tahu bagaimana caranya.
:::

## @lab Lab: lima langkah membangun pipeline produksi harian di Airflow
Bangun file `jobs_pipeline.py` dan `profile.json` di direktori ruang kerja Anda secara bertahap, dan jalankan modul pemeriksa setelah menyelesaikan setiap langkah. Pemeriksa akan mengeksekusi DAG Anda pada ketujuh file pengiriman serta file yang sengaja dirusak, lalu membandingkan isi database warehouse Anda dengan hasil perhitungan independen.

### @steps
1. **Persiapan lingkungan.** Ikuti panduan persiapan di pelajaran pertama (buat virtual environment, instal paket dengan constraint file resmi, jalankan `fetch_data.py`, dan salin template awal ke direktori kerja Anda). Buka salah satu file pengiriman harian dan periksa seratus baris data pertama secara manual untuk memahami variasinya.
2. **Pemeriksa langkah 1: profiling data.** Buat file `profile.json` yang memuat sembilan metrik hasil analisis dari ketujuh file pengiriman mentah: `files` (jumlah file pengiriman), `lines_total` (total baris tidak kosong), `invalid_json_lines`, `lines_missing_required` (JSON valid namun ada kolom wajib yang hilang atau kosong), `lines_bad_date` (JSON valid, kolom wajib lengkap, namun `posted_at` bukan tanggal ISO), `distinct_sources` (jumlah portal sumber unik di antara baris JSON valid), `busiest_source` (nilai `source` dengan baris terbanyak), `lines_with_salary` (baris JSON valid yang memiliki teks `salary_text` tidak kosong), dan `worst_day` (tanggal pengiriman, seperti `2026-03-04`, yang memiliki persentase baris rusak tertinggi). Uji dengan perintah: `python3 labs/mod-4-4/check.py ~/airflow-lab --step 1`.
3. **Pemeriksa langkah 2: struktur DAG.** Tuliskan struktur DAG sesuai spesifikasi kontrak teknis beserta lima task yang terhubung dalam satu rantai dependensi, meskipun task-task tersebut belum memproses data nyata (cukup mengembalikan nilai sederhana terlebih dahulu). Jalankan pengujian `--step 2` dan perbaiki konfigurasi yang ditandai oleh sistem penguji.
4. **Pemeriksa langkah 3: pemrosesan satu hari.** Lengkapi logika di dalam fungsi-fungsi task agar mampu memproses satu hari pengiriman secara penuh: validasi, transformasi, pemuatan ke tabel DuckDB, dan pembaruan mart analitik. Uji secara mandiri terlebih dahulu menggunakan fungsi `dag.test()` untuk satu tanggal, cocokkan jumlah barisnya dengan profil yang Anda peroleh di langkah 1, lalu jalankan pengujian `--step 3`.
5. **Pemeriksa langkah 4: idempotensi dan urutan eksekusi.** Skrip penguji akan mengeksekusi empat hari berbeda dalam enam kali run dengan urutan acak, termasuk dua pengujian rerun pada tanggal yang sama. Pastikan operasi pemuatan data Anda menimpa data lama untuk tanggal yang bersangkutan dan tabel mart dibangun ulang dengan benar. Cobalah merusak kode Anda secara sengaja terlebih dahulu (misalnya hapus perintah DELETE, lalu jalankan tanggal yang sama dua kali) untuk melihat dampak penggandaan data di tabel. Jalankan pengujian `--step 4`.
6. **Pemeriksa langkah 5: ketahanan terhadap kegagalan.** Sebuah file pengiriman disimulasikan datang terlambat beberapa detik; kiriman pada salah satu hari disimulasikan memuat mayoritas data rusak. Pastikan skrip Anda mampu memulihkan diri pada kasus pertama dan menghentikan pemrosesan secara aman tanpa memodifikasi database pada kasus kedua. Jalankan pengujian `--step 5`.
7. **Mengalami kendala?** Baca kembali materi pelajaran yang relevan, periksa struktur data mentah serta teks pesan kesalahan dari Airflow, lalu gunakan petunjuk bertingkat jika diperlukan: `python3 labs/mod-4-4/check.py ~/airflow-lab --step 3 --hint 1` (kemudian 2, lalu 3).
8. **Penyelesaian.** Ketika pengujian `--step all` berhasil lulus seutuhnya, jalankan perintah `python3 scripts/prove.py mod-4-4 ~/airflow-lab` untuk menghasilkan kode verifikasi kelulusan. Tuliskan file `NOTES.md` di direktori kerja Anda: tuliskan tiga kalimat mengenai hal yang paling mengejutkan Anda dalam Airflow, serta aspek apa saja yang akan Anda pantau jika pipeline ini berjalan setiap malam di produksi (misalnya persentase baris data yang ditolak per hari dan usia keterlambatan file kiriman terbaru).

> 💡 **Jeda Praktik 5 (Langkah 5: Ketahanan File Terlambat, Gate Kualitas, & Bukti Kelulusan):**
> 1. Di `jobs_pipeline.py`, pastikan task `extract` melempar exception saat file belum ada (agar di-retry oleh Airflow) dan task `validate` melempar exception jika baris rusak melampaui 50% (menghentikan pipeline tanpa merusak database).
> 2. Jalankan pemeriksaan langkah 5 dan evaluasi menyeluruh di terminal:
>    `python3 labs/mod-4-4/check.py ~/airflow-lab --step all`
> 3. Hasilkan kode bukti verifikasi Capstone:
>    `python3 scripts/prove.py mod-4-4 ~/airflow-lab`
> 4. **Indikator Sukses:** Seluruh tahapan pengujian berstatus `PASS` dan token bukti kelulusan dicetak ke terminal untuk verifikasi.

### @files
- labs/mod-4-4/starter/jobs_pipeline.py :: File template awal kerja: salin ke ruang kerja Anda dan kembangkan DAG di sana :: starter
- labs/mod-4-4/check.py :: Skrip pemeriksa otomatis: lima langkah pengujian dan petunjuk bertingkat :: test
- labs/mod-4-4/fetch_data.py :: Menghasilkan tujuh file pengiriman sintetis dan memverifikasi hash integritasnya :: config
- labs/mod-4-4/requirements.txt :: Spesifikasi versi Airflow 3.1.8 dan DuckDB beserta panduan instalasi :: config

### @deliverables
- Perintah `python3 labs/mod-4-4/check.py ~/airflow-lab --step all` berhasil lulus seutuhnya **di komputer Anda sendiri, di dalam virtual environment Anda**
- Anda mampu menjelaskan apa itu parameter `ds`, mengapa task wajib menggunakannya alih-alih tanggal hari ini, serta apa dampak dari opsi `catchup=False`
- Anda mampu menguraikan mengapa operasi `load` wajib menjalankan delete dan insert dalam satu transaksi database, dan apa konsekuensi fatal jika task melakukan append pada setiap percobaan retry
- Anda mampu menjelaskan mengapa file yang hilang wajib melempar exception alih-alih mengembalikan hasil kosong, serta mengapa kiriman rusak harus menggagalkan task sebelum data sempat ditulis
- File `NOTES.md` Anda mencatat evaluasi teknis mengenai hal yang Anda pelajari serta strategi pemantauan harian pipeline di produksi
- Sebelum menulis kode: `DESIGN.md` satu halaman di workspace Anda (template: `labs/shared/writing/design_doc_template_id.md`) yang lulus `python3 scripts/check_writing.py design ~/airflow-lab/DESIGN.md`, lalu diperbarui setiap kali sebuah keputusan berubah

### @verify
```bash
python3 labs/mod-4-4/check.py ~/airflow-lab --step all
python3 scripts/prove.py mod-4-4 ~/airflow-lab
```

## @chaos Retry yang melipatgandakan baris tabel
### @scenario
Sebuah tim rekayasa data mengelola pipeline harian di Airflow yang memuat data lowongan kerja ke analytical warehouse untuk menyuplai dasbor tren rekrutmen. Task `load` membaca file pengiriman hari itu lalu menyisipkan baris-baris data ke tabel `jobs` menggunakan perintah append biasa. Pipeline ini berjalan lancar selama berbulan-bulan tanpa kendala.

Pada suatu malam, server database mengalami lonjakan beban sehingga task `load` mengalami timeout setelah berhasil menyisipkan sebagian besar baris data. Scheduler Airflow menjalankan fungsinya sesuai konfigurasi: menjadwalkan retry otomatis untuk task yang gagal tersebut. Percobaan retry membaca file yang sama dan menyisipkan kembali seluruh baris data dari awal ke dalam tabel. Keesokan paginya pada dasbor visualisasi, tanggal tersebut menampilkan jumlah lowongan dua kali lipat lebih banyak dan grafik kebutuhan keahlian mencatat lonjakan drastis yang tidak wajar. Seminggu kemudian tim menyadari bahwa data hari Minggu sebelumnya juga mengalami penggelembungan serupa: seorang engineer sempat me-rerun jadwal hari itu secara manual untuk memastikan kebersihan data, dan eksekusi tersebut menyisipkan data tambahan ke tabel yang sama.

### @cause
Task pemuatan data tersebut **tidak bersifat idempoten**. Operasi retry otomatis, rerun manual oleh operator, dan proses backfill historis memiliki hakikat yang sama di mata data: eksekusi ulang dari task yang sama untuk tanggal yang sama. Task yang melakukan append akan mengubah setiap eksekusi ulang menjadi baris duplikat. Di samping itu, tabel mart analitik menambahkan data baru ke total sebelumnya alih-alih dibangun ulang secara menyeluruh, sehingga satu pemuatan ganda merusak tampilan dasbor analitik secara permanen.

Faktor penyebab lain: operasi load tidak dibungkus dalam transaksi atomik sehingga crash meninggalkan data parsial yang menggantung di database; tidak ada proses rekonsiliasi yang membandingkan jumlah baris tersimpan dengan jumlah baris di file mentah; serta pipeline tidak pernah diuji terhadap skenario eksekusi ganda pada tanggal yang sama.

### @fix
1. **Gantikan partisi data dalam satu transaksi atomik**: hapus seluruh baris untuk tanggal yang bersangkutan, sisipkan baris yang baru, lalu commit transaksi. Rerun dapat dilakukan berkali-kali dengan aman.
2. **Bangun ulang tabel turunan** (tabel mart analitik) langsung dari tabel fakta dasar alih-alih menambahkan angka secara akumulatif.
3. **Uji sifat idempotensi** di dalam pipeline CI: jalankan pemrosesan tanggal yang sama dua kali berturut-turut lalu bandingkan sidik jari tabel (jumlah baris dan hash checksum), sebagaimana yang diuji oleh skrip pemeriksa.
4. **Lakukan rekonsiliasi metrik**: catat jumlah baris yang dibaca, ditolak, dan dimuat pada setiap run, serta aktifkan peringatan otomatis jika jumlah baris yang termuat tidak sesuai dengan data valid.
5. **Perbaiki data historis**: jalankan ulang eksekusi untuk tanggal-tanggal yang terdampak. Pada pipeline yang telah idempoten, tindakan ini cukup berupa satu perintah rerun, dan angka yang akurat akan langsung pulih di dasbor tanpa memerlukan manipulasi SQL manual.

### @pattern
Di dalam sistem orkestrasi data, operasi retry, rerun manual, dan backfill adalah peristiwa normal dalam siklus hidup operasional, bukan anomali. Rancang setiap task sedemikian rupa sehingga eksekusi ulang untuk tanggal yang sama menghasilkan kondisi data yang identik: jadikan tanggal sebagai parameter utama, gunakan prinsip replace alih-alih append, dan pastikan seluruh operasi tulis bersifat all-or-nothing.

## @quiz
### Mengapa `start_date` sebuah DAG wajib berupa tanggal tetap dan bukan `datetime.now()`?
- [ ] Airflow secara otomatis menolak mengimpor file DAG apa pun yang mencantumkan jam saat ini dalam setting konfigurasi sistem
- [ ] Tanggal tetap membuat eksekusi task berjalan lebih cepat karena Airflow dapat mencatat jadwal di cache disk
- [x] File DAG diimpor berulang kali oleh scheduler, sehingga tanggal dinamis akan terus mengubah jadwal eksekusi
- [ ] Penggunaan start date dinamis diperbolehkan asalkan tidak dikombinasikan dengan konfigurasi retry pada task

> File DAG diparsing secara terus-menerus oleh Airflow scheduler. Jika start date berubah pada setiap siklus parsing, jadwal eksekusi tidak akan pernah stabil dan tanggal logis dari run yang dihasilkan kehilangan makna keteraturannya.

### Sebuah DAG run dijadwalkan untuk logical date 2026-03-02 tetapi baru dieksekusi pada 9 Maret. File mana yang harus dibaca oleh `extract`?
- [ ] File bertanggal 9 Maret karena itulah hari di mana task tersebut secara fisik sedang berjalan di server produksi backend
- [x] File bertanggal 2 Maret yang diambil dari parameter `ds`, karena run tersebut ditujukan bagi tanggal itu
- [ ] File terbaru yang ada di folder inbox, karena kiriman paling baru selalu memuat data yang paling akurat
- [ ] Seluruh file pengiriman selama bulan Maret, karena Airflow tidak dapat mengetahui tanggal spesifik run

> Parameter `ds` merepresentasikan tanggal logis yang menjadi target pemrosesan run tersebut. Menggunakan `ds` menjamin bahwa eksekusi yang terlambat, rerun manual, maupun backfill historis selalu menghasilkan data yang identik dengan eksekusi tepat waktu.

### Sebuah task menyisipkan 1.000 baris ke tabel lalu mengalami crash. Airflow me-retry task tersebut. Bagaimana desain yang tepat?
- [ ] Menonaktifkan fitur retry untuk seluruh task pemuatan data, karena retry hanya akan memperburuk kondisi
- [ ] Menghitung ulang jumlah baris setelah setiap percobaan dan menghapus data duplikat secara manual di pagi hari
- [x] Menghapus data tanggal tersebut lalu menyisipkannya kembali dalam satu transaksi sehingga retry aman diulang
- [ ] Menyisipkan data ke tabel kedua pada setiap percobaan lalu membiarkan dasbor memilih data yang paling baru

> Idempotensi adalah prinsip arsitektur yang paling mendasar: input yang sama untuk tanggal yang sama harus menghasilkan kondisi tabel yang sama, tidak peduli berapa kali task dijalankan ulang. Membungkus operasi delete dan insert dalam satu transaksi menjamin integritas all-or-nothing.

### File pengiriman harian belum tiba saat task `extract` mulai berjalan. Apa yang semestinya dilakukan oleh `extract`?
- [ ] Mengembalikan hasil kosong dan berstatus sukses agar seluruh task berikutnya di dalam pipeline tetap hijau tanpa hambatan
- [x] Memicu exception agar Airflow menandai percobaan tersebut gagal dan menjadwalkan retry beberapa saat kemudian
- [ ] Membuat file kosong dengan format nama yang sesuai agar task-task berikutnya tetap memiliki data untuk dibaca
- [ ] Mengabaikan task tersebut secara diam-diam dan membiarkan jadwal esok hari melengkapi data yang belum masuk

> Kegagalan yang eksplisit adalah informasi diagnostik yang berharga, sedangkan status sukses dengan data kosong adalah lubang data yang berbahaya. Memicu exception akan mengaktifkan mekanisme retry Airflow, yang akan berhasil memproses file begitu pengiriman tiba.

### Mengapa pipeline menolak pengiriman file jika lebih dari separuh baris data di dalamnya dinyatakan tidak valid?
- [ ] Airflow tidak memiliki kapasitas penyimpanan untuk menampung lebih dari 50% data tertolak di folder karantina storage lokal
- [ ] DuckDB tidak dapat menerima pembuatan tabel yang memuat lebih sedikit baris valid dibandingkan baris rusak
- [x] Tingkat kegagalan setinggi itu mengindikasikan masalah hulu yang parah, dan memprosesnya akan merusak warehouse
- [ ] Percobaan retry akan berjalan tanpa henti karena baris yang ditolak akan di-retry sampai menjadi data valid

> Jika 40% data yang tersisa tetap dimuat, laporan harian akan tampak normal di permukaan tetapi memuat angka yang salah fatal. Menggagalkan eksekusi di task `validate` sebelum data sempat ditulis melindungi integritas warehouse, dan task-task berikutnya berakhir aman dengan status `upstream_failed`.

### Mengapa task dalam Airflow sebaiknya mengembalikan nilai berupa path file atau angka ringkasan dan bukan data mentah itu sendiri?
- [ ] Fungsi Python di dalam task tidak diizinkan mengembalikan list objek, melainkan hanya angka tunggal atau string teks biasa
- [ ] Airflow secara otomatis menghapus setiap list kembalian yang memuat lebih dari sepuluh item sebelum task lanjut
- [x] Nilai kembalian task disimpan di database metadata Airflow (XCom), yang hanya dirancang untuk muatan bernilai kecil
- [ ] Mengembalikan kumpulan data mentah merusak sifat idempotensi task karena task berikutnya menerima salinan data

> Nilai return task disimpan di tabel metadata Airflow melalui XCom. Menyimpan dataset besar di sana akan membebani database operasional dan memperlambat sistem. Simpan data di file atau tabel database dan teruskan informasi lokasinya saja.

### Mengapa mengeksekusi operasi berat di level teratas (top-level) file DAG, seperti membuka koneksi database, merupakan praktik buruk?
- [ ] Kode top-level hanya berjalan satu kali sehingga koneksi database akan terbuka permanen selama umur operasional klaster
- [x] Airflow mengimpor file secara berulang dan berkala, sehingga kode tersebut akan dieksekusi terus dan membebani server
- [ ] Airflow melarang seluruh baris import di level teratas file DAG selain modul paket airflow resmi yang terverifikasi
- [ ] Scheduler akan mengabaikan DAG apa pun jika proses parsing top-level memerlukan waktu lebih dari beberapa milidetik

> Proses parsing file DAG berlangsung terus-menerus dalam frekuensi tinggi di scheduler. Batasi kode top-level hanya untuk deklarasi import dasar dan konfigurasi DAG; letakkan seluruh beban kerja pemrosesan data di dalam fungsi task.

### Dengan konfigurasi `catchup=False`, apa yang terjadi saat Anda mengaktifkan DAG yang memiliki `start_date` tiga bulan lalu?
- [ ] Airflow langsung mengeksekusi seluruh jadwal tiga bulan lalu secara paralel untuk mengejar ketertinggalan waktu kalender
- [x] Airflow hanya menjadwalkan eksekusi baru mulai saat ini, sedangkan periode masa lalu dijalankan manual jika perlu
- [ ] DAG akan berstatus jeda (paused) sampai ada operator yang memilih tanggal eksekusi secara manual lewat web UI
- [ ] Airflow akan menghapus jadwal lama dan memilih start date baru secara acak untuk keberlanjutan pipeline

> Fitur catchup akan memicu eksekusi otomatis untuk setiap interval jadwal yang terlewat di masa lalu. Menonaktifkannya (`catchup=False`) menjaga agar eksekusi historis tetap berada di bawah kendali penuh Anda melalui perintah backfill yang disengaja.

### Di wawancara system design Anda mendengar "Rancang pelaporan penjualan kami". Apa yang Anda lakukan lebih dulu?
- [ ] Langsung menggambar lima kotak dan menulis alat terkenal di setiap kotaknya
- [ ] Menjelaskan pipeline dari proyek terakhir Anda, karena Anda sangat mengenalnya
- [x] Bertanya siapa yang membaca angkanya, seberapa segar dan tepat, dan mengapa
- [ ] Menghitung biaya sebuah cluster besar, supaya anggarannya jelas bagi semuanya

> Kesegaran dan ketepatan menentukan pilihan antara job malam dan stream, dan antara murah dan mahal. Alat yang dipilih sebelum kebutuhannya diketahui hanyalah tebakan.

### Sebuah mapped task memuat satu file per toko. File satu toko rusak. Task sesudahnya memakai `trigger_rule="all_done"`. Apa yang Anda lihat keesokan paginya?
- [ ] Run merah: satu salinan yang gagal selalu membuat seluruh run gagal
- [x] Run hijau padahal satu toko hilang, kecuali task itu memeriksanya
- [ ] Tidak ada run sama sekali, karena Airflow menghentikan DAG dengan file rusak sebelum mulai
- [ ] Run yang menunggu file itu

> Task terakhir menentukan warna run. Dengan `all_done` ia berjalan dalam semua keadaan, dan ketika ia sukses, run-nya hijau. Jadi ia harus menghitung sendiri toko yang hilang dan memunculkan error.

## @resources
- [Airflow: DAGs](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html)
- [Airflow: the TaskFlow tutorial](https://airflow.apache.org/docs/apache-airflow/stable/tutorial/taskflow.html)
- [Airflow: best practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html)
- [Airflow: DAG runs (logical date, catchup, backfill)](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dag-run.html)
- [Airflow: installing from PyPI (constraint files)](https://airflow.apache.org/docs/apache-airflow/stable/installation/installing-from-pypi.html)

