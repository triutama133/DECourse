// The moving animations inside the lessons.
//
// A scene has two modes (the good way and the bad way). Each mode is a list of steps, and each step is a list of
// "beats". A beat describes the WHOLE picture: which things are on the stage and where. The player compares it with
// the picture before: a thing with the same key moves to its new place, a new key fades in, a missing key fades out.
// So a scene only says where things are, and the movement comes by itself, forwards, backwards and after a jump.
// The objects (robot, database, bucket...) are Blender pictures: art/blender/props.py.
(function (root) {
  "use strict";
  const W = 760, H = 300;
  const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const PROPS = ["robot", "robot-down", "db", "server", "bucket", "signpost", "tollgate", "warehouse", "warehouse-asleep", "laptop"];

  // ---------- one picture ----------
  function stage(draw) {
    const m = new Map();
    const put = (k, o) => { if (m.has(k)) throw new Error("the same key twice: " + k); m.set(k, o); };
    draw({
      // a box with centred text (a string, or a list of lines). tone: plain blue good bad hot dim ghost
      card: (k, x, y, w, h, text, tone = "plain", o = {}) => put(k, { type: "card", x, y, w, h, lines: [].concat(text), tone, z: o.z || 0, r: o.r ?? 7, from: o.from }),
      // a small thing that travels: always in front of the boxes
      chip: (k, x, y, w, text, tone = "blue", o = {}) => put(k, { type: "card", x, y, w, h: o.h || 26, lines: [text], tone, z: 1, r: 13, from: o.from }),
      img: (k, name, x, y, size) => put(k, { type: "img", name, x, y, w: size, h: size, z: 0 }),
      tx: (k, x, y, text, cls = "", anchor = "start") => put(k, { type: "tx", x, y, lines: [text], cls, anchor, z: 1 }),
      line: (k, x, y, len, cls = "") => put(k, { type: "line", x, y, len, cls, z: 1 }), // a vertical line
      res: (text, tone = "plain") => put("res", { type: "card", x: 20, y: 262, w: 720, h: 32, lines: [text], tone, z: 0, r: 7 })
    });
    return m;
  }
  const at = (e) => `transform:translate(${e.x}px,${e.y}px)`;
  const tspans = (e) => e.lines.map((t, i) => `<tspan x="0" y="${(i - (e.lines.length - 1) / 2) * 16 + 4.5}">${esc(t)}</tspan>`).join("");
  function inner(e) {
    if (e.type === "card") return `<rect rx="${e.r}" style="width:${e.w}px;height:${e.h}px" width="${e.w}" height="${e.h}"/><text class="ls-in" text-anchor="middle" style="transform:translate(${e.w / 2}px,${e.h / 2}px)">${tspans(e)}</text>`;
    if (e.type === "img") return `<image href="img/props/${e.name}.webp" width="${e.w}" height="${e.h}"/>`;
    if (e.type === "line") return `<line x1="0" y1="0" x2="0" y2="${e.len}"/>`;
    return `<text text-anchor="${e.anchor}">${esc(e.lines[0])}</text>`;
  }
  const cls = (e) => `ls-el ls-${e.type} ${e.type === "card" ? "t-" + e.tone : e.cls || ""}`;
  const el = (k, e) => `<g data-k="${esc(k)}" class="${cls(e)}" style="${at(e)}">${inner(e)}</g>`;
  function svg(map, label) {
    const layer = (z) => `<g class="ls-layer">${[...map].filter(([, e]) => e.z === z).map(([k, e]) => el(k, e)).join("")}</g>`;
    return `<svg class="ls-stage" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}" xmlns="http://www.w3.org/2000/svg">${layer(0)}${layer(1)}</svg>`;
  }

  // ---------- from one picture to the next ----------
  function patch(node, map) {
    const old = new Map();
    node.querySelectorAll("[data-k]").forEach((g) => { if (!g.classList.contains("ls-out")) old.set(g.dataset.k, g); });
    for (const [k, g] of old) {
      const e = map.get(k);
      if (e && g.classList.contains("ls-" + e.type)) continue;
      old.delete(k);
      g.classList.add("ls-out");
      setTimeout(() => g.remove(), 450);
    }
    for (const [k, e] of map) {
      const g = old.get(k);
      if (!g) {
        const t = document.createElementNS("http://www.w3.org/2000/svg", "g");
        t.innerHTML = el(k, e.from ? { ...e, x: e.from[0], y: e.from[1] } : e);
        const n = t.firstChild;
        n.classList.add("ls-new");
        node.querySelectorAll(".ls-layer")[e.z].appendChild(n);
        n.getBoundingClientRect(); // the browser must see the first place before the second one
        n.classList.remove("ls-new");
        n.style.transform = `translate(${e.x}px,${e.y}px)`;
        continue;
      }
      g.setAttribute("class", cls(e));
      g.style.transform = `translate(${e.x}px,${e.y}px)`;
      if (e.type === "card") {
        const [r, t] = g.children;
        r.style.width = e.w + "px";
        r.style.height = e.h + "px";
        t.style.transform = `translate(${e.w / 2}px,${e.h / 2}px)`;
        const s = tspans(e);
        if (t.dataset.s !== s) { t.innerHTML = s; t.dataset.s = s; }
      } else if (e.type === "img") g.firstChild.setAttribute("href", `img/props/${e.name}.webp`);
      else if (e.type === "tx") g.firstChild.textContent = e.lines[0];
    }
  }

  // ---------- the stories ----------
  const ok = (id, en) => ({ id: "✅ " + id, en: "✅ " + en });
  const no = (id, en) => ({ id: "🚨 " + id, en: "🚨 " + en });
  const place = (...a) => a.map(([modId, lessonIdx]) => ({ modId, lessonIdx }));
  const seq = (n, f) => Array.from({ length: n }, (_, i) => f(i));

  const SCENES = [
    {
      id: "anim-row-vs-column",
      placements: place(["mod-0-2", 0], ["mod-1-5", 5], ["mod-2-1", 0]),
      title: { id: "Lihat bergerak: tabel disimpan per baris atau per kolom", en: "See it move: a table stored by row or by column" },
      modes: [{ id: "columnar", label: ok("Per kolom (Parquet)", "By column (Parquet)") }, { id: "row", label: no("Per baris (CSV)", "By row (CSV)") }],
      build(l, mode) {
        const col = mode === "columnar", k = l("rb", "k");
        const T = [["101", "Ayu", "JKT", "150" + k], ["102", "Budi", "BDG", "120" + k], ["103", "Citra", "SBY", "150" + k]];
        const slot = (r, c) => (col ? c * 3 + r : r * 4 + c), sx = (i) => 22 + i * 60;
        const draw = (o) => (S) => {
          S.tx("h1", 20, 20, l("Tabel yang Anda lihat", "The table that you see"), "b");
          ["id", "user", "city", "amount"].forEach((h, c) => S.tx("hd" + c, 49 + c * 64, 40, h, "m", "middle"));
          S.card("q", 310, 28, 430, 32, "SELECT SUM(amount) FROM orders", "plain");
          S.card("n", 310, 70, 210, 60, [l("nilai yang dibaca", "values read"), l(`${o.read || 0} dari 12`, `${o.read || 0} of 12`)], o.read === 12 ? "bad" : o.read === 3 ? "good" : "plain");
          S.card("sum", 530, 70, 210, 60, ["SUM(amount)", o.sum ? l("420.000", "420,000") : "?"], o.sum ? "good" : "plain");
          S.tx("h2", 20, 172, l("Disk: semua nilai berbaris di satu garis", "The disk: all values stand in one line"), "b");
          seq(12, (i) => S.card("s" + i, sx(i), 182, 56, 34, "", "ghost"));
          T.forEach((row, r) => row.forEach((v, c) => {
            const i = slot(r, c), seen = o.seen && o.seen(i);
            S.card(`v${r}${c}`, o.disk ? sx(i) : 20 + c * 64, o.disk ? 184 : 48 + r * 32, o.disk ? 56 : 58, o.disk ? 30 : 28, v, seen ? (c === 3 ? "good" : "hot") : c === 3 ? "blue" : "plain", { z: 1 });
          }));
          if (o.head != null) S.tx("head", sx(o.head) + 28, 240, "▲", "head", "middle");
          if (o.sum) seq(3, (r) => S.chip("c" + r, 548 + r * 60, 134, 54, T[r][3], "good", { from: [sx(slot(r, 3)), 184] }));
          if (o.res) S.res(...o.res);
        };
        const order = col ? [9, 10, 11] : seq(12, (i) => i);
        return [
          { t: l("Sebuah pertanyaan datang", "A question arrives"), d: l("Bos bertanya: berapa total penjualan? Tabelnya punya 4 kolom, tetapi jawabannya hanya butuh satu: amount (biru).", "The boss asks: how much did we sell in total? The table has 4 columns, but the answer needs only one: amount (blue)."), beats: [draw({})] },
          { t: l("Tabel ditulis ke disk", "The table is written to the disk"), d: col ? l("Parquet menulis kolom demi kolom. Semua amount berdiri bersebelahan di ujung.", "Parquet writes column after column. All the amounts stand next to each other at the end.") : l("CSV menulis baris demi baris. Amount terpencar di antara nilai lain.", "A CSV file writes row after row. The amounts are spread between the other values."), beats: [draw({}), draw({ disk: 1 })] },
          { t: l("Komputer membaca", "The computer reads"), d: col ? l("Komputer langsung melompat ke kolom amount. Kolom lain tidak disentuh.", "The computer jumps straight to the amount column. It does not touch the other columns.") : l("Komputer harus melewati setiap nilai, juga nama dan kota yang tidak ditanyakan siapa pun.", "The computer must pass every value, also the names and cities that nobody asked for."), ms: col ? 520 : 260, beats: order.map((i, j) => draw({ disk: 1, head: i, read: j + 1, seen: (x) => order.indexOf(x) >= 0 && order.indexOf(x) <= j })) },
          { t: l("Jawaban sama, kerja berbeda", "Same answer, different work"), d: l("Kedua cara memberi 420.000. Di tabel dengan jutaan baris dan 50 kolom, bedanya menjadi detik atau menit, dan uang.", "Both ways give 420,000. In a table with millions of rows and 50 columns, the difference is seconds or minutes, and money."), beats: [draw({ disk: 1, read: order.length, seen: (x) => order.includes(x), sum: 1, res: col ? [l("✓ 3 dari 12 nilai dibaca: seperempat pekerjaan", "✓ 3 of 12 values read: a quarter of the work"), "good"] : [l("✗ 12 dari 12 nilai dibaca, 9 di antaranya sia-sia", "✗ 12 of 12 values read, and 9 of them were useless"), "bad"] })] }
        ];
      }
    },

    {
      id: "anim-btree-vs-scan",
      placements: place(["mod-1-3", 5], ["mod-1-3", 6]),
      title: { id: "Lihat bergerak: mencari satu pesanan dengan indeks", en: "See it move: find one order with an index" },
      modes: [{ id: "seek", label: ok("WHERE id = 740000", "WHERE id = 740000") }, { id: "scan", label: no("WHERE ABS(id) = 740000", "WHERE ABS(id) = 740000") }],
      build(l, mode) {
        const seek = mode === "seek", k = l("rb", "k"), n = (a, b) => l(a, b);
        const leaves = [`1–200${k}`, `200–350${k}`, `350–500${k}`, `500–600${k}`, `600–850${k}`, `850${k}–1${l("jt", "m")}`];
        const pages = ["1", "2", "3", "…", n("7.400", "7,400"), "…", n("9.999", "9,999"), n("10.000", "10,000")];
        const px = (i) => 22 + i * 91;
        const spot = { root: [440, 30], branch: [622, 86], leaf: [618, 142], page: [px(4) + 42, 252] };
        const draw = (o) => (S) => {
          const on = (x) => (o.path || []).includes(x), t = (x) => (on(x) ? "good" : seek ? "plain" : "dim");
          S.tx("h1", 20, 24, l("Indeks: daftar isi yang terurut", "The index: a sorted table of contents"), "b");
          S.card("root", 330, 14, 100, 30, "500" + k, t("root"));
          S.card("bl", 150, 70, 120, 30, `200${k} | 350${k}`, on("root") ? "dim" : t("x"));
          S.card("br", 490, 70, 120, 30, `600${k} | 850${k}`, t("branch"));
          leaves.forEach((s, i) => S.card("l" + i, 20 + i * 122, 126, 112, 28, s, i === 4 ? t("leaf") : on("root") && i < 3 ? "dim" : t("x")));
          S.tx("h2", 20, 184, l("Tabel: 1 juta pesanan di 10.000 halaman", "The table: 1 million orders on 10,000 pages"), "b");
          S.tx("cnt", 740, 184, l(`halaman dibaca: ${o.n || 0}`, `pages read: ${o.n || 0}`), o.bad ? "bad" : "b", "end");
          pages.forEach((p, i) => S.card("p" + i, px(i), 194, 84, 34, p, o.upto >= i ? (i === 4 ? "good" : "hot") : on("page") && i === 4 ? "good" : "plain"));
          if (o.at) S.tx("lens", o.at[0], o.at[1], "🔎", "lens", "middle");
          if (o.res) S.res(...o.res);
        };
        const P = ["root", "branch", "leaf", "page"], NUM = ["1", "2", "3", "…", n("7.400", "7,400"), "…", n("9.999", "9,999"), n("10.000", "10,000")];
        const go = (i) => draw({ path: P.slice(0, i + 1), at: spot[P[i]], n: i + 1 });
        const sc = (i) => draw({ upto: i, at: [px(i) + 42, 252], n: NUM[i] });
        const start = { t: l("Cari satu pesanan", "Find one order"), beats: [draw({ at: [300, 34] })] };
        if (seek) return [
          { ...start, d: l("Kolom id berdiri sendiri di WHERE, jadi database boleh memakai indeks. Pencarian mulai dari atas.", "The id column stands alone in the WHERE, so the database can use the index. The search starts at the top.") },
          { t: l("Belok kanan", "Turn right"), d: l("740 ribu lebih besar dari 500 ribu. Seluruh setengah kiri langsung dilewati.", "740 thousand is bigger than 500 thousand. The whole left half is skipped at once."), beats: [go(0), go(1)] },
          { t: l("Turun ke daun", "Down to the leaf"), d: l("740 ribu ada di antara 600 dan 850 ribu. Di daun ini tertulis: pesanan ada di halaman 7.400.", "740 thousand is between 600 and 850 thousand. This leaf says: the order is on page 7,400."), beats: [go(2)] },
          { t: l("Buka satu halaman tabel", "Open one page of the table"), d: l("3 halaman indeks ditambah 1 halaman tabel. Tabel sepuluh kali lebih besar pun hanya menambah paling banyak satu langkah.", "3 pages of the index plus 1 page of the table. Even a table ten times bigger adds at most about one step."), beats: [go(3), draw({ path: P, at: spot.page, n: 4, res: [l("✓ 4 halaman dibaca, bukan 10.000", "✓ 4 pages read, not 10,000"), "good"] })] }
        ];
        return [
          { ...start, d: l("ABS(id) mengubah id sebelum dibandingkan. Indeks hanya mengenal id, bukan ABS(id), jadi indeks tidak dapat dipakai (abu-abu).", "ABS(id) changes the id before it is compared. The index knows id, not ABS(id), so the index cannot be used (grey).") },
          { t: l("Baca dari halaman 1", "Read from page 1"), d: l("Tanpa indeks, database membuka halaman satu demi satu.", "Without the index, the database opens the pages one by one."), ms: 420, beats: [sc(0), sc(1), sc(2)] },
          { t: l("Ketemu, tetapi belum selesai", "Found, but not finished"), d: l("Pesanan ada di halaman 7.400. Database tidak tahu apakah masih ada yang lain, jadi harus terus membaca.", "The order is on page 7,400. The database does not know if there are more, so it must read on."), ms: 520, beats: [sc(3), sc(4)] },
          { t: l("Sampai halaman terakhir", "To the last page"), d: l("Hasilnya benar, tetapi semua halaman dibaca. Perbaikan: jangan bungkus kolom dengan fungsi.", "The result is right, but every page was read. The repair: do not put a function around the column."), ms: 420, beats: [sc(5), sc(6), sc(7), draw({ upto: 7, at: [px(7) + 42, 252], n: NUM[7], bad: 1, res: [l("✗ 10.000 halaman dibaca untuk satu pesanan", "✗ 10,000 pages read for one order"), "bad"] })] }
        ];
      }
    },

    {
      id: "anim-idempotent-retry",
      placements: place(["mod-1-2", 5], ["mod-2-3", 4], ["mod-2-4", 2], ["mod-4-4", 4]),
      title: { id: "Lihat bergerak: pekerjaan mati di tengah jalan, lalu diulang", en: "See it move: a job stops halfway and runs again" },
      modes: [{ id: "idempotent", label: ok("Hapus hari itu, lalu tulis", "Delete the day, then write") }, { id: "naive", label: no("Hanya menambah", "Only add") }],
      build(l, mode) {
        const k = l("rb", "k"), row = (i) => `#${i + 1} · 100${k}`;
        // rows: list of [key, number, tone]; hold: rows that are in the hands of the robot
        const draw = (o) => (S) => {
          S.img("src", "server", 14, 66, 100);
          S.tx("h1", 20, 40, l("Pesanan 19 Oktober", "Orders of 19 October"), "b");
          seq(3, (i) => S.card("o" + i, 118, 74 + i * 34, 104, 28, row(i), "blue"));
          S.img("bot", o.down ? "robot-down" : "robot", 300, 62, 120);
          S.tx("bl", 360, 206, o.down ? l("mati!", "crash!") : l(`proses ke-${o.run || 1}`, `run ${o.run || 1}`), o.down ? "bad" : "m", "middle");
          S.tx("h2", 510, 40, l("Tabel tujuan", "Target table"), "b");
          S.img("db", "db", 640, 66, 110);
          seq(5, (i) => S.card("s" + i, 510, 52 + i * 33, 118, 28, "", "ghost"));
          (o.rows || []).forEach(([key, i, tone], j) => S.card(key, 510, 52 + j * 33, 118, 28, row(i), tone, { z: 1, from: [404, 110] }));
          (o.hold || []).forEach(([key, i], j) => S.card(key, 404, 84 + j * 32, 98, 28, row(i), "blue", { z: 1, from: [118, 74 + i * 34] }));
          if (o.sum) S.card("sum", 510, 222, 230, 30, l(`total: ${o.sum}00.000`, `total: ${o.sum}00,000`), o.tone || "plain");
          if (o.res) S.res(...o.res);
        };
        const s1 = { t: l("Proses pertama mulai", "The first run starts"), d: l("Tiga pesanan, total 300.000, harus pindah ke tabel tujuan. Robot mengambil dua yang pertama.", "Three orders, 300,000 in total, must go to the target table. The robot takes the first two."), beats: [draw({}), draw({ hold: [["a0", 0], ["a1", 1]] })] };
        if (mode === "naive") {
          const a = [["a0", 0, "plain"], ["a1", 1, "plain"]];
          return [s1,
            { t: l("Mati setelah dua baris", "It stops after two rows"), d: l("Dua baris sudah tersimpan di tabel. Lalu jaringan putus dan proses mati.", "Two rows are already saved in the table. Then the network breaks and the job stops."), beats: [draw({ rows: a }), draw({ rows: a, down: 1, sum: 2 })] },
            { t: l("Proses diulang", "The job runs again"), d: l("Penjadwal menjalankannya lagi. Proses tidak melihat isi tabel: ia menambahkan ketiga baris.", "The scheduler starts it again. The job does not look at the table: it adds all three rows."), beats: [draw({ rows: a, run: 2, hold: [["b0", 0], ["b1", 1], ["b2", 2]] }), draw({ rows: [...a, ["b0", 0, "plain"], ["b1", 1, "plain"], ["b2", 2, "plain"]], run: 2 })] },
            { t: l("Hitung hasilnya", "Count the result"), d: l("Pesanan #1 dan #2 ada dua kali. Tidak ada pesan galat, jadi tidak ada yang tahu.", "Orders #1 and #2 are there twice. There is no error message, so nobody knows."), beats: [draw({ rows: [...a, ["b0", 0, "bad"], ["b1", 1, "bad"], ["b2", 2, "plain"]], run: 2, sum: 5, tone: "bad", res: [l("✗ 5 baris dan 500.000. Yang benar: 3 baris dan 300.000", "✗ 5 rows and 500,000. The truth: 3 rows and 300,000"), "bad"] })] }];
        }
        const all = (p, tone) => seq(3, (i) => [p + i, i, tone]);
        return [s1,
          { t: l("Mati setelah dua baris", "It stops after two rows"), d: l("Semua pekerjaan ada di dalam satu transaksi. Proses mati sebelum COMMIT, jadi database membatalkan kedua baris itu.", "All the work is inside one transaction. The job stops before the COMMIT, so the database takes the two rows back."), beats: [draw({ rows: [["a0", 0, "hot"], ["a1", 1, "hot"]] }), draw({ rows: [["a0", 0, "hot"], ["a1", 1, "hot"]], down: 1 }), draw({ down: 1 })] },
          { t: l("Proses diulang", "The job runs again"), d: l("Pertama hapus semua baris 19 Oktober (kali ini kosong), lalu tulis ketiganya, lalu COMMIT.", "First delete all rows of 19 October (there are none this time), then write all three, then COMMIT."), beats: [draw({ run: 2, hold: [["b0", 0], ["b1", 1], ["b2", 2]] }), draw({ run: 2, rows: all("b", "good"), sum: 3, tone: "good" })] },
          { t: l("Ulangi sekali lagi", "Run it one more time"), d: l("Baris lama dihapus, baris yang sama ditulis lagi. Berapa kali pun diulang, hasilnya sama. Itulah arti idempoten.", "The old rows are deleted and the same rows are written again. However often you run it, the result is the same. That is what idempotent means."), beats: [draw({ run: 3, hold: [["c0", 0], ["c1", 1], ["c2", 2]], rows: [] }), draw({ run: 3, rows: all("c", "good"), sum: 3, tone: "good", res: [l("✓ Selalu 3 baris dan 300.000", "✓ Always 3 rows and 300,000"), "good"] })] }];
      }
    },

    {
      id: "anim-scd2-asof",
      placements: place(["mod-1-4", 4]),
      title: { id: "Lihat bergerak: pelanggan naik tingkat, riwayat tetap ada", en: "See it move: a customer moves up, and the history stays" },
      modes: [{ id: "asof", label: ok("Join dengan tanggal", "Join with the dates") }, { id: "fanout", label: no("Join tanpa tanggal", "Join without the dates") }],
      build(l, mode) {
        const x = (d) => 60 + (d - 1) * 34, k = l("rb", "k"), end = 740;
        const draw = (o) => (S) => {
          S.tx("h1", 20, 24, l("dim_customer: pelanggan C1", "dim_customer: customer C1"), "b");
          S.card("v1", x(1), 38, (o.gold ? x(10) : end) - x(1), 46, ["sk 1 · Silver", o.gold ? l("1 Jan sampai 10 Jan", "1 Jan to 10 Jan") : l("1 Jan sampai sekarang", "1 Jan to now")], o.gold ? "plain" : "blue");
          if (o.gold) S.card("v2", x(10), 38, end - x(10), 46, ["sk 2 · Gold", l("10 Jan sampai sekarang", "10 Jan to now")], "hot", { from: [x(20), 38] });
          [1, 5, 10, 15, 20].forEach((d) => S.tx("d" + d, x(d), 106, d + " Jan", "m", "middle"));
          if (o.orders) {
            S.tx("h2", 20, 132, l("Pesanan", "Orders"), "b");
            S.chip("A", x(5) - 55, 140, 110, `A · 100${k}`, "blue", { from: [x(5) - 55, 230] });
            S.chip("B", x(15) - 55, 140, 110, `B · 100${k}`, "blue", { from: [x(15) - 55, 230] });
          }
          (o.out || []).forEach(([key, t, tone, cx, y, f]) => S.card(key, cx - 90, y, 180, 26, t, tone, { z: 1, from: [f - 90, 140] }));
          if (o.res) S.res(...o.res);
        };
        const a = (t) => `A · ${t} · 100${k}`, b = (t) => `B · ${t} · 100${k}`;
        const good = [["r1", a("Silver"), "good", x(5), 186, x(5)], ["r2", b("Gold"), "good", x(15), 186, x(15)]];
        const bad = [["r1", a("Silver"), "plain", x(5) - 10, 184, x(5)], ["r3", a("Gold"), "bad", x(5) - 10, 218, x(5)], ["r2", b("Gold"), "plain", x(15), 184, x(15)], ["r4", b("Silver"), "bad", x(15), 218, x(15)]];
        return [
          { t: l("Januari: C1 tingkat Silver", "January: C1 is Silver"), d: l("Satu baris untuk satu versi. Baris ini berlaku mulai 1 Januari dan belum ada akhirnya.", "One row for one version. This row is valid from 1 January and has no end yet."), beats: [draw({})] },
          { t: l("10 Januari: naik ke Gold", "10 January: up to Gold"), d: l("Baris lama tidak ditimpa. Ia ditutup pada 10 Januari, dan baris baru dibuka di hari yang sama.", "The old row is not overwritten. It is closed on 10 January, and a new row opens on the same day."), beats: [draw({}), draw({ gold: 1 })] },
          { t: l("Dua pesanan", "Two orders"), d: l("Pesanan A terjadi 5 Januari (masih Silver). Pesanan B terjadi 15 Januari (sudah Gold).", "Order A was on 5 January (still Silver). Order B was on 15 January (already Gold)."), beats: [draw({ gold: 1, orders: 1 })] },
          mode === "asof"
            ? { t: l("Join mencari versi yang tepat", "The join finds the right version"), d: l("Tanggal pesanan harus berada di antara awal dan akhir versi. Setiap pesanan mendapat tepat satu versi.", "The date of the order must be between the start and the end of the version. Every order gets exactly one version."), beats: [draw({ gold: 1, orders: 1, out: good.slice(0, 1) }), draw({ gold: 1, orders: 1, out: good }), draw({ gold: 1, orders: 1, out: good, res: [l("✓ 2 pesanan, total 200.000", "✓ 2 orders, 200,000 in total"), "good"] })] }
            : { t: l("Join mengambil semua versi", "The join takes every version"), d: l("Hanya customer_id yang dicocokkan. Kedua versi punya customer_id yang sama, jadi setiap pesanan muncul dua kali.", "Only the customer_id is compared. Both versions have the same customer_id, so every order appears twice."), beats: [draw({ gold: 1, orders: 1, out: [bad[0], bad[2]] }), draw({ gold: 1, orders: 1, out: bad }), draw({ gold: 1, orders: 1, out: bad, res: [l("✗ 4 baris, total 400.000: dua kali lipat dari yang benar", "✗ 4 rows, 400,000 in total: two times the truth"), "bad"] })] }
        ];
      }
    },

    {
      id: "anim-api-checkpoint",
      placements: place(["mod-1-6", 3], ["mod-4-2", 3]),
      title: { id: "Lihat bergerak: mengambil data per halaman dengan penanda", en: "See it move: fetch data page by page with a bookmark" },
      modes: [{ id: "safe", label: ok("Simpan data, lalu penanda", "Save data, then bookmark") }, { id: "unsafe", label: no("Simpan penanda dulu", "Save the bookmark first") }],
      build(l, mode) {
        const safe = mode === "safe", R = { 1: "101–105", 2: "106–110", 3: "111–115" };
        const draw = (o) => (S) => {
          S.img("api", "server", 20, 56, 120);
          S.tx("h1", 80, 196, l("API toko", "Shop API"), "b", "middle");
          if (o.say) S.card("say", 140, 20, 150, 32, o.say[0], o.say[1]);
          S.img("bot", o.down ? "robot-down" : "robot", 280, 66, 120);
          S.tx("bl", 340, 208, o.down ? l("mati!", "crash!") : o.ask || "", o.down ? "bad" : "m", "middle");
          S.tx("h2", 480, 34, l("File hasil", "Result file"), "b");
          seq(3, (i) => S.card("s" + i, 480, 46 + i * 42, 130, 34, "", "ghost"));
          (o.file || []).forEach((p, i) => (p === "gap" ? S.card("gap", 480, 46 + i * 42, 130, 34, l("106–110 hilang", "106–110 lost"), "bad", { z: 1 }) : S.card("p" + p, 480, 46 + i * 42, 130, 34, R[p], p === o.fresh ? "good" : "blue", { z: 1, from: [90, 100] })));
          if (o.hand) S.card(o.again ? "again" : "p" + o.hand, 150, 120, 124, 30, R[o.hand], "blue", { z: 1, from: [40, 100] });
          S.card("mark", 630, 46, 110, 60, ["🔖", o.mark || l("kosong", "empty")], o.mt || (o.mark ? "hot" : "plain"));
          S.tx("h3", 685, 34, l("Penanda", "Bookmark"), "b", "middle");
          if (o.res) S.res(...o.res);
        };
        const s = [
          { t: l("Halaman 1", "Page 1"), d: l("Robot meminta halaman pertama: 5 pesanan. Data disimpan ke file, lalu penanda mencatat c_105: lanjut dari sini.", "The robot asks for the first page: 5 orders. The data goes to the file, and the bookmark says c_105: go on from here."), beats: [draw({}), draw({ hand: 1 }), draw({ file: [1] }), draw({ file: [1], mark: "c_105" })] },
          { t: l("Server bilang: tunggu", "The server says: wait"), d: l("Terlalu banyak permintaan: server menjawab 429 dan meminta jeda 2 detik. Robot menunggu, lalu mencoba lagi dan mendapat halaman 2.", "Too many requests: the server answers 429 and asks for a pause of 2 seconds. The robot waits, tries again and gets page 2."), ms: 1000, beats: [draw({ file: [1], mark: "c_105", say: [l("429 · tunggu 2 detik", "429 · wait 2 seconds"), "bad"] }), draw({ file: [1], mark: "c_105", say: [l("200 · silakan", "200 · go ahead"), "good"], hand: 2 })] }
        ];
        if (safe) s.push(
          { t: l("Data disimpan, lalu mati", "Data saved, then a crash"), d: l("Halaman 2 sudah aman di file. Robot mati sebelum memindahkan penanda, jadi penanda masih c_105.", "Page 2 is safe in the file. The robot stops before it moves the bookmark, so the bookmark is still c_105."), beats: [draw({ file: [1, 2], mark: "c_105" }), draw({ file: [1, 2], mark: "c_105", down: 1 })] },
          { t: l("Mulai lagi dari penanda", "Start again from the bookmark"), d: l("Robot mengambil halaman 2 sekali lagi. Nomor pesanannya sudah ada di file, jadi salinannya dibuang.", "The robot fetches page 2 once more. These order numbers are already in the file, so the copy is thrown away."), beats: [draw({ file: [1, 2], mark: "c_105", ask: l("dari c_105", "from c_105") }), draw({ file: [1, 2], mark: "c_105", hand: 2, again: 1, ask: l("sudah ada", "already there") }), draw({ file: [1, 2], mark: "c_110", mt: "good", res: [l("✓ 10 pesanan, tidak ada yang hilang atau ganda", "✓ 10 orders, nothing lost and nothing double"), "good"] })] });
        else s.push(
          { t: l("Penanda pindah, lalu mati", "The bookmark moves, then a crash"), d: l("Penanda sudah c_110, tetapi halaman 2 masih di tangan robot. Robot mati, dan halaman 2 ikut hilang.", "The bookmark already says c_110, but page 2 is still in the hands of the robot. The robot stops, and page 2 is gone with it."), beats: [draw({ file: [1], mark: "c_110", hand: 2 }), draw({ file: [1], mark: "c_110", hand: 2, down: 1 }), draw({ file: [1], mark: "c_110", down: 1 })] },
          { t: l("Mulai lagi dari penanda", "Start again from the bookmark"), d: l("Robot percaya pada penanda dan melanjutkan ke halaman 3. Tidak ada yang pernah meminta halaman 2 lagi.", "The robot trusts the bookmark and goes on with page 3. Nobody ever asks for page 2 again."), beats: [draw({ file: [1], mark: "c_110", ask: l("dari c_110", "from c_110") }), draw({ file: [1], mark: "c_110", hand: 3 }), draw({ file: [1, "gap", 3], mark: "c_115", mt: "bad", res: [l("✗ 5 pesanan hilang untuk selamanya, tanpa pesan galat", "✗ 5 orders are lost for ever, without an error message"), "bad"] })] });
        return s;
      }
    },

    {
      id: "anim-parquet-zonemap",
      placements: place(["mod-2-1", 1], ["mod-2-6", 1]),
      title: { id: "Lihat bergerak: melewati bagian file yang tidak perlu", en: "See it move: skip the parts of a file you do not need" },
      modes: [{ id: "pruned", label: ok("Terurut tanggal", "Sorted by date") }, { id: "unsorted", label: no("Tidak terurut", "Not sorted") }],
      build(l, mode) {
        const good = mode === "pruned", M = l("Okt", "Oct");
        const rg = good ? [[1, 7], [8, 14], [15, 21], [22, 31]] : seq(4, () => [1, 31]);
        const hit = rg.map(([a, b]) => a <= 19 && 19 <= b), nHit = hit.filter(Boolean).length, gx = (i) => 20 + i * 148;
        const draw = (o) => (S) => {
          S.tx("h1", 20, 24, l("Satu file Parquet, 512 MB", "One Parquet file, 512 MB"), "b");
          S.tx("q", 740, 24, "WHERE order_date = '2026-10-19'", "blue", "end");
          rg.forEach(([a, b], i) => S.card("g" + i, gx(i), 38, 138, 76, [l("bagian ", "part ") + (i + 1), "128 MB", o.judge ? (hit[i] ? l("mungkin ada 19", "19 is possible") : l("tidak mungkin", "not possible")) : ""], !o.judge ? "plain" : hit[i] ? (good ? "good" : "bad") : "dim"));
          S.card("foot", 612, 38, 128, 76, [l("catatan kaki", "footer"), l("beberapa KB", "a few KB")], o.foot ? "hot" : "plain");
          if (o.foot) rg.forEach(([a, b], i) => S.chip("m" + i, gx(i) + 8, 122, 122, `${a}–${b} ${M}`, "hot", { from: [615, 80] }));
          S.img("bot", "robot", 20, 158, 96);
          let j = 0;
          if (o.read) hit.forEach((h, i) => { if (h) S.card("r" + i, 126 + j++ * 104, 186, 96, 40, "128 MB", good ? "good" : "bad", { z: 1, from: [gx(i) + 20, 60] }); });
          S.card("n", 570, 180, 170, 52, [l("data dibaca", "data read"), `${o.read ? nHit * 128 : 0} MB`], o.read ? (good ? "good" : "bad") : "plain");
          if (o.res) S.res(...o.res);
        };
        return [
          { t: l("Cari satu hari", "Look for one day"), d: l("File ini punya 4 bagian (row group). Kita hanya butuh 19 Oktober.", "This file has 4 parts (row groups). We only need 19 October."), beats: [draw({})] },
          { t: l("Baca catatan kaki dulu", "Read the footer first"), d: l("Di ujung file ada catatan kecil: tanggal terkecil dan terbesar dari setiap bagian.", "At the end of the file there is a small note: the smallest and the biggest date of every part."), beats: [draw({}), draw({ foot: 1 })] },
          { t: l("Bagian mana yang mungkin?", "Which parts are possible?"), d: good ? l("19 Oktober hanya mungkin ada di bagian 3. Tiga bagian lain tidak perlu dibuka.", "19 October can only be in part 3. The three other parts can stay closed.") : l("Data tercampur: setiap bagian berisi tanggal 1 sampai 31. Catatan kaki tidak dapat menolong.", "The data is mixed: every part holds dates from 1 to 31. The footer cannot help."), beats: [draw({ foot: 1, judge: 1 })] },
          { t: l("Baca yang perlu saja", "Read only what you need"), d: l("SQL-nya persis sama. Yang berbeda hanya urutan data saat file ditulis.", "The SQL is exactly the same. The only difference is the order of the data when the file was written."), beats: [draw({ foot: 1, judge: 1, read: 1 }), draw({ foot: 1, judge: 1, read: 1, res: good ? [l("✓ 128 dari 512 MB dibaca: 75% lebih sedikit", "✓ 128 of 512 MB read: 75% less"), "good"] : [l("✗ Semua 512 MB dibaca untuk satu hari", "✗ All 512 MB read for one day"), "bad"] })] }
        ];
      }
    },

    {
      id: "anim-iceberg-atomic",
      placements: place(["mod-2-2", 1], ["mod-2-2", 2]),
      title: { id: "Lihat bergerak: mengganti isi tabel saat orang sedang membaca", en: "See it move: change a table while people read it" },
      modes: [{ id: "iceberg", label: ok("Iceberg: pindahkan penunjuk", "Iceberg: move the pointer") }, { id: "hive", label: no("Folder biasa: timpa file", "Plain folder: overwrite files") }],
      build(l, mode) {
        if (mode === "iceberg") {
          const vx = { 1: 230, 2: 500 };
          const draw = (o) => (S) => {
            S.img("sign", "signpost", 20, 30, 130);
            S.tx("h1", 85, 176, l("Katalog", "Catalog"), "b", "middle");
            S.card("v1", vx[1], 56, 220, 60, [l("versi 1", "version 1"), "data_a.parquet"], o.back ? "good" : o.cur === 2 ? "plain" : "blue");
            if (o.v2) S.card("v2", vx[2], 56, 220, 60, [l("versi 2", "version 2"), "data_b.parquet"], o.cur === 2 && !o.back ? "good" : "ghost");
            S.chip("ptr", vx[o.cur || 1] + 45, 18, 130, l("▼ sekarang", "▼ current"), "hot");
            S.img("r1", "laptop", vx[1] + (o.back ? 0 : 10), 130, 90);
            S.tx("r1t", vx[1] + 55, 238, o.done ? l("pembaca 1 selesai", "reader 1 is done") : l("pembaca 1", "reader 1"), "m", "middle");
            if (o.r2) { S.img("r2", "laptop", o.back ? vx[1] + 115 : vx[2] + 120, 130, 90); S.tx("r2t", o.back ? vx[1] + 165 : vx[2] + 170, 238, l("pembaca 2", "reader 2"), "m", "middle"); }
            if (o.bot) { S.img("bot", "robot", vx[2] + 5, 130, 90); S.tx("bt", vx[2] + 50, 238, l("penulis", "writer"), "m", "middle"); }
            if (o.res) S.res(...o.res);
          };
          return [
            { t: l("Seseorang sedang membaca", "Somebody is reading"), d: l("Katalog berkata: versi sekarang adalah versi 1. Pembaca 1 mulai membaca data_a.", "The catalog says: the current version is version 1. Reader 1 starts to read data_a."), beats: [draw({})] },
            { t: l("Penulis bekerja di samping", "The writer works on the side"), d: l("Penulis membuat file baru. File lama tidak disentuh, dan belum ada yang melihat versi 2.", "The writer makes new files. The old file is not touched, and nobody can see version 2 yet."), beats: [draw({ bot: 1 }), draw({ bot: 1, v2: 1 })] },
            { t: l("Penunjuk pindah", "The pointer moves"), d: l("Satu gerakan kecil: katalog kini menunjuk versi 2. Pembaca 1 selesai dengan versi 1, pembaca baru langsung mendapat versi 2.", "One small move: the catalog now points to version 2. Reader 1 finishes with version 1, and a new reader gets version 2 at once."), beats: [draw({ bot: 1, v2: 1, cur: 2 }), draw({ bot: 1, v2: 1, cur: 2, r2: 1, done: 1 })] },
            { t: l("Kembali ke masa lalu", "Back in time"), d: l("data_a masih ada selama versi 1 belum dibersihkan. Pembaca 2 dapat meminta versi lama, atau tim dapat membatalkan perubahan yang salah.", "data_a is still there as long as version 1 is not cleaned up. Reader 2 can ask for the old version, or the team can undo a bad change."), beats: [draw({ v2: 1, cur: 2, r2: 1, done: 1, back: 1, res: [l("✓ Pembaca selalu melihat satu versi yang utuh", "✓ A reader always sees one complete version"), "good"] })] }
          ];
        }
        const draw = (o) => (S) => {
          S.img("b", "bucket", 20, 40, 130);
          S.tx("h1", 85, 186, l("Folder tabel", "Table folder"), "b", "middle");
          seq(3, (i) => S.card("f" + i, 230 + i * 174, 40, 160, 50, [`file_${i + 1}`, i < (o.neu || 0) ? l("BARU", "NEW") : l("lama", "old")], i < (o.neu || 0) ? "hot" : "blue"));
          S.img("r1", "laptop", 270, 130, 96);
          S.tx("r1t", 318, 244, l("pembaca", "reader"), "m", "middle");
          if (o.bot != null) { S.img("bot", o.down ? "robot-down" : "robot", 480 + o.bot * 60, 130, 96); S.tx("bt", 528 + o.bot * 60, 244, l("penulis", "writer"), "m", "middle"); }
          (o.got || []).forEach((t, i) => S.chip("g" + i, 380, 128 + i * 32, 92, t === "n" ? l("baru", "new") : l("lama", "old"), t === "n" ? "hot" : "blue", { from: [260 + i * 174, 55] }));
          if (o.res) S.res(...o.res);
        };
        return [
          { t: l("Seseorang sedang membaca", "Somebody is reading"), d: l("Tabel ini hanya sebuah folder berisi 3 file. Pembaca membuka file satu demi satu.", "This table is only a folder with 3 files. The reader opens the files one by one."), beats: [draw({})] },
          { t: l("Penulis menimpa file", "The writer overwrites files"), d: l("Penulis mengganti file langsung di folder yang sama. file_1 sudah baru, yang lain masih lama.", "The writer replaces the files in the same folder. file_1 is already new, the others are still old."), beats: [draw({ bot: 0 }), draw({ bot: 0, neu: 1 })] },
          { t: l("Pembaca mendapat campuran", "The reader gets a mix"), d: l("Pembaca mengambil file_1 yang baru, lalu file_2 dan file_3 yang lama. Totalnya tidak cocok dengan hari mana pun.", "The reader takes the new file_1, then the old file_2 and file_3. The total fits no day at all."), beats: [draw({ bot: 0, neu: 1, got: ["n"] }), draw({ bot: 0, neu: 1, got: ["n", "o"] }), draw({ bot: 0, neu: 1, got: ["n", "o", "o"] })] },
          { t: l("Tidak ada jalan kembali", "There is no way back"), d: l("Setelah semua file ditimpa, isi yang lama hilang. Kalau data barunya salah, tidak ada yang dapat dikembalikan.", "When all files are overwritten, the old content is gone. If the new data is wrong, there is nothing to go back to."), ms: 500, beats: [draw({ bot: 1, neu: 2, got: ["n", "o", "o"] }), draw({ bot: 2, neu: 3, got: ["n", "o", "o"] }), draw({ bot: 2, neu: 3, got: ["n", "o", "o"], res: [l("✗ Laporan tercampur, dan versi lama hilang", "✗ A mixed report, and the old version is gone"), "bad"] })] }
        ];
      }
    },

    {
      id: "anim-spark-shuffle",
      placements: place(["mod-3-0", 2], ["mod-3-1", 2], ["mod-3-1", 4], ["mod-3-1", 5]),
      title: { id: "Lihat bergerak: satu toko besar membuat satu pekerja kewalahan", en: "See it move: one big store gives one worker too much work" },
      modes: [{ id: "salted", label: ok("Kunci dipecah (salting)", "Key split up (salting)") }, { id: "skewed", label: no("Kunci apa adanya", "Key as it is") }],
      build(l, mode) {
        const salt = mode === "salted", bx = (i) => 20 + i * 245, home = [0, 0, 0, 0, 1, 1, 1, 2, 2, 2];
        // ten rows: nine from store JKT, one (number 5) from store BDG
        const name = (i, s) => (i === 5 ? "BDG" : s ? `JKT${i % 3}` : "JKT");
        const to = (i) => (i === 5 ? 1 : salt ? i % 3 : 0);
        const load = [0, 1, 2].map((w) => home.filter((_, i) => to(i) === w).length), max = Math.max(...load);
        const draw = (o) => (S) => {
          const seen = [0, 0, 0];
          seq(3, (w) => {
            S.card("w" + w, bx(w), 34, 230, 84, "", "plain");
            S.tx("wt" + w, bx(w) + 10, 24, l(`Pekerja ${w + 1}`, `Worker ${w + 1}`), "b");
            S.card("b" + w, bx(w), 142, 230, 70, "", o.moved ? (load[w] === max ? (salt ? "good" : "bad") : "plain") : "ghost");
            S.tx("bt" + w, bx(w) + 10, 134, o.moved ? l(`${load[w]} baris`, `${load[w]} ${load[w] === 1 ? "row" : "rows"}`) : l("setelah dipindah", "after the move"), "m");
            if (o.time) S.card("t" + w, bx(w), 222, Math.max(4, 230 * load[w] / 9), 16, "", load[w] === max && !salt ? "bad" : "good");
            if (o.time) S.tx("tt" + w, bx(w) + 10, 254, l(`${load[w]} detik`, `${load[w]} s`), "m");
          });
          home.forEach((h, i) => {
            const w = o.moved ? to(i) : h, j = seen[w]++;
            S.chip("r" + i, bx(w) + 6 + (j % 5) * 44, (o.moved ? 150 : 48) + Math.floor(j / 5) * 30, 42, name(i, salt && (o.salt || o.moved)), i === 5 ? "hot" : "blue");
          });
          if (o.junk) seq(3, (w) => S.chip("x" + w, bx(w) + 6 + (w ? 3 : 4) * 44, 48, 42, "✗", "dim"));
          if (o.res) S.res(...o.res);
        };
        return [
          { t: l("Setiap pekerja menyaring barisnya sendiri", "Every worker filters its own rows"), d: l("Baris yang rusak (✗) dibuang di tempat. Tidak ada yang pindah lewat jaringan, jadi ini cepat.", "Broken rows (✗) are thrown away on the spot. Nothing moves over the network, so this is fast."), beats: [draw({ junk: 1 }), draw({})] },
          { t: l("GROUP BY memindahkan baris", "GROUP BY moves the rows"), d: salt ? l("Dengan salting, kunci JKT dipecah menjadi JKT0, JKT1 dan JKT2. Baris toko besar itu kini terbagi ke tiga pekerja.", "With salting, the key JKT is split into JKT0, JKT1 and JKT2. The rows of the big store now go to three workers.") : l("Semua baris dengan toko yang sama harus bertemu di satu pekerja. 9 dari 10 baris milik toko JKT.", "All rows of the same store must meet at one worker. 9 of the 10 rows belong to store JKT."), beats: salt ? [draw({ salt: 1 }), draw({ moved: 1 })] : [draw({}), draw({ moved: 1 })] },
          { t: l("Siapa yang selesai terakhir?", "Who finishes last?"), d: salt ? l("Misalkan satu baris butuh satu detik. Pekerjaannya hampir rata, jadi semua selesai hampir bersamaan.", "Say that one row takes one second. The work is almost equal, so all finish at almost the same time.") : l("Misalkan satu baris butuh satu detik. Pekerja 2 dan 3 sudah menganggur, tetapi pekerjaan belum selesai sampai pekerja 1 selesai.", "Say that one row takes one second. Workers 2 and 3 have nothing to do, but the job is not finished until worker 1 is."), beats: [draw({ moved: 1, time: 1 })] },
          { t: l("Hasil akhir", "The end"), d: salt ? l("Tinggal satu langkah kecil: JKT0 + JKT1 + JKT2 = JKT. Spark versi baru sering dapat membagi join yang timpang sendiri (AQE).", "One small step is left: JKT0 + JKT1 + JKT2 = JKT. Newer Spark versions can often split an uneven join on their own (AQE).") : l("Di data sungguhan, inilah pekerjaan yang diam di 99%. Pekerja itu juga dapat kehabisan memori.", "With real data, this is the job that stands still at 99%. That worker can also run out of memory."), beats: [draw({ moved: 1, time: 1, res: salt ? [l(`✓ Selesai setelah ${max} detik, ditambah satu penjumlahan kecil`, `✓ Finished after ${max} seconds, plus one small sum`), "good"] : [l("✗ Selesai setelah 9 detik: dua pekerja hanya menunggu", "✗ Finished after 9 seconds: two workers only waited"), "bad"] })] }
        ];
      }
    },

    {
      id: "anim-kafka-cdc",
      placements: place(["mod-3-2", 1], ["mod-3-2", 3], ["mod-3-2", 6]),
      title: { id: "Lihat bergerak: satu perubahan berjalan dari database ke gudang data", en: "See it move: one change travels from the database to the warehouse" },
      modes: [{ id: "manual_commit", label: ok("Tulis, lalu penanda", "Write, then bookmark") }, { id: "auto_commit", label: no("Penanda dulu", "Bookmark first") }],
      build(l, mode) {
        const paid = l("42: lunas", "42: paid"), slot = (i) => 256 + i * 50;
        const draw = (o) => (S) => {
          S.img("pg", "db", 10, 36, 110);
          S.tx("h1", 65, 24, "Postgres", "b", "middle");
          S.card("wal", 14, 160, 170, 60, [l("buku perubahan (WAL)", "change log (WAL)"), ""], "plain");
          S.tx("h2", 214, 24, l("Kafka: tiga jalur", "Kafka: three lanes"), "b");
          [[0, 11, 12], [1, 16, 17], [2, 8, 9]].forEach(([p, a, b]) => {
            S.tx("p" + p, 214, 54 + p * 42, "P" + p, "m");
            S.card("a" + p, slot(0), 36 + p * 42, 44, 28, a, "plain");
            S.card("b" + p, slot(1), 36 + p * 42, 44, 28, b, "plain");
          });
          S.card("mark", 214, 176, 236, 32, l(`🔖 baca berikutnya: ${o.mark || 18}`, `🔖 read next: ${o.mark || 18}`), o.mt || "hot");
          S.img("bot", o.down ? "robot-down" : "robot", 476, 36, 110);
          S.tx("bl", 531, 168, o.down ? l("mati!", "crash!") : l("pembaca", "consumer"), o.down ? "bad" : "m", "middle");
          S.img("wh", "warehouse", 628, 36, 116);
          S.card("row", 616, 176, 128, 32, o.wh ? paid : l("42: baru", "42: new"), o.wt || (o.wh ? "good" : "plain"));
          if (o.ev) S.chip("ev", o.ev === "pg" ? 24 : o.ev === "wal" ? 54 : slot(2), o.ev === "pg" ? 76 : o.ev === "wal" ? 190 : 79, 90, o.ev === "k" ? "18 · 42" : paid, "blue");
          if (o.hand) S.chip("copy" + o.hand, 486, 112, 90, paid, "blue", { from: [slot(2), 79] });
          if (o.next) S.chip("next", o.next === "k" ? slot(2) + 96 : 640, o.next === "k" ? 79 : 220, 80, "19 · 57", "blue");
          if (o.res) S.res(...o.res);
        };
        const s = [
          { t: l("Pesanan 42 dibayar", "Order 42 is paid"), d: l("Postgres menulis setiap perubahan ke buku perubahannya. Debezium membaca buku itu, tanpa membebani tabel.", "Postgres writes every change into its change log. Debezium reads that log, without extra work for the tables."), beats: [draw({ ev: "pg" }), draw({ ev: "wal" })] },
          { t: l("Selalu di jalur yang sama", "Always in the same lane"), d: l("Nomor pesanan menentukan jalur. Semua perubahan pesanan 42 masuk ke P1, jadi urutannya tetap benar. Nomor antrean perubahan ini 18.", "The order number decides the lane. All changes of order 42 go to P1, so they stay in the right order. This change gets number 18."), beats: [draw({ ev: "wal" }), draw({ ev: "k" })] }
        ];
        if (mode === "manual_commit") s.push(
          { t: l("Tulis dulu, baru penanda", "Write first, then the bookmark"), d: l("Pembaca menulis pesanan 42 ke gudang data. Baru setelah itu berhasil, penanda pindah ke 19.", "The consumer writes order 42 to the warehouse. Only when that has worked, the bookmark moves to 19."), beats: [draw({ ev: "k", hand: 1 }), draw({ ev: "k", wh: 1 }), draw({ ev: "k", wh: 1, mark: 19, mt: "good" })] },
          { t: l("Bagaimana kalau mati di antaranya?", "What if it stops in between?"), d: l("Data sudah tertulis, penanda masih 18. Setelah hidup lagi, pembaca membaca 18 sekali lagi. Upsert menulis ke baris yang sama, jadi tidak ada baris ganda.", "The data is written, the bookmark still says 18. After the restart, the consumer reads 18 once more. The upsert writes to the same row, so there is no double row."), beats: [draw({ ev: "k", wh: 1, down: 1 }), draw({ ev: "k", wh: 1, hand: 2 }), draw({ ev: "k", wh: 1, mark: 19, mt: "good", res: [l("✓ Tidak ada yang hilang, tidak ada yang ganda", "✓ Nothing is lost, nothing is double"), "good"] })] });
        else s.push(
          { t: l("Penanda pindah terlalu cepat", "The bookmark moves too early"), d: l("Penanda disimpan otomatis dan sudah 19, padahal pesanan 42 belum tertulis. Tepat saat itu pembaca mati.", "The bookmark is saved automatically and already says 19, but order 42 is not written yet. At that moment the consumer stops."), beats: [draw({ ev: "k", hand: 1 }), draw({ ev: "k", hand: 1, mark: 19 }), draw({ ev: "k", mark: 19, down: 1 })] },
          { t: l("Setelah hidup lagi", "After the restart"), d: l("Pembaca mulai dari 19. Perubahan 18 masih ada di Kafka, tetapi tidak ada yang membacanya lagi.", "The consumer starts at 19. Change 18 is still in Kafka, but nobody reads it again."), beats: [draw({ ev: "k", mark: 19, next: "k" }), draw({ ev: "k", mark: 20, mt: "bad", next: "w", wt: "bad", res: [l("✗ Di gudang data, pesanan 42 tidak pernah menjadi lunas", "✗ In the warehouse, order 42 is never paid"), "bad"] })] });
        return s;
      }
    },

    {
      id: "anim-watermark-window",
      placements: place(["mod-3-3", 2], ["mod-4-3", 3]),
      title: { id: "Lihat bergerak: data yang datang terlambat", en: "See it move: data that arrives late" },
      modes: [{ id: "event_time", label: ok("Pakai waktu kejadian", "Use the time it happened") }, { id: "proc_time", label: no("Pakai waktu tiba", "Use the time it arrived") }],
      build(l, mode) {
        const evt = mode === "event_time", x = (m) => 60 + m * 64, t = (m) => "10:" + String(m).padStart(2, "0");
        // [time it happened, minute it arrived]
        const E = [[1, 1], [4, 4], [3, 6], [7, 7], [2, 8]];
        const draw = (n, o = {}) => (S) => {
          const ev = E.slice(0, n), newest = Math.max(0, ...ev.map((e) => e[0])), now = n ? ev[n - 1][1] : 0;
          const line = evt ? Math.max(0, newest - 2) : now, closed = line >= 5;
          const late = (i) => evt && i === 4, pos = (e) => (evt ? e[0] : e[1]);
          const c1 = ev.filter((e, i) => !late(i) && pos(e) < 5).length, c2 = ev.filter((e, i) => !late(i) && pos(e) >= 5).length;
          S.card("w1", x(0), 58, x(5) - x(0) - 4, 84, "", closed ? (evt ? "good" : "bad") : "plain");
          S.card("w2", x(5), 58, x(10) - x(5), 84, "", "plain");
          S.tx("t1", x(0) + 4, 48, `10:00–10:05 · ${l("jumlah", "count")} ${c1}${closed ? l(" · ditutup 🔒", " · closed 🔒") : ""}`, "b");
          S.tx("t2", x(5) + 24, 48, `10:05–10:10 · ${l("jumlah", "count")} ${c2}`, "b");
          seq(11, (m) => S.tx("m" + m, x(m), 160, t(m), "m", "middle"));
          S.line("wm", x(line), 58, 88, "wm");
          S.chip("wml", Math.max(20, Math.min(560, x(line) - 90)), 172, 180, evt ? `watermark ${t(line)}` : l(`jam dinding ${t(line)}`, `wall clock ${t(line)}`), "hot");
          if (evt) if (evt && n > 4) S.tx("dl", 528, 234, l("kotak terlambat", "late box"), "b", "end");
          if (evt) S.card("dlq", 540, 210, 200, 40, n > 4 ? "" : l("kotak terlambat: kosong", "late box: empty"), n > 4 ? "hot" : "ghost");
          ev.forEach((e, i) => S.chip("e" + i, late(i) ? 614 : x(pos(e)) - 27, late(i) ? 217 : 88, 54, t(e[0]), !evt && pos(e) >= 5 && e[0] < 5 ? "bad" : late(i) ? "hot" : "blue", { from: [x(e[1]) - 27, 0] }));
          if (o.res) S.res(...o.res);
        };
        return evt ? [
          { t: l("Dua pembelian tiba", "Two purchases arrive"), d: l("Kita menunggu data terlambat 2 menit. Kejadian terbaru 10:04, jadi garis watermark berdiri di 10:02. Jendela pertama masih terbuka.", "We wait 2 minutes for late data. The newest event is 10:04, so the watermark line stands at 10:02. The first window is still open."), beats: [draw(0), draw(1), draw(2)] },
          { t: l("10:03 tiba terlambat", "10:03 arrives late"), d: l("Ponselnya tidak punya sinyal. Jendela pertama masih terbuka, jadi pembelian ini masuk ke tempat yang benar.", "The phone had no signal. The first window is still open, so this purchase goes to the right place."), beats: [draw(3)] },
          { t: l("10:07 menutup jendela", "10:07 closes the window"), d: l("10:07 kurang 2 menit adalah 10:05. Garisnya sampai di ujung jendela pertama: jendela ditutup dan hasilnya dikirim.", "10:07 minus 2 minutes is 10:05. The line reaches the end of the first window: it closes and its result is sent."), beats: [draw(4)] },
          { t: l("10:02 tiba terlalu lambat", "10:02 arrives too late"), d: l("Jendelanya sudah ditutup. Pembelian ini masuk ke kotak terlambat, jadi dapat ditambahkan kemudian. Tidak ada yang hilang diam-diam.", "Its window is already closed. This purchase goes to the late box, so it can be added later. Nothing disappears silently."), beats: [draw(5), draw(5, { res: [l("✓ 3 dan 1 di jendela yang benar, 1 menunggu di kotak terlambat", "✓ 3 and 1 in the right windows, 1 waits in the late box"), "good"] })] }
        ] : [
          { t: l("Dua pembelian tiba", "Two purchases arrive"), d: l("Komputer hanya melihat jam dindingnya sendiri. Sejauh ini baik: keduanya tiba tepat waktu.", "The computer only looks at its own clock on the wall. So far so good: both arrive on time."), beats: [draw(0), draw(1), draw(2)] },
          { t: l("10:03 tiba pukul 10:06", "10:03 arrives at 10:06"), d: l("Ponselnya tidak punya sinyal. Pembelian pukul 10:03 dihitung di jendela 10:05 karena baru tiba sekarang.", "The phone had no signal. The purchase of 10:03 is counted in the 10:05 window, because it arrives only now."), beats: [draw(3)] },
          { t: l("10:07 tiba", "10:07 arrives"), d: l("Yang ini benar, tetapi jendelanya sudah berisi satu pembelian yang salah tempat.", "This one is right, but its window already holds one purchase in the wrong place."), beats: [draw(4)] },
          { t: l("10:02 tiba pukul 10:08", "10:02 arrives at 10:08"), d: l("Salah tempat lagi. Kalau data yang sama diputar ulang besok, hasilnya akan berbeda lagi.", "In the wrong place again. If you play the same data again tomorrow, the result is different again."), beats: [draw(5), draw(5, { res: [l("✗ Dihitung 2 dan 3. Yang benar: 4 dan 1", "✗ Counted: 2 and 3. The truth: 4 and 1"), "bad"] })] }
        ];
      }
    },

    {
      id: "anim-mpp-colocated-join",
      placements: place(["mod-2-6", 2]),
      title: { id: "Lihat bergerak: join di tiga komputer", en: "See it move: a join on three computers" },
      modes: [{ id: "colocated", label: ok("Dibagi menurut pelanggan", "Divided by customer") }, { id: "even_shuffle", label: no("Dibagi rata acak", "Dealt out like cards") }],
      build(l, mode) {
        const co = mode === "colocated", bx = (i) => 20 + i * 245, home = (c) => (c - 1) % 3, C = [1, 2, 3, 4, 5, 6];
        const O = co ? home : (c) => Math.floor((c - 1) / 2), P = co ? home : (c) => [1, 2, 0, 2, 1, 0][c - 1];
        const moved = C.filter((c) => O(c) !== home(c)).length + C.filter((c) => P(c) !== home(c)).length;
        const draw = (o) => (S) => {
          const so = [0, 0, 0], sc = [0, 0, 0], tone = (c, t) => (o.join || (o.pair && c === 1) ? "good" : o.pair ? "dim" : t);
          seq(3, (w) => { S.tx("nt" + w, bx(w) + 4, 24, l(`Komputer ${w + 1}`, `Computer ${w + 1}`), "b"); S.card("n" + w, bx(w), 34, 230, 126, "", "plain"); });
          C.forEach((c) => {
            const a = o.met ? home(c) : O(c), b = o.met ? home(c) : P(c), ja = so[a]++, jb = sc[b]++;
            S.chip("o" + c, bx(a) + 14 + ja * 104, 48, 98, l(`pesanan C${c}`, `order C${c}`), tone(c, "blue"));
            S.chip("c" + c, bx(b) + 14 + jb * 104, o.join ? 72 : 112, 98, l(`nama C${c}`, `name C${c}`), tone(c, "hot"));
          });
          S.card("net", 20, 176, 350, 34, l(`baris lewat jaringan: ${o.met ? moved : 0} dari 12`, `rows over the network: ${o.met ? moved : 0} of 12`), o.met ? (co ? "good" : "bad") : "plain");
          S.card("out", 390, 176, 350, 34, l(`baris hasil: ${o.done ? 6 : 0}`, `result rows: ${o.done ? 6 : 0}`), o.done ? "good" : "plain");
          if (o.res) S.res(...o.res);
        };
        return [
          { t: l("Dua tabel, tiga komputer", "Two tables, three computers"), d: co ? l("Kedua tabel dibagi menurut nomor pelanggan (DISTKEY). Pesanan C1 dan nama C1 sudah tinggal di komputer yang sama.", "Both tables are divided by the customer number (DISTKEY). Order C1 and name C1 already live on the same computer.") : l("Baris dibagikan bergiliran seperti kartu. Pesanan C1 dan nama C1 tinggal di komputer yang berbeda.", "The rows are dealt out in turn, like cards. Order C1 and name C1 live on different computers."), beats: [draw({})] },
          { t: l("Join punya satu aturan", "A join has one rule"), d: l("Pesanan dan nama hanya dapat digabung kalau keduanya ada di komputer yang sama.", "An order and a name can only be put together when both are on the same computer."), beats: [draw({ pair: 1 })] },
          { t: co ? l("Tidak ada yang perlu pindah", "Nothing has to move") : l("Semua orang pindah rumah", "Everybody moves house"), d: co ? l("Setiap komputer menggabungkan barisnya sendiri, semuanya pada saat yang sama.", "Every computer joins its own rows, all at the same time.") : l(`${moved} dari 12 baris harus menyeberangi jaringan sebelum join dapat dimulai. Dengan jutaan baris, inilah bagian yang lambat.`, `${moved} of the 12 rows must cross the network before the join can start. With millions of rows, this is the slow part.`), ms: 900, beats: [draw({ met: 1 }), draw({ met: 1, join: 1 })] },
          { t: l("Hasilnya sama", "The result is the same"), d: l("Kedua cara memberi 6 baris. Tabel kecil punya cara lain: simpan salinan lengkapnya di setiap komputer.", "Both ways give 6 rows. A small table has another way: keep a full copy on every computer."), beats: [draw({ met: 1, join: 1, done: 1, res: co ? [l("✓ 0 baris lewat jaringan", "✓ 0 rows over the network"), "good"] : [l(`✗ ${moved} dari 12 baris lewat jaringan untuk hasil yang sama`, `✗ ${moved} of 12 rows over the network for the same result`), "bad"] })] }
        ];
      }
    },

    {
      id: "anim-warehouse-autosuspend",
      placements: place(["mod-2-6", 3], ["mod-3-4", 4]),
      title: { id: "Lihat bergerak: gudang data yang lupa tidur", en: "See it move: the warehouse that forgets to sleep" },
      modes: [{ id: "suspend_60s", label: ok("Tidur setelah 60 detik", "Sleep after 60 seconds") }, { id: "suspend_1h", label: no("Tidur setelah 1 jam", "Sleep after 1 hour") }],
      build(l, mode) {
        const fast = mode === "suspend_60s", x = (m) => 60 + m * 5.6, T = [[0, "9:00"], [40, "9:40"], [60, "10:00"], [102, "10:42"], [120, "11:00"]];
        // idle: list of [from, to] minutes that are paid without work
        const draw = (o) => (S) => {
          S.img("wh", o.awake ? "warehouse" : "warehouse-asleep", 60, 14, 116);
          S.tx("st", 200, 60, o.awake ? (o.work ? l("Bekerja", "Working") : l("Bangun, tetapi tidak ada pekerjaan", "Awake, but there is no work")) : l("Tidur 💤 (tidak bayar)", "Asleep 💤 (you pay nothing)"), o.awake && !o.work ? "bad" : "b");
          S.tx("ck", 200, 88, l("jam ", "clock ") + o.clock, "m");
          S.card("pay", 540, 40, 200, 56, [l("menit yang dibayar", "minutes you pay"), String(o.paid)], fast ? "good" : "bad");
          S.card("ax", x(0), 178, x(120) - x(0), 3, "", "dim", { r: 1 });
          T.forEach(([m, s]) => S.tx("t" + m, x(m), 200, s, "m", "middle"));
          (o.idle || []).forEach(([a, b], i) => S.card("i" + i, x(a), 146, Math.max(3, x(b) - x(a)), 30, b - a > 20 ? l("bayar tanpa kerja", "paid, no work") : "", "bad", { r: 3 }));
          (o.jobs || []).forEach((m, i) => S.card("j" + i, x(m), 146, x(2) - x(0), 30, "", "good", { z: 1, r: 3 }));
          const now = Number(o.clock.split(":")[0]) * 60 + Number(o.clock.split(":")[1]) - 540;
          S.line("now", x(Math.max(0, now)), 136, 48, "wm");
          S.tx("lg", 60, 236, l("hijau: query berjalan · merah: menunggu, tetap dibayar", "green: a query runs · red: waiting, still paid"), "m");
          if (o.res) S.res(...o.res);
        };
        const bill = (S) => {
          S.tx("h", 20, 40, l("Tagihan 30 hari untuk 33 jam kerja yang sama", "The bill of 30 days for the same 33 hours of work"), "b");
          S.tx("b1t", 20, 94, l("tidur setelah 60 detik", "sleep after 60 seconds"), "m");
          S.card("b1", 200, 72, 99, 36, "$188", "good");
          S.tx("b2t", 20, 154, l("tidur setelah 1 jam", "sleep after 1 hour"), "m");
          S.card("b2", 200, 132, 524, 36, "$995", "bad");
          S.tx("src", 20, 210, l("Dari log di lab modul ini: 62,5 jam dibayar atau 331,8 jam dibayar, $3 per jam.", "From the log in the lab of this course: 62.5 hours paid or 331.8 hours paid, $3 per hour."), "m");
          S.res(...(fast ? [l("✓ $188: jeda tidur yang pendek", "✓ $188: a short wait before sleep"), "good"] : [l("✗ $995: lebih dari 5 kali lipat untuk pekerjaan yang sama", "✗ $995: more than 5 times as much for the same work"), "bad"]));
        };
        const s1 = { t: l("Query pertama", "The first query"), d: l("Pukul 9:00 gudang data bangun dan bekerja 2 menit. Setelah itu, hitungan mundur untuk tidur dimulai. Selama itu Anda tetap membayar.", "At 9:00 the warehouse wakes up and works for 2 minutes. Then the countdown to sleep starts. During the countdown you still pay."), beats: [draw({ clock: "8:59", paid: 0 }), draw({ awake: 1, work: 1, clock: "9:02", paid: 2, jobs: [0] })] };
        const s4 = { t: l("Tagihan satu bulan", "The bill of one month"), d: l("Satu pengaturan, tanpa mengubah satu query pun. Jeda yang terlalu pendek juga punya harga: gudang yang baru bangun kehilangan cache-nya.", "One setting, and not one query changed. A wait that is too short has a price too: a warehouse that wakes up has lost its cache."), beats: [bill] };
        return fast ? [s1,
          { t: l("Tidak ada pekerjaan", "No work"), d: l("Setelah 60 detik, lampunya mati. 37 menit berikutnya gratis.", "After 60 seconds the lights go out. The next 37 minutes are free."), beats: [draw({ awake: 1, clock: "9:03", paid: 3, jobs: [0], idle: [[2, 3]] }), draw({ clock: "9:39", paid: 3, jobs: [0], idle: [[2, 3]] })] },
          { t: l("Query kedua pukul 9:40", "The second query at 9:40"), d: l("Gudang data bangun dalam beberapa detik, bekerja 2 menit, lalu tidur lagi.", "The warehouse wakes up in a few seconds, works for 2 minutes, and goes back to sleep."), beats: [draw({ awake: 1, work: 1, clock: "9:42", paid: 5, jobs: [0, 40], idle: [[2, 3]] }), draw({ clock: "11:00", paid: 6, jobs: [0, 40], idle: [[2, 3], [42, 43]] })] }, s4]
          : [s1,
            { t: l("Tidak ada pekerjaan", "No work"), d: l("Hitungan mundurnya satu jam. Lampu tetap menyala, dan argo terus berjalan.", "The countdown is one hour. The lights stay on, and the meter keeps running."), beats: [draw({ awake: 1, clock: "9:20", paid: 20, jobs: [0], idle: [[2, 20]] }), draw({ awake: 1, clock: "9:40", paid: 40, jobs: [0], idle: [[2, 40]] })] },
            { t: l("Query kedua pukul 9:40", "The second query at 9:40"), d: l("Query kecil ini memulai hitungan satu jam dari awal. Kalau tiap 40 menit ada query, gudang tidak pernah tidur.", "This small query starts the one-hour countdown again. With a query every 40 minutes, the warehouse never sleeps."), beats: [draw({ awake: 1, work: 1, clock: "9:42", paid: 42, jobs: [0, 40], idle: [[2, 40]] }), draw({ awake: 1, clock: "10:42", paid: 102, jobs: [0, 40], idle: [[2, 40], [42, 102]] })] }, s4];
      }
    },

    {
      id: "anim-cloud-network-egress",
      placements: place(["mod-3-4", 2], ["mod-3-4", 6]),
      title: { id: "Lihat bergerak: data yang membayar tol", en: "See it move: data that pays a toll" },
      modes: [{ id: "endpoint_1az", label: ok("Pintu langsung, satu zona", "Direct door, one zone") }, { id: "nat_3az", label: no("Lewat NAT, tiga zona", "Through NAT, three zones") }],
      build(l, mode) {
        const free = mode === "endpoint_1az", rx = (i) => 26 + i * 92, usd = (n) => "$" + l(n.toLocaleString("de-DE"), n.toLocaleString("en-US"));
        const draw = (o) => (S) => {
          S.tx("h1", 20, 24, l("Jaringan privat Anda", "Your private network"), "b");
          if (free) S.card("z0", 20, 34, 276, 128, "", "plain"); else seq(3, (i) => S.card("z" + i, rx(i) - 4, 34, 88, 128, "", "plain"));
          if (free) S.tx("zt0", 158, 54, l("zona A", "zone A"), "m", "middle"); else seq(3, (i) => S.tx("zt" + i, rx(i) + 40, 54, l("zona ", "zone ") + "ABC"[i], "m", "middle"));
          seq(3, (i) => S.img("bot" + i, "robot", rx(i), 62, 80));
          S.img("nat", "tollgate", 390, 20, 100);
          S.tx("nt", 440, 20, l("NAT · bayar per GB", "NAT · pay per GB"), free ? "m" : "bad", "middle");
          S.card("ep", 370, 134, 140, 32, l("pintu S3 · gratis", "S3 endpoint · free"), free ? "good" : "ghost");
          S.img("s3", "bucket", 610, 40, 120);
          S.tx("s3t", 670, 178, "S3", "b", "middle");
          if (o.tb != null) seq(5, (i) => { const p = o.tb; S.chip("d" + i, p === 0 ? 38 + i * 48 : p === 1 ? 404 : 640, p === 0 ? 132 : p === 1 ? (free ? 137 : 84) : 74 + i * 8, p === 0 ? 46 : 62, "1 TB", !free && p > 0 ? "bad" : p === 2 ? "good" : "blue"); });
          if (o.sh) seq(3, (i) => S.chip("m" + i, rx((i + (o.sh === 2 ? 1 : 0)) % 3) + 8, 170, 64, l("acak", "shuffle"), free ? "good" : o.sh === 2 ? "bad" : "blue"));
          S.card("c1", 20, 206, 350, 40, l(`ke S3, 5 TB per hari: ${usd(o.a || 0)} per bulan`, `to S3, 5 TB a day: ${usd(o.a || 0)} a month`), o.a ? "bad" : o.aDone ? "good" : "plain");
          S.card("c2", 390, 206, 350, 40, l(`antarpekerja, 20 TB per hari: ${usd(o.b || 0)} per bulan`, `between workers, 20 TB a day: ${usd(o.b || 0)} a month`), o.b ? "bad" : o.bDone ? "good" : "plain");
          if (o.res) S.res(...o.res);
        };
        const a = free ? 0 : 6750, b = free ? 0 : 8000;
        return [
          { t: l("Pekerja di jaringan privat", "Workers in a private network"), d: free ? l("Pekerja tidak dapat dicapai dari internet. Ketiganya berada di satu zona (satu lokasi pusat data).", "Nobody on the internet can reach the workers. All three are in one zone (one data centre location).") : l("Pekerja tidak dapat dicapai dari internet. Mereka tersebar di tiga zona (tiga lokasi pusat data).", "Nobody on the internet can reach the workers. They are spread over three zones (three data centre locations)."), beats: [draw({ tb: 0 })] },
          { t: l("5 TB per hari ke S3", "5 TB a day to S3"), d: free ? l("S3 Gateway Endpoint adalah pintu langsung dari jaringan Anda ke S3. Tidak ada biaya per GB.", "An S3 Gateway Endpoint is a direct door from your network to S3. There is no price per GB.") : l("Tanpa pintu langsung, semuanya lewat NAT Gateway: $0,045 per GB. 5.000 GB per hari menjadi $225 per hari.", "Without the direct door, everything goes through the NAT Gateway: $0.045 per GB. 5,000 GB a day makes $225 a day."), beats: [draw({ tb: 0 }), draw({ tb: 1 }), draw({ tb: 2, a, aDone: 1 })] },
          { t: l("20 TB per hari antarpekerja", "20 TB a day between workers"), d: free ? l("Pekerja bertukar data di dalam satu zona. Itu gratis.", "The workers exchange data inside one zone. That is free.") : l("Dengan tiga zona, dua pertiga data menyeberang ke zona lain: $0,02 per GB, sekitar $267 per hari.", "With three zones, two thirds of the data crosses to another zone: $0.02 per GB, about $267 a day."), beats: [draw({ tb: 2, a, aDone: 1, sh: 1 }), draw({ tb: 2, a, aDone: 1, sh: 2, b, bDone: 1 })] },
          { t: l("Tagihan jaringan", "The network bill"), d: free ? l("Satu pengaturan Terraform (aws_vpc_endpoint) dan satu zona untuk pekerjaan batch. Layanan yang harus selalu hidup tetap butuh lebih dari satu zona.", "One Terraform setting (aws_vpc_endpoint) and one zone for batch jobs. A service that must always be up still needs more than one zone.") : l("Tidak ada data baru dan tidak ada laporan baru: uang ini hanya untuk memindahkan byte. Harga contoh dari AWS wilayah US East.", "No new data and no new report: this money is only for moving bytes. Example prices from AWS, region US East."), beats: [draw({ tb: 2, a, aDone: 1, sh: 2, b, bDone: 1, res: free ? [l("✓ $0 per bulan untuk jaringan", "✓ $0 a month for the network"), "good"] : [l("✗ $14.750 per bulan hanya untuk memindahkan data", "✗ $14,750 a month only to move data"), "bad"] })] }
        ];
      }
    }
  ];

  // ---------- the player ----------
  const quiet = () => { try { return root.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { return false; } };
  const api = {
    SCENES, PROPS, W, H, stage,
    find: (id) => SCENES.find((s) => s.id === id),
    // the finished picture of a step, as text for the page
    still: (step) => svg(stage(step.beats[step.beats.length - 1]), step.t + ". " + step.d),
    // play one step on a stage that is already on the page. Returns how long it takes, in ms.
    play(node, step, jump, alive = () => true) {
      node.setAttribute("aria-label", step.t + ". " + step.d);
      const beats = jump || quiet() ? step.beats.slice(-1) : step.beats, ms = step.ms || 800;
      node.style.setProperty("--ls-t", Math.min(650, ms * 0.85) + "ms");
      beats.forEach((b, i) => (i ? setTimeout(() => { if (alive()) patch(node, stage(b)); }, i * ms) : patch(node, stage(b))));
      return beats.length * ms;
    },
    preload() { if (!api.loaded && typeof Image !== "undefined") { api.loaded = 1; PROPS.forEach((p) => { new Image().src = `img/props/${p}.webp`; }); } }
  };
  root.LessonScenes = api;
})(typeof window !== "undefined" ? window : globalThis);
