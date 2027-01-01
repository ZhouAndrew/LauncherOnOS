#!/usr/bin/env node
// Windows/Linux local SQLite conflict review, independent of Thunderbird GUI.
// Never choose a side without a typed user confirmation and a version check.
import { hostname } from 'node:os';
import { stdin, stdout, stderr } from 'node:process';
import { createInterface } from 'node:readline/promises';
import { readFile } from 'node:fs/promises';
import { openSQLiteStore } from '../src/storage/sqlite.mjs';

const help=`Usage: node tools/conflicts.mjs DATABASE list [--json]
       node tools/conflicts.mjs DATABASE show CONFLICT_ID [--json]
       node tools/conflicts.mjs DATABASE choose CONFLICT_ID local|remote|merge [MERGED_JSON_FILE]
Use an isolated copy for testing. An active write lock owned by another device blocks choices.
Choosing a side requires typing CHOOSE LOCAL, CHOOSE REMOTE or CHOOSE MERGE.
The snapshots remain in the conflict journal after resolution.`;
const [file, action, id, choice, jsonFile] = process.argv.slice(2);
if (!file || !action || process.argv.includes('--help')) { console.log(help); process.exit(file ? 0 : 2); }
const store = await openSQLiteStore(file, { deviceId:process.env.TASK_PLANNER_DEVICE_ID || hostname() });
try {
  if(action === 'list') {
    const pending = await store.listConflicts();
    if(process.argv.includes('--json')) console.log(JSON.stringify(pending,null,2));
    else { if(!pending.length)console.log('No unresolved conflicts');
      for(const c of pending)console.log(`${c.id}  ${c.resource}  current=${c.localVersion} incoming-base=${c.remoteVersion}`);
    }
  } else if(action === 'show') {
    if(!id)throw Error('Specify a conflict ID');
    const c=(await store.listConflicts()).find(c=>c.id===id) ?? (await store.listConflicts('resolved')).find(c=>c.id===id);
    if(!c)throw Error('Conflict not found');
    const current=await store.readResource(c.resource);
    console.log(JSON.stringify({ conflict:c, current },null,2));
  } else if(action === 'choose') {
    if(!id || !['local','remote','merge'].includes(choice)) throw Error('Specify a conflict and local|remote|merge');
    const c=(await store.listConflicts()).find(c=>c.id===id);
    if(!c)throw Error('Open conflict not found');
    const current=await store.readResource(c.resource);
    let merged;
    if(choice==='merge') {
      if(!jsonFile)throw Error('Provide the complete merged JSON file');
      merged=JSON.parse(await readFile(jsonFile,'utf8'));
    }
    console.log(JSON.stringify({resource:c.resource, version:c.localVersion,
      currentVersion:current.version, local:c.local, remote:c.remote,
      ...(choice==='merge'?{merged}:{}), choice},null,2));
    const confirmation=`CHOOSE ${choice.toUpperCase()}`;
    const reader=createInterface({input:stdin,output:stdout});
    let response;
    try { response=await reader.question(`Type ${confirmation} to apply (anything else cancels): `); }
    finally {reader.close();}
    if(response.trim()!==confirmation)throw Error('Cancelled: confirmation did not match');
    console.log(JSON.stringify(await store.chooseConflict(id,{choice,merged,expectedVersion:current.version}),null,2));
  } else throw Error(help);
} catch(error) { stderr.write(`Conflict review failed: ${error.message}\n`);process.exitCode=1; }
finally { store.close(); }