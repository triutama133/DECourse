/* Plays the "Work day" investigations (job-day-data.js) inside the job simulator: #/job-sim/<company>/d1 or d2.
   Loaded after job-career.js; adds its methods to DataForgeApp. Progress lives in the same saved object (df_job_career). */
(function () {
  "use strict";
  if (typeof DataForgeApp === "undefined") return;

  const REPAIR = 20;   // minutes that are kept for the repair: the investigation ends this long before the deadline
  const clock = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
  const shuffled = (n) => { const a = Array.from({ length: n }, (_, i) => i); for (let i = n - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  const PARTS = { cause: "causes", fix: "fixes", msg: "messages" };

  // the plain words of the tables in Indonesian; log lines, column names and values stay as a computer writes them
  const ID_WORDS = { Mon: "Sen", Tue: "Sel", Wed: "Rab", Thu: "Kam", Fri: "Jum", Sat: "Sab", sum: "total", day: "hari", branches: "cabang", "revenue (Rp)": "omzet (Rp)", time: "jam", message: "pesan", arrived: "tiba", files: "file",
    "Finance (Rp)": "Keuangan (Rp)", step: "langkah", rows: "baris", orders: "pesanan", "orders + promo": "pesanan + promo", code: "kode", discount: "diskon", changed: "diubah", sent: "dikirim", payouts: "pembayaran", "we (Rp)": "kita (Rp)",
    "hour (Jakarta)": "jam (Jakarta)", "different day": "hari berbeda", city: "kota", events: "kejadian", "courier_id empty": "courier_id kosong", app: "aplikasi", table: "tabel", "last event": "kejadian terakhir", clinic: "klinik", value: "nilai", unit: "satuan",
    "last week": "minggu lalu", today: "hari ini", who: "siapa", "researcher A": "peneliti A", "researcher B": "peneliti B" };
  const word = (lang, c) => lang === "id" ? ID_WORDS[c] || c.replace(/ million$/, " juta").replace(/ billion$/, " miliar").replace(/^(\d+)\.(\d+) miliar$/, "$1,$2 miliar") : c;

  Object.assign(DataForgeApp.prototype, {
    jdDays(storyId) { return (window.JOB_DAY_DATA && window.JOB_DAY_DATA.DAYS[storyId]) || []; },
    jdDay(storyId, id) { return this.jdDays(storyId).find((d) => d.id === id); },
    jdRun(storyId, id) { const st = this.jcState(storyId); return (st.day && st.day[id]) || null; },
    jdBest(storyId, id) { const st = this.jcState(storyId); return (st.dayBest && st.dayBest[id]) || 0; },
    // day 1 is there from the first morning (no code needed); day 2 comes after the first big mission
    jdUnlocked(story, id) { return id === "d1" || Boolean(this.jobSimProofs[story.levels[0].missionId]) || this.jdBest(story.id, id) > 0; },
    jdStars(score) { return score >= 85 ? 3 : score >= 60 ? 2 : score > 0 ? 1 : 0; },
    jdStarsHtml(n, big) { return `<span class="jd-stars ${big ? "big" : ""}" role="img" aria-label="${n} / 3">${[1, 2, 3].map((k) => `<i class="${k <= n ? "on" : ""}">★</i>`).join("")}</span>`; },
    jdTrust(storyId) {
      return this.jdDays(storyId).reduce((v, d) => { const n = this.jdStars(this.jdBest(storyId, d.id)); return v + (n === 3 ? 6 : n === 2 ? 3 : n === 1 ? -2 : 0); }, 0);
    },

    // ---------- moves ----------
    jdStart(storyId, id) {
      const d = this.jdDay(storyId, id), st = this.jcState(storyId);
      if (!d) return;
      st.day = st.day || {};
      st.day[id] = { phase: "open", line: 0, t: d.start, done: [], last: null, int: null, order: { cause: shuffled(d.causes.length), fix: shuffled(d.fixes.length), msg: shuffled(d.messages.length), int: shuffled(d.interrupt.options.length) } };
      this._jdFrom = null;
      this.jcSave(); this.renderView(); window.scrollTo(0, 0);
    },
    jdNext(storyId, id) {
      const d = this.jdDay(storyId, id), r = this.jdRun(storyId, id);
      if (!r || r.phase !== "open") return;
      r.line += 1;
      if (r.line >= d.opening.length) r.phase = "play";
      this.jcSave(); this.renderView();
    },
    jdLeft(d, r) { return d.end - REPAIR - r.t; },
    jdPending(d, r) { return r.phase === "play" && r.int === null && r.t >= d.interrupt.at; },   // somebody is at your desk
    jdAct(storyId, id, actId) {
      const d = this.jdDay(storyId, id), r = this.jdRun(storyId, id);
      const a = d && d.actions.find((x) => x.id === actId);
      if (!a || !r || r.phase !== "play" || r.done.includes(actId) || a.mins > this.jdLeft(d, r) || this.jdPending(d, r)) return;
      this._jdFrom = r.t;
      r.t += a.mins; r.done.push(actId); r.last = actId;
      this.playTone(a.clue ? "ok" : "err");
      this.jcSave(); this.renderView();
    },
    jdInterrupt(storyId, id, oi) {
      const d = this.jdDay(storyId, id), r = this.jdRun(storyId, id);
      if (!r || !this.jdPending(d, r) || !d.interrupt.options[oi]) return;
      this._jdFrom = r.t;
      r.int = oi; r.t += d.interrupt.options[oi].mins; r.last = "int";
      this.playTone(d.interrupt.options[oi].ok ? "ok" : "err");
      this.jcSave(); this.renderView();
    },
    jdDecide(storyId, id) {
      const r = this.jdRun(storyId, id);
      if (!r || r.phase !== "play" || this.jdPending(this.jdDay(storyId, id), r)) return;
      r.phase = "cause"; this.jcSave(); this.renderView(); window.scrollTo(0, 0);
    },
    jdBackToWork(storyId, id) { const r = this.jdRun(storyId, id); if (r && r.phase === "cause") { r.phase = "play"; this.jcSave(); this.renderView(); } },
    jdPick(storyId, id, part, oi) {
      const d = this.jdDay(storyId, id), r = this.jdRun(storyId, id);
      if (!r || r.phase !== part || !d[PARTS[part]] || !d[PARTS[part]][oi]) return;
      r[part] = oi;
      r.phase = part === "cause" ? "fix" : part === "fix" ? "msg" : "end";
      if (r.phase === "end") {
        const st = this.jcState(storyId), s = this.jdScore(d, r).total;
        st.dayBest = st.dayBest || {};
        st.dayBest[id] = Math.max(st.dayBest[id] || 0, s);
        if (typeof this.recordStudy === "function") this.recordStudy();
        this.playTone(s >= 60 ? "win" : "err");
        window.scrollTo(0, 0);
      }
      this.jcSave(); this.renderView();
    },
    // 100 points: cause 30, evidence 20, repair 25, message 15, the visitor 5, time left 5; -10 if the damage could go on
    jdScore(d, r) {
      const keys = d.actions.filter((a) => a.key), found = keys.filter((a) => r.done.includes(a.id)).length;
      const spare = Math.max(0, this.jdLeft(d, r)), hold = d.actions.find((a) => a.hold);
      const rows = [
        ["cause", d.causes[r.cause].ok ? 30 : 0, 30],
        ["evidence", Math.round(20 * found / keys.length), 20],
        ["fix", [0, 12, 25][d.fixes[r.fix].ok], 25],
        ["msg", [0, 7, 15][d.messages[r.msg].ok], 15],
        ["visitor", r.int === null || d.interrupt.options[r.int].ok ? 5 : 0, 5],
        ["time", !found ? 0 : spare >= (d.end - REPAIR - d.start) / 4 ? 5 : spare >= 5 ? 3 : 0, 5]
      ];
      if (hold && !r.done.includes(hold.id)) rows.push(["hold", -10, 0]);
      return { rows, total: Math.max(1, rows.reduce((s, x) => s + x[1], 0)) };
    },

    // ---------- view ----------
    jdTable(tb) {
      return `<table class="jd-table"><thead><tr>${tb[0].map((c) => `<th>${this.esc(word(this.lang, c))}</th>`).join("")}</tr></thead><tbody>${tb.slice(1).map((row) => `<tr>${row.map((c) => `<td>${this.esc(word(this.lang, c))}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
    },
    jdSay(p, mood, text, extra) {
      return `<div class="jd-say" aria-live="polite">${this.jcFace(p, mood, "jd-face")}<div class="jd-bubble"><strong>${this.esc(p.name)}</strong><span class="jd-role">${this.esc(this.t(p.role).replace(/ \(.*\)$/, ""))}</span><p>${this.inline(this.t(text))}</p>${extra || ""}</div></div>`;
    },
    jdHud(d, r) {
      const span = d.end - REPAIR - d.start, used = Math.min(span, r.t - d.start), left = Math.max(0, this.jdLeft(d, r));
      const tone = left <= span * 0.25 ? "low" : left <= span * 0.55 ? "mid" : "good";
      return `<div class="jd-hud">
          <div class="jd-clock" data-from="${this._jdFrom == null ? r.t : this._jdFrom}" data-to="${r.t}">${clock(r.t)}</div>
          <div class="jd-time"><div class="jd-time-row"><span>${this.l(`Masih <strong>${left}</strong> menit untuk mencari`, `<strong>${left}</strong> minutes left to look`)}</span><span>${this.l(`tenggat ${clock(d.end)}, termasuk ${REPAIR} menit untuk memperbaiki`, `deadline ${clock(d.end)}, with ${REPAIR} minutes kept for the repair`)}</span></div>
            <div class="jc-meter ${tone}"><span style="width:${Math.round(100 * (1 - used / span))}%"></span></div></div>
        </div>`;
    },
    jdNotebook(d, r) {
      const clues = r.done.map((x) => d.actions.find((a) => a.id === x)).filter((a) => a && a.clue);
      return `<aside class="jd-notes"><h3>📓 ${this.l("Buku catatan Anda", "Your notebook")}</h3>
          ${clues.length ? `<ol>${clues.map((a, i) => `<li class="${i === clues.length - 1 && r.last === a.id ? "fresh" : ""}">${this.inline(this.t(a.clue))}</li>`).join("")}</ol>` : `<p class="small muted">${this.l("Masih kosong. Petunjuk yang Anda temukan muncul di sini.", "Still empty. The clues you find appear here.")}</p>`}</aside>`;
    },
    jdBrief(story, d) {
      const best = this.jdBest(story.id, d.id);
      return `
        <div class="jd-stage jc-enter" style="background-image:url('${this.jcDeskImg(story, true)}')">
          <div class="jd-title"><span class="jd-tag">${this.l("Hari kerja", "Work day")} · ${this.esc(this.t(d.when))}</span><h1>${this.esc(this.t(d.title))}</h1><p>${this.inline(this.t(d.goal))}</p>
            <button class="btn btn-primary jc-cta" onclick="app.jdStart('${story.id}','${d.id}')">${best ? "↺ " + this.l("Main lagi", "Play again") : "▶ " + this.l("Mulai hari ini", "Start the day")}</button>
            ${best ? `<p class="jd-best">${this.jdStarsHtml(this.jdStars(best))} ${this.l("hasil terbaik", "best result")}: ${best}/100</p>` : ""}
          </div>
        </div>
        <ol class="jd-how jc-enter">
          <li><strong>1. ${this.l("Cari petunjuk", "Look for clues")}</strong><span>${this.l("Setiap langkah memakan waktu. Anda tidak bisa memeriksa semuanya.", "Every step costs time. You cannot check everything.")}</span></li>
          <li><strong>2. ${this.l("Sebutkan penyebabnya", "Name the cause")}</strong><span>${this.l("Berhenti mencari begitu Anda punya bukti. Menebak dengan benar saja tidak cukup.", "Stop looking as soon as you have proof. A lucky guess is not enough.")}</span></li>
          <li><strong>3. ${this.l("Perbaiki dan beri kabar", "Repair and tell people")}</strong><span>${this.l("Pilihan Anda menentukan apa yang terjadi keesokan harinya.", "Your choices decide what happens the next day.")}</span></li>
        </ol>
        <p class="small muted jc-enter">${this.l("Tidak perlu menulis kode. Sekitar 5 menit. Boleh diulang sebanyak yang Anda mau.", "No code needed. About 5 minutes. Play it again as often as you like.")}</p>`;
    },
    jdPlay(story, co, d, r) {
      const id = `'${story.id}','${d.id}'`;
      let say, evidence = "";
      const pending = this.jdPending(d, r);
      if (r.phase === "open") {
        const x = d.opening[Math.min(r.line, d.opening.length - 1)];
        say = this.jdSay(this.jcPerson(co, x.who), x.mood, x.text, `<button class="btn btn-primary btn-sm" onclick="app.jdNext(${id})">${r.line === d.opening.length - 1 ? this.l("Mulai mencari", "Start looking") : this.l("Lanjut ▶", "Next ▶")}</button>`);
      } else if (pending) {
        const it = d.interrupt;
        say = this.jdSay(this.jcPerson(co, it.who), it.mood, it.text, `<div class="jd-answers">${r.order.int.map((k) => `<button class="jd-answer" onclick="app.jdInterrupt(${id},${k})">${this.inline(this.t(it.options[k].text))}</button>`).join("")}</div>`);
      } else if (r.last === "int") {
        const o = d.interrupt.options[r.int];
        say = this.jdSay(this.jcPerson(co, d.interrupt.who), o.ok ? "happy" : "worried", o.reply);
      } else if (r.last) {
        const a = d.actions.find((x) => x.id === r.last);
        if (a.who) say = this.jdSay(this.jcPerson(co, a.who), a.mood || "calm", a.text);
        else say = `<div class="jd-say"><div class="jd-bubble wide" aria-live="polite"><strong>${a.icon} ${this.esc(this.t(a.label))}</strong><p>${this.inline(this.t(a.text))}</p></div></div>`;
        if (a.table) evidence = `<div class="jd-evidence">${this.jdTable(a.table)}</div>`;
      } else {
        const x = d.opening[d.opening.length - 1];
        say = this.jdSay(this.jcPerson(co, x.who), "calm", { id: "Pilih langkah pertama Anda di bawah. Jamnya mulai berjalan.", en: "Choose your first step below. The clock is running." });
      }
      const left = this.jdLeft(d, r);
      const cards = d.actions.map((a) => {
        const used = r.done.includes(a.id), late = !used && a.mins > left;
        const pic = a.who ? this.jcAvatar(this.jcPerson(co, a.who), "", a.mood) : `<span class="jd-icon" aria-hidden="true">${a.icon}</span>`;
        return `<button class="jd-act ${used ? "used" : ""}" ${used || late || pending || r.phase === "open" ? "disabled" : ""} onclick="app.jdAct(${id},'${a.id}')">${pic}<span class="jd-act-label">${this.esc(this.t(a.label))}</span><span class="jd-mins">${used ? (a.clue ? "✓" : "✗ " + this.l("buntu", "dead end")) : late ? this.l("tidak sempat", "no time") : `${a.mins} ${this.l("mnt", "min")}`}</span></button>`;
      }).join("");
      return `
        <div class="jd-stage play" style="background-image:url('${this.jcDeskImg(story, true)}')">${this.jdHud(d, r)}${evidence}${say}</div>
        <div class="jd-cols">
          <section class="jd-acts" aria-label="${this.l("Apa yang Anda lakukan?", "What do you do?")}"><h3>${this.l("Apa yang Anda lakukan?", "What do you do?")}</h3><div class="jd-grid">${cards}</div></section>
          <div class="stack-sm"><div class="jd-goal">🎯 ${this.inline(this.t(d.goal))}</div>${this.jdNotebook(d, r)}
            <button class="btn btn-primary jd-decide" ${r.phase === "open" || pending || !r.done.length ? "disabled" : ""} onclick="app.jdDecide(${id})">${this.l("Saya tahu penyebabnya →", "I know the cause →")}</button></div>
        </div>`;
    },
    jdChoose(story, co, d, r) {
      const id = `'${story.id}','${d.id}'`, part = r.phase, mgr = this.jcPerson(co, co.manager);
      const heads = {
        cause: [this.l("Jadi, apa penyebabnya?", "So, what is the cause?"), this.l("Bandingkan setiap jawaban dengan catatan Anda.", "Hold every answer against your notes.")],
        fix: [this.l("Bagaimana Anda memperbaikinya?", "How do you repair it?"), this.l("Pikirkan juga bulan depan, bukan hanya hari ini.", "Think of next month too, not only of today.")],
        msg: [this.l("Pesan mana yang Anda kirim?", "Which message do you send?"), this.l("Penerimanya bukan orang teknis dan sedang menunggu.", "The reader is not technical, and is waiting.")]
      }[part];
      const said = part === "cause" ? "" : `<div class="jd-chosen"><strong>${this.l("Penyebab yang Anda pilih", "The cause you chose")}:</strong> ${this.inline(this.t(d.causes[r.cause].text))}</div>`;
      return `
        <div class="jd-steps">${["cause", "fix", "msg"].map((k, i) => `<span class="${k === part ? "now" : ["cause", "fix", "msg"].indexOf(part) > i ? "past" : ""}">${i + 1}. ${{ cause: this.l("Penyebab", "Cause"), fix: this.l("Perbaikan", "Repair"), msg: this.l("Pesan", "Message") }[k]}</span>`).join("")}</div>
        <div class="jd-cols">
          <section class="jd-choose">
            <div class="jd-ask">${this.jcFace(mgr, "calm", "jd-face sm")}<div><h2>${heads[0]}</h2><p class="muted">${heads[1]}</p></div></div>
            ${said}
            <div class="jd-options">${r.order[part].map((k) => `<button class="jd-option" onclick="app.jdPick(${id},'${part}',${k})">${this.inline(this.t(d[PARTS[part]][k].text))}</button>`).join("")}</div>
            ${part === "cause" && this.jdLeft(d, r) >= 5 ? `<button class="btn btn-quiet btn-sm" onclick="app.jdBackToWork(${id})">← ${this.l("Belum yakin, cari lagi", "Not sure yet, keep looking")}</button>` : ""}
          </section>
          ${this.jdNotebook(d, r)}
        </div>`;
    },
    jdEnd(story, co, d, r) {
      const id = `'${story.id}','${d.id}'`, s = this.jdScore(d, r), n = this.jdStars(s.total);
      const cause = d.causes[r.cause], fix = d.fixes[r.fix], msg = d.messages[r.msg];
      const reader = this.jcPerson(co, d.opening[0].who), mgr = this.jcPerson(co, co.manager);
      const labels = {
        cause: this.l("Penyebab yang benar", "The right cause"), evidence: this.l("Bukti di catatan Anda", "Proof in your notebook"), fix: this.l("Perbaikan yang tahan lama", "A repair that lasts"),
        msg: this.l("Pesan yang jelas", "A clear message"), visitor: this.l("Tetap tenang saat diganggu", "Calm when interrupted"), time: this.l("Waktu tersisa", "Time left"),
        hold: this.l("Kerusakan tidak dihentikan dulu", "The damage was not stopped first")
      };
      const verdict = [this.l("Ini hari yang berat. Coba lagi dengan catatan Anda.", "That was a hard day. Try again with what you know now."),
        this.l("Hari yang berat, tetapi Anda belajar sesuatu. Coba lagi.", "A hard day, but you learned something. Try again."),
        this.l("Kerja bagus. Masih ada satu dua hal yang bisa lebih baik.", "Good work. One or two things can still be better."),
        this.l("Persis seperti data engineer yang berpengalaman.", "Exactly like an experienced data engineer.")][n];
      return `
        <div class="jd-stage end" style="background-image:url('${this.jcDeskImg(story, n < 2)}')">
          <div class="jd-title"><span class="jd-tag">${this.l("Hari kerja selesai", "End of the work day")}</span>${this.jdStarsHtml(n, true)}<h1>${s.total}/100</h1><p>${verdict}</p></div>
        </div>
        <div class="jd-cols">
          <section class="stack-sm">
            <div class="jd-after ${cause.ok ? "good" : "bad"}"><h3>${cause.ok ? "✓" : "✗"} ${this.l("Penyebab", "The cause")}</h3><p>${this.inline(this.t(cause.why))}</p></div>
            <div class="jd-after ${fix.ok === 2 ? "good" : fix.ok ? "mid" : "bad"}"><h3>📅 ${this.l("Yang terjadi setelah itu", "What happened next")}</h3><p>${this.inline(this.t(fix.result))}</p></div>
            <div class="jc-chat"><div class="jc-chat-body">
              <div class="jc-chat-msg">${this.jcAvatar(reader, "lg", msg.ok === 2 ? "happy" : msg.ok ? "calm" : "worried")}<div><div class="jc-chat-who"><strong>${this.esc(reader.name)}</strong></div><p>${this.inline(this.t(msg.reply))}</p></div></div>
              <div class="jc-chat-msg">${this.jcAvatar(mgr, "lg", n === 3 ? "happy" : "calm")}<div><div class="jc-chat-who"><strong>${this.esc(mgr.name)}</strong> <span>${this.l("ingat ini untuk pekerjaan sungguhan", "remember this for a real job")}</span></div><p><strong>${this.inline(this.t(d.lesson))}</strong> <a href="#/curriculum/${d.mod}">${this.l("Modul", "Module")} ${d.mod.replace("mod-", "").replace("-", ".")}</a></p></div></div>
            </div></div>
            <div class="row" style="gap:8px">
              <button class="btn btn-primary" onclick="app.jcSetTab('inbox');app.go('job-sim','${story.id}')">📥 ${this.l("Ke meja Anda", "Back to your desk")}</button>
              <button class="btn btn-quiet" onclick="app.jdStart(${id})">↺ ${this.l("Main lagi", "Play again")}</button>
            </div>
          </section>
          <aside class="jd-notes"><h3>${this.l("Penilaian", "Your score")}</h3>
            <ul class="jd-score">${s.rows.map(([k, v, max]) => `<li class="${v === max && max ? "full" : v > 0 ? "" : "zero"}"><span>${labels[k]}</span><strong>${max ? `${v}/${max}` : v}</strong></li>`).join("")}</ul>
          </aside>
        </div>`;
    },
    jdRender(story, id) {
      const co = this.jcCo(story.id), d = this.jdDay(story.id, id);
      if (!d) return this.jcRenderDesk(story);
      const r = this.jdRun(story.id, id);
      const phase = r ? r.phase : "brief";
      let body;
      if (!r) body = this.jdBrief(story, d);
      else if (phase === "open" || phase === "play") body = this.jdPlay(story, co, d, r);
      else if (phase === "end") body = this.jdEnd(story, co, d, r);
      else body = this.jdChoose(story, co, d, r);
      setTimeout(() => this.jdAnimate(), 0);
      return `
        <div data-scene="day-${id}-${phase}" class="stack jd">
          ${this.jcTopBar(story, co, `<span class="jc-when-chip">${this.esc(this.t(d.when))}</span><button class="btn btn-quiet btn-sm" onclick="app.jcSetTab('inbox');app.go('job-sim','${story.id}')">← ${this.l("Ke meja Anda", "Back to your desk")}</button>`)}
          ${body}
        </div>`;
    },
    // the clock runs forward, then the new information arrives
    jdAnimate() {
      const el = document.querySelector(".jd-clock");
      const calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      const from = el ? Number(el.dataset.from) : 0, to = el ? Number(el.dataset.to) : 0;
      this._jdFrom = null;
      if (window.Motion && !calm) {
        window.Motion.animate(document.querySelectorAll(".jd-say, .jd-evidence, .jd-notes li.fresh"), { opacity: [0, 1], y: [14, 0] }, { duration: 0.35, delay: window.Motion.stagger(0.12) });
        window.Motion.animate(document.querySelectorAll(".jd-stars.big i.on"), { opacity: [0, 1], scale: [2.2, 1] }, { duration: 0.4, delay: window.Motion.stagger(0.22) });
      }
      if (!el || from >= to || calm) return;
      const t0 = performance.now(), ms = 650;
      el.classList.add("run");
      const tick = (now) => {
        const u = Math.min(1, (now - t0) / ms);
        el.textContent = clock(Math.round(from + (to - from) * u));
        if (u < 1) requestAnimationFrame(tick); else el.classList.remove("run");
      };
      requestAnimationFrame(tick);
    }
  });
})();
