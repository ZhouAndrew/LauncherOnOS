const preferenceKey = "task-planner.preview-viewport";
const minimumHeight = 96;

function readPreferences() {
  try {
    const saved = JSON.parse(localStorage.getItem(preferenceKey));
    return {
      height: Number.isFinite(saved?.height) && saved.height >= minimumHeight ? saved.height : null,
      positions: new Map((Array.isArray(saved?.positions) ? saved.positions : [])
        .filter(entry => Array.isArray(entry) && /^\d{4}-\d{2}-\d{2}$/.test(entry[0]) &&
          Number.isFinite(entry[1]) && entry[1] >= 0 && entry[1] <= 1440).slice(-31)),
    };
  } catch {
    return { height: null, positions: new Map() };
  }
}

function minuteAt(bands, offset) {
  for (const { from, to } of bands) {
    const length = (to - from) * 60;
    if (offset < length) return from * 60 + offset;
    offset -= length;
  }
  return bands.at(-1).to * 60;
}

function offsetAt(bands, minute) {
  let offset = 0;
  for (const { from, to } of bands) {
    if (minute < to * 60) return offset + Math.max(0, minute - from * 60);
    offset += (to - from) * 60;
  }
  return offset;
}

export function connectPreviewViewport(pane, handle, hourHeight) {
  const preferences = readPreferences();
  let day = "";
  let bands = [];
  let layoutKey;
  let targetKey;
  let observedTop = 0;
  let saveTimer;
  let drag;

  function save() {
    clearTimeout(saveTimer);
    saveTimer = undefined;
    try {
      localStorage.setItem(preferenceKey, JSON.stringify({
        height: preferences.height, positions: [...preferences.positions],
      }));
    } catch { /* The preview still works when storage is unavailable. */ }
  }

  function applyHeight(height) {
    if (height === null) pane.style.removeProperty("--preview-height");
    else pane.style.setProperty("--preview-height", height + "px");
  }

  function maxHeight() {
    return Math.max(minimumHeight, Math.floor(innerHeight * 0.85));
  }

  function describeSize() {
    if (!pane.getClientRects().length) return;
    const value = Math.round(pane.getBoundingClientRect().height);
    handle.setAttribute("aria-valuemin", minimumHeight);
    handle.setAttribute("aria-valuemax", maxHeight());
    handle.setAttribute("aria-valuenow", value);
    handle.setAttribute("aria-valuetext", value + " 像素");
  }

  const sizeWithinWindow = value => Math.min(maxHeight(), Math.max(minimumHeight, Math.round(value)));
  applyHeight(preferences.height);
  new ResizeObserver(describeSize).observe(pane);

  handle.addEventListener("pointerdown", event => {
    if (!event.isPrimary || event.button !== 0) return;
    event.preventDefault();
    handle.focus({ preventScroll: true });
    handle.setPointerCapture(event.pointerId);
    drag = { pointer: event.pointerId, startY: event.clientY, startHeight: pane.getBoundingClientRect().height };
  });
  handle.addEventListener("pointermove", event => {
    if (drag?.pointer !== event.pointerId) return;
    drag.height = sizeWithinWindow(drag.startHeight + event.clientY - drag.startY);
    applyHeight(drag.height);
  });
  handle.addEventListener("pointerup", event => {
    if (drag?.pointer !== event.pointerId) return;
    if (drag.height !== undefined) {
      preferences.height = drag.height;
      save();
    }
    drag = undefined;
  });
  handle.addEventListener("lostpointercapture", () => {
    if (!drag) return;
    drag = undefined;
    applyHeight(preferences.height);
  });
  handle.addEventListener("keydown", event => {
    const height = pane.getBoundingClientRect().height;
    const step = event.shiftKey ? 64 : 16;
    const sizes = { ArrowUp: height - step, ArrowDown: height + step, Home: minimumHeight, End: maxHeight() };
    if (!Object.hasOwn(sizes, event.key) || drag) return;
    event.preventDefault();
    preferences.height = sizeWithinWindow(sizes[event.key]);
    applyHeight(preferences.height);
    save();
  });

  function rememberScroll() {
    const top = pane.scrollTop;
    if (!bands.length || !pane.getClientRects().length || top === observedTop) return;
    observedTop = top;
    const positions = preferences.positions;
    positions.delete(day);
    positions.set(day, minuteAt(bands, top / hourHeight * 60));
    if (positions.size > 31) positions.delete(positions.keys().next().value);
    clearTimeout(saveTimer);
    saveTimer = setTimeout(save, 180);
  }
  pane.addEventListener("scroll", rememberScroll);
  window.addEventListener("pagehide", () => {
    rememberScroll();
    if (saveTimer !== undefined) save();
  });

  return {
    layout(nextDay, nextBands, firstOffset, target) {
      day = nextDay;
      bands = nextBands;
      pane.hidden = handle.hidden = !bands.length;
      const nextLayout = JSON.stringify([day, bands]);
      const nextTarget = target?.event.key;
      if (layoutKey === nextLayout && targetKey === nextTarget) return;
      const navigate = target && nextTarget !== targetKey;
      layoutKey = nextLayout;
      targetKey = nextTarget;
      if (!bands.length) return;
      const remembered = preferences.positions.get(day);
      const offset = navigate ? target.top - 45 :
        remembered === undefined ? firstOffset - 45 : offsetAt(bands, remembered);
      pane.scrollTop = Math.max(0, offset / 60 * hourHeight);
      observedTop = pane.scrollTop;
    },
  };
}
