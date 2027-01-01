// Shared protocol: no runtime-specific markup or raw provider writes.
export const VERSION = 1;
export const PORT = 17315;
const READ = new Set(["model", "nativeFilter", "refreshEvents", "reviewPlan", "reviewContinue", "reviewQueue", "discardReview"]);
const WRITE = new Set(["confirmPlan", "startWork", "stopWork", "completeWork", "cancelWork",
  "dismissStart", "setShelved", "slotDecision", "order", "filter", "settings", "openItem"]);
export function externalMessage(message, allowWrites = false) {
  if (!message || typeof message !== "object" || Array.isArray(message) || message.type !== "planner")
    throw Error("Invalid planner request");
  if (!READ.has(message.action) && !(allowWrites && WRITE.has(message.action)))
    throw Error("This operation is not enabled for external clients: " + message.action);
  // Native rowMenuCommand (including force-edit/delete), credentials, release
  // protection and bridge control are intentionally never remotely callable.
  return message;
}
export function plannerClient(transport) {
  return Object.freeze({
    request(action, values = {}) { return transport.request({ ...values, type: "planner", action }); },
    subscribe(listener) { return transport.subscribe?.(listener) ?? (() => {}); },
    native: Boolean(transport.native),
  });
}
export const COMPONENTS = Object.freeze(["calendar", "taskList", "taskForm", "eventForm",
  "schedulePreview", "currentWork", "history", "settings"]);
export function createRenderers(handlers) {
  for (const name of COMPONENTS) if (typeof handlers[name] !== "function") throw Error("Missing component: " + name);
  return Object.freeze(Object.fromEntries(COMPONENTS.map(n => [n, handlers[n]])));
}
