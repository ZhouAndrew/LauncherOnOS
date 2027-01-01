import { createRenderers } from "./contract.mjs";
const fmt = (seconds, zone) => Number.isFinite(seconds)
  ? new Intl.DateTimeFormat("zh-CN",{dateStyle:"short",timeStyle:"short",...(zone?{timeZone:zone}:{})}).format(new Date(seconds*1000)) : "—";
const line = text => String(text??"").replace(/[\r\n\x00-\x1f\x7f]/g," ");
export function textRenderers({ openItem = ref=>ref } = {}) {
  return createRenderers({
    calendar(model) {const zone=model.dayClock?.timeZone;
      const rows=[...(model.calendarEvents??[])].sort((a,b)=>a.start-b.start);
      return rows.map((e,i)=>[i+1,fmt(e.start,zone),fmt(e.end,zone),line(e.title),line(e.calendarName),line(e.status)].join(" | ")).join("\n");},
    taskList(model) {return (model.tasks??[]).map((t,i)=>[i+1,t.effective??t.order??"—",line(t.title),
      t.shelved?"搁置":line(t.status),t.estimate==null?"—":t.estimate+"s"].join(" | ")).join("\n");},
    taskForm:openItem, eventForm:openItem,
    schedulePreview(review,zone) {return "目标日历："+line(review.calendar)+"\n"+(review.changes??[]).map(c=>[c.action,
      c.before?[line(c.before.title),fmt(c.before.start,zone),fmt(c.before.end,zone)].join(" "):"—",
      c.after?[line(c.after.title),fmt(c.after.start,zone),fmt(c.after.end,zone),"提醒："+(c.after.alarms??[]).join(",")].join(" "):"—"].join(" | ")).join("\n")+
      "\n未排入："+(review.unscheduled??0)+"；搁置："+(review.shelved?.length??0);},
    currentWork(model) {const w=model.currentWork;return w?line(w.title)+" | "+fmt(w.startedAt,model.dayClock?.timeZone):"无当前执行";},
    history(model) {return (model.history??[]).map(h=>[line(h.title),fmt(h.actualStart,model.dayClock?.timeZone),
      fmt(h.actualEnd,model.dayClock?.timeZone),h.actualDuration??"—"].join(" | ")).join("\n");},
    settings(model) {return JSON.stringify(model.settings,null,2);}
  });
}
