import { cpSync, mkdirSync } from "node:fs";
mkdirSync("dist", { recursive: true });
for (const name of [
  "index.html",
  "style.css",
  "app.js",
  "detect.js",
  "stories.js",
  "assets",
])
  cpSync(name, "dist/" + name, { recursive: true });
for (const name of [
  "ort.wasm.min.mjs",
  "ort-wasm-simd-threaded.mjs",
  "ort-wasm-simd-threaded.wasm",
])
  cpSync("node_modules/onnxruntime-web/dist/" + name, "dist/" + name);
cpSync("node_modules/onnxruntime-web/README.md", "dist/onnxruntime-web.txt");
