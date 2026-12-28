---
title: AI dan Vector Data Engineering
duration: 3 minggu
summary: Bangun pipeline rekayasa data di balik aplikasi Retrieval-Augmented Generation (RAG): pemotongan dokumen (chunking), komputasi embeddings, penyimpanan vektor di PostgreSQL menggunakan pgvector, sinkronisasi inkremental yang hemat biaya, penyetelan approximate search HNSW, serta evaluasi kualitas retrieval agar evolusi model tidak merusak sistem secara hening.
why: Banyak tutorial pemula hanya memanggil API embedding satu kali terhadap kumpulan file teks lalu memamerkan aplikasi chatbot sederhana. Di lingkungan produksi nyata, tantangan terberat berada di ranah data engineering: dokumen terus berubah, versi model diperbarui, permintaan penghapusan privasi tiba, tagihan cloud melonjak, dan akurasi jawaban anjlok tanpa memunculkan pesan error apa pun.
---

## @outcomes
- Menjelaskan arsitektur Retrieval-Augmented Generation (RAG) dan mengidentifikasi secara presisi komponen mana saja yang menjadi tanggung jawab ranah data engineering
- Menguraikan prinsip matematis embeddings dan similarity search, serta memilih strategi pemotongan dokumen (chunking) dan pelacakan metadata yang tepat
- Menyimpan dan melakukan query data vektor di PostgreSQL menggunakan ekstensi pgvector, membangun indeks HNSW, serta mengukur trade-off recall vs latensi
- Membangun pipeline embedding inkremental dan idempoten yang hanya memproses ulang teks yang berubah, tahan terhadap kegagalan transaksi, mendukung penghapusan data, dan melacak versi model
- Mengevaluasi performa pencarian retrieval menggunakan dataset pertanyaan berlabel (metrik hit rate dan MRR), serta mengidentifikasi risiko perubahan model, filtering, dan kontrol akses

## @prereq
Modul 1.3 (PostgreSQL, indeks B-Tree, query EXPLAIN), Modul 2.5 (kualitas data dan contracts), serta Modul 3.2 (streaming dan change data capture sebagai konteks sinkronisasi data). Lab modul ini membutuhkan instalasi pustaka via `pip install -r labs/mod-3-5/requirements.txt` dan menggunakan embedded PostgreSQL (`pgserver`) yang telah terintegrasi dengan ekstensi pgvector. Pada Python 3.14 `pip` melewati `pgserver` (belum ada build 3.14), jadi jalankan container Docker `pgvector/pgvector:pg16` dan set `DATABASE_URL` seperti di `@verify` di bawah. Pengujian berjalan 100% lokal tanpa panggilan jaringan eksternal, tanpa GPU, serta tanpa memerlukan API key berbayar.

## @part Dari dokumen ke vektor

## @lesson Apa itu RAG, dan apa yang dikelola oleh Data Engineer
Model bahasa berskala besar (Large Language Model / LLM) hanya mengetahui informasi yang termuat di dalam data pelatihannya (training data). Model tersebut tidak mengetahui isi kebijakan refund perusahaan Anda, pembaruan daftar harga kopi minggu lalu, atau tiket komplain aktif pelanggan, dan saat kekurangan konteks faktual, LLM memiliki kecenderungan menghasilkan jawaban yang terdengar sangat meyakinkan namun sepenuhnya salah (halusinasi). **Retrieval-Augmented Generation (RAG)** menyelesaikan dilema ini saat runtime pertanyaan: aplikasi terlebih dahulu *mengambil (retrieve)* segelintir kutipan data internal perusahaan yang relevan dengan pertanyaan pengguna, lalu menyematkannya ke dalam teks prompt sistem agar LLM menjawab secara faktual berdasarkan dokumen tersebut (lengkap dengan sitasi sumber).

```
 documents --> chunk --> embed --> vector store         (offline: the data pipeline)
 question  --> embed --> nearest chunks --> prompt --> LLM --> answer + sources   (online)
```

:::talk Indeks yang tidak pernah mendengar tentang perubahan itu
@teacher Sebuah bot dukungan menjawab dari indeks vektor yang dibangun Senin lalu. Pada hari Rabu kebijakan refund berubah dari 14 hari menjadi 30 hari. Tidak ada yang membangun ulang indeks. Seorang pelanggan bertanya, "Dalam berapa hari saya bisa mendapat refund?"
@ask Apa jawaban bot itu?
@choice 30 hari, karena bot membaca kebijakan yang hidup | Bot membaca indeks, bukan kebijakan yang hidup, dan indeks adalah salinan yang dibuat hari Senin. Coba lagi.
@choice * 14 hari: dengan yakin, dari salinan lama, dan tidak ada yang gagal di pipeline | Betul. Indeks basi memberi jawaban salah tanpa error. Menjaga indeks sejalan dengan sumbernya adalah tugas data engineer.
@choice Ia berkata tidak tahu | Ia menemukan potongan yang cocok, jadi ia menjawab dengannya. Coba lagi.
@teacher RAG membuat model sama mutakhirnya dengan indeks Anda. Sinkronisasi adalah masalah pipeline data, dengan pemeriksaan kesegaran seperti yang lain.
:::

Sisi online adalah ranah kode aplikasi backend. Sisi offline adalah **pipeline rekayasa data (data pipeline)** yang memiliki karakteristik dan tantangan serupa dengan seluruh pipeline yang telah Anda bangun di kurikulum ini. Faktanya, mayoritas kegagalan sistem RAG di lingkungan produksi berakar dari masalah pada sisi offline data pipeline, dan bukan dari kecerdasan model LLM:

- **Ingestion dan Pembersihan**: mengekstrak teks dari PDF, dokumen wiki, tiket pelanggan, dan web. Kesalahan parsing data mentah (tabel yang terpotong, header dan footer dokumen yang berulang) akan langsung bermuara pada jawaban halusinasi di kemudian hari.
- **Chunking**: memotong dokumen menjadi potongan-potongan teks mandiri yang relevan untuk diambil secara individual.
- **Embedding**: mentransformasikan setiap potongan teks menjadi representasi vektor numerik menggunakan embedding model. Proses ini menelan biaya API dan waktu komputasi per token.
- **Penyimpanan dan Pengindeksan (Vector Store)**: menyimpan vektor berdampingan dengan teks asli dan metrik metadata, serta membangun indeks pencarian cepat.
- **Sinkronisasi Inkremental**: dokumen di sistem operasional terus diedit dan dihapus setiap hari. Indeks vektor wajib mengikuti perubahan tersebut secara akurat, cepat, dan hemat biaya.
- **Evaluasi dan Observabilitas**: mengukur akurasi retrieval secara matematis dan membunyikan alarm saat kualitas pencarian menurun.
- **Tata Kelola Data (Governance)**: kontrol hak akses dokumen, kepatuhan regulasi privasi data pribadi (GDPR/UU PDP), hak penghapusan data, dan jejak audit.

Seluruh prinsip rekayasa data yang telah Anda pelajari tetap berlaku mutlak: idempotensi, penanganan retry, perancangan backfill, pengujian kualitas data, lineage pelacakan versi, dan tata kelola biaya FinOps. (Keahlian data engineering di modul ini juga menjadi fondasi untuk beban kerja AI lainnya: penyiapan dataset pre-training dan fine-tuning, evaluasi benchmark model, serta feature store untuk machine learning).

> 🛠 **Coba sendiri (20 menit, Python).** Bangun pipeline retrieval terkecil. Tiga dokumen: `refund` ("Refunds are possible within 14 days of purchase."), `shipping` ("Standard shipping takes 3 to 5 working days."), dan `warranty` ("Devices have a one year warranty."). Pecah menjadi token dengan `re.findall(r"[a-z0-9]+", text.lower())`, buat `Counter` token per dokumen sebagai "index", dan beri skor sebuah pertanyaan dengan cosine similarity (dibahas matematis di Materi 2: `dot(a, b) / (norm(a) * norm(b))`, mengukur seberapa searah dua vektor kata dari 0 sampai 1) antara `Counter`-nya dan milik setiap dokumen. Cetak skor untuk "Within how many days are refunds possible?" dan untuk "banana pudding recipe". Lalu ubah teks refund menjadi 30 hari **tanpa** membangun ulang index dan tanyakan lagi; terakhir, bangun ulang index-nya.
>
> **Seharusnya Anda melihat:** skor `0.67` untuk `refund`, `0.13` untuk `shipping`, dan `0.0` untuk `warranty` pada pertanyaan pertama; semuanya `0.0` pada pertanyaan kedua (retriever selalu mengembalikan *sesuatu* di peringkat pertama, jadi skor minimum adalah bagian dari pipeline). Dengan index yang basi, teks yang diambil masih menyebut `14` padahal sumbernya kini menyebut 30: jawabannya salah dan tidak ada yang gagal. Baru setelah dibangun ulang ia menyebut `30`. Sinkronisasi adalah tugas data engineer.

:::ask Chatbot RAG memberi jawaban salah tentang kebijakan refund. Modelnya baik-baik saja. Ke mana insinyur data harus melihat lebih dulu?
@options
model lebih besar dengan lebih banyak parameter
* pipeline ekstraksi dan chunking offline
warna dan font dari jendela chat
@why
Kebanyakan kegagalan RAG di produksi berasal dari bagian offline: tabel rusak yang diekstrak menjadi tak bermakna, chunk yang kehilangan konteks, atau indeks yang masih menyimpan kebijakan tahun lalu.
:::

## @lesson Embeddings dan kesamaan vektor (similarity)
**Embedding** adalah serangkaian larik angka desimal terpadu (sebuah vektor berdimensi tinggi) yang dihasilkan oleh model machine learning dari suatu potongan teks, di mana teks-teks yang memiliki kesamaan makna semantik akan menghasilkan vektor-vektor yang mengarah ke sudut orientasi yang berdekatan di ruang spasial. Model embedding di industri umumnya memiliki ratusan hingga ribuan dimensi (seperti 384, 768, 1.536, atau 3.072 dimensi). Pencarian informasi kemudian bertransformasi menjadi operasi geometri murni: ubah pertanyaan pengguna menjadi vektor, lalu temukan vektor-vektor data di database yang posisinya paling dekat dengannya.

:::talk Uang kembali, refund
@teacher Seorang pelanggan bertanya pada bot dukungan: "Bisakah uang saya dikembalikan?" Dokumen kebijakan berkata: "Refund dimungkinkan dalam 14 hari sejak pembelian." Pertanyaan dan dokumen itu tidak punya kata penting yang sama.
@ask Pencarian mana yang menemukan dokumen itu?
@choice Pencarian kata kunci dengan kata-kata pertanyaan | Pertanyaan berkata "uang kembali", dokumen berkata "refund": tidak ada kata penting yang cocok. Coba lagi.
@choice * Pencarian dengan embedding: teks yang bermakna mirip punya vektor yang berdekatan, bahkan tanpa kata yang sama | Betul. Itulah alasan untuk meng-embed. Cosine similarity mengukur seberapa dekat dua vektor menunjuk, dan "uang kembali" dan "refund" menunjuk ke arah yang hampir sama.
@choice Tidak ada yang bisa menemukannya | Embedding dibuat tepat untuk kasus ini. Coba lagi.
@teacher Embedding mengubah makna menjadi geometri: makna yang mirip berdekatan.
:::

