const $ = (q) => document.querySelector(q);
const photo = $("canvas"),
  video = $("video"),
  input = $("input"),
  ctx = photo.getContext("2d");
let topic = 0,
  stream,
  version = 0,
  result,
  sound = true,
  audio;
function beep() {
  if (!sound || !window.AudioContext) return;
  audio ??= new AudioContext();
  const osc = audio.createOscillator(),
    gain = audio.createGain();
  osc.connect(gain).connect(audio.destination);
  osc.frequency.value = 740;
  gain.gain.value = 0.055;
  gain.gain.exponentialRampToValueAtTime(0.001, audio.currentTime + 0.12);
  osc.start();
  osc.stop(audio.currentTime + 0.13);
}
document.addEventListener("click", (e) => {
  if (e.target.closest("button")) beep();
});
$("#sound").onclick = (e) => {
  sound = !sound;
  e.currentTarget.setAttribute("aria-pressed", sound);
  $("#wave").setAttribute(
    "d",
    sound ? "M16 9q3 3 0 6m3-9q6 6 0 12" : "M16 9l6 6m0-6-6 6",
  );
};
$("#help").onclick = () => $("dialog").showModal();
const topics = [...document.querySelectorAll("#topics button")];
topics.forEach(
  (button, k) =>
    (button.onclick = () => {
      topic = k;
      topics.forEach((b) => b.setAttribute("aria-pressed", b === button));
      $(".talk").textContent = [
        "어디, 얼굴 좀 봅시다.",
        "그분도 귀하를 아시오?",
        "마감이 언제라 했소?",
      ][k];
    }),
);
function stop() {
  stream?.getTracks().forEach((t) => t.stop());
  video.srcObject = stream = null;
}
function show(state, msg = "") {
  for (const id of ["start", "live", "result"])
    $("#" + id).hidden = state !== id;
  $("#idle").hidden = state !== "start";
  video.hidden = $("#guide").hidden = state !== "live";
  photo.hidden = !["busy", "result"].includes(state);
  $("#status").hidden = $("#scan").hidden = state !== "busy";
  $("#error").textContent = msg;
}
function reset(msg = "") {
  version++;
  stop();
  photo.width = 1;
  result = null;
  show("start", msg);
}
document.querySelectorAll(".back").forEach((b) => (b.onclick = () => reset()));
window.addEventListener("pagehide", () => reset());
document.addEventListener("visibilitychange", () => {
  if (document.hidden && !$("#live").hidden) reset();
});
$("#open").onclick = async () => {
  const id = ++version;
  show("live");
  $("#snap").disabled = true;
  try {
    const s = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: "user" },
      audio: false,
    });
    if (version !== id) return s.getTracks().forEach((t) => t.stop());
    stream = video.srcObject = s;
    await video.play();
    $("#snap").disabled = false;
  } catch {
    if (id === version)
      reset(
        "카메라를 열 수 없소. HTTPS와 카메라 권한을 확인하거나 사진을 불러오시오.",
      );
  }
};
$("#snap").onclick = () => analyze(video);
$("#upload").onclick = () => input.click();
input.onchange = () => {
  const file = input.files[0];
  input.value = "";
  if (file) load(URL.createObjectURL(file));
};
$("#demo").onclick = () => load("./assets/sample.jpg");
async function load(url) {
  const id = ++version;
  const img = new Image();
  img.src = url;
  try {
    await img.decode();
    if (id === version) await analyze(img);
  } catch {
    if (id === version)
      reset("사진을 읽지 못했소. JPG나 PNG로 다시 시도해 주시오.");
  } finally {
    URL.revokeObjectURL(url);
  }
}
async function analyze(src) {
  const id = ++version;
  let w = src.videoWidth || src.naturalWidth,
    h = src.videoHeight || src.naturalHeight;
  const ratio = src === video ? video.clientWidth / video.clientHeight : w / h;
  const cw = Math.min(w, h * ratio),
    ch = Math.min(h, w / ratio);
  const scale = Math.min(1, 1280 / Math.max(cw, ch));
  photo.width = Math.round(cw * scale);
  photo.height = Math.round(ch * scale);
  if (src === video) ctx.setTransform(-1, 0, 0, 1, photo.width, 0);
  ctx.drawImage(
    src,
    (w - cw) / 2,
    (h - ch) / 2,
    cw,
    ch,
    0,
    0,
    photo.width,
    photo.height,
  );
  ctx.resetTransform();
  stop();
  show("busy");
  $("#status").textContent = "오리 도사가 살피는 중…";
  try {
    const { detect, reading } = await import("./detect.js");
    const [face] = await Promise.all([
      detect(photo),
      new Promise((resolve) => setTimeout(resolve, 950)),
    ]);
    if (id !== version) return;
    if (typeof face === "string") return reset(face);
    result = reading(face, topic);
    for (let i = 0; i < 10; i += 2) {
      ctx.beginPath();
      ctx.arc(
        face.points[i],
        face.points[i + 1],
        face.w * 0.025,
        0,
        Math.PI * 2,
      );
      ctx.fillStyle = "#ffeb25";
      ctx.fill();
      ctx.stroke();
    }
    $("#result small").textContent = result.topic + "  ✦  " + result.feature;
    $("#result h2").textContent = result.title;
    $("#result p").textContent = result.body;
    $("#luck").textContent = result.luck;
    $("details").open = false;
    $("#notes").replaceChildren(
      ...[
        ...result.notes,
        ...result.tips.map(
          (s, i) => ["이럴 때", "해볼 일", "주의"][i] + " · " + s,
        ),
      ].map((s) => {
        const p = document.createElement("p");
        p.textContent = s;
        return p;
      }),
    );
    show("result");
    beep();
  } catch (e) {
    console.error(e);
    reset("분석기를 불러오지 못했소. 최신 브라우저에서 새로고침해 주시오.");
  }
}
$("#save").onclick = async () => {
  const r = result;
  await document.fonts.ready;
  const card = document.createElement("canvas"),
    c = card.getContext("2d");
  card.width = 900;
  card.height = 1200;
  c.fillStyle = "#3945d8";
  c.fillRect(0, 0, 900, 1200);
  c.fillStyle = "#fff4b1";
  c.fillRect(36, 36, 828, 1128);
  c.textAlign = "center";
  function line(text, y, font, color = "#17183d") {
    c.fillStyle = color;
    c.font = font;
    c.fillText(text, 450, y, 740);
  }
  line("✦   관상탐지기   ·   " + r.topic + "   ✦", 132, "38px ng", "#354bdf");
  const img = new Image();
  img.src = "assets/committee.png";
  await img.decode();
  c.drawImage(img, 0, 0, img.width / 2, img.height / 2, 275, 185, 350, 350);
  line(r.title, 640, "78px royal", "#b62416");
  let row = "",
    y = 742;
  for (const word of r.body.split(" ")) {
    c.font = "36px ng";
    if (c.measureText(row + word).width > 710) {
      line(row, y, c.font);
      y += 58;
      row = "";
    }
    row += word + " ";
  }
  line(row, y, "36px ng");
  line(r.luck, 1040, "32px ng");
  line(
    new Date().toLocaleDateString("ko-KR") + "  ·  재미로 보는 관상",
    1110,
    "26px ng",
    "#354bdf",
  );
  const link = document.createElement("a");
  link.href = card.toDataURL();
  link.download = r.title + ".png";
  link.click();
};
