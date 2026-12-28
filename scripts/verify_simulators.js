#!/usr/bin/env node
// Automated CI check for:
//   1. Story-driven Job Career Mode (job-career-data.js + job-career.js)
//   2. Story-driven Panel Interview Loop (interview-sim-data.js + interview-sim.js)
//   3. Live SQLite WASM SQL Arena grading (interview-data.js + vendor/sqljs)
//   4. App helper invariants (import/export key coverage, Traceback Coach, spaced recall)
// Usage: node scripts/verify_simulators.js
"use strict";

const fs = require("fs");
const path = require("path");
const vm = require("vm");
const assert = require("assert");
const initSqlJs = require(path.join(__dirname, "../app/vendor/sqljs/sql-wasm.js"));

const ROOT = path.resolve(__dirname, "..");

function makeSandbox() {
  const store = {};
  const ctx = {
    window: null,
    globalThis: null,
    console,
    Math,
    JSON,
    Array,
    Object,
    String,
    Number,
    Date,
    Set,
    RegExp,
    Error,
    performance: { now: () => 1 },
    scrollTo: () => {},
    setTimeout: () => 0,
    clearTimeout: () => {},
    localStorage: {
      getItem: (k) => (k in store ? store[k] : null),
      setItem: (k, v) => { store[k] = String(v); },
      removeItem: (k) => { delete store[k]; },
      get length() { return Object.keys(store).length; },
      key: (i) => Object.keys(store)[i]
    },
    document: { querySelector: () => null, querySelectorAll: () => [], getElementById: () => null, body: {} },
    location: { hash: "#/interview", protocol: "http:" },
    navigator: { clipboard: { writeText: async () => {} } }
  };
  ctx.window = ctx;
  ctx.globalThis = ctx;
  return ctx;
}

function loadAppClass(ctx) {
  ctx.INTERVIEW_TABS = ["system-design", "sql-arena", "incidents", "silent-bugs", "pr-review", "active-recall", "stakeholder-defense"];
  ctx.TRANSLATIONS = {
    id: { interviewTitle: "Wawancara", interviewSubtitle: "Sub", tabSystemDesign: "SD", tabSqlArena: "SQL", tabIncidents: "Inc" },
    en: { interviewTitle: "Interview", interviewSubtitle: "Sub", tabSystemDesign: "SD", tabSqlArena: "SQL", tabIncidents: "Inc" }
  };
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "app/js/job-sim-data.js"), "utf8"), ctx);
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "app/js/job-sim-warmup.js"), "utf8"), ctx);
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "app/js/job-career-data.js"), "utf8"), ctx);
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "app/js/interview-sim-data.js"), "utf8"), ctx);
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "app/js/interview-data.js"), "utf8"), ctx);

  ctx.DataForgeApp = function DataForgeApp() {
    this.lang = "en";
    this.completedModules = ["mod-0-0", "mod-0-1", "mod-0-3"];
    this.activeInterviewTab = "system-design";
    this.activeInterviewMode = "loop";
    this.jobSimProofs = {};
    this.jobSimGates = {};
  };
  ctx.DataForgeApp.prototype = {
    t: function (o) { return o && typeof o === "object" ? (o[this.lang] || o.id || o.en) : o; },
    l: function (id, en) { return this.lang === "id" ? id : en; },
    esc: (s) => String(s == null ? "" : s),
    inline: (s) => String(s == null ? "" : s),
    md: (s) => String(s == null ? "" : s),
    playTone: () => {},
    recordStudy: () => {},
    renderView: () => {},
    go: (...parts) => { ctx.location.hash = "#/" + parts.join("/"); },
    renderDuelBanner: () => "<duel/>",
    renderInterviewTabContent: function () { return "<arena:" + this.activeInterviewTab + "/>"; },
    renderJobSimWorkspace: () => "<missions/>"
  };

  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "app/js/job-career.js"), "utf8"), ctx);
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "app/js/job-day-data.js"), "utf8"), ctx);
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "app/js/job-day.js"), "utf8"), ctx);
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "app/js/interview-sim.js"), "utf8"), ctx);
}

