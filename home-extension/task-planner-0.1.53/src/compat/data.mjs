// Data port. The legacy flat facade lets existing reconciliation code remain
// unchanged; all calls still use the Thunderbird provider's verified semantics.
export function createDataPort(provider, storage) {
  if (!provider || !storage) throw Error("Data provider and settings storage required");
  const call = name => (...args) => {
    const fn = provider[name];
    if (typeof fn !== "function") throw Error("Data provider does not support " + name);
    return fn.apply(provider, args);
  };
  const tasks = Object.freeze({ list: call("tasks"), get: call("getTask"),
    setOrder: call("setOrder"), command: call("rowMenuCommand"), open: call("openItem") });
  const events = Object.freeze({ list: call("events"), get: call("getEvent"),
    write: call("writeEvent"), remove: call("deleteEvent"), closeSlot: call("closePlanSlot"),
    clearAlarms: call("clearEventAlarms"), open: call("openItem"), release: call("releaseEvent") });
  const calendars = Object.freeze({ list: call("calendars"), clock: call("clock"),
    offline: call("calendarOffline"), refresh: call("refreshEventCalendars"),
    refreshTasks: call("refreshTaskSources"), links: call("eventLinkCalendars") });
  const settings = Object.freeze({ get: (...args) => storage.get(...args),
    set: (...args) => storage.set(...args) });
  const protection = Object.freeze({ setManaged: call("setManaged") });
  const legacy = Object.freeze({ tasks: tasks.list, getTask: tasks.get, setOrder: tasks.setOrder,
    rowMenuCommand: tasks.command, openItem: tasks.open, events: events.list, getEvent: events.get,
    writeEvent: events.write, deleteEvent: events.remove, closePlanSlot: events.closeSlot,
    clearEventAlarms: events.clearAlarms, releaseEvent: events.release, calendars: calendars.list,
    clock: calendars.clock, calendarOffline: calendars.offline, refreshEventCalendars: calendars.refresh,
    refreshTaskSources: calendars.refreshTasks, eventLinkCalendars: calendars.links,
    setManaged: protection.setManaged, activate: call("activate"), nativeFilter: call("nativeFilter"),
    rowMenu: call("rowMenu"), getWordPressLogin: call("getWordPressLogin"),
    setWordPressLogin: call("setWordPressLogin"), addWordPressCertificateException: call("addWordPressCertificateException"),
    get onChanged() { return provider.onChanged; }, get onOpenPlan() { return provider.onOpenPlan; },
    get onReleaseProtection() { return provider.onReleaseProtection; } });
  return Object.freeze({ tasks, events, calendars, settings, protection, legacy });
}