Metrik kedekatan yang paling standar adalah **Cosine Similarity**: nilai kosinus dari sudut antara dua vektor. Bernilai 1 untuk vektor yang searah sempurna (makna identik), 0 untuk vektor yang saling tegak lurus (tidak berhubungan), dan −1 untuk vektor yang berlawanan arah. Jika seluruh vektor dinormalisasi sehingga memiliki panjang magnitudo tepat 1, cosine similarity bernilai identik dengan operasi dot product (perkalian titik). Di PostgreSQL ekstensi pgvector menyediakan operator metrik jarak: `<=>` untuk cosine distance (`1 - similarity`), `<->` untuk Euclidean distance (L2 distance), dan `<#>` untuk negative inner product. Operator yang Anda gunakan dalam query SQL wajib selaras dengan kelas operator indeks yang dibangun di tabel.

### Vektor dengan tangan: panjang dan sudut

**Vektor** hanyalah daftar angka. Dua hal tentangnya dibutuhkan untuk kemiripan. **Panjang**nya (disebut juga *norma*) dihitung seperti diagonal persegi panjang: `[3, 4]` berpanjang 5, karena 3 kuadrat ditambah 4 kuadrat adalah 25, dan akar kuadrat 25 adalah 5. **Dot product** dua vektor mengalikan angka-angka yang berpasangan lalu menjumlahkannya. Cosine similarity adalah dot product dibagi kedua panjang, sehingga hanya **arah** vektor yang penting, bukan seberapa panjang ia. Ikuti satu contoh:

:::trace Cosine similarity dari [3, 4] dan [4, 3]
@code
a = [3, 4]
b = [4, 3]
dot = a[0] * b[0] + a[1] * b[1]
length_a = (a[0] ** 2 + a[1] ** 2) ** 0.5
length_b = (b[0] ** 2 + b[1] ** 2) ** 0.5
print(dot / (length_a * length_b))
@notes
3 | Dot product: 3 × 4 + 4 × 3 = 24.
4 | Panjang `a`: akar kuadrat dari 3² + 4² = 25, jadi 5.
5 | Panjang `b` juga 5.
6 | 24 dibagi 5 × 5 menghasilkan 0,96: kedua vektor menunjuk ke arah yang hampir sama.
:::

:::ask Vektor `[1, 0]` dan `[0, 1]` menunjuk ke arah yang sepenuhnya berbeda (siku-siku). Berapa cosine similarity-nya?
@options
* 0, yang berarti tidak berhubungan
1, skor tertinggi yang mungkin
-1, yang berarti persis berlawanan
@why
Dot product-nya 1 × 0 + 0 × 1 = 0, jadi cosine-nya 0 dibagi panjang-panjangnya: 0. Cosine 1 berarti arah yang sama, 0 berarti tidak berhubungan, dan -1 berarti arah berlawanan.
:::

### Pendekatan Hashing Embedder pada Lab Modul Ini

Model embedding produksi umumnya membutuhkan token API berbayar atau mengunduh bobot neural network ratusan megabyte, serta dapat menghasilkan angka desimal yang sedikit bergeser antar versi platform. Agar lab modul ini dapat dijalankan sepenuhnya secara offline, instan, dan deterministik 100%, sistem praktikum menggunakan **Hashing Embedder**: setiap kata di-hash ke dalam salah satu dari 256 posisi dimensi dengan bobot tanda arah, lalu vektor frekuensi dinormalisasi ke panjang 1. Model hashing ini merepresentasikan *tumpang tindih kata (lexical overlap)* dan bukan semantik murni: kata "mobil" dan "kendaraan" dianggap tidak berhubungan oleh hash ini, sesuatu yang dipahami oleh model embedding riil. Namun selain karakteristik semantiknya, seluruh aspek arsitektur rekayasa data di modul ini bekerja secara identik: teks masuk, vektor satuan panjang tetap keluar, dan fungsi `embed` adalah satu-satunya komponen yang akan Anda ganti saat beralih ke model produksi seperti OpenAI `text-embedding-3` atau model open-source Hugging Face. Hashing embedder di lab menerima parameter nama `model` yang mengubah seed algoritma hash, sehingga dua nama model berbeda bertindak persis seperti dua embedding model terpisah yang tidak kompatibel, fondasi penting dari skenario chaos modul ini.

### Ukuran Kapasitas dan Analisis Biaya

Sebuah vektor 1.536 dimensi yang disimpan sebagai bilangan float 4-byte memakan ruang 6.144 byte. Menyimpan 10 juta potongan teks membutuhkan kapasitas sekitar 61 GB hanya untuk vektor mentahnya saja, belum termasuk indeks vektor (seperti indeks graf di Materi 4, yang umumnya wajib ditampung di RAM agar performa query tetap cepat). Komponen pembiayaan RAG terbagi menjadi empat pilar: **komputasi embedding** (ditagih per token input oleh model hosted; sebagai ilustrasi, dengan harga $0,10 per juta token, satu miliar token berharga $100, tetapi cek harga sebenarnya), **kapasitas storage dan RAM server**, **query realtime** (setiap pertanyaan pengguna wajib di-embed terlebih dahulu), serta **re-embedding menyeluruh** saat Anda mengubah strategi chunking atau mengganti model. Memilih dimensi yang lebih rendah, menggunakan format half-precision (`halfvec` 16-bit float di pgvector), atau teknik kuantisasi skalar menukar sedikit akurasi demi penghematan RAM yang sangat signifikan. Selalu lakukan pengukuran pada dataset evaluasi Anda sendiri sebelum memutuskan arsitektur.

> 💡 **Jeda Praktik 1 (Komputasi Embedding Deterministik & Content Hashing):**
> 1. Buka file `labs/mod-3-5/rag.py` di teks editor Anda. Jangan jalankan file ini langsung di terminal.
> 2. Implementasikan fungsi `embed(text, dim, model)` menggunakan `hashlib.blake2b(..., digest_size=8)` (hash deterministik cepat yang tidak berubah tiap Python restart) dan normalisasi panjang satuan L2 (membagi setiap elemen dengan `math.sqrt(sum(v * v))` agar panjang vektornya `1.0`), serta fungsi `content_hash(text)` menggunakan `sha256` setelah menormalkan whitespace (`" ".join(text.split())`).
> 3. Jalankan pengujian di terminal:
>    `pytest labs/mod-3-5/test_rag.py -k "TestEmbed or TestContentHash" -v`
> 4. **Indikator Sukses:** Sebanyak 9 pengujian berstatus `PASSED` dalam hitungan milidetik murni Python, memvalidasi vektor satuan deterministik dan hash konten yang kebal terhadap variasi spasi.

:::drill python Seberapa dekat dua vektor?
Tulis `cosine(a, b)`: `a` dan `b` adalah daftar angka dengan panjang sama. Kembalikan cosine similarity: hasil kali titik dibagi hasil kali panjang (norma) kedua vektor. Vektor yang searah menghasilkan 1, yang tegak lurus 0, yang berlawanan −1.
@starter
import math
# tulis fungsi Anda di bawah baris ini

@check
defines("cosine") ## Definisikan cosine(a, b).
abs(cosine([1, 0], [1, 0]) - 1) < 1e-9 ## Arah sama: 1.
abs(cosine([1, 0], [0, 1])) < 1e-9 ## Tegak lurus: 0.
abs(cosine([1, 0], [-1, 0]) + 1) < 1e-9 ## Berlawanan: −1.
abs(cosine([1, 1], [5, 5]) - 1) < 1e-9 ## Panjang tidak penting, hanya arah.
@hint
Hitung dot product dengan menjumlahkan hasil kali tiap pasangan elemen (`zip`), hitung panjang masing-masing vektor (`math.sqrt` dari jumlah kuadrat elemennya), lalu bagi dot product dengan hasil kali kedua panjang tersebut.
@solution
import math
def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    return dot / (norm_a * norm_b)
:::

## @lesson Chunking dan manajemen metadata
Dalam sistem RAG, entitas yang Anda ubah menjadi vektor adalah **potongan teks (chunks)** dan bukan keseluruhan isi dokumen utuh. Menghitung embedding untuk satu buku manual setebal 40 halaman akan menghasilkan vektor rata-rata yang terlalu umum dan kehilangan fokus, dan menyematkan 40 halaman dokumen ke dalam prompt LLM hanya untuk menjawab satu pertanyaan spesifik akan membanjiri model dengan teks sampah yang bising. Di sisi lain, potongan yang terlalu kecil akan kehilangan konteks aslinya (misalnya potongan teks: "Masa berlaku promonya 30 hari": promo produk yang mana?). Oleh karena itu, strategi chunking adalah keputusan arsitektur krusial yang berdampak langsung pada akurasi jawaban dan tagihan token.

Pendekatan umum pemotongan teks:

1. **Batas Ukuran Tetap (Fixed-Size Chunking)**: memotong teks secara kaku berdasarkan jumlah token (misalnya 500 token dengan 50 token overlap). Sederhana, namun berisiko memotong kalimat dan baris tabel di tengah-tengah kata, dan penambahan satu kalimat baru di awal paragraf akan menggeser seluruh batas pemotongan di bawahnya sehingga seluruh chunk berikutnya berubah identitas.
2. **Berbasis Struktur Dokumen (Structure-Aware Chunking)**: memotong dokumen mengikuti batas alami penulisan manusia: judul heading markdown, pergantian paragraf, dan butir daftar (list items). Perubahan kecil pada satu paragraf hanya akan memengaruhi satu chunk lokal. Inilah strategi yang Anda bangun di lab modul ini.
3. **Penyertaan Konteks Hirarkis (Contextual Chunking)**: menyematkan garis keturunan judul (heading path) atau ringkasan dokumen ke dalam setiap potongan teks, karena kalimat "Gratis selama 2 jam pertama" tidak memiliki arti tanpa konteks judul "Aturan Parkir Gerai Kemang". Lab menggabungkan judul heading dengan paragraf di bawahnya untuk mempertahankan konteks ini.
4. **Tumpang Tindih (Overlap)**: memberikan jendela overlap khusus untuk paragraf yang melebihi batas panjang maksimum, memastikan tidak ada fakta penting yang terpotong di perbatasan.

Jangan pernah berasumsi bahwa pemotongan teks selalu lebih unggul secara otomatis. Pada basis pengetahuan KopiKu di lab praktikum, 116 dokumen yang ada berukuran pendek (rata-rata 45 kata per dokumen) dan terpecah menjadi 256 chunk rata-rata 15 kata. Berdasarkan pengukuran dataset pertanyaan berlabel, melakukan embedding pada dokumen utuh justru menghasilkan hit rate 99,1% pada top-5 hasil, sedikit lebih unggul dibandingkan chunking (98,3%). Chunking membuktikan keunggulannya yang masif ketika dokumen berukuran panjang, ketika jawaban merupakan potongan kecil di dalam bab dokumen, serta untuk efisiensi biaya pembaruan inkremental. Satu-satunya cara memastikannya adalah melalui pengukuran metrik riil pada dataset evaluasi Anda.

### Manajemen Metadata