function testJobCareer(ctx, app) {
  const { COMPANIES } = ctx.JOB_CAREER_DATA;
  const ids = Object.keys(COMPANIES);
  assert(ids.length >= 4, "Expected at least 4 companies in JOB_CAREER_DATA.COMPANIES");

  for (const lang of ["en", "id"]) {
    app.lang = lang;
    ctx.location.hash = "#/job-sim";
    const board = app.renderJobSimView();
    assert(!board.includes("undefined") && !board.includes("NaN"), "Job board clean in " + lang);

    for (const cid of ids) {
      const co = COMPANIES[cid];
      assert(co.people[co.manager], "Valid manager for " + cid);
      app._jc = app._jc || {};
      delete app._jc[cid];
      app.go("job-sim", cid);
      const post = app.renderJobSimView();
      assert(post.includes(co.name) && !post.includes("undefined"), "Posting renders for " + cid);

      app.jcSetStage(cid, "apply");
      const applyHtml = app.renderJobSimView();
      assert(!applyHtml.includes("undefined"), "Apply stage renders for " + cid);

      app.jcApply(cid);
      app.jcSetStage(cid, "interview");
      const iv = app.renderJobSimView();
      assert(iv.length > 100 && !iv.includes("undefined"), "Interview scene renders for " + cid);

      for (let q = 0; q < co.interview.questions.length; q++) {
        app.jcAnswer(cid, q, 0);
      }
      app.jcSetStage(cid, "offer");
      const offerHtml = app.renderJobSimView();
      assert(!offerHtml.includes("NaN") && !offerHtml.includes("undefined"), "Offer renders for " + cid);

      app.jcSign(cid);
      app.jcSetStage(cid, "day1");
      const day1Html = app.renderJobSimView();
      assert(day1Html.length > 100 && !day1Html.includes("NaN") && !day1Html.includes("undefined"), "Day 1 renders for " + cid);

      app.jcNextLine(cid);
      app.jcSetStage(cid, "desk");
      const deskHtml = app.renderJobSimView();
      assert(deskHtml.length > 100 && !deskHtml.includes("undefined"), "Desk renders for " + cid);
    }
  }
  console.log(`Job Career Mode verified: ${ids.length} companies x 2 languages`);
}

// Every picture that a scene names must be in app/img
function assertPictures(html, where) {
  for (const m of html.matchAll(/img\/[\w/.-]+\.(?:webp|mp4)/g)) assert(fs.existsSync(path.join(ROOT, "app", m[0])), `${where}: missing picture ${m[0]}`);
}

