// SQLite-backed local state for the non-Thunderbird clients.
//
// Thunderbird's native profile remains authoritative for VTODO/VEVENT data.
// This adapter stores the same compatibility-layer snapshots for HTML and CLI
// clients, and keeps lock/change/conflict metadata durable between restarts.
// It is loaded dynamically by Node clients so the XPI never imports node:sqlite.
import { randomUUID } from "node:crypto";

const json = value => JSON.stringify(value ?? null);
const parse = value => value == null ? null : JSON.parse(value);
const clock = () => Date.now();

export async function openSQLiteStore(filename = ":memory:", { deviceId = randomUUID(), now = clock } = {}) {
  let sqlite;
  try { sqlite = await import("node:sqlite"); }
  catch (error) { throw Error(`SQLite backend requires Node 22 or newer: ${error.message}`); }
  const db = new sqlite.DatabaseSync(filename);
  db.exec("PRAGMA journal_mode = WAL; PRAGMA foreign_keys = ON;");
  db.exec(`
    CREATE TABLE IF NOT EXISTS kv (
      key TEXT PRIMARY KEY,
      value TEXT NOT NULL,
      updated_at INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS device_lock (
      resource TEXT PRIMARY KEY,
      owner_device TEXT NOT NULL,
      lease_id TEXT NOT NULL,
      acquired_at INTEGER NOT NULL,
      expires_at INTEGER NOT NULL,
      updated_at INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS change_log (
      seq INTEGER PRIMARY KEY AUTOINCREMENT,
      change_id TEXT NOT NULL UNIQUE,
      resource TEXT NOT NULL,
      operation TEXT NOT NULL,
      payload TEXT NOT NULL,
      base_version INTEGER NOT NULL DEFAULT 0,
      device_id TEXT NOT NULL,
      created_at INTEGER NOT NULL
    );
    CREATE INDEX IF NOT EXISTS change_resource_seq ON change_log(resource, seq);
    CREATE TABLE IF NOT EXISTS conflicts (
      id TEXT PRIMARY KEY,
      resource TEXT NOT NULL,
      local_payload TEXT NOT NULL,
      remote_payload TEXT NOT NULL,
      local_version INTEGER NOT NULL,
      remote_version INTEGER NOT NULL,
      source_device TEXT,
      created_at INTEGER NOT NULL,
      status TEXT NOT NULL DEFAULT 'open',
      resolution TEXT
    );
    CREATE INDEX IF NOT EXISTS conflict_status ON conflicts(status, created_at);
    CREATE TABLE IF NOT EXISTS sync_state (
      peer TEXT PRIMARY KEY,
      cursor INTEGER NOT NULL DEFAULT 0,
      etag TEXT,
      updated_at INTEGER NOT NULL
    );
  `);

  let closed = false;
  const ensureOpen = () => { if (closed) throw Error("SQLite store is closed"); };
  const tx = fn => {
    ensureOpen();
    db.exec("BEGIN IMMEDIATE");
    try { const value = fn(); db.exec("COMMIT"); return value; }
    catch (error) { try { db.exec("ROLLBACK"); } catch {} throw error; }
  };
  const latestVersion = resource => Number(db.prepare(
    "SELECT COALESCE(MAX(seq), 0) AS version FROM change_log WHERE resource = ?"
  ).get(resource).version);
  const putKV = (key, value, at = now()) => db.prepare(
    "INSERT INTO kv(key,value,updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at"
  ).run(key, json(value), at);
  const getKV = key => parse(db.prepare("SELECT value FROM kv WHERE key = ?").get(key)?.value);
  const changeRow = row => ({ ...row, payload: parse(row.payload), baseVersion: Number(row.base_version), createdAt: Number(row.created_at) });

  const api = {
    deviceId,
    async get(keys) {
      ensureOpen();
      const list = Array.isArray(keys) ? keys : (typeof keys === "string" ? [keys] : Object.keys(keys ?? {}));
      return Object.fromEntries(list.map(key => [key, getKV(key)]));
    },
    async set(values) {
      return tx(() => { for (const [key, value] of Object.entries(values ?? {})) putKV(key, value); return { ok: true }; });
    },
    async snapshot() {
      ensureOpen();
      return Object.fromEntries(db.prepare("SELECT key,value FROM kv ORDER BY key").all().map(row => [row.key, parse(row.value)]));
    },
    latestVersion,
    async readResource(resource) { ensureOpen(); return { resource, version: latestVersion(resource), value: getKV(`resource:${resource}`) }; },
    async writeResource(resource, value, { baseVersion = 0, operation = "write", changeId = randomUUID() } = {}) {
      return tx(() => {
        const currentVersion = latestVersion(resource);
        const current = getKV(`resource:${resource}`);
        if (baseVersion !== currentVersion && json(current) !== json(value)) {
          const id = randomUUID();
          db.prepare("INSERT INTO conflicts(id,resource,local_payload,remote_payload,local_version,remote_version,source_device,created_at) VALUES(?,?,?,?,?,?,?,?)")
            .run(id, resource, json(current), json(value), currentVersion, baseVersion, deviceId, now());
          return { ok: false, conflict: { id, resource, local: current, remote: value, localVersion: currentVersion, remoteVersion: baseVersion } };
        }
        if (db.prepare("SELECT 1 FROM change_log WHERE change_id=?").get(changeId)) return { ok: true, duplicate: true, version: currentVersion };
        const result = db.prepare("INSERT INTO change_log(change_id,resource,operation,payload,base_version,device_id,created_at) VALUES(?,?,?,?,?,?,?)")
          .run(changeId, resource, operation, json(value), baseVersion, deviceId, now());
        putKV(`resource:${resource}`, value);
        return { ok: true, version: Number(result.lastInsertRowid), changeId };
      });
    },
    async changesSince(cursor = 0, limit = 500) {
      ensureOpen();
      return db.prepare("SELECT * FROM change_log WHERE seq > ? ORDER BY seq LIMIT ?").all(cursor, limit).map(changeRow);
    },
    async acquireLock(resource, { leaseId = randomUUID(), ttlMs = 120000, force = false, ownerDevice = deviceId } = {}) {
      return tx(() => {
        const at = now();
        const existing = db.prepare("SELECT * FROM device_lock WHERE resource=?").get(resource);
        const live = existing && existing.expires_at > at && existing.owner_device !== ownerDevice;
        if (live && !force) return { acquired: false, reason: "held", lock: { ...existing, expiresAt: Number(existing.expires_at) } };
        const expires = at + Math.max(1000, Number(ttlMs));
        db.prepare("INSERT INTO device_lock(resource,owner_device,lease_id,acquired_at,expires_at,updated_at) VALUES(?,?,?,?,?,?) ON CONFLICT(resource) DO UPDATE SET owner_device=excluded.owner_device,lease_id=excluded.lease_id,acquired_at=excluded.acquired_at,expires_at=excluded.expires_at,updated_at=excluded.updated_at")
          .run(resource, ownerDevice, leaseId, at, expires, at);
        return { acquired: true, lock: { resource, ownerDevice, leaseId, acquiredAt: at, expiresAt: expires, forced: Boolean(live && force) } };
      });
    },
    async releaseLock(resource, { leaseId, force = false, ownerDevice = deviceId } = {}) {
      return tx(() => {
        const existing = db.prepare("SELECT * FROM device_lock WHERE resource=?").get(resource);
        if (!existing) return { released: true, absent: true };
        if (!force && (existing.owner_device !== ownerDevice || (leaseId && existing.lease_id !== leaseId)))
          return { released: false, reason: "not-owner" };
        db.prepare("DELETE FROM device_lock WHERE resource=?").run(resource);
        return { released: true };
      });
    },
    async lockStatus(resource) {
      ensureOpen();
      const row = db.prepare("SELECT * FROM device_lock WHERE resource=?").get(resource);
      return row ? { resource, ownerDevice: row.owner_device, leaseId: row.lease_id, acquiredAt: Number(row.acquired_at), expiresAt: Number(row.expires_at), active: row.expires_at > now() } : null;
    },
    async listConflicts(status = "open") {
      ensureOpen();
      return db.prepare("SELECT * FROM conflicts WHERE status=? ORDER BY created_at, id").all(status).map(row => ({ id: row.id, resource: row.resource, local: parse(row.local_payload), remote: parse(row.remote_payload), localVersion: Number(row.local_version), remoteVersion: Number(row.remote_version), sourceDevice: row.source_device, createdAt: Number(row.created_at), status: row.status, resolution: parse(row.resolution) }));
    },
    // Retain the prior API name, but no longer permit metadata-only
    // resolution without an explicit choice and optimistic version check.
    async resolveConflict(id, resolution) {
      return api.chooseConflict(id, resolution);
    },
    // Explicit, optimistic conflict selection. Never silently replace a local
    // value during peer synchronization. Keep the original two snapshots in
    // the conflict journal even after the user makes a choice.
    async chooseConflict(id, { choice, merged, expectedVersion } = {}) {
      if (!["local", "remote", "merge"].includes(choice)) throw Error("Choose local, remote or merge explicitly");
      if (!Number.isSafeInteger(expectedVersion) || expectedVersion < 0) throw Error("Display the conflict and supply its current version before choosing");
      if (choice === "merge" && merged === undefined) throw Error("Merged payload is required");
      return tx(() => {
        const row = db.prepare("SELECT * FROM conflicts WHERE id=?").get(id);
        if (!row) throw Error("Unknown conflict: " + id);
        if (row.status !== "open") throw Error("Conflict has already been resolved");
        const version = latestVersion(row.resource);
        if (version !== Number(row.local_version) || version !== expectedVersion)
          throw Error("Resource changed since comparison; refresh both versions before choosing");
        const lease = db.prepare("SELECT * FROM device_lock WHERE resource IN (?, 'planner') ORDER BY CASE WHEN resource=? THEN 0 ELSE 1 END LIMIT 1")
          .get(row.resource, row.resource);
        if (lease && lease.expires_at > now() && lease.owner_device !== deviceId)
          throw Error("Another device holds the active write lock");
        const value = choice === "local" ? parse(row.local_payload) :
          choice === "remote" ? parse(row.remote_payload) : merged;
        let nextVersion = version;
        if (choice !== "local" && json(value) !== json(getKV(`resource:${row.resource}`))) {
          const result = db.prepare("INSERT INTO change_log(change_id,resource,operation,payload,base_version,device_id,created_at) VALUES(?,?,?,?,?,?,?)")
            .run(randomUUID(), row.resource, `resolve:${choice}`, json(value), version, deviceId, now());
          nextVersion = Number(result.lastInsertRowid);
          putKV(`resource:${row.resource}`, value);
        }
        const resolution = { choice, value, selectedBy: deviceId, previousVersion: version, version: nextVersion, resolvedAt: now() };
        db.prepare("UPDATE conflicts SET status='resolved',resolution=? WHERE id=?").run(json(resolution), id);
        return { id, status: "resolved", resource: row.resource, version: nextVersion, resolution };
      });
    },
    async getSyncState(peer) { ensureOpen(); const row = db.prepare("SELECT * FROM sync_state WHERE peer=?").get(peer); return row ? { peer, cursor: Number(row.cursor), etag: row.etag } : { peer, cursor: 0, etag: null }; },
    async setSyncState(peer, { cursor = 0, etag = null } = {}) { return tx(() => { db.prepare("INSERT INTO sync_state(peer,cursor,etag,updated_at) VALUES(?,?,?,?) ON CONFLICT(peer) DO UPDATE SET cursor=excluded.cursor,etag=excluded.etag,updated_at=excluded.updated_at").run(peer, cursor, etag, now()); return { peer, cursor, etag }; }); },
    close() { if (!closed) { db.close(); closed = true; } },
  };
  return api;
}

