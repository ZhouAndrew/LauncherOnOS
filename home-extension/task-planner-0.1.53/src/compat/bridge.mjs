import { externalMessage, PORT, VERSION } from "./contract.mjs";
// Explicitly enabled from Thunderbird. No automatic connection at startup.
// Only one job is dispatched at a time. Never retry a write after a lost response.
export function createBridge(dispatch, fetcher = fetch) {
  let active = null, error = "";
  function stop() { if (active) active.controller.abort(); active = null; }
  function status() { return { running: Boolean(active), allowWrites: Boolean(active?.allowWrites), error }; }
  async function start({ token, allowWrites = false }) {
    if (!/^[a-f0-9]{64}$/.test(token || "")) throw Error("Invalid bridge token");
    if (active) throw Error("Stop the existing bridge first");
    const session = { token, allowWrites: allowWrites === true, controller: new AbortController() };
    active = session; error = "";
    const post = async (path, body) => {
      const response = await fetcher("http://127.0.0.1:" + PORT + path, {
        method: "POST", redirect: "error", cache: "no-store",
        headers: { "Content-Type": "application/json", Authorization: "Bearer " + token },
        body: JSON.stringify({ version: VERSION, ...body }),
        signal: AbortSignal.any([session.controller.signal, AbortSignal.timeout(20000)]) });
      if (!response.ok) throw Error("Gateway HTTP " + response.status);
      return response.json();
    };
    // Verify credentials and liveness before reporting running.
    try { await post("/bridge/hello", {}); if (active !== session) throw Error("Bridge stopped"); }
    catch (e) { if (active === session) { active = null; error = e.message; } throw e; }
    void (async () => {
      try {
        while (active === session) {
          const { job } = await post("/bridge/pull", {});
          if (!job) { await new Promise(resolve => setTimeout(resolve, 500)); continue; }
          let result;
          try { result = await dispatch(externalMessage(job.message, session.allowWrites), {}); }
          catch (e) { result = { error: e.message }; }
          if (active !== session) return;
          await post("/bridge/result", { id: job.id, result: result ?? { error: "No planner response" } });
        }
      } catch (e) { if (active === session) { active = null; error = e.message; } }
    })();
    return status();
  }
  return { start, stop, status };
}
