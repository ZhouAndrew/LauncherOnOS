// Proposed thin, read-only workflow layer for Task Planner 0.1.50.
// No timers, storage, provider writes, new scheduling engine or external deps.
import { currentWork, isShelved, lifecycle, terminal } from "./execution.mjs";
import { availabilityWindows, belongsToPlan, busyEvents, lockedSegments, scheduleFor } from "./reconcile.mjs";
import { freeIntervals, positive } from "../generated/planner.js";

const validInterval = x => Number.isSafeInteger(x?.start) &&
  Number.isSafeInteger(x?.end) && x.start < x.end;
const overlaps = (x, start, end) => validInterval(x) && x.end > start && x.start < end;
const total = intervals => intervals.reduce((sum, x) => sum + x.end - x.start, 0);
const pendingTask = t => !terminal(t);

// The existing maintenance alarm supplies day/now. This only decides whether
// to present an offer. Opening/closing a tab is not marking the briefing done.
export function briefingDue(record, day, now, allowedFrom, enabled = true) {
  if (!enabled || now < allowedFrom) return false;
  if (record?.day !== day) return true;
  return !["done", "skipped"].includes(record.status) &&
    !(Number.isSafeInteger(record.snoozeUntil) && now < record.snoozeUntil);
}

// All budget values are forecasts, not promises. Free windows come from the
// same settings/policy as the actual scheduler; do not count overlapping events
// or time before now twice. Current open work without an actual end is uncertain.
export function dayCapacity({ input, settings, start, end, now, work, cacheOnly = false }) {
  if (!validInterval({ start, end })) throw Error("无效日期范围");
  if (input.sourceUnavailable) return { known: false, unallocatedSeconds: null, windows: [], provisional: true };
  const windows = availabilityWindows(input.windows.filter(validInterval), start, end);
  const busy = busyEvents(input, settings).filter(validInterval);
  const booked = [...(input.protectedSlots ?? []), ...(input.legacySlots ?? [])].filter(validInterval);
  const from = Math.max(start, now);
  const freeBeforeBookings = freeIntervals(windows, busy, from, settings.startNext);
  const unallocated = freeIntervals(windows, [...busy, ...booked], from, settings.startNext);
  return { known: true, capacitySeconds: total(freeBeforeBookings),
    bookedSeconds: total(freeBeforeBookings) - total(unallocated),
    unallocatedSeconds: total(unallocated), windows: unallocated,
    provisional: Boolean(work || cacheOnly), startNext: Boolean(settings.startNext) };
}

// Page IDs are stable; no per-page database. Display data respects the native
// task filter, while current work and outstanding decisions remain visible.
export function briefingPages({ input, settings, state, clock, now, attention = {}, starts = [], cacheOnly = false }) {
  const [start, end] = clock.values;
  const work = currentWork(state);
  const events = input.events.filter(e => e.status !== "CANCELLED" && overlaps(e, start, end));
  const rows = input.rows.filter(pendingTask);
  const slots = [...(input.protectedSlots ?? []), ...(input.legacySlots ?? [])]
    .filter(e => overlaps(e, start, end));
  const bookedKeys = new Set(slots.map(e => e.taskKey));
  const ordinary = rows.filter(t => !isShelved(state, t.key));
  const overdue = ordinary.filter(t => t.due != null && t.due < start);
  const today = ordinary.filter(t => !overdue.includes(t) &&
    (bookedKeys.has(t.key) || (t.due != null && t.due < end) ||
      (t.start != null && t.start >= start && t.start < end)));
  const others = ordinary.filter(t => !overdue.includes(t) && !today.includes(t));
  const shelf = Object.entries(state.shelved ?? {}).map(([key, record]) => {
    const row = input.universe.find(t => t.key === key);
    // Lack of a row may mean the current native filter/source read omitted it.
    return { key, title: row?.title ?? record.title, ref: record.ref,
      due: row?.due ?? null, seconds: state.continuations?.[key]?.seconds ??
        row?.estimate ?? settings.fallback ?? null, outsideFilter: !rows.some(t => t.key === key) };
  });
  return [
    { id: "events", items: events, plannedSlots: slots },
    ...(work || attention.decisions?.length || starts.length ?
      [{ id: "review-actual", work, decisions: attention.decisions ?? [], starts }] : []),
    ...(overdue.length ? [{ id: "overdue", items: overdue }] : []),
    { id: "today", items: today },
    ...(others.length ? [{ id: "other-tasks", items: others }] : []),
    ...(attention.queued?.length ? [{ id: "queued", items: attention.queued }] : []),
    ...(shelf.length ? [{ id: "shelved", items: shelf }] : []),
    { id: "new-arrangements" },
    { id: "availability", capacity: dayCapacity({ input, settings, start, end, now, work, cacheOnly }) },
    { id: "review-plan" },
  ];
}

