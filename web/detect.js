import * as ort from "./ort.wasm.min.mjs";
import { data } from "./stories.js";
ort.env.wasm.numThreads = 1;
let model;
const size = 640;
function overlap(a, b) {
  const w = Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x));
  const h = Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
  return (w * h) / (a.w * a.h + b.w * b.h - w * h);
}
export async function detect(photo) {
  model ??= await ort.InferenceSession.create("./assets/yunet.onnx", {
    executionProviders: ["wasm"],
  });
  const ctx = document.createElement("canvas").getContext("2d");
  ctx.canvas.width = ctx.canvas.height = size;
  const scale = size / Math.max(photo.width, photo.height);
  ctx.drawImage(photo, 0, 0, photo.width * scale, photo.height * scale);
  const n = size * size,
    rgba = ctx.getImageData(0, 0, size, size).data,
    input = new Float32Array(3 * n);
  for (let i = 0; i < n; i++) {
    input[i] = rgba[i * 4 + 2];
    input[i + n] = rgba[i * 4 + 1];
    input[i + 2 * n] = rgba[i * 4];
  }
  const out = await model.run({
    input: new ort.Tensor("float32", input, [1, 3, size, size]),
  });
  const faces = [];
  // Decode YuNet's three stride levels in original photo coordinates.
  for (const s of [8, 16, 32]) {
    const [cls, obj, box, kps] = ["cls", "obj", "bbox", "kps"].map(
      (k) => out[k + "_" + s].data,
    );
    const step = s / scale;
    for (let i = 0; i < cls.length; i++) {
      const score = Math.sqrt(Math.max(0, cls[i]) * Math.max(0, obj[i]));
      if (!Number.isFinite(score) || score < 0.76) continue;
      const col = i % (size / s),
        row = Math.floor((i * s) / size);
      const w = Math.exp(box[4 * i + 2]) * step,
        h = Math.exp(box[4 * i + 3]) * step;
      const x = (col + box[4 * i]) * step - w / 2,
        y = (row + box[4 * i + 1]) * step - h / 2;
      const points = Array.from(
        { length: 10 },
        (_, j) => ((j % 2 ? row : col) + kps[10 * i + j]) * step,
      );
      faces.push({ x, y, w, h, points, score });
    }
  }
  faces.sort((a, b) => b.score - a.score);
  const f = faces[0];
  if (!f) return "얼굴을 못 찾았소. 밝은 곳에서 정면을 보여 주시오.";
  if (faces.some((g) => overlap(f, g) < 0.3))
    return "한 번에 한 분씩 모시겠소.";
  const [a, b, c, d, e] = f.points;
  if (
    f.w * scale < 72 ||
    Math.abs(d - b) > 0.14 * f.w ||
    Math.abs(e - (a + c) / 2) > 0.18 * f.w
  )
    return "얼굴이 크게 보이는 정면 사진을 부탁하오.";
  return f;
}

const recent = [];
export function reading({ points, w }, topic) {
  const [a, b, c, d, e, f, g, h, i, j] = points;
  const gap = Math.hypot(c - a, d - b),
    u = (c - a) / gap,
    v = (d - b) / gap;
  const down = (x, y) => (y - (b + d) / 2) * u - (x - (a + c) / 2) * v;
  const drop = down((g + i) / 2, (h + j) / 2);
  const values = [
    gap / w,
    down(e, f) / drop,
    ((i - g) * u + (j - h) * v) / gap,
    drop / gap,
  ].map((r) => Math.round(100 * r));
  const offsets = values.map(
    (n, k) => (n - [46, 55, 84, 98][k]) / [2, 3, 6, 7][k],
  );
  const codes = offsets.map((n, k) => 3 * k + (n > 1 ? 2 : n < -1 ? 0 : 1));
  const rank = (k) => recent.indexOf(data.STORIES[topic][codes[k]][0]);
  const lead = [0, 1, 2, 3].sort(
    (a, b) => rank(a) - rank(b) || Math.abs(offsets[b]) - Math.abs(offsets[a]),
  )[0];
  const [title, body, ...tips] = data.STORIES[topic][codes[lead]];
  recent.push(title);
  if (recent.length > 9) recent.shift();
  const features = codes.map((code) => data.FEATURES[code]);
  const notes = [
    "얼굴 폭 대비 눈 간격",
    "눈에서 입까지 코끝 위치",
    "눈 간격 대비 입 너비",
    "눈 간격 대비 눈과 입 거리",
  ].map(
    (label, k) => label + " " + values[k] + "% · " + features[k][topic + 1],
  );
  const luck =
    "행운의 색  " + features[lead][4] + " · 행운템  " + features[lead][5];
  return {
    title,
    body,
    tips,
    notes,
    luck,
    topic: data.TOPICS[topic],
    feature: features[lead][0],
  };
}
