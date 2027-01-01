#!/usr/bin/env node
import http from "node:http";
import { randomBytes, randomUUID, timingSafeEqual } from "node:crypto";
import { readFile } from "node:fs/promises";
import { fileURLToPath, pathToFileURL } from "node:url";
import { resolve, extname, sep } from "node:path";
import { PORT, VERSION, externalMessage } from "../src/compat/contract.mjs";

const ROOT = fileURLToPath(new URL("../src/", import.meta.url));
const MIME = { ".html":"text/html; charset=utf-8", ".css":"text/css; charset=utf-8",
  ".mjs":"text/javascript; charset=utf-8", ".js":"text/javascript; charset=utf-8" };
const secret = () => randomBytes(32).toString("hex");
const authorized = (req, token) => {
  const incoming = Buffer.from(req.headers.authorization ?? "");
  const expected = Buffer.from("Bearer " + token);
  return incoming.length === expected.length && timingSafeEqual(incoming, expected);
};
async function body(req) {
  let size = 0; const chunks = [];
  for await (const chunk of req) {
    size += chunk.length; if (size > 1024 * 1024) throw Error("Request too large");
    chunks.push(chunk);
  }
  const data = JSON.parse(Buffer.concat(chunks).toString("utf8"));
  if (data.version !== VERSION) throw Error("Protocol version mismatch");
  return data;
}
export function createGateway({ port = PORT, jobTimeout = 55000 } = {}) {
  const clientToken = secret(), bridgeToken = secret();
  let job = null, heartbeat = 0;
  const json = (res, code, data) => {
    if (res.destroyed || res.writableEnded) return;
    res.writeHead(code, { "Content-Type":"application/json; charset=utf-8", "Cache-Control":"no-store" });
    res.end(JSON.stringify(data));
  };
  const server = http.createServer(async (req,res) => {
    try {
      const localHost = "127.0.0.1:" + server.address().port;
      if (req.headers.host !== localHost) return json(res,403,{error:"Invalid Host"});
      const origin = req.headers.origin;
      const extension = typeof origin === "string" && /^moz-extension:\/\/[a-f0-9-]+$/i.test(origin);
      if (origin && origin !== "http://" + localHost && !extension) return json(res,403,{error:"Invalid origin"});
      res.setHeader("X-Content-Type-Options","nosniff");
      res.setHeader("Referrer-Policy","no-referrer");
      if (extension) { res.setHeader("Access-Control-Allow-Origin",origin); res.setHeader("Vary","Origin"); }
      const path = new URL(req.url,"http://" + localHost).pathname;
      if (req.method === "OPTIONS" && extension && path.startsWith("/bridge/")) {
        res.writeHead(204,{"Access-Control-Allow-Methods":"POST","Access-Control-Allow-Headers":"authorization,content-type"}); return res.end();
      }
      if (req.method === "GET") {
        if (path === "/") { res.writeHead(302,{Location:"/ui/index.html"}); return res.end(); }
        // Static UI and its dependency graph only; nothing from profile or filesystem outside src.
        if (!/^\/(ui|compat|application|generated)\/[a-zA-Z0-9_.\/-]+$/.test(path)) return json(res,404,{error:"Not found"});
        const file = resolve(ROOT,"." + path), type = MIME[extname(file)];
        if (!file.startsWith(resolve(ROOT)+sep) || !type) return json(res,404,{error:"Not found"});
        try { const bytes = await readFile(file); res.writeHead(200,{"Content-Type":type,"Cache-Control":"no-store",
          "Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'"}); return res.end(bytes); }
        catch { return json(res,404,{error:"Not found"}); }
      }
      if (req.method !== "POST") return json(res,405,{error:"POST required"});
      if (path === "/client") {
        if (!authorized(req,clientToken)) return json(res,401,{error:"Invalid client token"});
        const data=await body(req); externalMessage(data.message,true);
        if (Date.now()-heartbeat>15000) return json(res,503,{error:"Thunderbird bridge is not connected"});
        if (job) return json(res,409,{error:"Another operation is pending; refresh or retry after it finishes"});
        const current = { id:randomUUID(),message:data.message,res,dispatched:false };
        job=current;
        current.timer=setTimeout(()=>{
          json(res,504,{error:current.dispatched ?
            "Result unknown. Do not repeat a write; check Thunderbird first." : "Request expired before dispatch"});
          // A dispatched operation may still be running. Block until receipt;
          // never replay it or let another mutation overtake it.
          if (!current.dispatched && job===current) job=null;
        },jobTimeout);
        res.on("close",()=>{if(!current.dispatched&&job===current){clearTimeout(current.timer);job=null;}});
        return;
      }
      if (!["/bridge/hello","/bridge/pull","/bridge/result"].includes(path)) return json(res,404,{error:"Not found"});
      if (!authorized(req,bridgeToken)) return json(res,401,{error:"Invalid bridge token"});
      const data=await body(req); heartbeat=Date.now();
      if (path === "/bridge/hello") {
        if (job?.dispatched) return json(res,409,{error:"An earlier operation is unresolved; inspect Thunderbird and restart gateway"});
        return json(res,200,{ok:true});
      }
      if (path === "/bridge/pull") {
        if (!job || job.dispatched) return json(res,200,{job:null});
        job.dispatched=true;
        return json(res,200,{job:{id:job.id,message:job.message}});
      }
      if (!job || !job.dispatched || data.id !== job.id) return json(res,409,{error:"Unknown job receipt"});
      clearTimeout(job.timer); json(job.res,200,data.result); job=null;
      return json(res,200,{ok:true});
    } catch(e) { json(res,400,{error:e.message}); }
  });
  return { server,clientToken,bridgeToken,
    async listen(){await new Promise((resolve,reject)=>{server.once("error",reject);server.listen(port,"127.0.0.1",resolve);});return server.address().port;},
    async close(){if(job){clearTimeout(job.timer);json(job.res,503,{error:"Gateway stopped; verify any dispatched operation"});job=null;}
      server.closeAllConnections(); await new Promise(resolve=>server.close(resolve));} };
}
if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const gateway=createGateway();const port=await gateway.listen();
  console.log("Task Planner local gateway: http://127.0.0.1:"+port+"/");
  console.log("Thunderbird bridge token: "+gateway.bridgeToken);
  console.log("HTML / CLI client token: "+gateway.clientToken);
  console.log("Start the bridge in Thunderbird Task Planner. Keep the gateway terminal private.");
  process.on("SIGINT",async()=>{await gateway.close();process.exit(0);});
}
