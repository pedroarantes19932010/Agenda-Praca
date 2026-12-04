import { mkdir, readFile, readdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(fileURLToPath(new URL("..", import.meta.url)));
const readText = (relative) => readFile(path.join(root, relative), "utf8");
const index = await readText("static/index.html");
const css = await readText("static/site.css");
const js = await readText("static/site.js");
const seed = JSON.parse(await readText("data-seed.json"));
const staticAssets = {
  "/": { type: "text/html; charset=utf-8", body: index, base64: false },
  "/static/site.css": { type: "text/css; charset=utf-8", body: css, base64: false },
  "/static/site.js": { type: "text/javascript; charset=utf-8", body: js, base64: false },
};
for (const filename of (await readdir(path.join(root, "static/img"))).filter((name) => name.endsWith(".webp"))) {
  const bytes = await readFile(path.join(root, "static/img", filename));
  staticAssets["/static/img/" + filename] = {
    type: "image/webp",
    body: bytes.toString("base64"),
    base64: true,
  };
}
const runtime = await readText("worker/runtime.js");
if (!runtime.includes("__ASSETS__") || !runtime.includes("__SEED__")) {
  throw new Error("Worker template is missing an asset placeholder.");
}
const output = runtime
  .replace("__ASSETS__", JSON.stringify(staticAssets))
  .replace("__SEED__", JSON.stringify(seed));
const dist = path.join(root, "dist");
await mkdir(path.join(dist, "server"), { recursive: true });
await mkdir(path.join(dist, ".openai"), { recursive: true });
await writeFile(path.join(dist, "server/index.js"), output);
await writeFile(path.join(dist, ".openai/hosting.json"), await readText(".openai/hosting.json"));
console.log("Built Worker with " + Object.keys(staticAssets).length + " embedded assets.");
