import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { renderWorker } from "./render-worker.mjs";

const root = resolve(fileURLToPath(new URL("..", import.meta.url)));
const template = "const assets = __ASSETS__; const seed = __SEED__;";
const literal = ["const workerPath =", "$" + "'", "$" + String.fromCharCode(96), "$", "__SEED__", "__ASSETS__"].join(" ");
const exampleAssets = { "/": { body: literal } };
const exampleSeed = [{ title: literal }];
assert.equal(
  renderWorker(template, exampleAssets, exampleSeed),
  "const assets = " + JSON.stringify(exampleAssets) + "; const seed = " + JSON.stringify(exampleSeed) + ";",
);
assert.throws(() => renderWorker("__ASSETS__", {}, []), /Missing Worker placeholder/);
assert.throws(() => renderWorker("__ASSETS__ __SEED__ __SEED__", {}, []), /Duplicate Worker placeholder/);

const workerPath = resolve(root, "dist/server/index.js");
const manifestPath = resolve(root, "dist/.openai/hosting.json");
const source = await readFile(workerPath, "utf8");
const manifest = JSON.parse(await readFile(manifestPath, "utf8"));
assert.equal(manifest.project_id, "appgprj_6afefbe974c881919df875582d05aefb");
assert.equal(manifest.d1, "DB");
const moduleUrl = "data:text/javascript;base64," + Buffer.from(source).toString("base64");
const worker = (await import(moduleUrl)).default;
assert.equal(typeof worker?.fetch, "function");

const mockDB = {
  prepare(sql) {
    return {
      bind() { return this; },
      async first() { return sql.includes("SELECT 1") ? { ok: 1 } : null; },
      async all() { return { results: [] }; },
      async run() { return { success: true, meta: { last_row_id: 1 } }; },
    };
  },
  async batch() { return []; },
};
const env = { DB: mockDB };
const home = await worker.fetch(new Request("https://agenda.test/"), env, {});
assert.equal(home.status, 200);
const page = await home.text();
assert.match(page, /Praça Edmundo Bittencourt/);
assert.equal(page, await readFile(resolve(root, "static/index.html"), "utf8"));
for (const filename of ["site.css", "site.js"]) {
  const resource = await worker.fetch(new Request("https://agenda.test/static/" + filename), env, {});
  assert.equal(resource.status, 200);
  assert.equal(await resource.text(), await readFile(resolve(root, "static", filename), "utf8"));
}
const activities = await worker.fetch(new Request("https://agenda.test/api/activities"), env, {});
const rows = await activities.json();
assert.equal(rows.length, 7);
assert.equal(rows.find((row) => row.id === 2).end, "17:00");
assert.match(rows.find((row) => row.id === 3).contact, /Thiago Viana/);
const image = await worker.fetch(new Request("https://agenda.test/static/img/foto-0.webp"), env, {});
assert.equal(image.status, 200);
assert.match(image.headers.get("content-type"), /image\/webp/);
const seed = await worker.fetch(new Request("https://agenda.test/api/seed", { method: "POST" }), env, {});
assert.equal(seed.status, 200);
const health = await worker.fetch(new Request("https://agenda.test/api/health"), env, {});
assert.equal(health.status, 200);
assert.equal((await health.json()).database, "cloudflare-d1");
console.log("Worker artifact, page assets, seed route, agenda corrections, and API health route are valid.");
