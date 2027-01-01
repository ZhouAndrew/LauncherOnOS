import test from "node:test";
import assert from "node:assert/strict";
import { briefingDue, briefingPages, dayCapacity, previewRestore, switchIntent } from "../src/application/daily-workflow.mjs";
import { initExecution, setShelved, startWork } from "../src/application/execution.mjs";
import { normalizeSettings } from "../src/application/settings.mjs";
const H = 3600, day = "2026-12-27", start = Date.parse(day + "T00:00:00Z") / 1000;
const time = n => start + n * H;
const task = (key, extra = {}) => ({ key, id: key, calendarId: "source", title: key, status: "NEEDS-ACTION",
  completed: false, percent: 0, estimate: H, start: null, due: null, ...extra });
const block = (s, e, extra = {}) => ({ start: time(s), end: time(e), calendarId: "fixed", busy: true,
  status: "CONFIRMED", ...extra });
function fixture() {
  const settings = normalizeSettings({ target: "plan", policy: "split", minimum: 600 });
  const state = { bindings: {}, history: {}, slotDecisions: {}, continuations: {} };
  initExecution(state);
  const tasks = [task("a", { due: time(11) }), task("b", { due: time(-1) }), task("c"), task("s", { estimate: 2 * H })];
  setShelved(state, tasks[3], true, time(8));
  const input = { windows: [block(9, 12), block(11, 13)], events: [block(10, 11), block(10.5, 11.5)],
    protectedSlots: [block(12, 12.5, { id: "booked", planId: "p", taskKey: "c", ordinal: 1 })],
    legacySlots: [], rows: tasks.map(t => ({ ...t, shelved: t.key === "s" })), universe: tasks,
    tasks: tasks.slice(0, 3), sourceUnavailable: false, linkedEventKeys: new Set(), awaitingDecision: new Set() };
  const plan = { id: "p", day, confirmed: true, settings };
  return { input, state, plan, settings, tasks, now: time(9), clock: { values: [start, time(24)] } };
}
test("daily briefing is due at agreed time and no repeated completed/skipped prompts", () => {
  assert.equal(briefingDue(null, day, 9, 10), false);
  for (const status of ["done", "skipped"]) assert.equal(briefingDue({day,status},day,10,10),false);
  assert.equal(briefingDue({day,status:"open",snoozeUntil:20},day,19,10),false);
  assert.equal(briefingDue({day,status:"open",snoozeUntil:20},day,20,10),true);
  assert.equal(briefingDue({day:"2026-12-26",status:"done"},day,10,10),true);
});
test("actual capacity excludes elapsed time, overlapping windows/busy events and bookings", () => {
  const f = fixture();
  const c = dayCapacity({ ...f, start, end: time(24), now: time(9.5) });
  assert.equal(c.capacitySeconds, 2*H);
  assert.equal(c.bookedSeconds, H/2);
  assert.equal(c.unallocatedSeconds, 1.5*H);
});
test("offline/unavailable source is unknown, not zero free time", () => {
  const f = fixture(); f.input.sourceUnavailable = true;
  assert.equal(dayCapacity({ ...f, start, end: time(24) }).unallocatedSeconds,null);
});
test("dynamic pages are ordered, shelf not normal queue, future booked task is shown", () => {
  const f = fixture();
  const pages = briefingPages(f);
  assert.deepEqual(pages.map(p=>p.id),["events","overdue","today","shelved","new-arrangements","availability","review-plan"]);
  assert.deepEqual(pages.find(p=>p.id==="today").items.map(t=>t.key),["a","c"]);
  assert.deepEqual(pages.find(p=>p.id==="shelved").items.map(t=>t.key),["s"]);
});
test("current work and pending decisions are visible; capacity flagged provisional", () => {
  const f = fixture();
  startWork(f.state, {uid:"a-slot",last:block(9,10)}, f.tasks[0], time(9));
  const pages = briefingPages({...f,attention:{decisions:[{id:"old"}]}});
  assert.equal(pages[1].id,"review-actual");
  assert.equal(pages[1].work.key,"a");
  assert.equal(pages.find(p=>p.id==="availability").capacity.provisional,true);
});
test("restore preview uses existing scheduling engine, does not unshelve or move others", () => {
  const f = fixture();
  const before = structuredClone(f.state);
  const draft = previewRestore({...f,task:f.tasks[3],seconds:2*H,earliest:time(9.5)});
  assert.equal(draft.canConfirm,true);
  assert.equal(draft.bookedSeconds,1.5*H);
  assert.equal(draft.remainingSeconds,H/2);
  assert.deepEqual(f.state,before);
  assert.ok(draft.segments.every(slot => slot.taskKey==="s"));
});
test("exact restore time conflicts with busy event; no changes", () => {
  const f = fixture();
  const draft = previewRestore({...f,task:f.tasks[3],seconds:2*H,earliest:time(9.25),
    scope:{start:time(10),end:time(11),exact:true}});
  assert.equal(draft.exactConflict,true);
  assert.equal(draft.canConfirm,false);
  assert.equal(draft.bookedSeconds,0);
});
test("exact partial slot explicitly retains remaining work", () => {
  const f = fixture();
  const draft = previewRestore({...f,task:f.tasks[3],seconds:2*H,earliest:time(9.25),
    scope:{start:time(11.5),end:time(12),exact:true}});
  assert.equal(draft.canConfirm,true);
  assert.equal(draft.bookedSeconds,H/2);
  assert.equal(draft.remainingSeconds,1.5*H);
});
test("changed calendar affects restore signature", () => {
  const f = fixture();
  const req = {...f,task:f.tasks[3],seconds:2*H,earliest:time(9.25)};
  const before = previewRestore(req);
  f.input.events.push(block(11.5,12));
  assert.notEqual(previewRestore(req).signature,before.signature);
});
test("stale shelf, outside filter and unreleased bookings cannot be restored", () => {
  const f = fixture(); const req = {...f,task:f.tasks[3],seconds:2*H,earliest:time(9.25)};
  assert.throws(()=>previewRestore({...req,task:task("s",{status:"IN-PROCESS"})}),/状态已变化/);
  f.input.rows=f.input.rows.filter(t=>t.key!=="s");
  assert.throws(()=>previewRestore(req),/筛选/);
  f.input.rows.push(f.tasks[3]);
  f.input.protectedSlots.push(block(12.5,13,{taskKey:"s",planId:"p"}));
  assert.throws(()=>previewRestore(req),/未释放/);
});
test("switch requires old task disposition and non-overlapping real times", () => {
  const f = fixture();
  startWork(f.state,{uid:"a-slot",last:block(9,10)},f.tasks[0],time(9));
  const req={state:f.state,target:f.tasks[3],now:time(9.5),actualStart:time(9.5),actualEnd:time(9.5)};
  assert.throws(()=>switchIntent(req),/上一项/);
  assert.throws(()=>switchIntent({...req,action:"pause",actualEnd:time(9.6)}),/不能重叠/);
  const before=structuredClone(f.state);
  const next=switchIntent({...req,action:"pause",oldProgress:25,remainingSeconds:H});
  assert.equal(next.old.key,"a");
  assert.equal(next.next.restoreShelf,true);
  assert.deepEqual(f.state,before);
});
test("choosing same active task keeps its existing session, not duplicate counting", () => {
  const f = fixture();
  startWork(f.state,{uid:"a-slot",last:block(9,10)},f.tasks[0],time(9));
  assert.deepEqual(switchIntent({state:f.state,target:f.tasks[0],now:time(9.5),actualStart:time(9.5)}),
    {kind:"keep-current",id:"a-slot"});
});
test("cache-only budget remains a forecast", () => {
  const f = fixture();
  assert.equal(dayCapacity({...f,start,end:time(24),cacheOnly:true}).provisional,true);
});
test("startNext retains the existing skip-started-window policy in restoration", () => {
  const f = fixture(); f.plan.settings.startNext = true;
  const result=previewRestore({...f,task:f.tasks[3],seconds:H,earliest:time(9.5)});
  assert.equal(result.canConfirm,false);
  assert.equal(result.remainingSeconds,H);
});
test("a shelf outside the current native filter stays visible without becoming eligible", () => {
  const f = fixture(); f.input.rows=f.input.rows.filter(t=>t.key!=="s");
  const page=briefingPages(f).find(p=>p.id==="shelved");
  assert.equal(page.items[0].outsideFilter,true);
});
test("actual time already recorded blocks retrospective overlap", () => {
  const f = fixture();
  f.state.workRecords.logged={taskKey:"a",sessions:[{start:time(9),end:time(9.5)}]};
  assert.throws(()=>switchIntent({state:f.state,target:f.tasks[1],now:time(10),actualStart:time(9.25)}),/已有实际记录重叠/);
});
test("unknown remaining estimate is allowed in a switch but not fabricated in a booking", () => {
  const f = fixture();
  assert.equal(switchIntent({state:f.state,target:f.tasks[1],now:time(9),actualStart:time(9)}).old,null);
  assert.throws(()=>previewRestore({...f,task:f.tasks[3],seconds:null,earliest:time(9.25)}),/剩余耗时/);
});
test("past-deadline bookings are exposed as a warning, never silently treated as on time", () => {
  const f = fixture();
  const result=previewRestore({...f,task:{...f.tasks[3],due:time(10)},seconds:2*H,earliest:time(9.5)});
  assert.equal(result.afterDueSeconds,H);
  assert.ok(result.canConfirm);
});
