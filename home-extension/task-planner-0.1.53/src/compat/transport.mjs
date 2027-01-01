import { plannerClient, VERSION } from "./contract.mjs";
export function nativeTransport(runtime) {
  return { native: true, request: message => runtime.sendMessage(message),
    subscribe(listener) { runtime.onMessage.addListener(listener);
      return () => runtime.onMessage.removeListener?.(listener); } };
}
export function httpTransport({ base, token, fetcher = fetch, interval = 30000 }) {
  const url = new URL(base);
  if (url.protocol !== "http:" || url.hostname !== "127.0.0.1" || url.username || url.password)
    throw Error("Only the local planner gateway is supported");
  const endpoint = new URL("/client", url);
  return { native: false,
    async request(message) {
      const secret = typeof token === "function" ? token() : token;
      if (!secret) throw Error("Enter the local gateway client token first");
      const response = await fetcher(endpoint, { method: "POST", redirect: "error", cache: "no-store",
        headers: { "Content-Type": "application/json", Authorization: "Bearer " + secret },
        body: JSON.stringify({ version: VERSION, message }), signal: AbortSignal.timeout(65000) });
      const value = await response.json();
      if (!response.ok) throw Error(value.error || "Gateway HTTP " + response.status);
      return value;
    },
    subscribe(listener) { const timer = setInterval(() => listener({ type: "planner-changed" }), interval);
      return () => clearInterval(timer); }
  };
}
export function browserClient(getToken = () => "") {
  if (globalThis.browser?.runtime?.sendMessage) return plannerClient(nativeTransport(globalThis.browser.runtime));
  return plannerClient(httpTransport({ base: location.origin, token: getToken }));
}
