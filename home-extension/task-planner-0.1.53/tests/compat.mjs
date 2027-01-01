import test from "node:test";
import assert from "node:assert/strict";
import {createDataPort} from "../src/compat/data.mjs";
import {plannerClient,externalMessage,COMPONENTS,VERSION} from "../src/compat/contract.mjs";
import {nativeTransport,httpTransport} from "../src/compat/transport.mjs";
import {textRenderers} from "../src/compat/text.mjs";
import {createGateway} from "../tools/gateway.mjs";

test("data port preserves provider identity, task references and optimistic revisions",async()=>{
  const ref={calendarId:"source",id:"task"}, event={calendarId:"plan",id:"event"};
  const calls=[];
  const provider={getTask(...a){assert.equal(this,provider);calls.push(a);return ref;},
    writeEvent(...a){assert.equal(this,provider);calls.push(a);return event;},
    setManaged(keys){calls.push([keys]);}, calendars(){return [{id:"plan"}];}};
  const storage={get:k=>({[k]:1}),set:x=>calls.push([x])};
  const port=createDataPort(provider,storage);
  assert.equal(await port.tasks.get(ref,true),ref);
  assert.equal(await port.legacy.writeEvent(event,"revision"),event);
  await port.protection.setManaged(["event"]);
  assert.deepEqual(calls,[[ref,true],[event,"revision"],[["event"]]]);
  assert.deepEqual(port.settings.get("planner"),{planner:1});
  assert.throws(()=>port.events.remove(event,"revision"),/does not support/);
});
test("native and text ports share command and component vocabulary",async()=>{
  let sent,listener;
  const runtime={sendMessage:m=>{sent=m;return {ok:true};},onMessage:{addListener:l=>listener=l,removeListener:l=>assert.equal(l,listener)}};
  const c=plannerClient(nativeTransport(runtime));
  await c.request("confirmPlan",{token:"preview",action:"ignored",type:"ignored"});
  assert.deepEqual(sent,{token:"preview",action:"confirmPlan",type:"planner"});
  c.subscribe(()=>{})();
  assert.deepEqual(Object.keys(textRenderers()),COMPONENTS);
  for(const action of ["releasePlanEvent","rowMenuCommand","wordpress","planner-bridge","retryPlan"])
    assert.throws(()=>externalMessage({type:"planner",action},true),/not enabled/);
  assert.throws(()=>httpTransport({base:"http://example.org",token:"test"}),/Only the local/);
});
test("gateway authenticates each role, rejects foreign origins and never replays ambiguous writes",async()=>{
  const g=createGateway({port:0,jobTimeout:80});const port=await g.listen();
  const base="http://127.0.0.1:"+port;
  const post=(path,token,data,headers={})=>fetch(base+path,{method:"POST",headers:{Authorization:"Bearer "+token,"Content-Type":"application/json",...headers},body:JSON.stringify({version:VERSION,...data})});
  const message={type:"planner",action:"confirmPlan",token:"reviewed"};
  try{
    assert.equal((await post("/bridge/hello",g.clientToken,{})).status,401);
    assert.equal((await post("/client",g.bridgeToken,{message})).status,401);
    assert.equal((await post("/client",g.clientToken,{message},{Origin:"https://outside.example"})).status,403);
    assert.equal((await post("/bridge/hello",g.bridgeToken,{})).status,200);
    const pending=post("/client",g.clientToken,{message});
    let job;
    for(let i=0;i<20&&!job;i++){job=(await (await post("/bridge/pull",g.bridgeToken,{})).json()).job;if(!job)await new Promise(r=>setTimeout(r,2));}
    assert.equal(job.message.token,"reviewed");
    assert.equal((await pending).status,504);
    assert.equal((await post("/client",g.clientToken,{message})).status,409);
    assert.equal((await (await post("/bridge/pull",g.bridgeToken,{})).json()).job,null);
    assert.equal((await post("/bridge/hello",g.bridgeToken,{})).status,409);
    assert.equal((await post("/bridge/result",g.bridgeToken,{id:job.id,result:{ok:true}})).status,200);
    const undelivered=await post("/client",g.clientToken,{message});
    assert.equal(undelivered.status,504);
    assert.equal((await (await post("/bridge/pull",g.bridgeToken,{})).json()).job,null);
  }finally{await g.close();}
});
