#!/usr/bin/env node
// Prints the routes an Express app serves, for the api-standards route coverage check
// (service.routes_command in the api-standards config). Express 4 and 5; nested routers, mount paths with
// parameters and mounted sub-apps included. No dependency besides the service's own express.
//
// Copy to api-standards/print-routes/print-routes.mjs:
//   routes_command: node api-standards/print-routes/print-routes.mjs ./src/app.js            # the module exports the app
//   routes_command: node api-standards/print-routes/print-routes.mjs ./src/app.js:app        # a named export
//   routes_command: node api-standards/print-routes/print-routes.mjs ./src/app.js:createApp()   # a factory, called with no arguments
// The module must not call app.listen() when imported (export the app; listen in a separate server file).
//
// How: before the app is loaded, Router#route, Router#use and app.use of the service's own express are wrapped
// to record every route and every mount; full paths are rebuilt from the mounts afterwards.
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [target = "./src/app.js"] = process.argv.slice(2);
const [file, exportSpec = "default"] = target.split(":");
const absFile = path.resolve(file);
const express = createRequire(absFile)("express");   // the copy the app itself will load

const routes = [];   // { router, path, route }
const mounts = [];   // { parent: router or app, path, child: router or app }
const isApp = (x) => typeof x === "function" && x.settings && typeof x.set === "function";
const isRouter = (x) => typeof x === "function" && Array.isArray(x.stack) && !isApp(x);
const routerOf = (x) => (isApp(x) ? x._router || x.router : x);

function mountArgs(args) {
  const flat = args.flat(Infinity);
  const first = flat[0];
  const paths = typeof first === "string" ? [first] : Array.isArray(args[0]) && args[0].every((p) => typeof p === "string") ? args[0] : ["/"];
  return { paths, children: flat.filter((a) => isRouter(a) || isApp(a)) };
}

let proto = Object.getPrototypeOf(express.Router());
while (proto && !Object.prototype.hasOwnProperty.call(proto, "route")) proto = Object.getPrototypeOf(proto);
if (!proto) {
  console.error("print-routes: cannot find Router#route in this version of express");
  process.exit(1);
}
const route0 = proto.route;
proto.route = function (p, ...rest) {
  const r = route0.call(this, p, ...rest);
  for (const one of [].concat(p)) routes.push({ router: this, path: String(one), route: r });
  return r;
};
const use0 = proto.use;
proto.use = function (...args) {
  const { paths, children } = mountArgs(args);
  for (const child of children.filter(isRouter)) for (const p of paths) mounts.push({ parent: this, path: p, child });
  return use0.apply(this, args);
};
const appUse0 = express.application.use;
express.application.use = function (...args) {
  const { paths, children } = mountArgs(args);
  for (const child of children) for (const p of paths) mounts.push({ parent: this, path: p, child });
  return appUse0.apply(this, args);
};

const mod = await import(pathToFileURL(absFile).href);
const isCall = exportSpec.endsWith("()");
const name = isCall ? exportSpec.slice(0, -2) : exportSpec;
let app = mod[name] ?? (name === "default" ? mod.default ?? mod : undefined);
if (isCall) app = await app();
if (!isApp(app)) {
  console.error(`print-routes: ${file}${name === "default" ? "" : ":" + name} is not an express app`);
  process.exit(1);
}

const join = (a, b) => {
  const p = (a + "/" + b).replace(/\/+/g, "/");
  return p.length > 1 ? p.replace(/\/$/, "") : p;
};
function prefixes(router, seen = new Set()) {
  if (router === routerOf(app)) return [""];
  if (seen.has(router)) return [];
  seen.add(router);
  const out = [];
  for (const m of mounts) {
    if (routerOf(m.child) !== router) continue;
    for (const pre of prefixes(routerOf(m.parent), seen)) out.push(join(pre, m.path));
  }
  return out;
}

const ALL = ["GET", "POST", "PUT", "PATCH", "DELETE"];
const seen = new Set();
const out = [];
for (const { router, path: p, route } of routes) {
  const methods = Object.keys(route.methods || {}).flatMap((m) => (m === "_all" ? ALL : [m.toUpperCase()]));
  const handlerFor = (method) => {
    const named = (route.stack || []).filter((l) => !l.method || l.method.toUpperCase() === method)
      .map((l) => l.name || (l.handle && l.handle.name)).filter((n) => n && n !== "<anonymous>");
    return named.at(-1) || "";
  };
  for (const pre of prefixes(router)) {
    for (const method of methods) {
      const full = join(pre, p);
      if (seen.has(method + " " + full)) continue;
      seen.add(method + " " + full);
      out.push({ method, path: full, location: handlerFor(method) });
    }
  }
}
out.sort((a, b) => (a.path === b.path ? a.method.localeCompare(b.method) : a.path < b.path ? -1 : 1));
console.log(JSON.stringify(out));
process.exit(0); // the app may hold open handles (DB pools)
