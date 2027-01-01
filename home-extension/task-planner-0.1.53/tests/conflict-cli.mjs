import test from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {openSQLiteStore} from '../src/storage/sqlite.mjs';
const cli=new URL('../tools/conflicts.mjs',import.meta.url).pathname;
test('Linux/Windows compatible local CLI compares both conflict sides and requires typed consent', async()=>{
  const dir=await mkdtemp(join(tmpdir(),'task-planner-conflict-cli-'));
  const db=join(dir,'planner.sqlite');
  try {
    const store=await openSQLiteStore(db,{deviceId:'test-client'});
    await store.writeResource('task:7',{value:'local'}, {baseVersion:0});
    const response=await store.writeResource('task:7',{value:'remote'}, {baseVersion:0});
    const id=response.conflict.id;
    store.close();
    const run=(args,input)=>spawnSync(process.execPath,[cli,db,...args],{input,encoding:'utf8',env:{...process.env,TASK_PLANNER_DEVICE_ID:'test-client'}});
    const listing=run(['list','--json']);assert.equal(listing.status,0,listing.stderr);
    assert.ok(listing.stdout.includes(id));
    const comparison=run(['show',id]);assert.equal(comparison.status,0,comparison.stderr);
    assert.match(comparison.stdout,/"local"/);assert.match(comparison.stdout,/"remote"/);
    const refused=run(['choose',id,'remote'],'no\n');assert.equal(refused.status,1);
    const accepted=run(['choose',id,'remote'],'CHOOSE REMOTE\n');assert.equal(accepted.status,0,accepted.stderr);
    const reopened=await openSQLiteStore(db,{deviceId:'test-client'});
    assert.deepEqual((await reopened.readResource('task:7')).value,{value:'remote'});
    assert.deepEqual((await reopened.listConflicts('resolved'))[0].local,{value:'local'});
    assert.deepEqual((await reopened.listConflicts('resolved'))[0].remote,{value:'remote'});
    reopened.close();
  }finally {await rm(dir,{recursive:true,force:true});}
});
