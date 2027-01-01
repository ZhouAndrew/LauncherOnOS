// Explicit opt-in device-to-device bridge used when Radicale is unavailable.
// It is intentionally separate from the Thunderbird background page. A user
// must start it, share its one-time token, and explicitly transfer a lock.
import { randomBytes, timingSafeEqual } from "node:crypto";
import http from "node:http";

const loopback = host => ["127.0.0.1", "::1", "localhost"].includes(host);
const bearer = (req, token) => {
  const got = Buffer.from(req.headers.authorization ?? ""), expected = Buffer.from("Bearer " + token);
  return got.length === expected.length && timingSafeEqual(got, expected);
};
const readBody = async req => {
  let size = 0; const chunks = [];
  for await (const chunk of req) { size += chunk.length; if (size > 4 * 1024 * 1024) throw Error("Peer request too large"); chunks.push(chunk); }
  return chunks.length ? JSON.parse(Buffer.concat(chunks).toString("utf8")) : {};
};

export function createPeerServer({ store, port = 0, host = "127.0.0.1", allowLan = false, token = randomBytes(32).toString("hex") }) {
  if (!store) throw Error("store is required");
  if (!loopback(host) && !allowLan) throw Error("LAN peer mode requires explicit allowLan=true");
  const json = (res, code, body) => { if (!res.writableEnded) { res.writeHead(code, { "Content-Type": "application/json", "Cache-Control": "no-store" }); res.end(JSON.stringify(body)); } };
  const server = http.createServer(async (req, res) => {
    try {
      if (!bearer(req, token)) return json(res, 401, { error: "Invalid peer token" });
      const path = new URL(req.url, `http://${host}`).pathname;
      if (req.method === "GET" && path === "/hello") return json(res, 200, { ok: true, deviceId: store.deviceId });
      if (req.method !== "POST") return json(res, 405, { error: "POST required" });
      const body = await readBody(req);
      if (path === "/changes/pull") return json(res, 200, { cursor: Number(body.cursor ?? 0), changes: await store.changesSince(Number(body.cursor ?? 0), Number(body.limit ?? 500)) });
      if (path === "/changes/push") {
        const results = [];
        for (const change of body.changes ?? []) results.push(await store.writeResource(change.resource, change.payload, { baseVersion: Number(change.baseVersion ?? 0), operation: "peer:" + (change.operation ?? "write"), changeId: `peer:${change.changeId ?? change.seq}` }));
        return json(res, 200, { cursor: Number(body.cursor ?? 0) + (body.changes?.length ?? 0), results });
      }
      if (path === "/lock/acquire") return json(res, 200, await store.acquireLock(body.resource, { ownerDevice: body.deviceId, leaseId: body.leaseId, ttlMs: body.ttlMs, force: body.force === true }));
      if (path === "/lock/release") return json(res, 200, await store.releaseLock(body.resource, { ownerDevice: body.deviceId, leaseId: body.leaseId, force: body.force === true }));
      return json(res, 404, { error: "Not found" });
    } catch (error) { return json(res, 400, { error: error.message }); }
  });
  return {
    token,
    server,
    async listen() { await new Promise((resolve, reject) => { server.once("error", reject); server.listen(port, host, resolve); }); return server.address(); },
    async close() { server.closeAllConnections?.(); await new Promise(resolve => server.close(resolve)); },
  };
}

export function createPeerClient({ baseUrl, token, fetcher = fetch }) {
  if (!baseUrl || !token) throw Error("baseUrl and token are required");
  const call = async (path, body) => { const response = await fetcher(new URL(path, baseUrl), { method: "POST", headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" }, body: JSON.stringify(body) }); const value = await response.json(); if (!response.ok) throw Error(value.error || `Peer HTTP ${response.status}`); return value; };
  return { hello: async () => { const response = await fetcher(new URL("/hello", baseUrl), { headers: { Authorization: "Bearer " + token } }); return response.json(); }, pull: body => call("/changes/pull", body), push: body => call("/changes/push", body), acquireLock: body => call("/lock/acquire", body), releaseLock: body => call("/lock/release", body) };
}

