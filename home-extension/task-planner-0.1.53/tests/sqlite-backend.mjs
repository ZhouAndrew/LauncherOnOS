import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { openSQLiteStore } from "../src/storage/sqlite.mjs";
import { createReplicator } from "../src/sync/replicator.mjs";

test("SQLite state survives restart and supports explicit single-device lock transfer", async () => {
  const dir = await mkdtemp(join(tmpdir(), "task-planner-sqlite-"));
  const file = join(dir, "planner.sqlite");
  try {
    const a = await openSQLiteStore(file, { deviceId: "desktop" });
    assert.deepEqual(await a.get(["planner"]), { planner: null });
    assert.equal((await a.set({ planner: { revision: 1, filter: "today" } })).ok, true);
    const first = await a.acquireLock("planner", { ttlMs: 10_000 });
    assert.equal(first.acquired, true);
    const b = await openSQLiteStore(file, { deviceId: "tablet" });
    assert.equal((await b.acquireLock("planner")).acquired, false);
    assert.equal((await b.acquireLock("planner", { force: true })).lock.ownerDevice, "tablet");
    assert.equal((await a.releaseLock("planner", { leaseId: first.lock.leaseId })).released, false);
    a.close(); b.close();
    const reopened = await openSQLiteStore(file, { deviceId: "tablet" });
    assert.deepEqual((await reopened.get(["planner"])).planner, { revision: 1, filter: "today" });
    reopened.close();
  } finally { await rm(dir, { recursive: true, force: true }); }
});

test("replication keeps both sides when the base revision is stale", async () => {
  const dir = await mkdtemp(join(tmpdir(), "task-planner-replication-"));
  try {
    const local = await openSQLiteStore(join(dir, "local.sqlite"), { deviceId: "desktop" });
    const remote = await openSQLiteStore(join(dir, "remote.sqlite"), { deviceId: "tablet" });
    await local.writeResource("task:1", { title: "local" }, { baseVersion: 0, changeId: "local-1" });
    await remote.writeResource("task:1", { title: "remote" }, { baseVersion: 0, changeId: "remote-1" });
    const outgoing = await remote.changesSince(0);
    const applied = await createReplicator({ store: local, peer: "tablet", send: async () => ({ cursor: 0 }) }).applyBatch({ cursor: 1, changes: outgoing });
    assert.equal(applied.conflicts, 1);
    assert.equal((await local.readResource("task:1")).value.title, "local");
    assert.equal((await local.listConflicts()).length, 1);
    local.close(); remote.close();
  } finally { await rm(dir, { recursive: true, force: true }); }
});


test('user compares both divergent versions and atomically selects one with a version guard', async()=>{
  const dir=await mkdtemp(join(tmpdir(),'task-planner-conflict-choice-'));
  const file=join(dir,'planner.sqlite');
  try {
    const local=await openSQLiteStore(file,{deviceId:'desktop'});
    const original=await local.writeResource('task:42',{title:'local',notes:'keep this'}, {baseVersion:0,changeId:'a'});
    const conflict=await local.writeResource('task:42',{title:'remote',notes:'also keep'}, {baseVersion:0,changeId:'b'});
    assert.equal(conflict.ok,false);
    const shown=(await local.listConflicts())[0];
    assert.deepEqual(shown.local,{title:'local',notes:'keep this'});
    assert.deepEqual(shown.remote,{title:'remote',notes:'also keep'});
    await assert.rejects(local.chooseConflict(shown.id,{choice:'remote'}),/current version/);
    await assert.rejects(local.resolveConflict(shown.id,{comment:'silently resolved'}),/Choose local/);
    await assert.rejects(local.chooseConflict(shown.id,{choice:'merge',expectedVersion:original.version}),/Merged payload/);
    const choice=await local.chooseConflict(shown.id,{choice:'remote',expectedVersion:original.version});
    assert.equal((await local.readResource('task:42')).value.title,'remote');
    assert.equal((await local.listConflicts()).length,0);
    assert.equal((await local.listConflicts('resolved'))[0].resolution.choice,'remote');
    assert.deepEqual((await local.listConflicts('resolved'))[0].local,shown.local);
    assert.deepEqual((await local.listConflicts('resolved'))[0].remote,shown.remote);
    assert.ok(choice.version>original.version);
    await assert.rejects(local.chooseConflict(shown.id,{choice:'local',expectedVersion:original.version}),/already been resolved/);
    local.close();
  }finally {await rm(dir,{recursive:true,force:true});}
});

test('conflict selection refuses stale comparisons and another device active lock',async()=>{
  const dir=await mkdtemp(join(tmpdir(),'task-planner-conflict-stale-'));
  const file=join(dir,'planner.sqlite');
  try {
    const local=await openSQLiteStore(file,{deviceId:'desktop'});
    const first=await local.writeResource('task:42',{title:'local'},{baseVersion:0});
    const conflict=await local.writeResource('task:42',{title:'remote'},{baseVersion:0});
    const other=await openSQLiteStore(file,{deviceId:'tablet'});
    const lease=await other.acquireLock('planner');
    await assert.rejects(local.chooseConflict(conflict.conflict.id,{choice:'remote',expectedVersion:first.version}),/active write lock/);
    await other.releaseLock('planner',{leaseId:lease.lock.leaseId});
    await local.writeResource('task:42',{title:'newer local'},{baseVersion:first.version});
    await assert.rejects(local.chooseConflict(conflict.conflict.id,{choice:'remote',expectedVersion:first.version}),/Resource changed/);
    assert.deepEqual((await local.readResource('task:42')).value,{title:'newer local'});
    assert.equal((await local.listConflicts()).length,1);
    local.close();other.close();
  }finally {await rm(dir,{recursive:true,force:true});}
});
