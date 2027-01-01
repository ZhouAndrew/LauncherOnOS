// Small CalDAV collection adapter. It uses ETags and sync-collection tokens
// when Radicale provides them, and falls back to a safe depth-1 refresh.
const xmlUnescape = value => String(value ?? "").replaceAll("&lt;", "<").replaceAll("&gt;", ">").replaceAll("&quot;", '"').replaceAll("&apos;", "'").replaceAll("&amp;", "&");
const tag = (text, name) => xmlUnescape(text.match(new RegExp(`<[^>]*${name}[^>]*>([\\s\\S]*?)</[^>]*${name}\\s*>`, "i"))?.[1] ?? "").trim();
const responses = xml => [...String(xml).matchAll(/<[^>]*response\b[^>]*>([\s\S]*?)<\/[^>]*response\s*>/gi)].map(match => {
  const body = match[1], href = tag(body, "href"), status = tag(body, "status"), etag = tag(body, "getetag"), data = tag(body, "calendar-data");
  return { href, status, etag: etag || null, data: data || null, deleted: /(?:^|\s)404(?:\s|$)/.test(status) };
});
const tokenOf = xml => tag(xml, "sync-token") || null;
const join = (base, href) => new URL(href, base).toString();

export function createRadicaleSync({ baseUrl, collection, auth, fetcher = fetch }) {
  if (!baseUrl || !collection) throw Error("baseUrl and collection are required");
  const root = new URL(collection.replace(/^\/+/, ""), baseUrl.endsWith("/") ? baseUrl : baseUrl + "/").toString();
  const headers = () => ({ ...(auth ? { Authorization: auth } : {}), "Content-Type": "application/xml; charset=utf-8" });
  const request = async (url, options = {}) => fetcher(url, { redirect: "error", cache: "no-store", ...options, headers: { ...headers(), ...(options.headers ?? {}) } });
  return {
    root,
    async pull({ syncToken = null } = {}) {
      const report = `<?xml version="1.0" encoding="utf-8"?><C:sync-collection xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav"><D:sync-token>${syncToken || ""}</D:sync-token><D:sync-level>1</D:sync-level><D:prop><D:getetag/><C:calendar-data/></D:prop></C:sync-collection>`;
      let response = await request(root, { method: "REPORT", headers: { Depth: "1" }, body: report });
      if ([403, 405, 501].includes(response.status)) {
        response = await request(root, { method: "PROPFIND", headers: { Depth: "1" }, body: `<?xml version="1.0"?><D:propfind xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav"><D:prop><D:getetag/><C:calendar-data/></D:prop></D:propfind>` });
      }
      if (!response.ok && response.status !== 207) throw Error(`Radicale pull failed: HTTP ${response.status}`);
      const body = await response.text();
      let entries = responses(body);
      if (!entries.some(entry => entry.data) && entries.length) {
        entries = await Promise.all(entries.filter(entry => !entry.deleted && entry.href).map(async entry => {
          const item = await request(join(root, entry.href), { method: "GET", headers: { Accept: "text/calendar" } });
          return item.ok ? { ...entry, data: await item.text() } : entry;
        }));
      }
      return { syncToken: tokenOf(body) || syncToken, entries };
    },
    async push(changes) {
      if (!Array.isArray(changes)) throw Error("changes must be an array");
      const results = [];
      for (const change of changes) {
        if (!change?.href) throw Error("Each CalDAV change needs href");
        const url = join(root, change.href);
        const headersForWrite = { "Content-Type": "text/calendar; charset=utf-8", ...(change.etag ? { "If-Match": change.etag } : { "If-None-Match": "*" }) };
        const result = change.deleted
          ? await request(url, { method: "DELETE", headers: headersForWrite })
          : await request(url, { method: "PUT", headers: headersForWrite, body: change.data });
        results.push({ href: change.href, status: result.status, ok: result.ok, conflict: result.status === 412, etag: result.headers.get("etag") });
      }
      return results;
    },
  };
}

