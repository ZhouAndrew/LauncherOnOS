import test from 'node:test';
import assert from 'node:assert/strict';
import { disarmFutureEvents, restorePausedAlarms } from '../src/application/reconcile.mjs';
import { normalizeSettings } from '../src/application/settings.mjs';

const now = 1_800_000_000;
function scenario() {
  const original = { id:'uid-stable', calendarId:'plan', owner:'uid-stable',
    title:'Confirmed', start:now+3600, end:now+4200, status:'CONFIRMED',
    alarms:[0,300], alarmCount:2, revision:'r1' };
  let provider={...original}, writes=[], persistCount=0, failDisarm=false, lostResponse=false;
  const binding = { uid:original.id, calendarId:original.calendarId, taskKey:'task',
    planId:'p', confirmed:true, last:{...original} };
  const state={ bindings:{[binding.uid]:binding}, history:{} };
  const plan={ id:'p', settings:normalizeSettings({target:'plan', leads:[0,300]}) };
  const input={tasks:[{key:'task',scheduleStart:now-100}]};
  const api={
    async getEvent(ref) {assert.deepEqual(ref,{calendarId:'plan',id:'uid-stable'});return {...provider};},
    async clearEventAlarms(ref,rev) {
      assert.equal(rev,provider.revision);
      writes.push(['disarm',ref.id]);
      if(failDisarm) return null;
      provider={...provider,alarms:[],alarmCount:0,revision:'r2'};
      return {...provider};
    },
    async writeEvent(value,rev) {
      assert.equal(rev,provider.revision);
      assert.equal(value.id,original.id);
      writes.push(['restore',value.id]);
      provider={...provider,alarms:value.alarms,alarmCount:value.alarms.length,revision:'r3'};
      if(lostResponse) {lostResponse=false;throw Error('transport response lost');}
      return {...provider};
    }
  };
  const opts={api,state,now,persist:async()=>{persistCount++;}};
  return {original,binding,state,plan,input,api,opts,writes,
    provider:()=>provider,overwrite:x=>{provider={...provider,...x};},
    failDisarm:x=>{failDisarm=x;},lostResponse:()=>{lostResponse=true;},persistCount:()=>persistCount};
}
const pause = s => disarmFutureEvents({...s.opts,verify:true});
const resume = s => restorePausedAlarms({...s.opts,plan:s.plan,input:s.input});

test('disable and re-enable preserve the event UID and restore the confirmed alarms once',async()=>{
  const s=scenario();
  assert.deepEqual(await pause(s),[]);
  assert.deepEqual(s.binding.pausedAlarms,[0,300]);
  assert.deepEqual(s.provider().alarms,[]);
  assert.deepEqual(await pause(s),[]);
  assert.equal(s.writes.length,1);
  assert.deepEqual(await resume(s),[]);
  assert.deepEqual(s.provider().alarms,[0,300]);
  assert.equal(s.provider().id,s.original.id);
  assert.equal(s.binding.pausedAlarms,undefined);
  assert.deepEqual(await resume(s),[]);
  assert.deepEqual(s.writes,[['disarm',s.original.id],['restore',s.original.id]]);
});

test('failed or missing disarm read-back retains persisted alarms and fails visibly',async()=>{
  const s=scenario();s.failDisarm(true);
  assert.match((await pause(s))[0],/回读不一致/);
  assert.deepEqual(s.binding.pausedAlarms,[0,300]);
  assert.equal(s.binding.last.revision,'r1');
  s.failDisarm(false);
  assert.deepEqual(await pause(s),[]);
  assert.equal(s.binding.last.revision,'r2');
});

test('lost restoration response is idempotent on authoritative re-read',async()=>{
  const s=scenario();await pause(s);s.lostResponse();
  assert.match((await resume(s))[0],/transport response lost/);
  assert.deepEqual(s.binding.pausedAlarms,[0,300]);
  assert.deepEqual(await resume(s),[]);
  assert.equal(s.binding.pausedAlarms,undefined);
  assert.equal(s.writes.filter(w=>w[0]==='restore').length,1);
});

test('an external alarm modification must not be silently overwritten on restore',async()=>{
  const s=scenario();await pause(s);
  s.overwrite({alarms:[120],alarmCount:1,revision:'external'});
  assert.match((await resume(s))[0],/其他客户端修改/);
  assert.deepEqual(s.provider().alarms,[120]);
  assert.deepEqual(s.binding.pausedAlarms,[0,300]);
  assert.equal(s.writes.filter(w=>w[0]==='restore').length,0);
});
