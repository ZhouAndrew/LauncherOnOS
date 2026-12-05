export function planDrop(input, { key, target, after, descending, snapshot }) {
  const display = descending ? [...input.rows].reverse() : input.rows;
  const from = display.findIndex(task => task.key === key);
  const anchor = display.findIndex(task => task.key === target);
  const start = Math.min(from, anchor);
  const end = Math.max(from, anchor);
  const current = display.slice(start, end + 1).map(task => [task.key, task.effective, task.order]);
  if (from < 0 || anchor < 0 || JSON.stringify(current) !== JSON.stringify(snapshot)) {
    throw Error("任务列表已变化，请刷新后重新拖动");
  }
  if (from === anchor) return [];
  const boundary = anchor + Number(after);
  const to = boundary - Number(from < boundary);
  if (from === to) return [];
  const slots = display.slice(Math.min(from, to), Math.max(from, to) + 1);
  if (slots.some(task => task.readOnly)) throw Error("无法移动经过只读任务");
  const rotated = [...slots];
  const [item] = rotated.splice(from - Math.min(from, to), 1);
  rotated.splice(to - Math.min(from, to), 0, item);

  // Preserve the effective places of legacy duplicates outside the moved range.
  const moved = new Set(slots.map(task => task.key));
  const destinations = new Set(slots.map(task => task.effective));
  const duplicates = input.universe.filter(task => !moved.has(task.key) && destinations.has(task.order));
  if (duplicates.some(task => task.readOnly)) throw Error("有只读任务占用了相同排序号");
  return [
    ...duplicates.map(task => ({ task, value: input.order.get(task.key) })),
    ...rotated.map((task, index) => ({ task, value: slots[index].effective })),
  ].filter(({ task, value }) => task.order !== value);
}
