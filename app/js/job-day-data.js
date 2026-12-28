/* "Work day": short investigations inside the job simulator (app/js/job-day.js plays them).
   One day = something is wrong, a deadline, and actions that cost minutes. The learner looks for clues, names the cause,
   chooses a repair and a message, and sees the next morning.
   Every action: mins, who (a person) or icon, text (what you find), table (optional), clue (goes into the notebook; key: true
   means it proves the cause). Causes, repairs and messages: ok 2 = best, 1 = half, 0 = wrong. All companies are fictional. */
(function (root) {
  "use strict";
  const T = (id, en) => ({ id, en });
  const DAYS = {
    kopiku: [
      {
        id: "d1", start: 490, end: 570, mod: "mod-1-6",
        when: T("Minggu 1", "Week 1"),
        title: T("Ke mana omzet kemarin?", "Where did yesterday's revenue go?"),
        goal: T("Rapat direksi mulai pukul 09.30. Mereka butuh satu jawaban: apakah omzet kemarin benar-benar turun?", "The board meets at 09:30. They need one answer: did yesterday's revenue really fall?"),
        opening: [
          { who: "dewi", mood: "worried", text: T("Dasbor bilang omzet kemarin Rp 255 juta. Biasanya sekitar Rp 412 juta. Turun 38 persen! Saya harus menjelaskannya ke direksi pukul 09.30.", "The dashboard says yesterday's revenue was Rp 255 million. Normally it is about Rp 412 million. Down 38 percent! I have to explain this to the board at 09:30.") },
          { who: "rina", mood: "calm", text: T("Tenang. Cari tahu dulu apakah tokonya yang bermasalah, atau datanya. Waktu Anda tidak cukup untuk memeriksa semuanya, jadi pilih baik-baik.", "Stay calm. First find out whether the shops have a problem, or the data. You don't have time to check everything, so choose well.") }
        ],
        actions: [
          { id: "ask", who: "sari", mood: "calm", mins: 10, label: T("Tanya Bu Sari: apakah kafe sepi kemarin?", "Ask Sari: were the cafés quiet yesterday?"),
            text: T("Sepi? Justru sebaliknya. Kemarin hari gajian, antreannya panjang di mana-mana.", "Quiet? The opposite. Yesterday was payday, there were queues everywhere."),
            clue: T("Kafe ramai seperti biasa. Penurunannya mungkin tidak nyata.", "The cafés were busy as always. The drop may not be real.") },
          { id: "count", icon: "🔎", mins: 10, label: T("Hitung: berapa cabang yang ada di data kemarin?", "Count: how many branches are in yesterday's data?"),
            text: T("Anda menghitung cabang yang berbeda untuk tiap hari.", "You count the different branches for each day."),
            table: [["day", "branches", "revenue (Rp)"], ["Mon", "120", "409 million"], ["Tue", "120", "415 million"], ["Wed", "75", "255 million"]],
            clue: T("Hanya 75 dari 120 cabang yang ada di data kemarin.", "Only 75 of the 120 branches are in yesterday's data."), key: true },
          { id: "log", icon: "📜", mins: 15, label: T("Baca log proses pemuatan semalam", "Read the log of last night's load"),
            text: T("Log-nya hijau. Tidak ada error satu pun.", "The log is green. Not a single error."),
            table: [["time", "message"], ["06:00", "start load"], ["06:01", "found 75 files"], ["06:03", "75 files loaded, status OK"]],
            clue: T("Pukul 06.00 program menemukan 75 file dan menganggap itu cukup.", "At 06:00 the program found 75 files and thought that was fine.") },
          { id: "folder", icon: "📁", mins: 15, label: T("Buka folder tempat cabang mengirim file", "Open the folder where the branches send their files"),
            text: T("Sekarang ada 120 file. Anda mengurutkannya menurut jam kedatangan.", "There are 120 files now. You sort them by arrival time."),
            table: [["arrived", "files"], ["05:10 - 05:55", "75"], ["06:20 - 06:24", "45"]],
            clue: T("45 file baru tiba pukul 06.20, setelah program selesai.", "45 files arrived only at 06:20, after the program had finished."), key: true },
          { id: "rerun", icon: "🔄", mins: 20, label: T("Muat ulang dasbor dan lihat lagi", "Reload the dashboard and look again"),
            text: T("Dua puluh menit menunggu. Angkanya persis sama: Rp 255 juta. Dasbor hanya menampilkan apa yang ada di tabel.", "Twenty minutes of waiting. The number is exactly the same: Rp 255 million. A dashboard only shows what is in the table.") },
          { id: "price", icon: "🏷️", mins: 20, label: T("Periksa apakah harga di menu berubah", "Check whether the menu prices changed"),
            text: T("Tidak ada harga yang berubah minggu ini. Jejak ini buntu.", "No price changed this week. A dead end.") }
        ],
        interrupt: { at: 525, who: "andi", mood: "worried", text: T("Saya dengar omzet jatuh. Apa saya harus menelepon semua manajer kafe sekarang?", "I hear revenue collapsed. Should I call all café managers now?"),
          options: [
            { text: T("Belum, Pak. Saya sedang memeriksa datanya dan memberi kabar pukul 09.15.", "Not yet. I'm checking the data and will tell you more at 09:15."), mins: 3, ok: 2, reply: T("Baik. Pukul 09.15 saya tunggu.", "Good. I'll wait until 09:15.") },
            { text: T("Ya, sebaiknya telepon semuanya, siapa tahu ada kafe yang tutup.", "Yes, better call them all, maybe some cafés are closed."), mins: 3, ok: 0, reply: T("120 telepon... Satu jam kemudian semua manajer panik tanpa alasan.", "120 calls... An hour later every manager panics for no reason.") }
          ] },
        causes: [
          { ok: 2, text: T("Program berjalan sebelum 45 cabang mengirim filenya", "The load ran before 45 branches had sent their files"), why: T("Tepat. Penjualannya ada, hanya belum masuk. Program yang 'berhasil' tetap bisa memuat data yang tidak lengkap.", "Exactly. The sales exist, they just were not loaded. A program that 'succeeded' can still load incomplete data.") },
          { ok: 0, text: T("Pelanggan membeli jauh lebih sedikit daripada biasanya", "Customers bought far less than they normally do"), why: T("Kafe justru ramai, dan 45 cabang sama sekali tidak ada di data.", "The cafés were busy, and 45 branches are missing from the data completely.") },
          { ok: 0, text: T("Dasbor salah menghitung jumlah dari tabel penjualan", "The dashboard adds up the sales table incorrectly"), why: T("Dasbor menjumlahkan dengan benar. Tabelnya yang tidak lengkap.", "The dashboard adds correctly. It is the table that is incomplete.") }
        ],
        fixes: [
          { ok: 2, text: T("Jalankan ulang hari itu dengan aman, lalu tahan laporan kalau cabangnya kurang dari 120", "Run that day again safely, and hold back the report whenever branches are missing"), result: T("Pukul 09.20 angkanya Rp 418 juta. Minggu depannya dua cabang terlambat lagi: laporan menunggu, dan tidak ada yang panik.", "At 09:20 the number is Rp 418 million. A week later two branches are late again: the report waits, and nobody panics.") },
          { ok: 1, text: T("Jalankan ulang hari itu sekarang, dan mulai besok jalankan programnya satu jam lebih siang", "Run that day again now, and from tomorrow start the program one hour later each day"), result: T("Hari ini selamat. Tiga minggu kemudian sebuah cabang terlambat dua jam, dan masalah yang sama kembali tanpa peringatan.", "Today is saved. Three weeks later a branch is two hours late, and the same problem is back without a warning.") },
          { ok: 0, text: T("Kalikan omzetnya dengan 120 dibagi 75 supaya angkanya kembali terlihat seperti biasa", "Multiply the revenue by 120 divided by 75, so that the number looks normal again"), result: T("Angkanya terlihat bagus, tetapi itu karangan. Keuangan menemukan selisih dengan bank dan bertanya siapa yang membuatnya.", "The number looks fine, but it is invented. Finance finds a difference with the bank and asks who made it up.") }
        ],
        messages: [
          { ok: 2, text: T("Omzet tidak turun. Data 45 dari 120 cabang belum masuk. Angka yang benar siap pukul 09.20; mohon jangan pakai yang sekarang.", "Revenue did not fall. Data of 45 of the 120 branches is missing. The right number is ready at 09:20; please don't use the current one."), reply: T("Terima kasih! Itu persis yang perlu saya katakan ke direksi.", "Thank you! That is exactly what I need to tell the board.") },
          { ok: 1, text: T("Ada masalah kecil di data. Kami sedang memperbaikinya, dan nanti kami beri kabar lagi kalau semuanya sudah selesai.", "There is a small problem in the data. We are working on it and will let you know again when everything is finished."), reply: T("Baik... tapi apa yang saya katakan pukul 09.30?", "All right... but what do I say at 09:30?") },
          { ok: 0, text: T("Job ingestion jalan pukul 06.00 dengan status OK, partisi incomplete karena late arrival file dari upstream system cabang.", "The ingestion job ran at 06:00 with status OK, partition incomplete because of late arriving files from the upstream branch systems."), reply: T("Maaf, saya tidak mengerti satu kata pun. Jadi omzetnya turun atau tidak?", "Sorry, I did not understand a word. So did revenue fall or not?") }
        ],
        lesson: T("'Program selesai tanpa error' tidak sama dengan 'datanya lengkap'. Selalu hitung apa yang seharusnya datang.", "'The program finished without an error' is not the same as 'the data is complete'. Always count what should have arrived.")
      },
      {
        id: "d2", start: 780, end: 870, mod: "mod-1-3",
        when: T("Bulan 3", "Month 3"),
        title: T("Dua omzet, satu perusahaan", "Two revenues, one company"),
        goal: T("Pukul 14.30 Keuangan dan Marketing bertemu. Angka siapa yang benar, dan kenapa berbeda?", "At 14:30 Finance and Marketing meet. Whose number is right, and why are they different?"),
        opening: [
          { who: "dewi", mood: "worried", text: T("Sejak Selasa, omzet di laporan Marketing 7 persen lebih tinggi daripada pembukuan saya. Sebelumnya selalu sama.", "Since Tuesday, revenue in Marketing's report is 7 percent higher than my books. Before that they were always equal.") },
          { who: "rina", mood: "calm", text: T("'Sejak Selasa' itu petunjuk yang bagus. Sesuatu berubah hari itu.", "'Since Tuesday' is a good hint. Something changed that day.") }
        ],
        actions: [
          { id: "days", icon: "🔎", mins: 10, label: T("Bandingkan kedua omzet hari demi hari", "Compare both revenues day by day"),
            text: T("Perbedaannya mulai tepat hari Selasa dan tidak pernah hilang.", "The difference starts exactly on Tuesday and never goes away."),
            table: [["day", "Finance (Rp)", "Marketing (Rp)"], ["Mon", "409 million", "409 million"], ["Tue", "415 million", "444 million"], ["Wed", "418 million", "447 million"]],
            clue: T("Senin sama. Mulai Selasa Marketing 7 persen lebih tinggi.", "Monday is equal. From Tuesday Marketing is 7 percent higher.") },
          { id: "rows", icon: "🔢", mins: 15, label: T("Hitung baris sebelum dan sesudah join di laporan Marketing", "Count the rows before and after the join in Marketing's report"),
            text: T("Laporan Marketing menggabungkan (join) pesanan dengan tabel promo. Join itu seharusnya tidak menambah baris.", "Marketing's report joins the orders with the promo table. That join should not add any rows."),
            table: [["step", "rows"], ["orders", "8240"], ["orders + promo", "8817"]],
            clue: T("Setelah join ada 577 baris lebih banyak. Join itu menggandakan pesanan.", "After the join there are 577 more rows. The join copies orders."), key: true },
          { id: "promo", icon: "🎟️", mins: 15, label: T("Lihat tabel promo", "Look at the promo table"),
            text: T("Satu kode promo muncul dua kali.", "One promo code is there twice."),
            table: [["code", "discount", "changed"], ["PAGI5", "5%", "1 Mar"], ["KOPI11", "10%", "2 Mar"], ["KOPI11", "11%", "Tue"]],
            clue: T("KOPI11 punya dua baris sejak Selasa.", "KOPI11 has two rows since Tuesday."), key: true },
          { id: "bayu", who: "bayu", mood: "calm", mins: 10, label: T("Tanya Mas Bayu: ada rilis hari Selasa?", "Ask Bayu: was there a release on Tuesday?"),
            text: T("Tidak ada rilis minggu ini. Tapi tim Marketing bisa mengubah tabel promo sendiri, coba lihat di sana.", "No release this week. But the Marketing team can change the promo table themselves, have a look there."),
            clue: T("Tidak ada kode baru. Marketing bisa mengubah tabel promo.", "No new code. Marketing can edit the promo table.") },
          { id: "bank", who: "dewi", mood: "calm", mins: 25, label: T("Cocokkan pembukuan Bu Dewi dengan rekening bank", "Check Dewi's books against the bank account"),
            text: T("Setelah 25 menit: pembukuan Keuangan sama persis dengan bank. Angka Bu Dewi benar.", "After 25 minutes: Finance's books match the bank exactly. Dewi's number is right."),
            clue: T("Pembukuan Keuangan cocok dengan bank.", "Finance's books match the bank.") },
          { id: "all", icon: "📚", mins: 40, label: T("Baca seluruh kode laporan dari awal sampai akhir", "Read the whole code of the report from start to end"),
            text: T("Empat puluh menit untuk 900 baris SQL. Tidak ada yang tampak salah, karena kodenya memang tidak berubah.", "Forty minutes for 900 lines of SQL. Nothing looks wrong, because the code has not changed.") }
        ],
        interrupt: { at: 815, who: "hendra", mood: "worried", text: T("Saya butuh satu angka untuk pers, sekarang. Yang lebih tinggi saja, boleh?", "I need one number for the press, now. Can I just take the higher one?"),
          options: [
            { text: T("Tolong jangan. Beri saya waktu sampai 14.15, lalu Anda dapat angka yang terbukti.", "Please don't. Give me until 14:15 and you get a number that is proven."), mins: 2, ok: 2, reply: T("Baik. Lebih baik terlambat daripada harus meralat di koran.", "Fine. Better late than a correction in the newspaper.") },
            { text: T("Boleh, selisihnya cuma 7 persen dan nanti masih bisa kita perbaiki.", "All right, it is only 7 percent and we can still correct it later."), mins: 2, ok: 0, reply: T("Sudah terkirim. Dua hari kemudian koran menulis tentang angka yang salah.", "Sent. Two days later the newspaper writes about the wrong number.") }
          ] },
        causes: [
          { ok: 2, text: T("Satu kode promo punya dua baris, jadi join menghitung pesanannya dua kali", "One promo code has two rows, so the join counts its orders twice"), why: T("Tepat. Ini disebut fan-out: join ke tabel yang kuncinya tidak unik menggandakan baris.", "Exactly. This is called a fan-out: a join to a table whose key is not unique copies rows.") },
          { ok: 0, text: T("Keuangan lupa mencatat pesanan yang memakai kode promo sejak Selasa", "Finance forgot to book the orders with a promo code since Tuesday"), why: T("Pembukuan Keuangan cocok dengan bank. Marketing yang menghitung terlalu banyak.", "Finance's books match the bank. It is Marketing that counts too much.") },
          { ok: 0, text: T("Marketing memakai zona waktu lain, jadi harinya terpotong berbeda", "Marketing uses another time zone, so their days are cut differently"), why: T("Kalau begitu, sebagian hari lebih tinggi dan sebagian lebih rendah. Di sini selalu lebih tinggi.", "Then some days would be higher and some lower. Here it is always higher.") }
        ],
        fixes: [
          { ok: 2, text: T("Sisakan satu baris per kode promo, dan tambahkan tes yang gagal kalau ada kode yang ganda", "Keep one row for each promo code, and add a test that fails when a code is there twice"), result: T("Kedua omzet sama lagi. Bulan depannya tes itu menangkap kode ganda berikutnya sebelum ada yang melihat laporannya.", "Both revenues are equal again. A month later the test catches the next double code before anyone sees the report.") },
          { ok: 1, text: T("Tambahkan DISTINCT di akhir laporan Marketing supaya baris yang kembar hilang dari hasilnya", "Add a DISTINCT at the end of Marketing's report, so that equal rows disappear from the result"), result: T("Kedua baris KOPI11 punya diskon berbeda, jadi barisnya tidak kembar dan DISTINCT tidak menghapusnya. Anda mengulang dari awal keesokan harinya.", "The two KOPI11 rows have different discounts, so the rows are not equal and DISTINCT does not remove them. You start again the next day.") },
          { ok: 0, text: T("Bagi omzet Marketing dengan 1,07 setiap hari supaya hasilnya sama dengan angka Keuangan", "Divide Marketing's revenue by 1.07 every day, so that it equals the number from Finance"), result: T("Minggu berikutnya promo KOPI11 lebih laku, selisihnya menjadi 12 persen, dan tidak ada yang ingat dari mana 1,07 berasal.", "The next week KOPI11 sells better, the difference is 12 percent, and nobody remembers where the 1.07 came from.") }
        ],
        messages: [
          { ok: 2, text: T("Angka Keuangan benar. Laporan Marketing menghitung pesanan KOPI11 dua kali sejak Selasa. Sudah diperbaiki, dan sekarang ada tes yang menjaganya.", "Finance's number is right. Marketing's report counted KOPI11 orders twice since Tuesday. It is repaired, and a test now watches it."), reply: T("Jelas. Kita bisa memakai rapatnya untuk hal lain.", "Clear. We can use the meeting for something else.") },
          { ok: 1, text: T("Kedua angka sekarang sudah sama lagi. Ada sesuatu di data promo, tetapi itu sudah saya bereskan, jadi tidak perlu khawatir.", "Both numbers are equal again now. There was something in the promo data, but I have taken care of it, so there is no need to worry."), reply: T("Bagus, tapi angka mana yang salah minggu ini? Saya sudah mengirim laporannya.", "Good, but which number was wrong this week? I have already sent my report.") },
          { ok: 0, text: T("Tim Marketing mengubah tabel promo tanpa memberi tahu siapa pun, jadi kesalahan ini sepenuhnya tanggung jawab mereka.", "The Marketing team changed the promo table without telling anybody, so this mistake is completely their responsibility."), reply: T("Rapatnya menjadi pertengkaran, dan masalahnya tetap sama.", "The meeting turns into a fight, and the problem is still there.") }
        ],
        lesson: T("Hitung baris sebelum dan sesudah setiap join. Kalau jumlahnya bertambah, kunci di sisi lain tidak unik.", "Count the rows before and after every join. If there are more, the key on the other side is not unique.")
      }
    ],

    paynusa: [
      {
        id: "d1", start: 420, end: 510, mod: "mod-2-4",
        when: T("Minggu 1", "Week 1"),
        title: T("Merchant yang dibayar dua kali", "The merchants who were paid twice"),
        goal: T("Pukul 08.30 bank mengirim pembayaran berikutnya. Sebelum itu Anda harus tahu apa yang terjadi semalam.", "At 08:30 the bank sends the next payments. Before that you must know what happened last night."),
        opening: [
          { who: "maya", mood: "worried", text: T("Tiga merchant menelepon: uang mereka masuk dua kali. Biasanya orang menelepon karena uangnya kurang, jadi saya percaya mereka!", "Three merchants called: they got their money twice. People normally call because money is missing, so I believe them!") },
          { who: "fajar", mood: "calm", text: T("Setiap malam satu program mengirim pembayaran ke merchant. Mulai dari sana, dan jangan mengirim apa pun sebelum kita paham.", "Every night one program sends the payments to the merchants. Start there, and don't send anything before we understand it.") }
        ],
        actions: [
          { id: "log", icon: "📜", mins: 15, label: T("Baca log program pembayaran semalam", "Read last night's log of the payment program"),
            text: T("Program itu berjalan dua kali.", "The program ran two times."),
            table: [["time", "message"], ["03:00", "start, 1200 payouts"], ["03:10", "ERROR: network, stopped at 480"], ["03:15", "automatic retry, 1200 payouts"], ["03:40", "done, status OK"]],
            clue: T("Percobaan pertama berhenti di 480. Percobaan kedua mulai lagi dari awal.", "The first try stopped at 480. The second try started from the beginning again."), key: true },
          { id: "dup", icon: "🔎", mins: 15, label: T("Cari payout_id yang dikirim lebih dari sekali", "Look for a payout_id that was sent more than once"),
            text: T("Anda mengelompokkan menurut payout_id.", "You group by payout_id."),
            table: [["sent", "payouts"], ["1x", "720"], ["2x", "480"]],
            clue: T("Tepat 480 pembayaran dikirim dua kali.", "Exactly 480 payments were sent twice."), key: true },
          { id: "stop", icon: "✋", mins: 5, label: T("Tahan pengiriman pukul 08.30 untuk sementara", "Put the 08:30 payments on hold for now"), hold: true,
            text: T("Pengiriman ditahan. Apa pun penyebabnya, sekarang kesalahannya tidak bisa bertambah besar.", "The payments are on hold. Whatever the cause is, the mistake cannot get bigger now."),
            clue: T("Pengiriman berikutnya ditahan.", "The next payments are on hold.") },
          { id: "bank", who: "putri", mood: "calm", mins: 20, label: T("Tanya Bu Putri: apakah bank menggandakan sesuatu?", "Ask Putri: did the bank double anything?"),
            text: T("Saya sudah menelepon bank. Mereka menerima 1.680 perintah dari kita dan menjalankan semuanya. Bagi mereka tidak ada yang aneh.", "I called the bank. They got 1,680 orders from us and carried out all of them. For them nothing was strange."),
            clue: T("Bank menerima 1.680 perintah, bukan 1.200.", "The bank got 1,680 orders, not 1,200.") },
          { id: "merch", icon: "☎️", mins: 30, label: T("Telepon ketiga merchant dan minta mutasi rekening", "Call the three merchants and ask for bank statements"),
            text: T("Setelah tiga puluh menit: ya, uangnya benar-benar masuk dua kali. Itu sudah Anda ketahui.", "After thirty minutes: yes, the money really arrived twice. You knew that already.") },
          { id: "net", icon: "🌐", mins: 25, label: T("Cari tahu kenapa jaringan putus pukul 03.10", "Find out why the network broke at 03:10"),
            text: T("Pemeliharaan rutin di penyedia internet. Itu akan terjadi lagi, dan sistem yang baik harus tahan.", "Planned work at the internet provider. It will happen again, and a good system has to survive it.") }
        ],
        interrupt: { at: 455, who: "lukas", mood: "worried", text: T("Bolehkah saya mengirim email ke semua 1.200 merchant bahwa mereka harus mengembalikan uang?", "Can I send an email to all 1,200 merchants that they must pay money back?"),
          options: [
            { text: T("Tunggu sebentar. Sebagian besar dibayar dengan benar; saya buatkan daftar persisnya.", "Please wait. Most were paid correctly; I'm making the exact list for you."), mins: 3, ok: 2, reply: T("Bagus, daftar yang tepat menghindari ratusan telepon.", "Good, an exact list saves us hundreds of calls.") },
            { text: T("Ya, kirim saja ke semuanya, yang tidak kena pasti tidak akan peduli.", "Yes, send it to all of them, the others will simply ignore it."), mins: 3, ok: 0, reply: T("Seribu merchant yang bingung menelepon layanan pelanggan sebelum makan siang.", "A thousand confused merchants call customer service before lunch.") }
          ] },
        causes: [
          { ok: 2, text: T("Percobaan ulang mulai dari awal dan mengirim 480 pembayaran sekali lagi", "The retry started from the beginning and sent 480 payments once more"), why: T("Tepat. Program itu tidak ingat apa yang sudah dikirimnya sebelum berhenti.", "Exactly. The program did not remember what it had sent before it stopped.") },
          { ok: 0, text: T("Bank menjalankan sebagian perintah pembayaran dari kita sebanyak dua kali", "The bank carried out some of the payment orders that we sent two times"), why: T("Bank menerima 1.680 perintah dari kita dan menjalankan masing-masing satu kali.", "The bank got 1,680 orders from us and carried out each of them once.") },
          { ok: 0, text: T("Beberapa merchant terdaftar dua kali di dalam sistem dengan nama berbeda", "Some merchants are registered twice in the system under different names"), why: T("Kalau begitu payout_id-nya berbeda. Di sini payout_id yang sama dikirim dua kali.", "Then the payout_id would be different. Here the same payout_id was sent twice.") }
        ],
        fixes: [
          { ok: 2, text: T("Kirim payout_id sebagai kunci ke bank, supaya permintaan kedua yang sama diabaikan", "Send the payout_id to the bank as a key, so that a second equal request is ignored"), result: T("Dua minggu kemudian jaringan putus lagi pukul 03.10. Percobaan ulang berjalan, dan setiap merchant dibayar tepat satu kali.", "Two weeks later the network breaks again at 03:10. The retry runs, and every merchant is paid exactly once.") },
          { ok: 1, text: T("Matikan percobaan ulang otomatis, dan biarkan seseorang memeriksanya setiap pagi", "Switch the automatic retry off, and let a person look at it every single morning"), result: T("Tidak ada lagi pembayaran ganda. Tetapi saat jaringan putus lagi, 700 merchant baru dibayar siang hari dan mengeluh.", "No more double payments. But when the network breaks again, 700 merchants are paid only at noon and complain.") },
          { ok: 0, text: T("Hapus 480 baris ganda dari tabel pembayaran kita, supaya laporannya benar lagi", "Delete the 480 double rows from our payment table, so that the report is right again"), result: T("Tabelnya rapi, tetapi uangnya tetap hilang, dan sekarang bukti siapa yang dibayar dua kali juga hilang.", "The table is tidy, but the money is still gone, and now the proof of who was paid twice is gone too.") }
        ],
        messages: [
          { ok: 2, text: T("480 merchant dibayar dua kali karena percobaan ulang pukul 03.15. Pengiriman berikutnya ditahan. Daftar lengkapnya terlampir.", "480 merchants were paid twice because of the retry at 03:15. The next payments are on hold. The full list is attached."), reply: T("Dengan daftar ini saya bisa memotongnya dari pembayaran berikutnya. Terima kasih.", "With this list I can take it off their next payment. Thank you.") },
          { ok: 1, text: T("Kami menemukan masalah di program malam. Beberapa merchant menerima uang dua kali, dan kami akan memperbaikinya secepatnya.", "We found a problem in the night program. Some merchants received money twice, and we are going to repair it as soon as possible."), reply: T("Beberapa itu berapa? Dan siapa saja?", "How many is some? And who are they?") },
          { ok: 0, text: T("Semua sudah kembali normal sekarang, programnya selesai dengan status OK, dan besok akan berjalan seperti biasanya lagi.", "Everything is back to normal now, the program finished with status OK, and tomorrow it will run again just like it always does."), reply: T("Normal? Kita kehilangan uang 480 kali!", "Normal? We lost money 480 times!") }
        ],
        lesson: T("Setiap program akan dijalankan ulang suatu hari. Buatlah supaya menjalankannya dua kali memberi hasil yang sama: itu namanya idempoten.", "Every program will be run again some day. Build it so that running it twice gives the same result: that is called idempotent.")
      },
      {
        id: "d2", start: 600, end: 690, mod: "mod-1-6",
        when: T("Bulan 3", "Month 3"),
        title: T("Bank dan kita berbeda setiap hari", "The bank and we differ every day"),
        goal: T("Auditor datang pukul 11.30. Mereka ingin tahu kenapa total harian kita tidak sama dengan bank.", "The auditors come at 11:30. They want to know why our daily totals do not equal the bank's."),
        opening: [
          { who: "maya", mood: "worried", text: T("Sejak server baru dipasang hari Senin, total harian kita tidak pernah sama dengan bank. Kadang lebih tinggi, kadang lebih rendah.", "Since the new server was installed on Monday, our daily totals never equal the bank's. Sometimes higher, sometimes lower.") },
          { who: "fajar", mood: "calm", text: T("Kadang lebih tinggi, kadang lebih rendah. Itu bukan uang yang hilang; itu terdengar seperti sesuatu yang bergeser.", "Sometimes higher, sometimes lower. That is not lost money; it sounds like something that moves.") }
        ],
        actions: [
          { id: "week", icon: "🔎", mins: 10, label: T("Bandingkan total satu minggu penuh dengan bank", "Compare the total of the whole week with the bank"),
            text: T("Per hari berbeda, tetapi totalnya hampir sama.", "Each day is different, but the sum is almost the same."),
            table: [["day", "we (Rp)", "bank (Rp)"], ["Mon", "8.1 billion", "7.7 billion"], ["Tue", "7.6 billion", "7.9 billion"], ["Wed", "7.9 billion", "8.0 billion"], ["sum", "23.6 billion", "23.6 billion"]],
            clue: T("Total tiga hari sama. Tidak ada uang yang hilang, hanya harinya yang tertukar.", "The sum of the three days is equal. No money is lost, only the days are mixed up."), key: true },
          { id: "hours", icon: "🕒", mins: 15, label: T("Lihat jam berapa transaksi yang berbeda itu terjadi", "Look at which hours the different transactions happened"),
            text: T("Semua transaksi yang harinya berbeda terjadi antara tengah malam dan pukul tujuh pagi.", "All transactions with a different day happened between midnight and seven in the morning."),
            table: [["hour (Jakarta)", "different day"], ["00 - 07", "100%"], ["07 - 24", "0%"]],
            clue: T("Hanya transaksi antara 00.00 dan 07.00 yang masuk hari yang salah.", "Only transactions between 00:00 and 07:00 get the wrong day."), key: true },
          { id: "server", who: "fajar", mood: "calm", mins: 10, label: T("Tanya Mas Fajar: apa yang berbeda di server baru?", "Ask Fajar: what is different on the new server?"),
            text: T("Programnya sama. Tetapi server lama memakai jam Jakarta, dan yang baru memakai UTC, seperti kebanyakan server cloud.", "The program is the same. But the old server used Jakarta time, and the new one uses UTC, like most cloud servers."),
            clue: T("Server lama: jam Jakarta. Server baru: UTC, tujuh jam di belakang.", "Old server: Jakarta time. New server: UTC, seven hours behind.") },
          { id: "missing", icon: "🧾", mins: 25, label: T("Cari transaksi yang ada di bank tetapi tidak ada di kita", "Look for transactions that the bank has and we do not"),
            text: T("Dua puluh lima menit kemudian: tidak ada satu pun. Setiap transaksi ada di kedua sisi.", "Twenty-five minutes later: there are none. Every transaction is on both sides."),
            clue: T("Tidak ada transaksi yang hilang.", "No transaction is missing.") },
          { id: "round", icon: "🧮", mins: 20, label: T("Periksa apakah jumlah uang dibulatkan berbeda", "Check whether the amounts are rounded differently"),
            text: T("Semua jumlah disimpan sebagai rupiah bulat, di kedua sisi. Bukan itu.", "All amounts are stored as whole rupiah, on both sides. That is not it.") },
          { id: "restart", icon: "🔄", mins: 20, label: T("Mulai ulang server baru dan hitung lagi", "Restart the new server and count again"),
            text: T("Angkanya sama persis seperti sebelumnya. Memulai ulang tidak memperbaiki aturan yang salah.", "Exactly the same numbers as before. A restart does not repair a wrong rule.") }
        ],
        interrupt: { at: 635, who: "teguh", mood: "worried", text: T("Para auditor sudah di lobi, lebih awal. Bisakah kita bilang saja semuanya sudah cocok?", "The auditors are in the lobby already, early. Can we just say that everything matches?"),
          options: [
            { text: T("Tidak. Kita tunjukkan perbedaannya dan jelaskan apa yang sedang kami buktikan.", "No. We show them the difference and explain what we are proving right now."), mins: 3, ok: 2, reply: T("Anda benar. Auditor memaafkan kesalahan, tetapi tidak kebohongan.", "You are right. Auditors forgive a mistake, but not a lie.") },
            { text: T("Boleh, totalnya hampir sama, jadi itu sebenarnya tidak benar-benar salah.", "All right, the sum is almost equal, so it is not really a wrong statement."), mins: 3, ok: 0, reply: T("Auditor menemukannya dalam sepuluh menit. Sekarang mereka ingin memeriksa semuanya.", "The auditors find it in ten minutes. Now they want to check everything.") }
          ] },
        causes: [
          { ok: 2, text: T("Server baru memotong hari menurut UTC, bukan menurut jam Jakarta", "The new server cuts the days by UTC and not by Jakarta time"), why: T("Tepat. Pukul 03.00 hari Selasa di Jakarta masih pukul 20.00 hari Senin di UTC.", "Exactly. 03:00 on Tuesday in Jakarta is still 20:00 on Monday in UTC.") },
          { ok: 0, text: T("Bank mengirim sebagian transaksinya kepada kita sehari terlambat", "The bank sends us a part of its transactions one day too late"), why: T("Lalu kenapa hanya transaksi antara tengah malam dan pukul tujuh, dan baru sejak server baru?", "Then why only transactions between midnight and seven, and only since the new server?") },
          { ok: 0, text: T("Server baru kehilangan sebagian transaksi saat sedang sangat sibuk", "The new server loses a part of the transactions when it is very busy"), why: T("Totalnya sama dan tidak ada transaksi yang hilang.", "The sums are equal and no transaction is missing.") }
        ],
        fixes: [
          { ok: 2, text: T("Ubah waktu ke jam Jakarta dulu, baru ambil tanggalnya, lalu hitung ulang sejak Senin", "Convert the time to Jakarta first, then take the date, and calculate again since Monday"), result: T("Semua hari cocok dengan bank, juga hari-hari yang lalu. Program itu sekarang memberi hasil yang sama di server mana pun.", "All days match the bank, also the past ones. The program now gives the same result on every server.") },
          { ok: 1, text: T("Atur jam server baru ke Jakarta, sama seperti server lama, dan lanjutkan dari hari ini", "Set the clock of the new server to Jakarta, like the old server, and go on from today"), result: T("Mulai hari ini cocok. Tetapi hari-hari sejak Senin tetap salah, dan server berikutnya akan membawa masalah yang sama.", "It matches from today. But the days since Monday stay wrong, and the next server will bring back the same problem.") },
          { ok: 0, text: T("Tambahkan satu baris koreksi setiap hari, supaya total kita selalu sama dengan bank", "Add one correction row to every day, so that our total always equals the bank's total"), result: T("Totalnya selalu cocok, juga saat suatu hari uang benar-benar hilang. Auditor menyebutnya manipulasi.", "The totals always match, also on the day when money really is missing. The auditors call it manipulation.") }
        ],
        messages: [
          { ok: 2, text: T("Tidak ada uang yang hilang. Sejak Senin transaksi antara 00.00 dan 07.00 dihitung di hari sebelumnya. Ini daftarnya, dan ini perhitungan ulangnya.", "No money is lost. Since Monday, transactions between 00:00 and 07:00 were counted on the day before. Here is the list, and here is the new calculation."), reply: T("Auditor menandatanganinya. 'Penjelasan yang jelas,' kata mereka.", "The auditors sign it. 'A clear explanation,' they say.") },
          { ok: 1, text: T("Perbedaannya disebabkan oleh zona waktu di server yang baru. Ini hal teknis yang sering terjadi, dan totalnya nanti pasti akan cocok.", "The difference is caused by the time zone on the new server. This is a technical thing that happens often, and the totals will match later on."), reply: T("Mungkin. Tetapi auditor ingin melihat bukti, bukan 'nanti'.", "Maybe. But the auditors want to see a proof, not 'later on'.") },
          { ok: 0, text: T("Angka dari bank pasti salah, karena program kita sama sekali tidak berubah dan selalu berjalan dengan baik selama bertahun-tahun.", "The numbers from the bank must be wrong, because our program has not changed at all and has always worked well for many years."), reply: T("Bank tidak senang. Dan mereka benar.", "The bank is not amused. And they are right.") }
        ],
        lesson: T("Simpan waktu dalam UTC, tetapi putuskan dengan sengaja hari milik zona waktu mana yang dipakai laporan.", "Store times in UTC, but decide on purpose which time zone's day your report uses.")
      }
    ],

    gokirim: [
      {
        id: "d1", start: 480, end: 570, mod: "mod-2-5",
        when: T("Minggu 1", "Week 1"),
        title: T("Makassar berhenti mengirim?", "Did Makassar stop delivering?"),
        goal: T("Pukul 09.30 bonus kurir dihitung. Kalau datanya salah, ratusan kurir tidak menerima bonusnya.", "At 09:30 the courier bonus is calculated. If the data is wrong, hundreds of couriers get no bonus."),
        opening: [
          { who: "yuli", mood: "worried", text: T("Menurut dasbor, kurir di Makassar mengantar nol paket sejak tadi malam. Tetapi pelanggan di sana menerima paketnya!", "The dashboard says the couriers in Makassar have delivered zero parcels since last night. But the customers there do get their parcels!") },
          { who: "nadia", mood: "calm", text: T("Paketnya sampai, tetapi angkanya nol. Jadi informasinya hilang di suatu tempat di jalan. Ikuti jejaknya.", "The parcels arrive, but the number is zero. So the information gets lost somewhere on the way. Follow its path.") }
        ],
        actions: [
          { id: "rows", icon: "🔎", mins: 10, label: T("Hitung: berapa kejadian yang masuk dari Makassar?", "Count: how many events came in from Makassar?"),
            text: T("Jumlah barisnya normal! Tetapi kolom courier_id hampir selalu kosong.", "The number of rows is normal! But the column courier_id is almost always empty."),
            table: [["city", "events", "courier_id empty"], ["Surabaya", "41 200", "0%"], ["Makassar", "9 800", "97%"]],
            clue: T("Datanya masuk, tetapi courier_id kosong pada 97 persen baris Makassar.", "The data does arrive, but courier_id is empty in 97 percent of the Makassar rows."), key: true },
          { id: "raw", icon: "📦", mins: 15, label: T("Buka satu pesan mentah dari aplikasi kurir", "Open one raw message from the courier app"),
            text: T("Anda membandingkan pesan lama dan pesan baru.", "You compare an old and a new message."),
            table: [["app", "message"], ["5.1", '{"courier_id": 8812, ...}'], ["5.2", '{"courierId": 8812, ...}']],
            clue: T("Di versi 5.2 nama kolomnya berubah: courierId, bukan courier_id.", "In version 5.2 the field has a new name: courierId, not courier_id."), key: true },
          { id: "agus", who: "agus", mood: "calm", mins: 10, label: T("Tanya Pak Agus: apa yang berubah tadi malam?", "Ask Agus: what changed last night?"),
            text: T("Kami merilis aplikasi versi 5.2, dan mulai di Makassar dulu. Kota lain menyusul besok pagi.", "We released version 5.2 of the app, and started in Makassar. The other cities follow tomorrow morning."),
            clue: T("Aplikasi 5.2 dirilis tadi malam, hanya di Makassar. Besok semua kota.", "App 5.2 went out last night, only in Makassar. All cities tomorrow.") },
          { id: "gps", icon: "🛰️", mins: 20, label: T("Periksa apakah sinyal GPS di Makassar bermasalah", "Check for GPS problems in Makassar"),
            text: T("Semua titik GPS masuk akal. Dua puluh menit untuk jejak yang buntu.", "All GPS points make sense. Twenty minutes for a dead end.") },
          { id: "call", who: "rizky", mood: "calm", mins: 20, label: T("Minta Mas Rizky menelepon beberapa kurir", "Ask Rizky to call some couriers"),
            text: T("Mereka sedang mengantar dan bilang aplikasinya jalan seperti biasa. Bahkan lebih cepat dari sebelumnya.", "They are out delivering and say the app works fine. Even faster than before."),
            clue: T("Para kurir bekerja seperti biasa.", "The couriers are working as usual.") },
          { id: "scale", icon: "🖥️", mins: 25, label: T("Tambah server supaya data masuk lebih cepat", "Add servers so that data comes in faster"),
            text: T("Lebih banyak server, tagihan lebih besar, dan courier_id tetap kosong.", "More servers, a bigger bill, and courier_id is still empty.") }
        ],
        interrupt: { at: 515, who: "yuli", mood: "worried", text: T("Bagian gaji bertanya: apakah perhitungan bonus pukul 09.30 bisa berjalan?", "Payroll asks: can the bonus calculation at 09:30 run?"),
          options: [
            { text: T("Tahan dulu untuk Makassar. Kota lain datanya lengkap dan boleh jalan.", "Hold it for Makassar. The other cities are complete and can go ahead."), mins: 3, ok: 2, reply: T("Bagus, jadi hanya satu kota yang menunggu.", "Good, so only one city has to wait.") },
            { text: T("Jalankan saja, nanti kalau ada yang protes kita bayar belakangan.", "Just let it run, and if somebody complains we pay them later on."), mins: 3, ok: 0, reply: T("Ratusan kurir melihat 'bonus: Rp 0' di aplikasinya, dan berhenti bekerja.", "Hundreds of couriers see 'bonus: Rp 0' in their app, and stop working.") }
          ] },
        causes: [
          { ok: 2, text: T("Aplikasi baru mengganti nama satu kolom, dan pipeline tidak mengenalinya", "The new app renamed one field, and the pipeline does not know the new name"), why: T("Tepat. Tidak ada error, karena kolom yang hilang hanya menjadi kosong. Itu yang membuatnya berbahaya.", "Exactly. There is no error, because a missing field just becomes empty. That is what makes it dangerous.") },
          { ok: 0, text: T("Aplikasi baru tidak lagi mengirim data dari kota Makassar ke server", "The new app no longer sends any data from Makassar to the server"), why: T("9.800 kejadian masuk dari Makassar. Datanya ada, hanya satu kolom yang kosong.", "9,800 events came in from Makassar. The data is there, only one field is empty.") },
          { ok: 0, text: T("Kurir di Makassar lupa masuk ke akunnya setelah memperbarui aplikasi", "The couriers in Makassar forgot to log in after they updated the app"), why: T("Di pesan mentahnya ada nomor kurir. Mereka sudah masuk.", "The raw message does contain the courier's number. They are logged in.") }
        ],
        fixes: [
          { ok: 2, text: T("Terima kedua nama kolom, olah ulang data mentah sejak tadi malam, dan beri alarm kalau courier_id kosong", "Accept both field names, process the raw data since last night again, and raise an alarm for empty courier_id"), result: T("Pukul 09.25 Makassar lengkap. Besoknya versi 5.2 sampai di semua kota, dan tidak ada yang menyadarinya.", "At 09:25 Makassar is complete. The next day version 5.2 reaches all cities, and nobody notices anything.") },
          { ok: 1, text: T("Minta tim aplikasi mengembalikan versi 5.1 di Makassar dan membatalkan rilis di kota lainnya besok", "Ask the app team to bring back version 5.1 in Makassar and to cancel tomorrow's release in the other cities"), result: T("Setelah dua hari datanya benar lagi. Tetapi bonus tadi malam tetap hilang, dan tim aplikasi kesal.", "After two days the data is right again. But last night's bonus is still missing, and the app team is annoyed.") },
          { ok: 0, text: T("Isi courier_id yang kosong dengan nomor kurir terakhir yang pernah mengantar di jalan yang sama itu", "Fill the empty courier_id with the number of the last courier who delivered in that same street before"), result: T("Kurir yang libur menerima bonus, dan yang bekerja tidak. Sekarang datanya salah dan terlihat benar.", "Couriers on holiday get a bonus, and the ones who worked do not. Now the data is wrong and looks right.") }
        ],
        messages: [
          { ok: 2, text: T("Makassar mengantar seperti biasa. Versi aplikasi baru mengirim nomor kurir dengan nama lain. Bonus Makassar siap pukul 09.45, tanpa ada yang hilang.", "Makassar is delivering as usual. The new app version sends the courier number under another name. The Makassar bonus is ready at 09:45, nothing is lost."), reply: T("Syukurlah. Saya sampaikan ke para kurir.", "What a relief. I'll tell the couriers.") },
          { ok: 1, text: T("Ada perubahan skema di aplikasi yang tidak dikomunikasikan. Kami sudah menemukannya, dan sedang mengerjakan solusinya bersama tim aplikasi.", "There was a schema change in the app that nobody announced. We have found it, and we are working on a solution together with the app team."), reply: T("Kedengarannya baik. Tetapi apakah para kurir menerima bonusnya hari ini?", "Sounds good. But do the couriers get their bonus today?") },
          { ok: 0, text: T("Tim aplikasi merusak pipeline kami lagi. Silakan tanya mereka kapan semuanya akan diperbaiki, karena kami tidak bisa apa-apa.", "The app team has broken our pipeline again. Please ask them when everything will be repaired, because there is nothing we can do."), reply: T("Saya bertanya kepada Anda, bukan kepada mereka.", "I was asking you, not them.") }
        ],
        lesson: T("Sebuah kolom yang berganti nama tidak memunculkan error, hanya kolom kosong. Sepakati nama kolom dengan pengirimnya, dan pasang alarm untuk nilai kosong.", "A renamed field gives no error, only empty values. Agree on the names with the sender, and put an alarm on empty values.")
      },
      {
        id: "d2", start: 540, end: 630, mod: "mod-3-2",
        when: T("Bulan 3", "Month 3"),
        title: T("Terlalu bagus untuk jadi kenyataan", "Too good to be true"),
        goal: T("Pukul 10.30 Pak Made menunjukkan dasbor kepada pelanggan terbesar kita. Apakah angkanya benar?", "At 10:30 Made shows the dashboard to our biggest customer. Is the number right?"),
        opening: [
          { who: "rizky", mood: "happy", text: T("Lihat! Pagi ini tidak ada satu pun paket yang terlambat. Nol! Belum pernah terjadi!", "Look! Not a single late parcel this morning. Zero! That has never happened before!") },
          { who: "nadia", mood: "worried", text: T("Hari Senin, hujan deras, dan nol paket terlambat? Kalau angkanya terlalu bagus, saya malah khawatir. Tolong periksa.", "Monday, heavy rain, and zero late parcels? When a number is too good, I get worried. Please check it.") }
        ],
        actions: [
          { id: "fresh", icon: "🕒", mins: 10, label: T("Lihat jam kejadian terakhir di tabel", "Look at the time of the last event in the table"),
            text: T("Sekarang sekitar pukul sembilan pagi.", "It is about nine in the morning now."),
            table: [["table", "last event"], ["parcel_status", "01:12"]],
            clue: T("Kejadian terakhir di tabel dari pukul 01.12. Delapan jam tanpa data baru.", "The last event in the table is from 01:12. Eight hours without new data."), key: true },
          { id: "log", icon: "📜", mins: 15, label: T("Baca log program yang membaca status paket", "Read the log of the program that reads the parcel status"),
            text: T("Baris yang sama, ribuan kali.", "The same line, thousands of times."),
            table: [["time", "message"], ["01:12", 'cannot read weight "12,5kg", retry'], ["01:13", 'cannot read weight "12,5kg", retry'], ["...", "..."]],
            clue: T("Program itu terus mencoba satu pesan rusak yang sama dan tidak pernah maju.", "The program keeps trying the same broken message and never moves on."), key: true },
          { id: "queue", icon: "📬", mins: 10, label: T("Lihat berapa pesan yang sedang menunggu", "Look at how many messages are waiting"),
            text: T("1,9 juta pesan menunggu, dan jumlahnya bertambah setiap menit.", "1.9 million messages are waiting, and there are more every minute."),
            clue: T("1,9 juta pesan sedang menunggu. Tidak ada yang hilang.", "1.9 million messages are waiting. Nothing is lost.") },
          { id: "agus", who: "agus", mood: "calm", mins: 15, label: T("Tanya Pak Agus: dari mana '12,5kg' berasal?", "Ask Agus: where does '12,5kg' come from?"),
            text: T("Gudang baru di Malang mengetik beratnya dengan tangan. Seharusnya angka saja, tetapi tidak ada yang memeriksanya.", "The new warehouse in Malang types the weight by hand. It should be just a number, but nobody checks it."),
            clue: T("Gudang Malang mengetik berat dengan tangan.", "The Malang warehouse types weights by hand.") },
          { id: "drivers", icon: "🌧️", mins: 20, label: T("Bandingkan dengan laporan cuaca dan lalu lintas", "Compare it with the weather and traffic reports"),
            text: T("Hujan deras dan tiga jalan ditutup. Seharusnya banyak yang terlambat.", "Heavy rain and three closed roads. There should be many late parcels."),
            clue: T("Dengan cuaca ini seharusnya banyak paket terlambat.", "With this weather many parcels should be late.") },
          { id: "design", icon: "🎨", mins: 25, label: T("Periksa warna dan pengaturan di dasbor", "Check the colours and settings of the dashboard"),
            text: T("Semua pengaturannya benar. Dasbor dengan jujur menampilkan tabel yang berhenti pukul 01.12.", "All settings are right. The dashboard honestly shows a table that stopped at 01:12.") }
        ],
        interrupt: { at: 575, who: "made", mood: "happy", text: T("Nol keterlambatan! Boleh saya kirim tangkapan layarnya ke pelanggan sekarang?", "Zero delays! Can I send the customer a screenshot right now?"),
          options: [
            { text: T("Jangan dulu. Datanya mungkin berhenti tadi malam; pukul 10.15 saya beri kepastian.", "Please don't yet. The data may have stopped last night; I'll be sure at 10:15."), mins: 3, ok: 2, reply: T("Untung Anda bilang. Saya tunggu.", "Good that you say so. I'll wait.") },
            { text: T("Boleh, itu angka dari dasbor resmi kita, jadi pasti sudah diperiksa.", "Sure, it is the number from our official dashboard, so it has been checked."), mins: 3, ok: 0, reply: T("Pelanggan membalas: 'Aneh, 400 paket kami belum sampai.'", "The customer replies: 'Strange, 400 of our parcels have not arrived.'") }
          ] },
        causes: [
          { ok: 2, text: T("Satu pesan rusak menahan program, jadi sejak 01.12 tidak ada status baru yang masuk", "One broken message blocks the program, so no new status has come in since 01:12"), why: T("Tepat. Ini disebut poison message. Tanpa data baru, tidak ada paket yang bisa 'terlambat'.", "Exactly. This is called a poison message. Without new data, no parcel can be 'late'.") },
          { ok: 0, text: T("Para kurir berangkat lebih pagi karena hujan, jadi semua paket sampai tepat waktu", "The couriers left earlier because of the rain, so all the parcels arrived on time"), why: T("Tidak ada satu pun kejadian baru sejak pukul 01.12, termasuk paket yang tepat waktu.", "There is not a single new event since 01:12, not even for parcels that were on time.") },
          { ok: 0, text: T("Dasbor menyembunyikan paket yang terlambat karena filternya salah dipasang", "The dashboard hides the late parcels because one of its filters is set wrongly"), why: T("Dasbornya benar. Tabel di belakangnya yang berhenti.", "The dashboard is right. The table behind it has stopped.") }
        ],
        fixes: [
          { ok: 2, text: T("Taruh pesan rusak di tempat terpisah, lanjutkan membaca, dan beri alarm kalau data lebih tua dari 15 menit", "Put the broken message in a separate place, read on, and raise an alarm when data is older than 15 minutes"), result: T("Dalam 20 menit semua pesan terbaca. Minggu depannya Malang mengirim '9kg': satu pesan disisihkan, dan sisanya jalan terus.", "In 20 minutes all messages are read. The next week Malang sends '9kg': one message is put aside, and the rest goes on.") },
          { ok: 1, text: T("Perbaiki pesan yang satu itu dengan tangan, lalu jalankan programnya lagi dari tempat ia berhenti tadi", "Repair that one message by hand, and then start the program again from the place where it stopped"), result: T("Semua data kembali. Dua malam kemudian Malang mengetik '7,2kg', dan Anda dibangunkan pukul tiga pagi.", "All the data is back. Two nights later Malang types '7,2kg', and you are woken up at three in the morning.") },
          { ok: 0, text: T("Lompat ke pesan yang paling baru, supaya dasbornya langsung menampilkan keadaan yang sekarang lagi", "Jump to the newest message, so that the dashboard shows the present situation again straight away"), result: T("Dasbornya hidup, tetapi delapan jam status hilang. Ratusan paket selamanya 'dalam perjalanan'.", "The dashboard is alive, but eight hours of status are gone. Hundreds of parcels are 'on the way' for ever.") }
        ],
        messages: [
          { ok: 2, text: T("Angka nol itu tidak benar: sejak 01.12 tidak ada data baru yang masuk. Tidak ada yang hilang, dan angka yang benar siap pukul 10.20.", "The zero is not real: no new data has come in since 01:12. Nothing is lost, and the right number is ready at 10:20."), reply: T("Lebih baik tahu sekarang daripada di depan pelanggan. Terima kasih.", "Better to know it now than in front of the customer. Thank you.") },
          { ok: 1, text: T("Dasbornya sedang mengalami sedikit keterlambatan. Mohon bersabar, angkanya akan diperbarui sebentar lagi secara otomatis.", "The dashboard has a small delay at the moment. Please be patient, the numbers will be updated automatically in a short while."), reply: T("Sedikit? Jadi angka nol itu benar atau tidak?", "Small? So is the zero right or not?") },
          { ok: 0, text: T("Ada poison message di consumer group, jadi offset-nya tidak maju dan lag-nya sudah mencapai 1,9 juta di semua partisi.", "There is a poison message in the consumer group, so the offset does not move and the lag has reached 1.9 million on all partitions."), reply: T("Racun? Haruskah saya menelepon seseorang?", "Poison? Should I call somebody?") }
        ],
        lesson: T("Angka yang terlalu bagus juga harus diperiksa. Tampilkan selalu kapan data terakhir masuk, tepat di samping angkanya.", "A number that is too good needs a check too. Always show when the last data came in, right next to the number.")
      }
    ],

    cloudpulse: [
      {
        id: "d1", start: 510, end: 600, mod: "mod-1-5",
        when: T("Minggu 1", "Week 1"),
        title: T("Gula darah yang mustahil", "The impossible blood sugar"),
        goal: T("Pukul 10.00 para dokter memakai laporan mingguan. Angka yang salah di sini bisa merugikan pasien.", "At 10:00 the doctors use the weekly report. A wrong number here can harm patients."),
        opening: [
          { who: "ratna", mood: "worried", text: T("Rata-rata gula darah di Klinik 07 turun dari 110 menjadi sekitar 6. Orang dengan gula darah 6 mg/dL tidak bisa duduk di ruang tunggu!", "The average blood sugar at Clinic 07 fell from 110 to about 6. A person with a blood sugar of 6 mg/dL cannot sit in a waiting room!") },
          { who: "indah", mood: "calm", text: T("Jadi pasiennya baik-baik saja, tetapi angkanya tidak. Cari tahu apa yang diukur, dan dengan apa.", "So the patients are fine, but the numbers are not. Find out what was measured, and with what.") }
        ],
        actions: [
          { id: "clinics", icon: "🔎", mins: 10, label: T("Bandingkan rata-rata per klinik dan per hari", "Compare the average for each clinic and each day"),
            text: T("Hanya satu klinik yang aneh, dan baru sejak Jumat.", "Only one clinic is strange, and only since Friday."),
            table: [["clinic", "Thu", "Fri", "Sat"], ["06", "108", "111", "109"], ["07", "110", "6.1", "6.0"], ["08", "112", "110", "113"]],
            clue: T("Hanya Klinik 07, dan baru sejak Jumat.", "Only Clinic 07, and only since Friday.") },
          { id: "raw", icon: "📦", mins: 15, label: T("Buka data mentah Klinik 07, semua kolomnya", "Open the raw data of Clinic 07, with all columns"),
            text: T("Di data mentah ada kolom yang tidak pernah kita pakai.", "The raw data has a column that we never use."),
            table: [["day", "value", "unit"], ["Thu", "112", "mg/dL"], ["Fri", "6.2", "mmol/L"], ["Sat", "5.9", "mmol/L"]],
            clue: T("Kolom 'unit' berubah dari mg/dL menjadi mmol/L, dan pipeline mengabaikannya.", "The column 'unit' changed from mg/dL to mmol/L, and the pipeline ignores it."), key: true },
          { id: "dimas", who: "dimas", mood: "calm", mins: 10, label: T("Tanya Mas Dimas: ada yang baru di Klinik 07?", "Ask Dimas: is there anything new at Clinic 07?"),
            text: T("Ya, hari Jumat mereka mendapat alat ukur baru, buatan Eropa.", "Yes, on Friday they got a new measuring device, made in Europe."),
            clue: T("Klinik 07 memakai alat ukur baru sejak Jumat.", "Clinic 07 has had a new device since Friday."), key: true },
          { id: "ratio", icon: "🧮", mins: 10, label: T("Bagi angka lama dengan angka baru", "Divide the old number by the new number"),
            text: T("110 dibagi 6,1 kira-kira 18. Dokter tahu angka itu: 1 mmol/L gula darah sama dengan sekitar 18 mg/dL.", "110 divided by 6.1 is about 18. Doctors know that number: 1 mmol/L of blood sugar is about 18 mg/dL."),
            clue: T("Angka lama kira-kira 18 kali angka baru.", "The old number is about 18 times the new one.") },
          { id: "patients", icon: "☎️", mins: 30, label: T("Minta klinik menelepon semua pasien dengan angka rendah", "Let the clinic call all patients with a low value"),
            text: T("Tiga puluh menit dan 60 orang ketakutan. Semuanya merasa sehat.", "Thirty minutes and 60 frightened people. All of them feel fine.") },
          { id: "avg", icon: "📉", mins: 20, label: T("Hitung median, bukan rata-rata", "Calculate the median, not the average"),
            text: T("Mediannya juga 6. Hampir setiap nilai di klinik itu rendah, bukan hanya beberapa.", "The median is 6 too. Almost every value at that clinic is low, not just a few.") }
        ],
        interrupt: { at: 545, who: "arif", mood: "worried", text: T("Dokter jaga bertanya: apakah kami bisa memakai laporan pagi ini atau tidak?", "The doctor on duty asks: can we use this morning's report or not?"),
          options: [
            { text: T("Klinik 07 jangan dipakai dulu. Laporan 399 klinik lainnya aman.", "Not for Clinic 07 for now. The report is safe for the other 399 clinics."), mins: 3, ok: 2, reply: T("Jelas dan bisa langsung dikerjakan. Terima kasih.", "Clear, and I can act on it. Thank you.") },
            { text: T("Pakai saja, dokter pasti melihat sendiri kalau ada angka yang aneh.", "Just use it, a doctor will surely notice when a number looks strange."), mins: 3, ok: 0, reply: T("Seorang dokter baru hampir memberikan suntikan gula kepada pasien yang sehat.", "A new doctor almost gave a healthy patient a sugar injection.") }
          ] },
        causes: [
          { ok: 2, text: T("Alat baru mengirim satuan yang lain, dan pipeline mengabaikan satuannya", "The new device sends another unit, and the pipeline ignores the unit"), why: T("Tepat. Angka tanpa satuan tidak berarti apa-apa.", "Exactly. A number without its unit means nothing.") },
          { ok: 0, text: T("Alat baru itu rusak dan mengukur nilai yang terlalu rendah sejak Jumat", "The new device is broken and has measured values too low since Friday"), why: T("Nilainya tepat 18 kali lebih kecil. Alat yang rusak tidak salah serapi itu.", "The values are exactly 18 times smaller. A broken device is not wrong in such a tidy way.") },
          { ok: 0, text: T("Koma desimalnya hilang saat data dari klinik itu dipindahkan ke tabel", "The decimal point got lost when the clinic's data was moved into the table"), why: T("Kalau begitu bedanya 10 atau 100 kali, bukan 18 kali.", "Then the difference would be 10 or 100 times, not 18 times.") }
        ],
        fixes: [
          { ok: 2, text: T("Baca kolom satuan, ubah semuanya ke mg/dL, tolak satuan yang tidak dikenal, dan hitung ulang sejak Jumat", "Read the unit column, convert everything to mg/dL, refuse unknown units, and calculate again since Friday"), result: T("Laporannya benar sebelum pukul sepuluh. Bulan depannya 20 klinik lain mendapat alat baru, dan tidak ada masalah sama sekali.", "The report is right before ten. A month later 20 other clinics get the new device, and there is no problem at all.") },
          { ok: 1, text: T("Kalikan semua nilai gula darah dari Klinik 07 dengan 18, mulai hari Jumat yang lalu dan seterusnya", "Multiply all the blood sugar values of Clinic 07 by 18, starting from last Friday and from then on"), result: T("Hari ini benar. Minggu depannya mereka memakai alat lama lagi untuk sehari, dan laporannya menunjukkan gula darah 1.980.", "Right for today. The next week they use the old device again for a day, and the report shows a blood sugar of 1,980.") },
          { ok: 0, text: T("Buang semua nilai di bawah 20 dari laporan, karena nilai serendah itu pasti kesalahan pengukuran", "Remove all values below 20 from the report, because values that low must be measuring mistakes"), result: T("Klinik 07 menghilang dari laporan. Dua pasien yang benar-benar sakit tidak terlihat oleh siapa pun.", "Clinic 07 disappears from the report. Nobody sees the two patients who really are ill.") }
        ],
        messages: [
          { ok: 2, text: T("Pasiennya aman. Klinik 07 punya alat baru yang memakai satuan mmol/L. Jangan pakai angkanya sebelum pukul 09.55; setelah itu semuanya dalam mg/dL.", "The patients are safe. Clinic 07 has a new device that uses mmol/L. Don't use its numbers before 09:55; after that all are in mg/dL."), reply: T("Terima kasih. Saya sampaikan ke semua dokter sekarang.", "Thank you. I'm telling all the doctors now.") },
          { ok: 1, text: T("Kami menemukan perbedaan satuan di salah satu klinik. Itu masalah yang sudah dikenal, dan kami sedang memperbaikinya sekarang.", "We found a difference in units at one of the clinics. That is a well-known kind of problem, and we are repairing it at the moment."), reply: T("Klinik yang mana? Dan apa yang harus dilakukan dokter sampai selesai?", "Which clinic? And what should the doctors do until then?") },
          { ok: 0, text: T("Laporannya baik-baik saja, hanya terlihat agak aneh. Para dokter bisa menghitungnya sendiri kalau mereka kalikan dengan 18.", "The report is fine, it only looks a little strange. The doctors can work it out themselves if they multiply it by 18."), reply: T("Anda ingin dokter jaga menghitung di kepala, di tengah keadaan darurat?", "You want a doctor on duty to calculate in their head, in an emergency?") }
        ],
        lesson: T("Simpan satuan di samping setiap angka, dan tolak satuan yang tidak Anda kenal. Jangan pernah menebaknya.", "Keep the unit next to every number, and refuse a unit you do not know. Never guess it.")
      },
      {
        id: "d2", start: 960, end: 1050, mod: "mod-2-5",
        when: T("Bulan 3", "Month 3"),
        title: T("Nomor telepon di tempat yang salah", "Phone numbers in the wrong place"),
        goal: T("Pukul 17.30 dr. Arif harus melapor kepada bagian hukum. Apa yang bocor, kepada siapa, dan apakah sudah berhenti?", "At 17:30 dr. Arif must report to the legal department. What leaked, to whom, and has it stopped?"),
        opening: [
          { who: "ratna", mood: "worried", text: T("Seorang peneliti dari universitas mengirimi saya ini. Di data penelitian yang seharusnya anonim ada nama dan nomor telepon pasien!", "A researcher from the university sent me this. The research data should be anonymous, and there are names and phone numbers of patients in it!") },
          { who: "indah", mood: "worried", text: T("Ini serius. Pikirkan urutannya: apa yang paling dulu?", "This is serious. Think about the order: what comes first?") }
        ],
        actions: [
          { id: "stop", icon: "🔒", mins: 5, label: T("Tutup akses ke data penelitian itu sekarang juga", "Close the access to that research data right now"), hold: true,
            text: T("Akses ditutup. Mulai sekarang tidak ada orang lain yang bisa membuka filenya.", "The access is closed. From now on nobody else can open the file."),
            clue: T("Akses sudah ditutup.", "The access is closed."), key: true },
          { id: "cols", icon: "🔎", mins: 10, label: T("Bandingkan kolom minggu lalu dengan kolom hari ini", "Compare last week's columns with today's columns"),
            text: T("Ada satu kolom baru.", "There is one new column."),
            table: [["last week", "today"], ["patient_code", "patient_code"], ["age_group", "age_group"], ["result", "result"], ["-", "notes"]],
            clue: T("Sejak hari ini ada kolom 'notes', dan perawat menulis nama serta nomor telepon di sana.", "Since today there is a column 'notes', and nurses write names and phone numbers there."), key: true },
          { id: "sql", icon: "📄", mins: 10, label: T("Baca SQL yang membuat data penelitian", "Read the SQL that makes the research data"),
            text: T("SELECT * FROM visits. Bintang itu berarti: semua kolom, juga kolom yang baru dibuat besok.", "SELECT * FROM visits. The star means: all columns, also the ones that somebody adds tomorrow."),
            clue: T("Programnya memakai SELECT *, jadi setiap kolom baru ikut otomatis.", "The program uses SELECT *, so every new column comes along by itself."), key: true },
          { id: "who", icon: "👁️", mins: 15, label: T("Periksa siapa saja yang membuka file itu hari ini", "Check who opened the file today"),
            text: T("Log akses menunjukkan dua orang.", "The access log shows two people."),
            table: [["time", "who"], ["14:05", "researcher A"], ["15:20", "researcher B"]],
            clue: T("Dua peneliti membuka file itu. Tidak ada orang lain.", "Two researchers opened the file. Nobody else did.") },
          { id: "kevin", who: "kevin", mood: "calm", mins: 15, label: T("Tanya Mas Kevin: sejak kapan ada kolom 'notes'?", "Ask Kevin: since when is there a column 'notes'?"),
            text: T("Sejak rilis tadi malam. Para perawat sudah lama memintanya. Kami tidak tahu ada yang menyalin seluruh tabelnya.", "Since last night's release. The nurses had asked for it for a long time. We did not know that somebody copies the whole table."),
            clue: T("Kolom 'notes' datang bersama rilis tadi malam.", "The column 'notes' came with last night's release.") },
          { id: "nurse", icon: "☎️", mins: 25, label: T("Telepon para perawat dan tanya kenapa mereka menulis nama", "Call the nurses and ask why they write names"),
            text: T("'Karena kami harus menelepon pasiennya kembali.' Itu masuk akal. Bukan mereka masalahnya.", "'Because we must call the patient back.' That makes sense. They are not the problem.") }
        ],
        interrupt: { at: 990, who: "dimas", mood: "worried", text: T("Bagaimana kalau kita hapus filenya diam-diam? Hanya dua orang yang melihatnya.", "What if we just delete the file quietly? Only a few people have seen it."),
          options: [
            { text: T("Tidak. Ini data pasien, jadi kita melaporkannya, dan kita simpan buktinya.", "No. This is patient data, so we report it, and we keep the evidence."), mins: 3, ok: 2, reply: T("Anda benar. Maaf, saya panik.", "You're right. Sorry, I panicked.") },
            { text: T("Baik, hapus saja, sebelum masalah ini menjadi lebih besar lagi.", "All right, delete it, before this problem gets any bigger than it is."), mins: 3, ok: 0, reply: T("Peneliti itu sudah punya salinannya. Sekarang kebocoran ini juga menjadi sebuah penyembunyian.", "The researcher has a copy already. Now the leak is a cover-up too.") }
          ] },
        causes: [
          { ok: 2, text: T("Program menyalin semua kolom, jadi kolom catatan yang baru ikut terkirim", "The program copies all columns, so the new notes column was sent along"), why: T("Tepat. SELECT * ke luar perusahaan adalah pintu terbuka untuk kolom yang belum ada hari ini.", "Exactly. A SELECT * that leaves the company is an open door for columns that do not exist yet.") },
          { ok: 0, text: T("Seorang peneliti menebak kata sandi dan masuk ke database pasien kita", "A researcher guessed a password and got into our database of patients"), why: T("Mereka membuka file yang memang kita berikan kepada mereka.", "They opened the file that we gave them ourselves.") },
          { ok: 0, text: T("Para perawat mengirim data pasien langsung ke universitas itu lewat email", "The nurses sent the patient data directly to the university in an email"), why: T("Mereka menulis catatan di sistem kita, seperti seharusnya. Program kitalah yang meneruskannya.", "They wrote notes in our system, as they should. It was our program that passed them on.") }
        ],
        fixes: [
          { ok: 2, text: T("Sebutkan kolom yang boleh keluar satu per satu, dan hentikan ekspor kalau ada kolom yang tidak dikenal", "List the columns that may leave one by one, and stop the export when there is an unknown column"), result: T("Tiga bulan kemudian ada kolom baru 'address'. Ekspornya berhenti, Anda mendapat pesan, dan tidak ada yang bocor.", "Three months later there is a new column 'address'. The export stops, you get a message, and nothing leaks.") },
          { ok: 1, text: T("Hapus kolom notes dari ekspor, dan minta semua tim memberi tahu Anda sebelum membuat kolom yang baru", "Remove the notes column from the export, and ask all teams to tell you before they make a new column"), result: T("Kebocoran ini berhenti. Tetapi dua bulan kemudian ada orang baru yang tidak tahu janji itu, dan membuat kolom baru.", "This leak has stopped. But two months later a new colleague does not know about the promise, and adds a column.") },
          { ok: 0, text: T("Cari semua nama dan nomor telepon di dalam teks catatan dan ganti dengan bintang sebelum dikirimkan", "Search for all names and phone numbers inside the notes and replace them with stars before sending"), result: T("Programnya menemukan '0812-3456-7890', tetapi tidak menemukan 'anaknya Bu Tini, rumah biru di samping masjid'.", "The program finds '0812-3456-7890', but it does not find 'the son of Tini, the blue house next to the mosque'.") }
        ],
        messages: [
          { ok: 2, text: T("Mulai tadi malam nama dan telepon ada di data penelitian. Akses sudah ditutup. Dua peneliti membukanya; keduanya diminta menghapus salinannya.", "Since last night names and phone numbers were in the research data. The access is closed. Two researchers opened it; both are asked to delete their copy."), reply: T("Itu semua yang dibutuhkan bagian hukum. Jujur dan lengkap, terima kasih.", "That is all the legal department needs. Honest and complete, thank you.") },
          { ok: 1, text: T("Ada insiden privasi di data penelitian. Kami sudah mengambil tindakan dan akan mengirimkan laporan lengkapnya kepada Anda minggu depan.", "There was a privacy incident in the research data. We have taken measures and are going to send you the complete report some time next week."), reply: T("Minggu depan? Untuk kebocoran data ada tenggat hukum yang dihitung dalam jam.", "Next week? For a data leak there are legal deadlines that count in hours.") },
          { ok: 0, text: T("Universitas itu menerima sedikit data tambahan karena kesalahan teknis, tetapi kami yakin mereka tidak akan menyalahgunakannya.", "The university received a little extra data because of a technical mistake, but we are confident that they are not going to misuse it."), reply: T("'Sedikit data tambahan'? Itu nama dan nomor telepon pasien!", "'A little extra data'? Those are names and phone numbers of patients!") }
        ],
        lesson: T("Pertama hentikan kebocorannya, lalu cari penyebabnya, lalu laporkan dengan jujur. Dan jangan pernah mengirim SELECT * ke luar.", "First stop the leak, then find the cause, then report it honestly. And never send a SELECT * outside.")
      }
    ]
  };
  root.JOB_DAY_DATA = { DAYS };
})(typeof window !== "undefined" ? window : globalThis);
