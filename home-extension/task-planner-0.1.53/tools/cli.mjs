#!/usr/bin/env node
import { readFile } from "node:fs/promises";
import { createInterface } from "node:readline/promises";
import { stdin,stdout,stderr } from "node:process";
import { PORT,plannerClient } from "../src/compat/contract.mjs";
import { httpTransport } from "../src/compat/transport.mjs";
import { textRenderers } from "../src/compat/text.mjs";
const args=process.argv.slice(2);
const help="Usage: node tools/cli.mjs tasks|calendar|calendars|history|current|settings|set-settings FILE|starts|review|open-task N|open-event N|start N|stop|complete|cancel|shelve N|unshelve N|order N VALUE [--json]\nUses the connected Thunderbird profile; mutating commands require explicit confirmation and bridge write permission.";
if(!args.length||args.includes("--help")){console.log(help);process.exit(0);}
const rl=createInterface({input:stdin,output:stdout});
try {
  const token=process.env.TASK_PLANNER_TOKEN || (await rl.question("Client token: ")).trim();
  const client=plannerClient(httpTransport({base:"http://127.0.0.1:"+PORT, token}));
  const call=async(action,values={})=>{const x=await client.request(action,values);if(x.error)throw Error(x.error);return x;};
  const model=await call("model");
  const r=textRenderers({openItem:identity=>call("openItem",{identity})});
  const show=(key,raw)=>console.log(args.includes("--json")?JSON.stringify(raw,null,2):r[key](model));
  const task=()=>{const t=model.tasks?.[Number(args[1])-1];if(!t)throw Error("Invalid task index; run tasks");return t;};
  const ask=async(text)=> /^y(es)?$/i.test((await rl.question(text+" [y/N] ")).trim());
  const mutate=async(action,values,label)=>{if(await ask(label)){const x=await call(action,values);console.log(JSON.stringify(x));if(x.planError)process.exitCode=2;}else console.log("Cancelled");};
  switch(args[0]){
    case "tasks":show("taskList",model.tasks);break;
    case "calendar":show("calendar",model.calendarEvents);break;
    case "calendars":console.log(JSON.stringify(model.calendars,null,2));break;
    case "history":show("history",model.history);break;
    case "current":show("currentWork",model.currentWork);break;
    case "starts":console.log(JSON.stringify(model.startRequests,null,2));break;
    case "settings":show("settings",model.settings);break;
    case "set-settings":{
      if(!args[1])throw Error("Specify a complete settings JSON file exported using settings --json");
      const settings=JSON.parse(await readFile(args[1],"utf8"));
      if(!settings||typeof settings!=="object"||Array.isArray(settings)||Object.keys(model.settings).some(k=>!Object.hasOwn(settings,k)))throw Error("Incomplete settings; export current settings first");
      console.log("Current:",JSON.stringify(model.settings,null,2),"\nProposed:",JSON.stringify(settings,null,2));
      if(await ask("Save these settings? Calendar changes still require a separate review")){
        const latest=await call("model");
        if(JSON.stringify(latest.settings)!==JSON.stringify(model.settings))throw Error("Settings changed while confirming; export again");
        console.log(JSON.stringify(await call("settings",{settings}),null,2));
      }else console.log("Cancelled");
      break;
    }
    case "review":{
      const draft=await call("reviewPlan",{orderReview:true});
      console.log(r.schedulePreview(draft,model.dayClock?.timeZone));
      if(draft.changes.length&&await ask("Confirm the displayed start/end times and write to calendar?")) console.log(JSON.stringify(await call("confirmPlan",{token:draft.token})));
      else await call("discardReview",{token:draft.token});
      break;
    }
    case "open-task":if(await ask("Open task in Thunderbird?"))await r.taskForm(task());break;
    case "open-event":{const identity=[...(model.calendarEvents??[])].sort((a,b)=>a.start-b.start)[Number(args[1])-1];if(!identity)throw Error("Invalid event index");if(await ask("Open event in Thunderbird?")) await r.eventForm(identity);break;}
    case "start":{const s=model.startRequests?.[Number(args[1])-1];if(!s){console.log("Available confirmed starts:",model.startRequests);break;}await mutate("startWork",{id:s.id},"Start "+s.title+" now?");break;}
    case "stop":case "complete":case "cancel": {const w=model.currentWork;if(!w)throw Error("No current activity");
      await mutate({stop:"stopWork",complete:"completeWork",cancel:"cancelWork"}[args[0]],{id:w.id},args[0]+" "+w.title+"?");break;}
    case "shelve":case "unshelve":{const identity=task();await mutate("setShelved",{identity,value:args[0]==="shelve"},args[0]+" "+identity.title+"?");break;}
    case "order":{const t=task(),value=Number(args[2]);if(!Number.isSafeInteger(value)||value<=0)throw Error("Invalid order number");await mutate("order",{key:t.key,value,original:[t.key,t.effective,t.order]},"Change order of "+t.title+" to "+value+"?");break;}
    default:throw Error(help);
  }
}catch(e){stderr.write(e.message+"\n");process.exitCode=1;}finally{rl.close();}