// Plays every work day well, badly, and out of order; the texts must be complete in both languages
function testWorkDays(ctx, app) {
  const { DAYS } = ctx.JOB_DAY_DATA, { COMPANIES } = ctx.JOB_CAREER_DATA;
  const stories = ctx.JOB_SIM_DATA.stories;
  const show = (where) => { const h = app.renderJobSimView(); assert(!/undefined|NaN|\[object/.test(h), "Clean page: " + where); assertPictures(h, where); return h; };
  let n = 0;
  for (const cid of Object.keys(COMPANIES)) {
    assert(DAYS[cid] && DAYS[cid].map((d) => d.id).join() === "d1,d2", "Two work days for " + cid);
    const co = COMPANIES[cid], story = stories.find((s) => s.id === cid);
    for (const d of DAYS[cid]) {
      n += 1;
      (function texts(o, at) {
        if (!o || typeof o !== "object") return;
        if ("id" in o && "en" in o) { assert(o.id && o.en && o.id !== o.en, `Both languages at ${at}`); assert(!/\u2014/.test(o.id + o.en), `No em dash at ${at}`); return; }
        for (const k of Object.keys(o)) if (k !== "table") texts(o[k], `${at}.${k}`);
      })(d, `${cid}.${d.id}`);
      for (const p of [...d.opening, ...d.actions.filter((a) => a.who), d.interrupt]) assert(co.people[p.who], `Known person ${p.who} in ${cid}.${d.id}`);
      for (const k of ["causes", "fixes", "messages"]) {
        assert(d[k].filter((o) => o.ok === 2).length === 1 && d[k].some((o) => o.ok === 0), `One best answer in ${cid}.${d.id}.${k}`);
        for (const lang of ["id", "en"]) { const L = d[k].map((o) => o.text[lang].length); assert(Math.max(...L) / Math.min(...L) < 1.4, `Answers of similar length in ${cid}.${d.id}.${k}.${lang}: ${L}`); }
      }
      const budget = d.end - 20 - d.start, all = d.actions.reduce((s, a) => s + a.mins, 0), keys = d.actions.filter((a) => a.key);
      assert(all > budget, `${cid}.${d.id}: there must be too little time for everything`);
      assert(keys.length >= 2 && keys.reduce((s, a) => s + a.mins, 0) + 3 <= budget * 0.75, `${cid}.${d.id}: the proof must fit in the time`);

      for (const lang of ["en", "id"]) {
        app.lang = lang;
        app._jc = {}; app.jobSimProofs = {};
        app.jcState(cid).stage = "desk";
        assert(app.jdUnlocked(story, "d1") && !app.jdUnlocked(story, "d2"), "Only day one is open at the start");
        app.go("job-sim", cid, d.id);
        show(`${cid}.${d.id} brief`);
        const run = () => app.jdRun(cid, d.id), pick = (part, list, ok) => app.jdPick(cid, d.id, part, list.findIndex((o) => o.ok === ok));
        const visitor = (ok) => { if (app.jdPending(d, run())) { show("visitor"); app.jdInterrupt(cid, d.id, d.interrupt.options.findIndex((o) => o.ok === ok)); show("reply"); } };
        const start = () => { app.jdStart(cid, d.id); d.opening.forEach(() => { show("opening"); app.jdNext(cid, d.id); }); };

        // a good day: stop the damage, find the proof, decide well
        start();
        for (const a of d.actions.filter((x) => x.hold || x.key)) { visitor(2); app.jdAct(cid, d.id, a.id); show(`${cid}.${d.id} ${a.id}`); }
        visitor(2); app.jdDecide(cid, d.id); show("cause"); pick("cause", d.causes, 2); show("fix"); pick("fix", d.fixes, 2); show("message"); pick("msg", d.messages, 2); show("end");
        const best = app.jdBest(cid, d.id);
        assert(best >= 95, `A good day in ${cid}.${d.id} gets 3 stars, got ${best}`);
        assert(app.jdTrust(cid) === 6, "A good day raises trust");

        // a bad day: only dead ends, then guess wrong; cheating by skipping steps does nothing
        start();
        app.jdPick(cid, d.id, "msg", 0); assert(run().phase === "play", "No jumping to the end");
        app.jdDecide(cid, d.id);
        assert(run().phase === "cause", "Deciding is possible"); app.jdBackToWork(cid, d.id);
        for (const a of d.actions.filter((x) => !x.key && !x.hold)) { visitor(0); app.jdAct(cid, d.id, a.id); show("dead end"); }
        const t = run().t; app.jdAct(cid, d.id, run().done[0]); assert(run().t === t, "The same step does not count twice");
        assert(app.jdLeft(d, run()) >= -3, "The clock cannot run past the time for the repair");
        visitor(0); app.jdDecide(cid, d.id); pick("cause", d.causes, 0); pick("fix", d.fixes, 0); pick("msg", d.messages, 0); show("bad end");
        const low = app.jdScore(d, run()).total;
        assert(low < 20, `A bad day in ${cid}.${d.id} scores low, got ${low}`);
        assert(app.jdBest(cid, d.id) === best, "The best result is kept");

        // guessing right without looking is not enough for three stars
        start(); app.jdDecide(cid, d.id); pick("cause", d.causes, 2); pick("fix", d.fixes, 2); pick("msg", d.messages, 2);
        assert(app.jdStars(app.jdScore(d, run()).total) < 3 || d.actions.every((a) => !a.key), `Guessing in ${cid}.${d.id} must not give 3 stars`);
      }
    }
    // the interview can be lost, and tried again
    for (const lang of ["en", "id"]) {
      app.lang = lang; app._jc = {}; app.go("job-sim", cid); app.jcApply(cid); app.jcSetStage(cid, "interview");
      co.interview.questions.forEach((q, k) => app.jcAnswer(cid, k, q.options.findIndex((o) => !o.good)));
      assert(show("lost interview").includes("'rejected'"), "Weak answers lead to a rejection in " + cid);
      app.jcSetStage(cid, "rejected"); show("rejection letter"); app.jcRetryInterview(cid);
      co.interview.questions.forEach((q, k) => app.jcAnswer(cid, k, q.options.findIndex((o) => o.good)));
      assert(show("won interview").includes("'offer'"), "Good answers lead to an offer in " + cid);
      for (const st of ["posting", "apply", "offer", "signed", "day1", "desk"]) { app.jcSetStage(cid, st); show(`${cid} ${st}`); }
      for (const tab of ["inbox", "board", "team", "career"]) { app.jcTab = tab; show(`${cid} ${tab}`); }
      app.jcTab = "inbox";
    }
  }
  console.log(`Work days verified: ${n} days x 2 languages, played well, badly and by guessing`);
}

function testInterviewSim(ctx, app) {
  const { COMPETENCIES, TRACKS } = ctx.INTERVIEW_SIM_DATA;
  assert(COMPETENCIES.length === 4 && TRACKS.length === 3, "Expected 4 competencies and 3 interview tracks");

  for (const lang of ["en", "id"]) {
    app.lang = lang;
    app.activeInterviewMode = "loop";
    ctx.location.hash = "#/interview";
    const lobby = app.renderInterviewView();
    assert(!lobby.includes("undefined") && !lobby.includes("NaN"), "Interview lobby clean in " + lang);

    for (const tr of TRACKS) {
      assert(tr.people[tr.screening.who], "Valid recruiter in " + tr.id);
      assert(tr.rounds.length === 3, "3 rounds in " + tr.id);

      app.isRestartTrack(tr.id);
      app.isOpenTrack(tr.id);
      const prep = app.renderInterviewView();
      assert(prep.includes(tr.company) && !prep.includes("undefined"), "Prep clean for " + tr.id);

      app.isPickPitch(tr.id, tr.screening.pitches.findIndex((p) => p.good));
      app.isStartCall(tr.id);
      tr.rounds.forEach((r, ri) => {
        assert(tr.people[r.who], "Valid speaker " + r.who);
        const callHtml = app.renderInterviewView();
        assertPictures(callHtml, "interview call");
        assert(callHtml.includes(tr.people[r.who].name) && !callHtml.includes("undefined"), "Call clean for " + r.id);
        app.isAnswerStep(tr.id, ri, "initial", r.initial.options.findIndex((o) => o.good));
        app.isAnswerStep(tr.id, ri, "followup", r.followup.options.findIndex((o) => o.good));
        app.isNextRound(tr.id);
      });

      const goodScore = app.isComputeSignals(tr, app.isState(tr.id)).total;
      assert(goodScore >= 75, `Optimal path for ${tr.id} scored ${goodScore}, expected >= 75`);
      const debriefHtml = app.renderInterviewView();
      assert(!debriefHtml.includes("NaN") && !debriefHtml.includes("undefined"), "Debrief clean for " + tr.id);

      app.isRestartTrack(tr.id);
      app.isPickPitch(tr.id, tr.screening.pitches.findIndex((p) => !p.good));
      app.isStartCall(tr.id);
      tr.rounds.forEach((r, ri) => {
        app.isAnswerStep(tr.id, ri, "initial", r.initial.options.findIndex((o) => !o.good));
        app.isAnswerStep(tr.id, ri, "followup", r.followup.options.findIndex((o) => !o.good));
        app.isNextRound(tr.id);
      });
      const badScore = app.isComputeSignals(tr, app.isState(tr.id)).total;
      assert(badScore < 70, `Weak path for ${tr.id} scored ${badScore}, expected < 70`);
    }

    app.isSetMode("arena");
    const arenaHtml = app.renderInterviewView();
    assert(arenaHtml.includes("<arena:system-design/>") && arenaHtml.includes("<duel/>"), "Arena fallback works in " + lang);
    app.isSetMode("loop");
  }
  console.log(`Interview Loop Simulator verified: ${TRACKS.length} tracks x 2 languages`);
}

async function testSqlArena(ctx) {
  const probs = ctx.INTERVIEW_DATA.sqlArenaProblems;
  assert(probs.length === 4, "Expected 4 sqlArenaProblems");
  const SQL = await initSqlJs({ locateFile: (f) => path.join(ROOT, "app/vendor/sqljs", f) });
  const norm = (rows) => rows.map((r) => JSON.stringify(r.map((v) => (typeof v === "number" ? Math.round(v * 100) / 100 : v)))).sort();

  for (const p of probs) {
    assert(p.sandboxSetup && p.sandboxAdversarial && p.sqliteSolutionSql, "Missing SQLite sandbox fields on " + p.id);
    const db1 = new SQL.Database();
    db1.exec(p.sandboxSetup);
    const mainRes = db1.exec(p.sqliteSolutionSql);
    db1.close();
    assert(mainRes.length === 1 && mainRes[0].values.length > 0, "Main SQLite run empty on " + p.id);

    const db2 = new SQL.Database();
    db2.exec(p.sandboxSetup + "\n" + p.sandboxAdversarial);
    const advRes = db2.exec(p.sqliteSolutionSql);
    db2.close();
    assert(advRes.length === 1 && advRes[0].values.length > 0, "Adversarial SQLite run empty on " + p.id);

    const dbBad = new SQL.Database();
    dbBad.exec(p.sandboxSetup);
    const badRes = dbBad.exec("SELECT 1;");
    dbBad.close();
    const sameCols = badRes[0].columns.length === mainRes[0].columns.length;
    const sameRows = sameCols && JSON.stringify(norm(badRes[0].values)) === JSON.stringify(norm(mainRes[0].values));
    assert(!sameRows, "Bad query incorrectly matched reference on " + p.id);
  }
  console.log(`Live SQL Arena verified in SQLite WASM: ${probs.length} problems x main + hostile checks`);
}

function testAppHelpers() {
  const appSrc = fs.readFileSync(path.join(ROOT, "app/js/app.js"), "utf8");
  const impStart = appSrc.indexOf("importProgress(");
  assert(impStart > -1, "importProgress missing in app.js");
  const impBlock = appSrc.slice(impStart, impStart + 4500);
  for (const key of ["df_py_done", "df_sql_done", "df_drills", "df_drill_code", "df_job_career", "df_interview_sim"]) {
    assert(appSrc.includes(`"${key}"`), `Missing persistence key ${key} in app.js`);
    assert(impBlock.includes(key), `importProgress missing sync for ${key}`);
  }
  assert(appSrc.includes("pyFriendlyError(") && appSrc.includes("sqlStartWarm("), "Missing Traceback Coach or SQL warmup in app.js");
  console.log("App helper & import/export sync verified");
}

(async () => {
  const ctx = makeSandbox();
  loadAppClass(ctx);
  const app = new ctx.DataForgeApp();
  ctx.window.app = app;

  testJobCareer(ctx, app);
  testWorkDays(ctx, app);
  testInterviewSim(ctx, app);
  await testSqlArena(ctx);
  testAppHelpers();
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
