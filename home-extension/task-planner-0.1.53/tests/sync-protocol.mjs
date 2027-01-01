import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { openSQLiteStore } from "../src/storage/sqlite.mjs";
import { createRadicaleSync } from "../src/sync/radicale.mjs";
import { createPeerClient, createPeerServer } from "../src/sync/peer.mjs";

test("peer bridge transfers incremental changes and only explicit lock transfer changes owner", async () => {
  const dir = await mkdtemp(join(tmpdir(), "task-planner-peer-"));
  const a = await openSQLiteStore(join(dir, "a.sqlite"), { deviceId: "desktop" });
  const server = createPeerServer({ store: a });
  const address = await server.listen();
  const client = createPeerClient({ baseUrl: `http://127.0.0.1:${address.port}/`, token: server.token });
  try {
    assert.equal((await client.hello()).deviceId, "desktop");
    await a.writeResource("task:1", { title: "from desktop" }, { changeId: "desktop-1" });
    const batch = await client.pull({ cursor: 0 });
    assert.equal(batch.changes.length, 1);
    const held = await a.acquireLock("planner", { ttlMs: 10_000 });
    assert.equal((await client.acquireLock({ resource: "planner", deviceId: "tablet" })).acquired, false);
    assert.equal((await client.releaseLock({ resource: "planner", deviceId: "desktop", leaseId: held.lock.leaseId })).released, true);
    assert.equal((await client.acquireLock({ resource: "planner", deviceId: "tablet", force: false })).acquired, true);
  } finally { await server.close(); a.close(); await rm(dir, { recursive: true, force: true }); }
});

test("Radicale adapter uses sync REPORT and preserves 412 as a conflict", async () => {
  const calls = [];
  const sync = createRadicaleSync({ baseUrl: "http://127.0.0.1:1234/", collection: "planner/", fetcher: async (url, options) => {
    calls.push({ url: String(url), options });
    if (options.method === "REPORT") return new Response(`<?xml version="1.0"?><D:multistatus xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav"><D:response><D:href>/planner/e1.ics</D:href><D:propstat><D:prop><D:getetag>\"e1\"</D:getetag><C:calendar-data>BEGIN:VCALENDAR\\nEND:VCALENDAR</C:calendar-data></D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat></D:response><D:sync-token>token-2</D:sync-token></D:multistatus>`, { status: 207 });
    return new Response("", { status: 412 });
  } });
  const pulled = await sync.pull({ syncToken: "token-1" });
  assert.equal(pulled.syncToken, "token-2");
  assert.equal(pulled.entries[0].etag, '"e1"');
  const pushed = await sync.push([{ href: "e1.ics", etag: '"old"', data: "BEGIN:VCALENDAR" }]);
  assert.equal(pushed[0].conflict, true);
  assert.equal(calls[0].options.method, "REPORT");
});