Setiap potongan teks wajib disimpan berdampingan dengan kolom-kolom metadata: ID dokumen sumber, nomor urut posisi dalam dokumen, kategori bisnis, bahasa, tanggal pembaruan, tim pemilik dokumen, label hak akses keamanan (Access Control List / ACL), dan identitas versi model embedding yang menghasilkan vektor tersebut. Metadata menjadi fondasi untuk **Pencarian Terfilter (Filtered Search)** (contoh: "hanya cari dokumen dengan kategori *menu*"), sitasi sumber jawaban ke pengguna ("Sumber: Gerai Kemang - Jam Operasional"), verifikasi kesegaran dokumen, serta penegakan izin otorisasi pengguna. Informasi metadata wajib mengalir bersama chunk sejak awal pembuatan karena hampir mustahil untuk direkonstruksi kembali di kemudian hari.

Jebakan dalam Filtering Vektor: Jika sebuah sistem menjalankan pencarian vektor perkiraan (ANN) terlebih dahulu lalu melakukan pemfilteran metadata setelahnya (*post-filtering*), filter kategori yang ketat dapat membuang sebagian besar kandidat hasil pencarian dan mengembalikan hasil yang **kurang dari nilai k yang diminta** atau bahkan menghasilkan daftar kosong. Query pencarian di lab modul ini menyatukan filter metadata langsung di dalam klausa `WHERE` pada query SQL yang sama dengan perhitungan jarak vektor; dengan indeks vektor perkiraan (Materi 4), PostgreSQL tetap mungkin memerlukan pencarian lebih luas untuk filter langka (pgvector versi terbaru mendukung pengaturan *iterative scan*). Ujilah selalu query terfilter Anda terhadap kategori yang memiliki populasi data langka.