// Shared preview gate for a targeted restoration. Pass an authoritative native
// task (getTask(ref, true)) and a fresh readInputs result. This NEVER unshelves.
// Existing plan stays intact: use the same scheduleFor as buildQueueReview.
// Explicit remaining seconds avoids silently treating elapsed time as progress.
export function previewRestore({ state, input, plan, task, seconds, earliest, now, scope = null }) {
  if (!plan?.confirmed || !plan.settings.enabled) throw Error("请先预览并确认普通计划");
  if (!task || terminal(task) || !isShelved(state, task.key)) throw Error("搁置任务已变化");
  if (state.shelved[task.key].lifecycle !== lifecycle(task)) throw Error("任务状态已变化，请刷新后重试");
  if (!input.rows.some(row => row.key === task.key)) throw Error("任务不在当前筛选中，请先调整筛选");
  if (input.sourceUnavailable) throw Error("可用时段来源不可用");
  if (!positive(seconds) || !Number.isSafeInteger(earliest) || earliest <= now ||
      !Number.isSafeInteger(earliest + seconds)) throw Error("请确认有效的剩余耗时与最早开始时间");
  if (state.currentWorkId === task.key || input.awaitingDecision?.has(task.key))
    throw Error("请先确认该任务的实际执行状态");
  if ((input.protectedSlots ?? []).some(slot => slot.taskKey === task.key && slot.end > now))
    throw Error("搁置任务尚有未释放的计划时段，请先重试日历更新");
  if (scope && (!validInterval(scope) || scope.start < earliest || (scope.exact && scope.end - scope.start > seconds)))
    throw Error("无效的指定时段");

  const locked = lockedSegments(state, plan, now);
  const ids = new Set(locked.map(event => event.id));
  locked.push(...(input.protectedSlots ?? []).filter(event =>
    belongsToPlan(event, plan) && !ids.has(event.id)));
  const scheduleStart = task.start ?? (state.postponedUntil?.[task.key] === task.due ? task.due : null);
  const revived = { ...task, shelved: false, scheduleStart,
    continuation: { seconds, after: Number.MAX_SAFE_INTEGER } };
  // Do not move fixed events or existing bookings. Scope is a search window;
  // exact is an optional user request for a single explicit segment.
  const eligibleWindows = availabilityWindows(input.windows, -Infinity, Infinity)
    .filter(w => !plan.settings.startNext || w.start >= earliest);
  const windows = scope ? availabilityWindows(eligibleWindows, scope.start, scope.end) : eligibleWindows;
  const requested = scope?.exact ? scope.end - scope.start : seconds;
  const projected = { ...input, windows,
    tasks: [{ ...revived, continuation: { ...revived.continuation, seconds: requested } }] };
  const result = scheduleFor(projected, { ...plan.settings, avoidBusy: true }, locked, earliest, plan);
  const fitsExact = !scope?.exact || (result.segments.length === 1 &&
    result.segments[0].start === scope.start && result.segments[0].end === scope.end);
  const segments = fitsExact ? result.segments : [];
  const bookedSeconds = total(segments);
  // Existing makeSchedule applies earliest start, not a hard due-date cut-off.
  const afterDueSeconds = Number.isSafeInteger(task.due) ? segments.reduce((sum, slot) =>
    sum + Math.max(0, slot.end - Math.max(slot.start, task.due)), 0) : 0;
  const signature = JSON.stringify([plan.id, plan.settings, task.key, task.status,
    task.percent, task.start, task.due, task.estimate, state.shelved[task.key], earliest, seconds,
    scope, segments, seconds - bookedSeconds]);
  return { signature, segments, requestedSeconds: seconds, bookedSeconds,
    remainingSeconds: seconds - bookedSeconds, afterDueSeconds, exactConflict: !fitsExact,
    canConfirm: segments.length > 0, provisional: Boolean(currentWork(state)), diagnostics: result.unscheduled.map(e => e.diagnostic?.reason ?? "unknown") };
}

// A compound switch needs one decision, not stop/start calls from the UI.
// Return a normalized intention only. Background must re-read both tasks and
// commit via the existing run()/executionWrite() before calling scheduleUpdate.
// This does not create a fake VEVENT for off-plan work.
export function switchIntent({ state, target, action, actualStart, actualEnd, now, oldProgress, remainingSeconds }) {
  const work = currentWork(state);
  if (!target || terminal(target)) throw Error("新任务不存在或已经结束");
  if (!Number.isSafeInteger(actualStart) || actualStart > now ||
      (target.start != null && actualStart < target.start)) throw Error("请核对实际开始时间");
  if (work?.key === target.key) return { kind: "keep-current", id: work.id };
  if (work && !["pause", "shelve", "complete", "cancel"].includes(action)) throw Error("请先决定上一项任务如何处理");
  if (work && (!Number.isSafeInteger(actualEnd) || actualEnd < work.startedAt ||
      actualEnd > actualStart)) throw Error("实际执行记录不能重叠");
  if (oldProgress != null && (![0, 25, 50, 75, 100].includes(oldProgress)))
    throw Error("无效完成进度");
  if (oldProgress === 100 && action !== "complete") throw Error("100% 需要明确确认完成");
  if (action === "complete" && oldProgress != null && oldProgress !== 100) throw Error("完成决定与进度不一致");
  if (actualStart < now && Object.values(state.workRecords ?? {}).some(r =>
      r.sessions.some(s => s.end != null && s.end > actualStart && s.start < now)))
    throw Error("补录时间与已有实际记录重叠，请先核对");
  if (["complete", "cancel"].includes(action) && remainingSeconds != null) throw Error("已结束任务不能有待续排耗时");
  if (remainingSeconds != null && !positive(remainingSeconds)) throw Error("无效剩余耗时");
  return { kind: "switch", old: work ? { id: work.id, key: work.key, action, actualEnd,
      progress: oldProgress ?? null, remainingSeconds: remainingSeconds ?? null } : null,
    next: { ref: { calendarId: target.calendarId, id: target.id, recurrence: target.recurrence,
      recurrenceTimezone: target.recurrenceTimezone }, key: target.key, actualStart,
      restoreShelf: isShelved(state, target.key) } };
}
