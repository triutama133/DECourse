// The moving lesson animations: every picture of every step, in both modes and both languages.
//   node scripts/test_lesson_scenes.js
const fs = require("fs"), path = require("path"), vm = require("vm");
const ROOT = path.resolve(__dirname, "..");
global.window = {};
for (const f of ["curriculum-data.js", "lesson-scenes.js"]) vm.runInThisContext(fs.readFileSync(path.join(ROOT, "app/js", f), "utf8"), { filename: f });
const { SCENES, W, H, stage } = window.LessonScenes;
const modules = window.CURRICULUM_DATA.flatMap((x) => x.modules);
let bad = 0, pictures = 0;
const fail = (where, msg) => { bad++; console.log(`✗ ${where}: ${msg}`); };
// rough width of a text at 12.5px (wide letters and pictures count more)
const width = (s) => [...String(s)].reduce((n, c) => n + (/[\u{2190}-\u{1FAFF}]/u.test(c) ? 13 : /[A-Z_@%&mw]/.test(c) ? 8.6 : /[ilj.,:;|'!()\s]/.test(c) ? 3.9 : 6.9), 0);
const lang = { id: (id) => id, en: (_, en) => en };
const placed = new Set();
// a word that the title of the lesson must have: when lessons move, the animation must move with them
const ABOUT = {
  "anim-row-vs-column": /two kinds of database|Parquet|Rows versus columns/, "anim-btree-vs-scan": /EXPLAIN|Indexes/,
  "anim-idempotent-retry": /idempotency|Incremental|survives/i, "anim-scd2-asof": /Slowly changing/, "anim-api-checkpoint": /checkpoint/i,
  "anim-parquet-zonemap": /Parquet file|zone maps/, "anim-iceberg-atomic": /Iceberg|concurrent writers/, "anim-spark-shuffle": /MapReduce|wide|shuffles|skew/,
  "anim-kafka-cdc": /offsets|consumers|Change data capture/, "anim-watermark-window": /Watermarks/, "anim-mpp-colocated-join": /distribution and joins/,
  "anim-warehouse-autosuspend": /Cost|spend your money/, "anim-cloud-network-egress": /network/
};

for (const sc of SCENES) {
  for (const p of sc.placements) {
    const m = modules.find((x) => x.id === p.modId);
    if (!m || !m.lessons[p.lessonIdx]) fail(sc.id, `no lesson ${p.modId} ${p.lessonIdx}`);
    else if (!ABOUT[sc.id] || !ABOUT[sc.id].test(m.lessons[p.lessonIdx].title.en)) fail(sc.id, `is in the wrong lesson: ${p.modId} "${m.lessons[p.lessonIdx].title.en}"`);
    placed.add(`${p.modId}/${p.lessonIdx}`);
  }
  const ends = [];
  for (const mode of sc.modes) {
    const shape = {};
    for (const [lg, l] of Object.entries(lang)) {
      const steps = sc.build(l, mode.id);
      shape[lg] = steps;
      if (steps.length !== 4) fail(sc.id, `${mode.id} has ${steps.length} steps`);
      let before = null;
      const seen = new Map();
      let moves = 0;
      steps.forEach((s, i) => {
        const at = `${sc.id} ${mode.id} ${lg} step ${i + 1}`;
        if (!s.t || !s.d || s.d.length > 230) fail(at, `text missing or too long (${s.d && s.d.length})`);
        if (/[—–] /.test(s.t + s.d)) fail(at, "long dash in the text");
        s.beats.forEach((b, j) => {
          pictures++;
          const map = stage(b);
          for (const [k, e] of map) {
            const w = at + ` picture ${j + 1} "${k}"`;
            if ([e.x, e.y].some((v) => !Number.isFinite(v))) fail(w, "no place");
            if (e.x < 0 || e.y < 0 || e.x > W || e.y > H || (e.w && (e.x + e.w > W || e.y + e.h > H))) fail(w, `outside the stage: ${e.x},${e.y},${e.w},${e.h}`);
            if (e.type === "img" && !fs.existsSync(path.join(ROOT, `app/img/props/${e.name}.webp`))) fail(w, "no picture " + e.name);
            for (const t of e.lines || []) {
              if (/undefined|NaN|—/.test(t)) fail(w, `wrong text: ${t}`);
              if (e.type === "card" && width(t) > e.w - 4) fail(w, `text too wide (${Math.round(width(t))} in ${e.w}): ${t}`);
              if (e.type === "tx") {
                const tw = width(t), x0 = e.anchor === "end" ? e.x - tw : e.anchor === "middle" ? e.x - tw / 2 : e.x;
                if (x0 < 0 || x0 + tw > W) fail(w, `text leaves the stage: ${t}`);
              }
            }
            const o = seen.get(k);
            if (o && (o.x !== e.x || o.y !== e.y || o.w !== e.w)) moves++;
            if (e.from && !(before && before.has(k))) moves++;
            seen.set(k, e);
          }
          before = map;
        });
      });
      if (!moves) fail(`${sc.id} ${mode.id}`, "nothing moves");
      const last = stage(steps[3].beats[steps[3].beats.length - 1]).get("res");
      if (!last) fail(`${sc.id} ${mode.id}`, "no result at the end"); else if (lg === "en") ends.push(last.lines[0] + last.tone);
    }
    shape.id.forEach((s, i) => { if (s.d === shape.en[i].d) fail(`${sc.id} ${mode.id} step ${i + 1}`, "the same text in both languages"); if (s.beats.length !== shape.en[i].beats.length) fail(sc.id, "different pictures per language"); });
  }
  if (ends.length !== 2 || !/good$/.test(ends[0]) || !/bad$/.test(ends[1])) fail(sc.id, "the first mode must end well and the second badly: " + ends.join(" | "));
}
console.log(`${SCENES.length} moving animations in ${placed.size} lessons, ${pictures} pictures checked, ${bad} problems`);
process.exit(bad ? 1 : 0);