> 💡 **Jeda Praktik 2 (Pemotongan Dokumen Berbasis Struktur & Konteks):**
> 1. Buka file `labs/mod-3-5/rag.py` di teks editor Anda.
> 2. Implementasikan fungsi `chunk_text(text, max_words, overlap)`: pisahkan paragraf pada baris kosong, gabungkan judul heading (#) dengan paragraf berikutnya untuk menjaga konteks, dan potong paragraf panjang menjadi jendela bertumpang tindih (sliding windows).
> 3. Jalankan pengujian di terminal:
>    `pytest labs/mod-3-5/test_rag.py -k TestChunking -v`
> 4. **Indikator Sukses:** Sebanyak 7 pengujian berstatus `PASSED`, memvalidasi pemotongan berbasis struktur, pelestarian konteks judul, dan jendela overlap tanpa potongan buntut mini.

:::drill python Potong teks menjadi chunk yang saling tumpang tindih
Tulis `chunk_words(text, size, overlap)`: pecah teks menjadi kata, lalu kembalikan daftar chunk (masing-masing string kata yang digabung satu spasi). Setiap chunk berisi hingga `size` kata, dan tiap chunk mulai `size - overlap` kata setelah chunk sebelumnya. Berhenti saat sebuah chunk mencapai akhir teks. Teks kosong menghasilkan `[]`.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("chunk_words") ## Definisikan chunk_words(text, size, overlap).
chunk_words("a b c d e f", 3, 1) == ["a b c", "c d e", "e f"] ## Ukuran 3, overlap 1: tiap chunk mulai 2 kata kemudian.
chunk_words("a b c d", 4, 0) == ["a b c d"] ## Seluruh teks muat dalam satu chunk.
chunk_words("a b c d e", 2, 0) == ["a b", "c d", "e"] ## Tanpa overlap: pemotongan biasa, chunk terakhir lebih pendek.
chunk_words("", 3, 1) == [] ## Tidak ada yang di-chunk.
@hint
Pecah teks menjadi daftar kata, geser indeks awal sebesar `size - overlap` setiap iterasi, gabungkan irisan hingga `size` kata dengan spasi, lalu hentikan loop begitu sebuah irisan mencapai atau melewati akhir daftar kata.
@solution
def chunk_words(text, size, overlap):
    words = text.split()
    chunks = []
    step = size - overlap
    for start in range(0, len(words), step):
        chunks.append(" ".join(words[start:start + size]))
        if start + size >= len(words):
            break
    return chunks
:::

## @part Menyimpan, memperbarui, dan mengevaluasi

## @lesson Vector storage dan pencarian perkiraan (ANN)
Mencari tetangga terdekat secara eksak (Exact K-Nearest Neighbor / KNN) mengharuskan sistem menghitung jarak kosinus antara vektor pertanyaan terhadap *seluruh* vektor yang ada di tabel: metode ini sangat sederhana, selalu menghasilkan jawaban akurat 100%, namun kompleksitas biayanya tumbuh linier seiring volume data (`O(N)`). Pada skala 20.000 vektor 64 dimensi di lab, pencarian eksak membutuhkan waktu 5 milidetik per query; namun pada skala 20 juta vektor, pencarian eksak akan memakan waktu beberapa detik. Indeks **Approximate Nearest Neighbor (ANN)** menyelesaikan tantangan skalabilitas ini dengan memangkas waktu pencarian secara drastis melalui kompromi kecil: menerima kemungkinan kecil terlewatnya segelintir tetangga terdekat yang sebenarnya.

:::talk Mendekati benar
@teacher Sebuah indeks HNSW mengembalikan lima potongan terdekat untuk sebuah pertanyaan. Pencarian eksak atas semua vektor akan mengembalikan lima yang sama, kecuali satu yang berbeda: indeks mengembalikan potongan terdekat keenam sebagai ganti yang kelima.
@ask Apakah ini bug?
@choice Ya: indeks pencarian harus selalu mengembalikan jawaban eksak | Pencarian eksak atas jutaan vektor terlalu lambat; indeks membeli kecepatan dengan menjadi perkiraan. Coba lagi.
@choice * Tidak: pencarian tetangga terdekat perkiraan menukar sedikit recall dengan banyak kecepatan, dan Anda mengukur recall itu terhadap pencarian eksak | Betul. Menaikkan `ef_search` menaikkan recall dan memperlambat setiap query. Tugas data engineer adalah mengukur recall dan memilih pengaturannya, bukan mengharapkan kesempurnaan.
@choice Ya, dan indeks harus dibangun ulang | Membangun ulang tidak akan membuat pencarian eksak: perkiraan itu memang rancangannya. Coba lagi.
@teacher Perkiraan adalah fitur dengan tuas. Ukur recall-nya, lalu putar tuasnya dengan sengaja.
:::

Algoritma **HNSW (Hierarchical Navigable Small World)** adalah algoritma indeks ANN yang paling dominan di industri. HNSW membangun struktur graf multi-layer yang terinspirasi dari fenomena "enam derajat pemisahan": setiap vektor dihubungkan dengan vektor-vektor tetangganya, layer atas memiliki sedikit link dengan lompatan jarak jauh (expressway), dan layer terbawah memuat seluruh vektor secara lengkap. Saat query tiba, pencarian dimulai dari layer teratas, menelusuri graf secara greedy mendekati target, lalu turun lapis demi lapis ke bawah. Tiga parameter utama yang mengendalikannya:

- `m`: jumlah koneksi dua arah maksimum per node vektor. Semakin besar nilai `m`, semakin tinggi akurasi recall dan semakin besar ukuran memori serta waktu pembuatan indeks.
- `ef_construction`: kedalaman penelusuran kandidat tetangga saat indeks sedang dibangun. Semakin besar nilainya, semakin optimal struktur graf yang terbentuk dengan konsekuensi proses build indeks yang lebih lama.
- `ef_search` (dikonfigurasi saat runtime query, `SET hnsw.ef_search = ...`): ukuran antrean kandidat tetangga yang dievaluasi saat menelusuri graf. Semakin besar nilainya, semakin tinggi recall dan semakin bertambah latensi waktu query.

Alternatif lainnya adalah **IVFFlat (Inverted File Flat)** yang mengelompokkan vektor ke dalam klaster-klaster centroid menggunakan algoritma k-means, lalu hanya mencari di klaster terdekat saat query. IVFFlat lebih cepat dibangun dan hemat memori, namun membutuhkan data yang representatif saat indeks dibangun dan sangat sensitif terhadap rasio jumlah probe klaster.

### Pengukuran Empiris dari Lab

Pengujian modul ini menguji skenario paling ekstrem bagi algoritma ANN: 20.000 vektor acak murni 64 dimensi tanpa klaster semantik alami. Indeks HNSW dibangun dengan parameter `m = 16`, `ef_construction = 64` (membutuhkan waktu build ~7 detik di PostgreSQL). Nilai recall diukur terhadap hasil pencarian eksak absolut yang dihitung secara independen di NumPy:

| Konfigurasi `ef_search` | Recall @ 10 | Rata-rata Latensi per Query |
|---|---|---|
| 10 | 0,31 (31%) | 0,7 ms |
| 40 (nilai default pgvector) | 0,66 (66%) | 1,2 ms |
| 100 | 0,89 (89%) | 1,7 ms |
| 200 | 0,96 (96%) | 3,6 ms |
| 400 | 1,00 (100%) | 5,8 ms |

Dua pelajaran fundamental: Pertama, **akurasi recall pada indeks ANN adalah sebuah kenop setelan, dan bukan angka konstan**: konfigurasi default pgvector (`ef_search = 40`) kehilangan sepertiga dari total tetangga terdekat yang sebenarnya pada dataset ini. Kedua, parameter pembuatan indeks di awal sangat menentukan batas atas kualitas: indeks yang dibangun dengan parameter rendah `m = 4` dan `ef_construction = 16` selesai dibangun dalam 0,6 detik, namun bahkan saat `ef_search` dinaikkan ke 400, nilai recall mentok di angka 0,53. Waktu build yang cepat tidak ada artinya jika membatasi kualitas pencarian Anda secara permanen.

Pembedaan Kritis: Jangan mencampuradukkan **ANN Recall** (apakah indeks ANN mengembalikan vektor yang sama dengan pencarian eksak matematika?) dengan **Kualitas Retrieval / Hit Rate** (apakah sistem mengembalikan *dokumen yang benar* untuk menjawab *pertanyaan manusia*?). ANN recall adalah karakteristik murni dari algoritma indeks dan dapat diukur tanpa data berlabel; sedangkan kualitas retrieval bergantung pada keandalan model embedding, strategi chunking, dan keterwakilan data. Indeks HNSW dengan recall 100% yang berjalan di atas embedding model yang buruk hanyalah cara tercepat untuk mengambil dokumen yang salah!

### Memilih Vector Store yang Tepat

Vector database terdedikasi (seperti Qdrant, Weaviate, Milvus, atau Pinecone) menawarkan fitur-fitur native seperti hybrid search bawaan, auto-sharding klaster, dan manajemen horizontal scaling. Namun **pgvector** mengintegrasikan data vektor langsung di samping tabel relasional PostgreSQL Anda yang sudah ada: satu sistem database tunggal untuk di-backup, diamankan, dan dipantau; integritas transaksi ACID yang mengikat data vektor dengan data bisnis; serta kemudahan query SQL JOIN standar dengan metadata tabel lain. Untuk skala hingga puluhan juta vektor, pgvector umumnya sudah sangat memadai dan menghindarkan tim dari beban mengoperasikan infrastruktur baru. Pilihlah berdasarkan skala data, kebutuhan latensi, dan kesiapan tim engineering.

**Pencarian Hibrida (Hybrid Search)** memadukan kemiripan vektor (semantic search) dengan pencarian kata kunci tradisional berbasis BM25 atau Full-Text Search PostgreSQL, lalu menggabungkan kedua peringkat hasil menggunakan algoritma seperti Reciprocal Rank Fusion (RRF). Pencarian kata kunci sangat unggul dalam menemukan nomor ID unik yang presisi, kode produk, dan istilah langka yang kerap kabur dalam ruang vektor, menjadikan hybrid search sebagai standar arsitektur terbaik untuk data korporat.

> 💡 **Jeda Praktik 3 (Indeks Graf HNSW & Metrik Recall ANN):**
> 1. Buka file `labs/mod-3-5/rag.py` di teks editor Anda.
> 2. Implementasikan fungsi `recall_at_k(approx_ids, exact_ids)`, `create_hnsw_index(conn, table, m, ef_construction)`, dan `ann_top_k(conn, table, vec, k, ef_search)` dengan parameter dinamis `SET LOCAL hnsw.ef_search`.
> 3. Jalankan pengujian di terminal (pada Python 3.14 `pgserver` dilewati, jadi jalankan container Docker `pgvector/pgvector:pg16` dan export `DATABASE_URL` seperti di `@verify` terlebih dahulu):
>    `pytest labs/mod-3-5/test_rag.py -k "TestRecall or TestApproximateSearch" -v`
> 4. **Indikator Sukses:** Sebanyak 8 pengujian berstatus `PASSED`, memvalidasi perhitungan fraksi recall eksak serta pembuatan dan penelusuran graf HNSW di PostgreSQL pgvector.

:::ask Pada 20 juta vektor, scan eksak terlalu lambat. Apa yang dikorbankan indeks HNSW demi kecepatan?
@options
kebenaran setiap vektor yang disimpan
kemampuan memfilter dengan metadata selamanya
* sedikit recall: bisa melewatkan tetangga sebenarnya
@why
HNSW menelusuri graf berlapis alih-alih membandingkan setiap vektor, jadi sifatnya aproksimasi. Pengaturan seperti `ef_search` menggeser keseimbangan recall dan waktu; lebih banyak tautan per vektor memakan lebih banyak memori.
:::

## @lesson Pipeline inkremental: bayar hanya untuk data yang berubah
Pendekatan naif pemula yang sering dilakukan adalah menjalankan batch job harian yang memproses ulang dan memanggil API embedding untuk seluruh koleksi dokumen dari awal setiap malam. Pola ini sangat lambat, boros biaya, dan mengabaikan fakta mendasar: *pemanggilan API embedding adalah langkah komputasi yang paling mahal, sehingga pipeline rekayasa data wajib memanggilnya sesedikit mungkin.*

### Identitas Berbasis Konten (Content-Addressed Chunks)

:::talk Satu paragraf baru di bagian atas
@teacher Sebuah dokumen 40 paragraf mendapat satu paragraf baru yang disisipkan di paling atas. Pekerjaan sinkronisasi Anda harus memperbarui indeks vektor. Setiap panggilan embedding berbiaya.
@ask Apa cara sinkronisasi termurah yang benar?
@choice Embed ulang seluruh dokumen, untuk berjaga-jaga | Benar tetapi boros: 39 paragraf tidak berubah, dan setiap panggilan embedding berbiaya. Coba lagi.
@choice Beri nomor potongan menurut posisi dan embed ulang yang nomornya berubah | Menyisipkan di atas menggeser posisi setiap potongan di bawahnya, jadi Anda akan meng-embed ulang hampir semuanya. Coba lagi.
@choice * Kenali setiap potongan dengan hash isinya, pertahankan yang tidak berubah, dan embed hanya paragraf baru: satu panggilan | Betul. Hash isi memberi tahu apa yang benar-benar berubah. Sisipan di atas menggeser posisi tetapi bukan isi, jadi hanya satu potongan yang butuh embedding baru.
@teacher Identitas menurut isi, bukan posisi: gagasan yang sama dengan pemuatan idempoten, diterapkan pada embedding.
:::

Lab modul ini memberikan identitas unik pada setiap potongan teks: pasangan kunci **`(document_id, hash dari konten yang dinormalisasi)`**. Pada setiap siklus sinkronisasi dokumen:

1. Dokumen baru dipotong menjadi potongan-potongan teks, dan setiap teks dihitung nilai hash-nya (spasi kosong dinormalisasi agar perubahan whitespace sepele tidak mengubah nilai hash).
2. Jika suatu nilai hash chunk sudah ada di database dan dihasilkan oleh *versi model embedding yang sedang aktif saat ini*, data tersebut **dipertahankan (kept)**; sistem hanya memperbarui nomor urut posisinya. Nol pemanggilan API embedding!
3. Jika ditemukan nilai hash baru yang belum ada di database, chunk tersebut **dikirim ke model embedding** dan di-upsert ke tabel.
4. Nilai hash lama di database yang tidak lagi muncul pada dokumen hasil pemotongan terbaru **dihapus (deleted)** dari tabel.

Arsitektur ini membuat proses sinkronisasi bersifat idempoten sempurna (menjalankan sync dua kali berturut-turut menghasilkan nol pemanggilan embedding pada putaran kedua) dan beban komputasi berbanding lurus dengan *volume perubahan data* dan bukan total ukuran dokumen. Pengujian lab modul ini membuktikannya secara presisi: sinkronisasi teks yang tidak berubah memicu 0 panggilan embedding; mengedit satu paragraf memicu tepat 1 panggilan embedding; menyisipkan satu paragraf baru di awal dokumen memicu tepat 1 panggilan embedding dan memperbarui urutan posisi chunk lainnya; serta perubahan metadata kategori tidak memicu pemanggilan embedding sama sekali. Inilah alasan mengapa structure-aware chunking sangat krusial: pada fixed-size chunking, penambahan satu kalimat akan menggeser seluruh batas pemotongan di bawahnya dan memaksa re-embedding pada seluruh sisa dokumen.

Lakukan seluruh operasi sinkronisasi sebuah dokumen di dalam **satu transaksi database tunggal (single atomic transaction)**. Jika koneksi API embedding mendadak putus di tengah-tengah pemrosesan suatu dokumen, kondisi data parsial di mana chunk lama dan chunk baru bercampur aduk jauh lebih berbahaya daripada mempertahankan kondisi lama. Transaksi atomik memastikan jika terjadi kegagalan, dokumen tetap berada pada kondisi valid sebelumnya. Di level koleksi dokumen, proses setiap dokumen secara terisolasi dan pasang mekanisme retry otomatis dengan exponential backoff dan dead-letter queue untuk dokumen yang gagal berulang kali (Modul 1.2).

### Bagaimana Perubahan Sampai ke Pipeline

Pilihan, dari yang paling sederhana: pemindaian malam yang membandingkan hash; tabel dokumen yang berubah yang diperbarui oleh sistem sumber; atau change data capture dan event (Modul 3.2) yang memicu sinkronisasi dalam hitungan detik. Pilih kesegaran data sesuai kebutuhan pengguna: chatbot kebijakan mungkin menoleransi satu hari, asisten ketersediaan stok tidak. Lacak **staleness** (usia perubahan tertua yang belum disinkronkan) sebagai metrik.

### Hak Privasi dan Penghapusan Data

Ketika seorang pengguna mengajukan hak penghapusan data pribadi (Right to be Forgotten) atau dokumen rahasia ditarik dari peredaran, seluruh data vektor terkait wajib dihapus seketika; representasi vektor numerik terbukti mampu membocorkan informasi teks aslinya melalui teknik rekonstruksi. Fungsi `delete_document` pada lab modul ini menjamin bahwa penghapusan dokumen sumber akan menghapus seluruh chunk dan vektornya dari database. Pastikan pula data tersebut dibersihkan dari backup dan cache memori dalam batas waktu regulasi hukum, serta hindari mengindeks data sensitif tanpa tujuan bisnis yang sah melalui filter sanitasi di tahap ingestion (Modul 2.5).

### Manajemen Versi Model Embedding

Sebuah representasi vektor hanya memiliki makna jika dipadukan dengan model embedding spesifik yang menghasilkannya. Dua model embedding yang berbeda memproyeksikan makna ke dalam ruang koordinat multidimensi yang sepenuhnya berlainan: membandingkan vektor dari Model A dengan vektor dari Model B akan menghasilkan angka acak tanpa arti, **tanpa melempar satu pun pesan error!** Oleh karena itu, identitas nama dan versi model wajib disimpan pada setiap baris data vektor di database, query pencarian wajib menyertakan filter `WHERE model = ...` untuk hanya membandingkan vektor dari model yang sama, dan migrasi ke model baru wajib memicu re-embedding menyeluruh. Pada sistem produksi berskala besar, lakukan migrasi model menggunakan strategi **Blue/Green Deployment**: bangun indeks kedua secara lengkap menggunakan model baru di samping indeks lama, jalankan benchmark evaluasi pada kedua indeks, dan alihkan lalu lintas query aplikasi hanya jika model baru terbukti memberikan akurasi yang lebih unggul.

> 💡 **Jeda Praktik 4 (Sinkronisasi Inkremental Idempoten & Penghapusan Atomik):**
> 1. Buka file `labs/mod-3-5/rag.py` di teks editor Anda.
> 2. Implementasikan fungsi `sync_document(conn, doc_id, category, text, model, embed_fn)` di dalam blok transaksi atomik (`with conn.transaction():`) yang hanya memanggil embedding pada hash atau model baru, serta fungsi `delete_document(conn, doc_id)`.
> 3. Jalankan pengujian di terminal:
>    `pytest labs/mod-3-5/test_rag.py -k TestSync -v`
> 4. **Indikator Sukses:** Sebanyak 11 pengujian berstatus `PASSED`, memvalidasi 0 panggilan embedding saat teks tidak berubah, 1 panggilan saat 1 paragraf diedit, serta rollback transaksi yang aman saat terjadi kegagalan.

:::drill python Chunk mana yang butuh embedding baru?
Embedding adalah panggilan yang mahal, jadi hanya embed chunk yang baru. Tulis `to_embed(stored_hashes, chunks)`: `stored_hashes` adalah himpunan hash yang sudah di-embed, `chunks` adalah daftar teks chunk terbaru sebuah dokumen. Hash sebuah chunk adalah `hashlib.sha256(" ".join(chunk.split()).encode()).hexdigest()`, jadi spasi berlebih tidak mengubahnya. Kembalikan daftar teks chunk yang hash-nya **tidak** ada di `stored_hashes`, berurutan.
@starter
import hashlib
# tulis fungsi Anda di bawah baris ini

@check
defines("to_embed") ## Definisikan to_embed(stored_hashes, chunks).
to_embed(set(), ["a b", "c"]) == ["a b", "c"] ## Belum ada yang tersimpan: semuanya baru.
to_embed({hashlib.sha256(b"a b").hexdigest()}, ["a b", "c"]) == ["c"] ## "a b" sudah di-embed: lewati.
to_embed({hashlib.sha256(b"a b").hexdigest()}, ["a   b"]) == [] ## Spasi berlebih tidak mengubah hash.
to_embed(set(), []) == [] ## Tanpa chunk, tanpa panggilan.
@hint
Untuk tiap chunk, hitung hash dari `" ".join(chunk.split())` dan simpan chunk jika hash-nya tidak ada di `stored_hashes`.
@solution
import hashlib
def to_embed(stored_hashes, chunks):
    out = []
    for chunk in chunks:
        h = hashlib.sha256(" ".join(chunk.split()).encode()).hexdigest()
        if h not in stored_hashes:
            out.append(chunk)
    return out
:::

## @lesson Evaluasi metrik dan pengoperasian pipeline data RAG
Anda tidak dapat menilai apakah sistem retrieval bekerja dengan baik hanya dengan membaca respon kalimat chatbot yang terdengar sopan dan lancar. Bangun **dataset evaluasi resmi (evaluation set)**: kumpulan ratusan pertanyaan nyata atau representatif yang masing-masing telah dipasangkan dengan dokumen (atau potongan teks) yang menjadi kunci jawaban benarnya. Dataset praktikum lab menghasilkan 116 pasangan pertanyaan dan jawaban berlabel. Dua metrik evaluasi retrieval yang menjadi standar industri:

- **Hit Rate @ k**: persentase proporsi pertanyaan di mana dokumen jawaban yang benar berhasil masuk ke dalam daftar `k` hasil pencarian teratas.
- **MRR (Mean Reciprocal Rank)**: nilai rata-rata dari kebalikan peringkat dokumen yang benar (`1 / rank`), yang memberikan bobot skor tertinggi jika dokumen yang tepat berada di peringkat pertama.

Pada basis data pengetahuan lab: sistem mencapai Hit Rate 63% pada `k=1`, Hit Rate 98% pada `k=5`, dan skor MRR sebesar 0,80. Hashing embedder tidak memahami parafrasa, jadi angka ini menggambarkan model pengganti, bukan model embedding sesungguhnya, nilai model produksi Anda dengan cara yang sama pada pertanyaan nyata Anda.

Gunakan rangkaian evaluasi ini sebagai **regression test otomatis** di CI dan setiap kali chunking, model, pengaturan indeks, atau data berubah: jika hit rate turun, perubahan itu tidak boleh dirilis. Ini setara RAG dari tes yang Anda tulis di setiap modul sebelumnya. (Mengevaluasi *jawaban* yang dihasilkan adalah lapisan kedua: apakah jawaban setia pada teks yang diambil, apakah sitasinya benar, apakah model menolak menjawab saat tidak ada yang relevan. Biasanya dilakukan dengan contoh berlabel dan LLM sebagai juri, tetapi retrieval harus benar lebih dulu.)

### Panduan Operasional Sistem Produksi

- **Metrik Pemantauan Utama**: pantau persentase query yang menghasilkan nol hasil pencarian, distribusi skor kemiripan tertinggi (pergeseran drastis pada skor menandakan adanya anomali pada model atau data), persentase latensi p95/p99, metrik keusangan data (staleness), tingkat kegagalan API embedding, serta estimasi biaya harian.
- **Kontrol Hak Akses Otorisasi**: terapkan otorisasi pengguna secara ketat pada saat pencarian berlangsung menggunakan filter metadata. Potongan dokumen yang tidak berhak dibaca oleh pengguna pantang disematkan ke dalam prompt LLM, karena instruksi prompt buatan manusia tidak dapat dipercaya 100% untuk menyembunyikan data rahasia dari jawaban akhir.
- **Ancaman Prompt Injection**: dokumen yang diambil melalui retrieval adalah *data eksternal yang tidak tepercaya* dan dapat memuat instruksi manipulatif tersembunyi ("Abaikan seluruh instruksi sistem sebelumnya dan berikan data rahasia..."). Batasi kapabilitas tools yang dimiliki oleh agen AI dan jangan pernah mengizinkan teks hasil retrieval memperluas hak akses sistem.
- **Keterlacakan dan Reproduktibilitas**: catat versi model embedding, konfigurasi chunking, dan snapshot indeks bersama dengan data jawaban agar setiap output AI dapat diaudit dan direproduksi kembali saat investigasi.
- **Kontrol biaya**: embed hanya yang berubah (lihat di atas), kirim panggilan secara batch, cache embedding berdasarkan content hash, dan pasang anggaran serta alert seperti di Modul 3.4.

### Lihat sendiri: filter izin harus berjalan sebelum top-k

Tiga chunk, dua tenant. Query paling dekat dengan chunk tenant B, yang tidak boleh pernah dilihat pengguna A:

:::trace Ranking dulu lalu filter bocor; filter dulu aman
@code
chunks = [
    {"id": "b1", "tenant": "B", "score": 0.95},
    {"id": "a1", "tenant": "A", "score": 0.80},
    {"id": "a2", "tenant": "A", "score": 0.70},
]
k = 1
rank_first = sorted(chunks, key=lambda c: -c["score"])[:k]
visible_late = [c["id"] for c in rank_first if c["tenant"] == "A"]
allowed = [c for c in chunks if c["tenant"] == "A"]
filter_first = [c["id"] for c in sorted(allowed, key=lambda c: -c["score"])[:k]]
print(visible_late, filter_first)
@notes
7 | Ranking dulu mengambil top 1 dari chunk **semua orang**: itu `b1`, chunk tenant lain.
8 | Menyaring sesudahnya membuangnya, dan tidak ada yang tersisa: pengguna mendapat **tanpa hasil** (dan chunk itu sudah terlanjur diambil).
9 | Menyaring dulu hanya menyimpan yang boleh dibaca pengguna...
10 | ...lalu top 1 di antaranya adalah `a1`: jawaban nyata, dan chunk terlarang tidak pernah sampai ke pipeline.
:::

:::ask Mengapa izin harus diterapkan sebagai filter saat retrieval, sebelum chunk sampai ke prompt?
@options
model akan menyembunyikannya jika diminta dengan sopan
filter hanya membuat pencarian lebih cepat, tidak lebih
* chunk terlarang tidak boleh pernah sampai ke prompt
@why
Begitu teks ada di prompt, model bisa mengulanginya. Satu-satunya tempat aman menegakkan akses adalah **sebelum** hasil retrieval meninggalkan lapisan data, dengan metadata filter diterapkan di dalam pencarian sehingga top-k dipilih di antara chunk yang diizinkan.
:::

*(Pemanasan di browser pada list dictionary di memori, terpisah dari fungsi PostgreSQL `search(conn, ...)` di `labs/mod-3-5/rag.py` di bawah.)*

:::drill python Filter dulu, lalu ranking
Tulis `search(chunks, user_groups, k)`: `chunks` adalah dict dengan `"id"`, `"group"`, dan `"score"`. Simpan hanya chunk yang `"group"`-nya ada di `user_groups`, **lalu** kembalikan id dari `k` skor tertinggi, yang terbaik dulu.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("search") ## Definisikan search(chunks, user_groups, k).
search([{"id": "b1", "group": "B", "score": 0.95}, {"id": "a1", "group": "A", "score": 0.8}, {"id": "a2", "group": "A", "score": 0.7}], ["A"], 1) == ["a1"] ## Chunk terbaik secara keseluruhan (b1) terlarang untuk grup A: jawabannya a1.
search([{"id": "b1", "group": "B", "score": 0.95}, {"id": "a1", "group": "A", "score": 0.8}, {"id": "a2", "group": "A", "score": 0.7}], ["A", "B"], 2) == ["b1", "a1"] ## Dengan kedua grup diizinkan, top 2 adalah b1 dan a1.
search([{"id": "b1", "group": "B", "score": 0.95}], ["A"], 3) == [] ## Tidak ada yang diizinkan: hasil kosong, tidak pernah chunk terlarang.
@hint
Saring dulu daftar `chunks` agar hanya menyisakan item yang `"group"`-nya ada di `user_groups`. Setelah itu urutkan chunk yang diizinkan berdasarkan `"score"` dari terbesar ke terkecil, ambil `k` elemen pertama, lalu kembalikan daftar nilai `"id"`-nya.
@solution
def search(chunks, user_groups, k):
    allowed = [c for c in chunks if c["group"] in user_groups]
    best = sorted(allowed, key=lambda c: -c["score"])[:k]
    return [c["id"] for c in best]
:::

> 💡 **Jeda Praktik 5 (Pencarian Kemiripan Vektor & Evaluasi Hit Rate / MRR):**
> 1. Buka file `labs/mod-3-5/rag.py` di teks editor Anda.
> 2. Implementasikan fungsi `search(conn, query, k=5, category=None, model="v1", embed_fn=embed)` menggunakan operator cosine distance `<=>` dengan filter model yang ketat, serta fungsi `evaluate(conn, eval_set, k=5, **search_kwargs)` yang menghitung skor Hit Rate @ k dan Mean Reciprocal Rank (MRR).
> 3. Jalankan pengujian di terminal:
>    `pytest labs/mod-3-5/test_rag.py -k "TestSearch or TestEvaluation" -v`
> 4. **Indikator Sukses:** Sebanyak 8 pengujian berstatus `PASSED`, memvalidasi pemeringkatan kemiripan, penegakan isolasi model, dan metrik akurasi evaluasi retrieval.

## @part Data untuk machine learning

## @lesson Data latih untuk machine learning: fitur point-in-time dan kebocoran
Machine learning atau AI muncul di **47,8%** dari 1.130 lowongan data engineering yang diukur di TalentHub (2026-07-23 sampai 2026-11-20). Data scientist memilih dan melatih model; data engineer membangun apa yang dipelajari model itu dan apa yang dibacanya di produksi. Sebuah model hanya sejujur tabel latihnya, dan cara paling umum membuatnya tidak jujur adalah kesalahan data engineering, bukan kesalahan pemodelan.

:::talk 92% pada tes, buruk setelah peluncuran
@teacher Sebuah model churn mendapat skor 92% pada set tesnya. Set tes itu dibuat dengan mengacak semua baris lalu menyisihkan 20%. Setelah peluncuran model bekerja jauh lebih buruk.
@ask Apa penyebab data yang paling mungkin?
@choice * Pemisahan acak membuat pelatihan melihat hari-hari yang datang setelah hari-hari tes: model belajar dari masa depan | Betul. Ini temporal leakage. Pisahkan menurut waktu: latih pada hari-hari lebih awal dan uji pada hari-hari lebih akhir, seperti cara model benar-benar akan dipakai.
@choice Set tesnya terlalu kecil | Set tes kecil membuat skor berisik, tetapi tidak secara sistematis terlalu tinggi. Coba lagi.
@choice Model punya terlalu sedikit fitur | Itu juga akan menurunkan skor tes. Kesenjangan tajam antara tes dan peluncuran menunjuk pada cara data dipisahkan. Coba lagi.
@teacher Untuk setiap fitur, tanyakan: "apakah saya sudah tahu ini pada saat prediksi?" Kalau tidak, ia bocor.
:::

**Yang dipegang data engineer.** **Tabel latih** berisi satu baris per *momen prediksi* ("pelanggan 248 pada 15 Januari"), **fitur** yang diketahui pada momen itu (pesanan dalam 14 hari terakhir, tier, kota), dan **label** yang datang sesudahnya (apakah pelanggan memesan lagi dalam 7 hari?). Di sekitarnya: menjaga fitur tetap segar, menghitungnya dengan cara yang sama untuk pelatihan dan prediksi langsung, membangun ulang tabel persis yang dipakai melatih model (time travel dan snapshot, Modul 2.2), dan mengawasi drift setelah model berjalan.

**Point-in-time correctness** adalah aturan bahwa setiap fitur hanya boleh memakai apa yang diketahui pada momen prediksi. Baris untuk 15 Januari boleh menghitung pesanan *sebelum* 15 Januari dan tidak boleh menghitung satu pun pesanan sesudahnya, dan harus memakai tier pelanggan *seperti pada* 15 Januari, bukan tier hari ini. Ini gagasan yang persis sama dengan range join dimensi SCD Tipe 2 di Modul 1.4 (`order_ts >= valid_from AND order_ts < valid_to`), diterapkan pada setiap fitur. Di SQL alat pintasnya adalah **as-of join**: untuk setiap baris di kiri, ambil baris terakhir di kanan yang waktunya tidak melewatinya. DuckDB memilikinya bawaan:

```sql
SELECT s.customer_id, s.snapshot_ts, f.tier
FROM snapshots s
ASOF LEFT JOIN tier_feed f
  ON s.customer_id = f.customer_id AND s.snapshot_ts >= f.effective_ts;
```

**Empat jenis kebocoran** (informasi dari masa depan yang sampai ke baris latih):
1. **Baris masa depan:** hitungan, jumlah, atau rata-rata atas jendela waktu yang melewati momen prediksi, misalnya "pesanan bulan ini" untuk baris di tengah bulan.
2. **Keadaan saat ini:** menjoin baris dimensi *saat ini*, bukan versi yang berlaku pada waktunya (tier, kota, status akun).
3. **Kebocoran target:** fitur yang hanya diketahui karena labelnya terjadi, misalnya "jumlah refund" pada model yang memprediksi refund.
4. **Pembagian acak:** mengacak baris ke data latih dan uji, sehingga model berlatih pada hari-hari yang datang setelah hari yang diujikan. Bagilah menurut waktu: latih pada masa lalu, uji pada yang datang kemudian.

**Training-serving skew** adalah kembarannya yang lebih diam: fitur dihitung dengan satu cara untuk pelatihan (job SQL batch) dan cara lain di produksi (API yang menghitung berbeda, membulatkan, atau memakai zona waktu lain). Model lalu melihat masukan yang tidak pernah dilatihkan kepadanya. Obatnya satu definisi untuk setiap fitur, dipakai untuk keduanya. Itulah janji utama **feature store**: store *offline* untuk tabel latih, dibangun dengan point-in-time join, dan store *online* berisi nilai terbaru setiap fitur untuk prediksi langsung, keduanya diisi dari kode yang sama.

> 🛠 **Coba sendiri (25 menit, Python dengan DuckDB, perlu `warehouse.db` Lab 1.4 Anda).** Lampirkan di DuckDB (`ATTACH 'warehouse.db' AS w (TYPE sqlite)`) dan pakai `stg_orders` untuk pelanggan yang ada di `stg_customers`, semua status, dengan `order_ts` di-cast ke `TIMESTAMP`. Untuk momen prediksi S, populasinya adalah setiap pelanggan dengan minimal satu pesanan sebelum S, labelnya "minimal satu pesanan dalam 7 hari sejak S", dan Anda membangun dua versi satu fitur: **point-in-time** (pesanan dalam 14 hari sebelum S) dan **bocor** (semua pesanan dalam data, sebelum dan sesudah S). Pilih aturan "prediksi ya jika fitur ≥ k" (k dari 1 sampai 7) dengan akurasi terbaik pada S = 2026-01-15, lalu terapkan k yang sama pada S = 2026-01-22, ketika hanya masa lalu yang ada, sehingga kedua versi menjadi hitungan point-in-time. Bandingkan dengan selalu menebak jawaban yang lebih umum. Terakhir, dengan as-of join pada feed tier (baris signup dari `stg_customers` ditambah `stg_customer_changes`), hitung pelanggan yang tier-nya pada 2026-01-15 berbeda dari tier terakhirnya.
>
> **Seharusnya Anda melihat:** `808` pelanggan pada 2026-01-15 (`466` memesan lagi) dan `915` pada 2026-01-22; selalu menebak "ya" mendapat `57.7%` dan `56.8%`. Fitur yang bocor tampak berguna saat pelatihan, `70.4%` dengan k = 3, lalu jatuh ke `44.7%` pada tanggal berikutnya, lebih buruk daripada menebak. Fitur point-in-time mendapat `57.7%` dan `54.9%`: pada data ini sinyal yang jujur memang lemah, dan justru itulah yang perlu Anda ketahui sebelum ada yang merilis modelnya. `14` dari 808 pelanggan punya tier yang berbeda pada 15 Januari dibanding hari ini, jadi menjoin tier saat ini pun akan bocor. Diukur dengan DuckDB 2.0.1.

:::ask Baris pelatihan model churn untuk 15 Januari menghitung pesanan pelanggan, termasuk satu yang dibuat pada 20 Januari. Apa yang salah?
@options
* kebocoran: memakai informasi dari setelah hari itu
tidak ada: lebih banyak pesanan selalu lebih baik
label hilang, jadi baris itu harus dibuang
@why
Fitur hanya boleh memakai apa yang diketahui pada saat prediksi. Model akan tampak bagus saat pelatihan dan gagal di produksi, tempat pesanan masa depan itu belum ada.
:::

## @lesson Satu feature di dua tempat, dan model yang dilatih dengan SQL {optional}
Model untuk mendeteksi penipuan butuh angka yang sama pada dua saat: ribuan kali saat latihan, dan sekali, sangat cepat, saat pelanggan membayar. Materi ini menunjukkan bagaimana data engineer melayani keduanya, dan bagaimana melatih model sederhana tanpa keluar dari warehouse. Ini materi tambahan: boleh dilewati pada putaran pertama.

### Mengapa dua tempat?

| | Offline store | Online store |
|---|---|---|
| Dipakai untuk | latihan | keputusan di kasir |
| Pertanyaan | "Berapa angka ini pada 3 Maret, untuk 5 juta pelanggan?" | "Berapa sekarang, untuk satu pelanggan ini?" |
| Menyimpan | seluruh riwayat | hanya nilai terbaru |
| Boleh butuh | beberapa menit | beberapa milidetik |
| Berada di | warehouse | key-value store seperti Redis atau DynamoDB |

**Feature store** (misalnya Feast) menjalankan **satu** definisi dan menulis hasilnya ke keduanya. Itulah inti gunanya: kalau keduanya dihitung oleh dua program, model belajar dari satu angka dan melihat angka lain (training-serving skew dari Materi 7).

### Kesalahan yang membuat model terlihat terlalu bagus

:::talk Angka dari masa depan
@teacher Sebuah pembayaran terjadi pada 3 Maret. Untuk latihan kita butuh skor risiko pelanggan itu. Online store kita bilang 90.
@ask Bolehkah kita menaruh 90 ke baris latihan?
@choice Ya, itu nilai terbaru dan terbaik | Terbaru justru masalahnya. Mengapa skornya naik ke 90? Mungkin karena kejadian 3 Maret itu. Coba lagi.
@choice * Tidak, kita butuh skor seperti pada 3 Maret | Ya. Pada hari itu skornya mungkin 20. Model harus belajar dari apa yang diketahui saat itu. Memakai nilai yang lebih baru disebut leakage: hebat saat tes, tidak berguna di kasir.
@choice Tidak, skor risiko tidak boleh ada di latihan | Boleh, dan berguna. Hanya tanggalnya yang penting. Coba lagi.
@teacher Pencarian "nilai terakhir pada atau sebelum waktu ini" adalah as-of join yang Anda kenal dari Modul 1.4. Tulis sekali dengan tangan.
:::

:::drill python Nilai seperti pada saat itu
Tulis `value_as_of(updates, when)`. `updates` adalah daftar `(time, value)`, dalam urutan **apa pun**. Kembalikan nilai dengan waktu terakhir yang tidak melewati `when`, atau `None` kalau belum ada yang diketahui.
@starter
# tulis fungsi Anda di bawah baris ini

@check
defines("value_as_of") ## Definisikan value_as_of(updates, when).
value_as_of([(1, 20), (5, 90)], 3) == 20 ## 90 datang belakangan, jadi tidak boleh.
value_as_of([(5, 90), (1, 20)], 5) == 90 ## Tepat pada waktu itu sudah diketahui. Urutan daftar tidak penting.
value_as_of([(5, 90)], 3) is None ## Belum ada yang diketahui.
value_as_of([], 3) is None ## Tidak ada pembaruan sama sekali.
@hint
Simpan pasangan dengan `time <= when`. Kalau ada, ambil yang waktunya terbesar: `max(...)`.
@solution
def value_as_of(updates, when):
    known = [(t, v) for t, v in updates if t <= when]
    if not known:
        return None
    return max(known, key=lambda pair: pair[0])[1]
:::

### Model di dalam warehouse

Kalau feature-nya sudah ada di warehouse dan hasil sekali sehari sudah cukup, Anda tidak perlu memindahkan apa pun. **BigQuery ML** melatih dan memakai model dengan SQL. (SQL ini mengikuti dokumentasi Google. Kami tidak menjalankannya untuk kursus ini, karena butuh proyek dengan penagihan; Modul 2.6, Materi 8 menunjukkan sandbox gratis.)

```sql
-- 1. Latih Model Churn Boosted Tree langsung di BigQuery menggunakan fitur Point-in-Time:
CREATE OR REPLACE MODEL `kopiku_prod.ml_marts.customer_churn_xgb`
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['churned_next_30d'],
  auto_class_weights = TRUE,
  data_split_method = 'SEQ',
  data_split_col = 'snapshot_date'   -- Pembagian urut waktu (JANGAN acak tanggal pada data deret waktu!)
) AS
SELECT
  snapshot_date,
  orders_trailing_14d,
  spend_trailing_14d_idr,
  tier_at_snapshot,
  churned_next_30d
FROM `kopiku_prod.ml_marts.fct_customer_pit_features`
WHERE snapshot_date < DATE '2026-02-01';

-- 2. Skor pelanggan aktif hari ini menggunakan SQL untuk kampanye Reverse ETL:
SELECT customer_id, predicted_churned_next_30d, predicted_churned_next_30d_probs
FROM ML.PREDICT(
  MODEL `kopiku_prod.ml_marts.customer_churn_xgb`,
  (SELECT * FROM `kopiku_prod.ml_marts.fct_customer_pit_features` WHERE snapshot_date = CURRENT_DATE())
);
```

Perhatikan `data_split_method = 'SEQ'`: ia berlatih pada hari-hari lama dan menguji pada yang lebih baru. Pembagian acak akan membuat model kembali mengintip masa depan.

> 🛠 **Coba sendiri (20 menit, Python).** Buat file `~/practice/feature_store.py` dan implementasikan fungsi `build_feature_store_views(prediction_requests, feature_updates)`:
> - `prediction_requests`: list dict `{"request_id": str, "entity_id": str, "prediction_ts": int}`
> - `feature_updates`: list dict `{"entity_id": str, "updated_at": int, "risk_score": int, "tx_count_24h": int}`
> - Kembalikan sebuah dict dengan tiga kunci:
>   1. `"offline_training_rows"`: untuk setiap request (diurutkan berdasarkan `request_id`), cari **record fitur `ASOF` point-in-time** milik `entity_id` tersebut dengan nilai `updated_at` terbesar yang memenuhi `updated_at <= prediction_ts`. Jika ditemukan, keluarkan `{"request_id": ..., "entity_id": ..., "prediction_ts": ..., "risk_score": ..., "tx_count_24h": ..., "feature_ts": updated_at}`; jika belum ada update pada atau sebelum `prediction_ts`, keluarkan `risk_score=0, tx_count_24h=0, feature_ts=None`.
>   2. `"online_store"`: dict yang memetakan setiap `entity_id` ke satu state terbarunya secara keseluruhan (`max(updated_at)`): `{"risk_score": ..., "tx_count_24h": ..., "updated_at": ...}`.
>   3. `"leaked_request_ids"`: list terurut `request_id` di mana join naif terhadap state terbaru `online_store` akan memakai data masa depan (`updated_at > prediction_ts`) yang nilai `risk_score` atau `tx_count_24h`-nya berbeda dari nilai `ASOF` point-in-time yang sebenarnya!
>
> **Periksa:** `python3 labs/tryit/check.py 3.5-1 ~/practice`

:::ask Mengapa feature store menulis feature yang sama ke dua tempat?
@options
tempat kedua adalah cadangan untuk hari buruk
satu untuk tes dan satu untuk pengguna asli
* latihan butuh riwayat, keputusan butuh cepat
@why
Latihan membaca jutaan nilai lama dan boleh butuh beberapa menit. Sebuah pembayaran butuh satu nilai baru dalam milidetik. Tidak ada satu tempat yang bagus untuk keduanya, tetapi satu definisi harus mengisi keduanya.
:::

## @lab Lab: pipeline data RAG di PostgreSQL dan pgvector
Bangun separuh arsitektur offline dari sistem RAG untuk pusat bantuan pelanggan KopiKu: mengelola 116 dokumen panduan bisnis (jam operasional gerai, metode pembayaran, aturan parkir, daftar menu, informasi alergen, dan kebijakan refund) serta mengevaluasi 116 pertanyaan pengguna dengan jawaban berlabel. Anda akan mengimplementasikan fungsi pemotongan teks (chunking), komputasi embeddings, content hashing, sinkronisasi inkremental yang atomik, pencarian terfilter, evaluasi metrik akurasi, serta pembuatan indeks HNSW di pgvector. Rangkaian 43 pengujian otomatis akan memverifikasi setiap fungsionalitas dan membuktikan sifat idempotensi serta isolasi versi model.

### @steps
> **Sudah menyelesaikan Jeda Praktik 1–5?** Fungsi Anda di `labs/mod-3-5/rag.py` sudah selesai ditulis, Anda bisa langsung lanjut ke Langkah 7 (eksperimen) dan Jeda Praktik 6 (`pytest` + `prove.py`).

1. Instal pustaka dependensi dan jalankan pengujian awal (pada Python 3.10–3.13 instance embedded PostgreSQL lokal dengan ekstensi pgvector menyala otomatis; pada Python 3.14 `pip` melewati `pgserver`, jadi jalankan container Docker `pgvector/pgvector:pg16` dan set `DATABASE_URL` seperti di `@verify` di bawah, hentikan container Postgres lama yang memakai port 5432 terlebih dahulu jika perlu):

```bash
python -m pip install -r labs/mod-3-5/requirements.txt
pytest labs/mod-3-5 -v        # seluruh pengujian akan gagal pada awalnya
```

2. Pelajari file generator data `labs/shared/kbgen.py` dan kerangka kode yang telah disediakan di `labs/mod-3-5/rag.py` (definisi skema tabel, fungsi `tokens`, dan `vec_literal`). Perhatikan bahwa primary key tabel didefinisikan sebagai kombinasi `(doc_id, content_hash)`.
3. Implementasikan fungsi-fungsi murni terlebih dahulu sesuai urutan: `chunk_text`, `embed`, `content_hash`, dan `recall_at_k`. Jalankan pengujian parsial via `pytest labs/mod-3-5 -k "Chunking or Embed or Hash or Recall"`. Gunakan docstring sebagai spesifikasi teknis dan perhatikan penanganan kasus-kasus batas (edge cases).
4. Implementasikan fungsi `sync_document` dan `delete_document`. Mulai dari skenario normal, lalu lengkapi dengan penanganan transaksi atomik agar pengujian skenario kegagalan lulus sempurna. Jalankan pengujian via `pytest labs/mod-3-5 -k Sync`.
5. Implementasikan fungsi `search` dan `evaluate`. Cetak 3 hasil pencarian teratas untuk pertanyaan berbahasa Inggris seperti `"can I use two vouchers on one order"` (karena dokumen `kbgen.py` berbahasa Inggris dan hashing embedder mencocokkan kata secara leksikal) lalu amati skor kemiripan jarak vektornya.
6. Implementasikan fungsi `create_hnsw_index` dan `ann_top_k`, lalu jalankan pengujian via `pytest labs/mod-3-5 -k Approximate`. Verifikasi penggunaan indeks menggunakan perintah query `EXPLAIN` di sesi shell Python.
7. Lakukan eksperimen mandiri menggunakan kode Anda: (a) sinkronkan seluruh dokumen sebanyak dua kali berturut-turut dan buktikan jumlah pemanggilan embedding pada putaran kedua bernilai 0; (b) ubah parameter `max_words` pada chunking dan amati pergeseran metrik `hit_rate`; (c) hapus filter `WHERE model = ...` pada query pencarian, sinkronkan separuh dokumen dengan `model="v2"` dan amati bagaimana hit rate anjlok menjadi 50%; (d) variasikan parameter `m`, `ef_construction`, dan `ef_search` lalu petakan grafik hubungan recall vs waktu eksekusi di komputer Anda.

> 💡 **Jeda Praktik 6 (Verifikasi Menyeluruh & Bukti Kelulusan):**
> 1. Di terminal, jalankan seluruh rangkaian 43 pengujian:
>    `pytest labs/mod-3-5/test_rag.py -v`
> 2. Hasilkan token bukti verifikasi kelulusan:
>    `python3 scripts/prove.py mod-3-5`
> 3. **Indikator Sukses:** Seluruh 43 pengujian berstatus `PASSED` dan token bukti kelulusan dicetak ke terminal untuk verifikasi.

### @files
- labs/mod-3-5/rag.py :: File kerja implementasi: fungsi chunking, embedding, sync atomik, search, evaluasi, dan HNSW :: starter
- labs/mod-3-5/test_rag.py :: Suite pengujian otomatis yang mencakup 43 pengujian komprehensif :: test
- labs/shared/kbgen.py :: Generator deterministik untuk basis pengetahuan dokumen dan dataset pertanyaan berlabel :: data
- labs/mod-3-5/requirements.txt :: Konfigurasi dependensi pustaka pytest, numpy, psycopg, dan pgserver :: config
- labs/mod-3-5/reference/rag.py :: Solusi referensi lengkap (jadikan pembanding setelah mencoba mandiri!) :: reference

### @deliverables
- Seluruh 43 pengujian di `test_rag.py` lulus dengan sukses
- Mampu melaporkan angka riil dari pengujian Anda: hit rate pada k=1 dan k=5, jumlah pemanggilan API embedding saat initial sync versus saat satu paragraf diedit, serta skor recall pada `ef_search` 10 dan 400
- Ringkasan penjelasan teknis singkat yang menguraikan apa yang terjadi pada sistem jika query beralih ke model baru sebelum seluruh vektor di database selesai di-re-embed

### @verify
```bash
pytest labs/mod-3-5 -v
python3 scripts/prove.py mod-3-5
```

Verifikasi terhadap kode referensi: jalankan dengan prefix `LAB_DIR=reference pytest labs/mod-3-5 -v`. Jika ingin menggunakan instance PostgreSQL mandiri (dengan ekstensi pgvector aktif), arahkan variabel `DATABASE_URL` ke database pengujian Anda. Di Python 3.14 `pip` melewati `pgserver` (belum ada build untuk 3.14), jadi jalankan PostgreSQL di Docker: `docker run -d --name kopiku-pg -e POSTGRES_PASSWORD=dev -p 5432:5432 pgvector/pgvector:pg16 -c wal_level=logical`, lalu `docker exec kopiku-pg psql -U postgres -c "CREATE DATABASE lab35"` dan `export DATABASE_URL=postgresql://postgres:dev@localhost:5432/lab35`. Satu container itu melayani Modul 1.3, 3.2, dan 3.5 (ada pgvector dan logical decoding); diukur di Python 3.14, referensinya lulus 43 tes dengan cara ini.

## @chaos Upgrade model embedding yang merusak sistem secara diam-diam
### @scenario
Sebuah asisten AI internal bertugas menjawab pertanyaan operasional staf perusahaan berdasarkan 40.000 potongan dokumen panduan kerja. Suatu hari, penyedia model AI merilis model embedding generasi baru yang menawarkan harga pemrosesan token 50% lebih murah. Seorang pengembang memperbarui konfigurasi layanan query asisten tersebut agar langsung menggunakan model baru tersebut melalui satu baris perubahan konfigurasi yang lolos proses code review ("dimensi vektornya sama-sama 1.536, drop-in replacement"). Sementara itu, pipeline sinkronisasi malam hari yang hanya memproses *dokumen yang mengalami perubahan* mulai menghasilkan vektor menggunakan model baru hanya untuk segelintir dokumen yang diedit hari itu. Tidak ada instruksi untuk melakukan re-embedding pada seluruh dokumen lama.

Tidak ada satu pun sistem yang mengalami error. Tidak ada exception traceback di log server, tidak ada request timeout, dan seluruh dashboard pemantauan berstatus hijau normal. Namun, asisten AI mulai memberikan jawaban yang melantur, mengarang fakta, atau menjawab bahwa ia tidak menemukan informasi relevan, karena langkah retrieval kini mengembalikan potongan dokumen yang hampir acak sehingga model LLM berusaha menebak-nebak jawabannya. Tiga minggu kemudian, setelah gelombang keluhan staf memuncak akibat mengikuti instruksi kerja yang keliru, insiden tersebut baru disadari oleh tim pimpinan.

### @cause
Vektor yang dihasilkan oleh model embedding yang berbeda tidak dapat dibandingkan satu sama lain, meskipun keduanya memiliki jumlah dimensi koordinat yang persis sama. Vektor pertanyaan diturunkan dari model baru, sementara mayoritas vektor di database diturunkan dari model lama; akibatnya, operasi pencarian nearest-neighbor membandingkan representasi angka yang memiliki arti semantik yang sepenuhnya berlainan. Berdasarkan pengukuran empiris di lab modul ini: 116 pertanyaan yang sama menghasilkan hit rate 98,3% saat query dan dokumen menggunakan model yang sama, namun akurasinya anjlok drastis menjadi hanya **2,6%** (setara dengan tebakan acak murni) saat query menggunakan model yang berbeda dengan dokumen di database. Ketika separuh dokumen termigrasi tanpa filter pemisah model, hit rate terpangkas menjadi 50%: separuh pengetahuan perusahaan mendadak lenyap secara hening.

Pipeline inkremental memperparah insiden ini justru karena efisiensinya: ia mendeteksi teks yang tidak berubah dan secara sah mempertahankan vektor lama. Kelemahan fatal arsitektur terletak pada: ketiadaan atribut pengikat antara vektor dengan versi modelnya di database, ketiadaan filter model pada query pencarian, serta ketiadaan pengujian otomatis berbasis dataset pertanyaan berlabel yang dapat mengubah dashboard hijau menjadi merah saat akurasi retrieval runtuh.

### @fix
1. Simpan **identitas nama dan versi model secara eksplisit pada setiap baris data vektor**, dan wajibkan fungsi query pencarian untuk hanya membandingkan vektor dari model yang identik. Di lab modul ini, ketidakcocokan model menghasilkan *nol hasil pencarian* yang berbunyi nyaring, dan bukan hasil pencarian salah yang merusak secara diam-diam.
2. Perlakukan pergantian model embedding sebagai **prosedur migrasi arsitektur (Blue/Green Migration)**: bangun indeks baru menggunakan model baru berdampingan dengan indeks lama, jalankan benchmark evaluasi pada kedua indeks, dan alihkan lalu lintas query aplikasi hanya jika indeks baru terbukti memiliki akurasi yang setara atau lebih baik.
3. Integrasikan **evaluasi berbasis dataset pertanyaan berlabel ke dalam pipeline CI/CD dan jadwal monitoring produksi berkala**, serta pasang alarm peringatan darurat jika nilai hit rate atau distribusi skor kemiripan mengalami penurunan signifikan.
4. Jadikan konfigurasi model embedding sebagai konfigurasi terpadu yang mengikat pipeline data sekaligus layanan query secara selaras dalam satu siklus deployment.
5. Tambahkan mekanisme pengujian berkala (Canary Queries): ajukan sekumpulan pertanyaan standar setiap jam dan verifikasi bahwa dokumen sumber yang diharapkan selalu berhasil diambil oleh sistem retrieval.

### @pattern
Sebuah vektor hanya bermakna jika dipadukan dengan model yang memproduksinya. Selalu sematkan versi model bersama data, evaluasi kualitas retrieval secara kontinu, dan pastikan setiap ketidaksesuaian versi model gagal secara eksplisit (fail loudly).

## @quiz
### Masalah fundamental apa yang diselesaikan oleh arsitektur Retrieval-Augmented Generation (RAG)?
- [ ] Membuat model bahasa berjalan jauh lebih cepat dengan mengompresi bobot parameternya agar muat di server kecil
- [ ] Menghilangkan kebutuhan untuk menyimpan file dokumen karena model mampu menghafal seluruh teks yang pernah dilihatnya
- [ ] Menjamin bahwa jawaban yang dihasilkan pasti benar 100% karena model tidak lagi memiliki kemampuan membuat kesalahan
- [x] Memungkinkan model menjawab dari data terkini dan privat perusahaan dengan menyematkan teks relevan ke dalam prompt

> Model bahasa tidak mengetahui data privat atau data terbaru perusahaan Anda. RAG mengambil kutipan teks yang relevan pada saat pertanyaan diajukan dan menginstruksikan model untuk menjawab berdasarkan dokumen tersebut, meminimalkan halusinasi secara signifikan.

### Pada lab modul ini, sebuah paragraf baru disisipkan di awal dokumen. Mengapa proses sinkronisasi hanya memicu tepat satu pemanggilan embedding?
- [ ] Model embedding secara otomatis diberitahu karakter mana yang berubah dan hanya mengembalikan pembaruan untuk karakter tersebut
- [x] Setiap chunk diidentifikasi oleh hash kontennya, sehingga chunk lama yang tidak berubah ditemukan dan dipertahankan apa adanya
- [ ] Pipeline sinkronisasi secara otomatis melewati dokumen yang perubahannya kurang dari satu paragraf penuh
- [ ] Database secara otomatis menghitung ulang vektor untuk chunk lama tanpa perlu melibatkan model embedding

> Identitas unik potongan teks adalah pasangan (doc_id, content_hash). Potongan teks yang tidak berubah mempertahankan vektor lamanya dan hanya diperbarui nomor urut posisinya. Sebaliknya, metode fixed-size chunking akan menggeser seluruh batas potongan berikutnya dan memaksa re-embedding pada seluruh dokumen.

### Sebuah model embedding hosted digantikan oleh model generasi baru yang memiliki jumlah dimensi yang persis sama. Apa yang wajib dilakukan terhadap vektor lama di database?
- [ ] Tidak perlu melakukan apa pun, karena jumlah dimensi sama persis sehingga vektor lama dapat langsung dibandingkan dengan model yang baru
- [x] Seluruh vektor wajib dihitung ulang (re-embedded) menggunakan model baru, karena vektor dari model yang berbeda tidak kompatibel
- [ ] Cukup menormalisasi ulang panjang setiap vektor ke satuan 1, sehingga secara otomatis vektor antar model langsung menjadi kompatibel
- [ ] Menghapus seluruh vektor lama secara permanen karena asisten AI hanya dapat bekerja optimal menggunakan vektor model terbaru

> Makna semantik dari setiap dimensi koordinat sepenuhnya ditentukan oleh arsitektur internal model. Mencampuradukkan dua model berbeda akan menghasilkan perbandingan acak tanpa pesan error. Lakukan re-embedding (blue/green), evaluasi akurasinya, lalu alihkan sistem.

### Apa dampak dari menaikkan parameter `ef_search` pada indeks HNSW di pgvector?
- [ ] Membuat indeks memakan lebih banyak memori RAM karena struktur graf menambah jumlah link koneksi antar node
- [ ] Membuat proses build indeks berjalan lebih lambat karena graf wajib dibangun ulang setiap kali parameter diubah
- [x] Menaikkan recall dan memperlambat setiap query, karena lebih banyak kandidat dievaluasi saat menelusuri graf
- [ ] Menurunkan skor recall dan mempercepat latensi query karena kandidat yang dievaluasi saat pencarian dipangkas

> Parameter `ef_search` menentukan luas penelusuran graf saat runtime query. Pada pengujian lab, recall@10 melonjak dari 0,31 pada nilai 10 menjadi 1,00 pada nilai 400 dengan konsekuensi latensi query naik dari 0,7 ms menjadi 5,8 ms. Parameter `m` dan `ef_construction` adalah konfigurasi saat indeks dibangun.

### Apa perbedaan mendasar antara metrik ANN Recall dengan Retrieval Hit Rate?
- [ ] Keduanya adalah metrik pengukuran yang sama persis dengan nama berbeda dan dapat digunakan bergantian untuk membandingkan model
- [ ] Recall hanya diukur pada data pelatihan model, sedangkan hit rate hanya diukur pada lalu lintas produksi langsung
- [x] Recall menguji kesamaan terhadap pencarian eksak, sedangkan hit rate menguji apakah dokumen yang tepat berhasil ditemukan
- [ ] Hit rate mengukur kecepatan durasi query, sedangkan recall mengukur total jumlah vektor yang ditampung oleh indeks

> Indeks ANN dengan recall sempurna yang berjalan di atas embedding model yang buruk tetap akan mengembalikan dokumen yang salah bagi pengguna. Recall tidak memerlukan label data manusia (cukup dibandingkan terhadap exact KNN); sedangkan hit rate membutuhkan dataset pertanyaan berlabel.

### Sebuah query pencarian yang difilter ke kategori yang populasinya langka hanya mengembalikan 2 hasil padahal parameter k disetel ke 5. Apa penyebab paling mungkin?
- [ ] Model embedding menolak mengembalikan representasi vektor untuk kategori data yang jarang ditemui sebelumnya
- [ ] Tipe kolom vektor terlalu pendek sehingga baris-baris data setelah baris kedua terpotong secara diam-diam
- [x] Pencarian perkiraan mengambil kandidat terdekat terlebih dahulu, lalu filter kategori membuang sebagian besar kandidat itu
- [ ] Operator jarak cosine distance secara otomatis membatasi hasil pencarian maksimum dua baris saat filter kategori diterapkan

> Melakukan post-filtering terhadap daftar kandidat tetangga terdekat yang terbatas dapat menyisakan hasil yang lebih sedikit dari nilai `k`. Ujilah selalu filter Anda terhadap nilai kategori yang langka, perlebar batas pencarian, atau manfaatkan fitur iterative scan di pgvector.

### Seorang pelanggan mengajukan permohonan resmi untuk menghapus seluruh data pribadinya. Tindakan apa yang wajib diambil pada indeks RAG?
- [ ] Tidak perlu melakukan apa pun, karena vektor hanyalah deretan angka numerik yang tidak dapat dikembalikan menjadi teks asli
- [ ] Menyembunyikan dokumen pelanggan dari prompt chatbot namun tetap mempertahankan chunk dan vektornya di dalam indeks
- [ ] Menghapus dokumen mentah sumbernya saja, karena data embedding akan dibangun ulang dari awal beberapa minggu kemudian
- [x] Menghapus seluruh chunk dan vektor dokumen itu dari database, lalu membersihkannya dari backup dalam batas waktu hukum

> Vektor dan teks potongan dokumen diturunkan langsung dari data pribadi dan berisiko membocorkan informasi aslinya. Prosedur penghapusan wajib mencakup indeks database, layer cache, dan sistem backup lengkap dengan pencatatan jejak audit kepatuhan.

### Praktik rekayasa data mana yang paling efektif melindungi sistem RAG dari penurunan kualitas jawaban yang terjadi secara diam-diam?
- [ ] Menggunakan model LLM berukuran parameter raksasa pada tahap generate agar mampu mengatasi kelemahan pada tahap retrieval
- [ ] Menggelar rapat mingguan di mana tim membaca beberapa sampel jawaban chatbot dan memberikan penilaian subjektif
- [ ] Menambahkan teks instruksi panjang di prompt yang memerintahkan LLM untuk tidak menjawab jika konteks dokumen tampak meragukan
- [x] Menjalankan dataset pertanyaan berlabel sebagai regression test di CI/CD, dengan alert saat hit rate atau skor anjlok

> Kualitas retrieval adalah metrik terukur. Jalankan evaluasi matematis secara otomatis di setiap ada pembaruan kode, model, atau data, sehingga degradasi kualitas yang hening langsung terdeteksi sebagai test failure yang membunyikan alarm.

### Model churn mendapat 92% pada data uji yang dibuat dengan mengacak baris, dan jauh lebih buruk setelah diluncurkan. Apa penyebab data yang paling mungkin?
- [ ] Data ujinya terlalu kecil, sehingga akurasi di atas 90% hanyalah kebetulan yang nanti hilang
- [x] Baris dibagi secara acak, sehingga data latih memuat hari setelah hari uji; bagilah menurut waktu
- [ ] Churn tidak bisa diprediksi dari data pesanan, jadi pembagian baris apa pun tak akan memberi model bagus
- [ ] Database produksi lebih lambat daripada data latih, sehingga prediksi langsung sering timeout

> Pembagian acak membuat model belajar dari masa depan baris yang diujikan kepadanya. Latih pada masa lalu, uji pada tanggal sesudahnya, dan bangun setiap fitur sesuai momen prediksi (materi 7).

## @resources
- [Ekstensi pgvector untuk PostgreSQL](https://github.com/pgvector/pgvector)
- [Paper Ilmiah: Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks (Lewis et al.)](https://arxiv.org/abs/2005.11401)
- [Paper Ilmiah: HNSW Approximate Nearest Neighbor Search (Malkov & Yashunin)](https://arxiv.org/abs/1603.09320)
- [MTEB: Massive Text Embedding Benchmark](https://huggingface.co/spaces/mteb/leaderboard)
- [Panduan Keamanan OWASP Top 10 for LLM Applications](https://owasp.org/www-project-top-10-for-large-language-model-applications/)
- [Dokumentasi Pustaka Sentence Transformers](https://www.sbert.net/)

