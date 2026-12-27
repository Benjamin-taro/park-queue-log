// 園内マップの「3D」表示。index.html が、初めて「3D」を押したときに読み込む。
// map/<パーク>.svg（tools/make_maps.py が OpenStreetMap から作った地図）を立体のジオラマにし、
// 待ち時間を柱の高さで、混み具合を行列と歩く人で見せる。
// 建物の高さと人の動きは見た目のための作りもの。人の数だけは、その時刻の記録の待ち時間から決めている。
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {SVGLoader} from 'three/addons/loaders/SVGLoader.js';
import {CSS2DRenderer, CSS2DObject} from 'three/addons/renderers/CSS2DRenderer.js';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {UnrealBloomPass} from 'three/addons/postprocessing/UnrealBloomPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

// ── 設定 ─────────────────────────────────────────────
const PER_MIN = 2.4;  // 柱の高さ: 待ち1分あたりの高さ（地図の1単位 = 0.5m）
const SLAB = 36;      // ジオラマの土台の厚さ
// 地面の絵は園内マップの SVG をそのまま使う。色は index.html の明るい配色に合わせる
const MAP_CSS = `.m-land{fill:#efe6cf}.m-edge{fill:none;stroke:#b8a57e;stroke-width:3}.m-grass{fill:#bfe09a}.m-wood{fill:#8fc476}
.m-sand{fill:#f2e1ad}.m-rock{fill:#d3b28c}.m-water{fill:#7fcbee;stroke:#62b6e0;stroke-width:1.5}
.m-stream{fill:none;stroke:#7fcbee;stroke-width:6;stroke-linecap:round}.m-plaza{fill:#fcf6e8}
.m-path{fill:none;stroke:#fcf6e8;stroke-width:6;stroke-linecap:round;stroke-linejoin:round}
.m-rail{fill:none;stroke:#8a6d4b;stroke-width:2.5;stroke-dasharray:6 4}.m-track{fill:none;stroke:#d0605a;stroke-width:1.6}
.m-bldg{fill:#d6c19c}.m-ride{fill:#e5ac77}`;
const LEVEL_COLOR = {l1: '#2fd0b3', l2: '#ffc23d', l3: '#ff7a4f', l4: '#ff5e9f', off: '#8a90a0'};
// 人: 見えるように実物よりかなり大きくしている。引いて見るときは、さらに少し大きくする
const P_SCALE = 1.4, QUEUE_MAX = 10000;
// 歩く人は、園路の長さ7単位につき1人ぶん用意する（1,500〜16,000人）。園路の長いパークでも、混み具合が同じなら同じ密度に見える。
// 上限は、いくつものパークを並べた「全パーク」の地図に合わせてある
const WALK_PER = 7, WALK_MIN = 1500, WALK_MAX = 16000;
// トイレの看板: 柱の高さと看板の高さ（人より少し高く、建物に埋もれない程度）
const WC_POLE = 16, WC_SIGN = 14;
// 行列: 待ち1分あたりの人数と上限、2人並びの前後の間隔、横の間隔、園路の中心からの距離、
// 折り返したときの列の間隔、折り返すまでの長さ
const Q_PER_MIN = 1.2, Q_CAP = 150, Q_STEP = 2.4, Q_PAIR = 1.7, Q_SIDE = 4.5, Q_LANE = 4, Q_ROOM = 260;
// 歩く人の混み具合: 待ち時間を、どのくらい離れたところまで効かせるか（地図の単位）と、混み具合を数える升目の大きさ
const BUSY_REACH = 200, BUSY_CELL = 50;
const PEOPLE_COLORS = ['#ff6b6b', '#ffd93d', '#4dabf7', '#b197fc', '#f783ac', '#ffffff', '#69db7c', '#ff922b', '#3bc9db', '#ffa8a8'];

// ── 小道具 ───────────────────────────────────────────
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const level = w => w <= 15 ? 'l1' : w <= 40 ? 'l2' : w <= 70 ? 'l3' : 'l4';
const hash = i => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const rng = seed => () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
const M_PER_UNIT = 0.5;  // 地図の 1 単位 = 0.5m（tools/make_maps.py と同じ）
const WHITE = new THREE.Color('#ffffff');
// 外形の範囲を文字にしたもの。高さで立てた建物と、地図の建物の層の同じ形を見分ける
const boxKey = pts => { let a = Infinity, b = Infinity, c = -Infinity, d = -Infinity; for (const q of pts) { a = Math.min(a, q.x); b = Math.min(b, q.y); c = Math.max(c, q.x); d = Math.max(d, q.y); } return `${Math.round(a)},${Math.round(b)},${Math.round(c)},${Math.round(d)}`; };
// OpenStreetMap の色（#29afd1、blue など）。読めない書き方は使わない。ジオラマの色に合わせて少し明るくする
const osmColor = s => {
  if (!s) return null;
  s = s.trim().toLowerCase().replace(/[\s_-]/g, '');
  if (!/^#([0-9a-f]{3}|[0-9a-f]{6})$/.test(s) && !(s in THREE.Color.NAMES)) return null;
  return new THREE.Color(s).lerp(WHITE, 0.15);
};
// 屋根の向き: いちばん長い辺の向きを u とし、u と、それに直角な v の幅（L ≧ Wd）と真ん中 c を返す
const roofAxes = pts => {
  let best = 0, u = new THREE.Vector2(1, 0);
  pts.forEach((p, i) => { const q = pts[(i + 1) % pts.length], d = q.clone().sub(p), l = d.length(); if (l > best) { best = l; u = d.divideScalar(l); } });
  let v = new THREE.Vector2(-u.y, u.x);
  const span = w => { let lo = Infinity, hi = -Infinity; for (const p of pts) { const t = p.dot(w); lo = Math.min(lo, t); hi = Math.max(hi, t); } return [lo, hi]; };
  let [a0, a1] = span(u), [b0, b1] = span(v);
  if (b1 - b0 > a1 - a0) { [u, v] = [v, u.clone().negate()]; [a0, a1] = span(u); [b0, b1] = span(v); }
  const c = u.clone().multiplyScalar((a0 + a1) / 2).add(v.clone().multiplyScalar((b0 + b1) / 2));
  return {u, v, c, L: a1 - a0, Wd: b1 - b0};
};
const RIDGE = {gabled: 1, saltbox: 1, gambrel: 1, round: 1, 'side_half-hipped': 1, hipped: 0, 'half-hipped': 0, mansard: 0};
// 屋根の高さが書かれていないときの高さ（単位）。とがった屋根は高め、棟のある屋根は幅の3分の1ほど
const defaultRoof = (roof, ax, total) => {
  const big = Math.max(ax.L, ax.Wd);
  if (roof in RIDGE) return Math.min(ax.Wd * 0.35, total * 0.5);
  if (roof === 'dome') return Math.min(big * 0.5, total * 0.5);
  if (roof === 'onion') return Math.min(big * 0.9, total * 0.6);
  if (roof === 'pyramidal' || roof === 'cone') return Math.min(big * 0.8, total * 0.5);
  return 0;
};
// 屋根: 壁の上端の輪から、形ごとの輪を重ねて面を張る。とがった屋根は真ん中の1点へ、棟のある屋根は棟の線へ寄せていく
function roofGeometry(pts, roof, ax, z0, rh, color) {
  const {u, c} = ax;
  const toward = (p, q, t) => [p.x + (q.x - p.x) * t, p.y + (q.y - p.y) * t];
  let target, prof;  // target(p): 輪が寄っていく先の点。prof: [寄せる割合, 高さの割合] の列
  if (roof in RIDGE) {
    const half = RIDGE[roof] ? ax.L / 2 : Math.max(0, (ax.L - ax.Wd) / 2);
    target = p => { const t = Math.max(-half, Math.min(half, p.clone().sub(c).dot(u))); return c.clone().add(u.clone().multiplyScalar(t)); };
    prof = roof === 'round' ? [[0.13, 0.5], [0.5, 0.87], [1, 1]] : roof === 'gambrel' || roof === 'mansard' ? [[0.25, 0.65], [1, 1]] : [[1, 1]];
  } else {
    target = () => c;
    prof = roof === 'dome' ? [[0.08, 0.38], [0.29, 0.71], [0.62, 0.92], [1, 1]]
      : roof === 'onion' ? [[-0.12, 0.15], [-0.05, 0.35], [0.3, 0.6], [0.7, 0.82], [1, 1]] : [[1, 1]];
  }
  const rings = [pts.map(p => [p.x, p.y, z0])];
  for (const [t, z] of prof) rings.push(pts.map(p => [...toward(p, target(p), t), z0 + rh * z]));
  const pos = [];
  const same = (a, b) => Math.abs(a[0] - b[0]) < 1e-6 && Math.abs(a[1] - b[1]) < 1e-6 && Math.abs(a[2] - b[2]) < 1e-6;
  const tri = (a, b, d) => { if (!same(a, b) && !same(b, d) && !same(a, d)) pos.push(...a, ...b, ...d); };
  for (let r = 0; r + 1 < rings.length; r++) {
    const A = rings[r], B = rings[r + 1];
    for (let i = 0; i < pts.length; i++) {
      const j = (i + 1) % pts.length;
      tri(A[i], A[j], B[j]); tri(A[i], B[j], B[i]);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.computeVertexNormals();
  const col = new Float32Array(pos.length);
  for (let i = 0; i < col.length; i += 3) col.set([color.r, color.g, color.b], i);
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  return geo;
}
const viewBox = svg => svg.match(/viewBox="0 0 (\d+) (\d+)"/).slice(1).map(Number);
const pip = (pts, x, y) => {
  let c = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const a = pts[i], b = pts[j];
    if ((a.y > y) !== (b.y > y) && x < (b.x - a.x) * (y - a.y) / (b.y - a.y) + a.x) c = !c;
  }
  return c;
};

// 太陽の高さと方位（index.html の sun に方位を足したもの）。方位は南から西回り
function sun(ms, lat, lon) {
  const n = (ms - 946728000000) / 864e5, rad = Math.PI / 180;
  const L = 280.46 + 0.9856474 * n, g = (357.528 + 0.9856003 * n) * rad;
  const lam = (L + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)) * rad, eps = 23.439 * rad;
  const dec = Math.asin(Math.sin(eps) * Math.sin(lam));
  const ra = Math.atan2(Math.cos(eps) * Math.sin(lam), Math.cos(lam));
  const gmst = 18.697374558 + 24.06570982441908 * n;
  let H = ((gmst * 15 + lon) * rad - ra) % (2 * Math.PI);
  if (H > Math.PI) H -= 2 * Math.PI; if (H < -Math.PI) H += 2 * Math.PI;
  const la = lat * rad;
  const alt = Math.asin(Math.sin(la) * Math.sin(dec) + Math.cos(la) * Math.cos(dec) * Math.cos(H));
  const az = Math.atan2(Math.sin(H), Math.cos(H) * Math.sin(la) - Math.tan(dec) * Math.cos(la));
  return {alt: alt / rad, altR: alt, az};
}
const SKY = [[-18,'#070e26','#141f45'],[-8,'#18214f','#463b78'],[-2,'#33509a','#e7845e'],[4,'#3d7fcb','#f2bd86'],[14,'#2c7ad0','#a6d4f4']];
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const mix = (a, b, t) => '#' + rgb(a).map((v, i) => Math.round(v + (rgb(b)[i] - v) * t).toString(16).padStart(2, '0')).join('');
function skyColors(alt) {
  if (alt <= SKY[0][0]) return SKY[0].slice(1);
  for (let i = 1; i < SKY.length; i++) if (alt <= SKY[i][0]) {
    const [a0, t0, h0] = SKY[i - 1], [a1, t1, h1] = SKY[i], t = (alt - a0) / (a1 - a0);
    return [mix(t0, t1, t), mix(h0, h1, t)];
  }
  return SKY.at(-1).slice(1);
}

// 園路の折れ線の、始点から s の位置と向き
function walkAt(w, s, out) {
  const c = w.cum;
  let lo = 0, hi = c.length - 2;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (c[m] <= s) lo = m; else hi = m - 1; }
  const L = c[lo + 1] - c[lo] || 1, f = clamp((s - c[lo]) / L, 0, 1), ax = w.xy[lo * 2], az = w.xy[lo * 2 + 1];
  out.tx = (w.xy[lo * 2 + 2] - ax) / L; out.tz = (w.xy[lo * 2 + 3] - az) / L;
  out.x = ax + out.tx * L * f; out.z = az + out.tz * L * f;
  return out;
}

// 園路どうしのつながりを引くための索引。どの園路のどの頂点がどこにあるかを、4単位の升目で丸めて引く
function walkIndex(walks) {
  const idx = new Map();
  for (const w of walks) for (let i = 0; i < w.cum.length; i++) {
    const k = `${Math.round(w.xy[i * 2] / 4)},${Math.round(w.xy[i * 2 + 1] / 4)}`;
    if (!idx.has(k)) idx.set(k, []); idx.get(k).push({w, i});
  }
  idx.near = (x, z) => {
    const out = [], i0 = Math.round(x / 4), j0 = Math.round(z / 4);
    for (let i = i0 - 1; i <= i0 + 1; i++) for (let j = j0 - 1; j <= j0 + 1; j++) out.push(...(idx.get(`${i},${j}`) || []));
    return out;
  };
  return idx;
}

// 園路の s0 から dir の向きに、つながった園路へ乗り継ぎながら maxLen まで辿った折れ線。
// 分かれ道では、いちばんまっすぐ進める園路を選ぶ
function followWalk(net, w, s0, dir, maxLen) {
  const pts = [], at = walkAt(w, s0, {});
  const push = (x, z) => { const n = pts.length; if (!n || Math.hypot(x - pts[n - 2], z - pts[n - 1]) > 0.01) pts.push(x, z); };
  push(at.x, at.z);
  const used = new Set([w]);
  let cur = w, d = dir, sCur = s0, len = 0;
  for (let hop = 0; hop < 12 && len < maxLen; hop++) {
    const c = cur.cum, n = c.length;
    for (let i = d > 0 ? 0 : n - 1; d > 0 ? i < n : i >= 0; i += d) {
      if (d > 0 ? c[i] <= sCur : c[i] >= sCur) continue;
      const m = pts.length;
      push(cur.xy[i * 2], cur.xy[i * 2 + 1]);
      if (pts.length > m) len += Math.hypot(pts[m] - pts[m - 2], pts[m + 1] - pts[m - 1]);
      if (len >= maxLen) break;
    }
    if (len >= maxLen || pts.length < 4) break;
    const m = pts.length, ex = pts[m - 2], ez = pts[m - 1], px = ex - pts[m - 4], pz = ez - pts[m - 3], pl = Math.hypot(px, pz) || 1;
    let best = null, bs = -0.3;  // 来た道を引き返す向きは選ばない
    for (const e of net.near(ex, ez)) {
      const {w: w2, i} = e, x0 = w2.xy[i * 2], z0 = w2.xy[i * 2 + 1];
      if (used.has(w2) || Math.hypot(x0 - ex, z0 - ez) > 6) continue;
      for (const d2 of [1, -1]) {
        const j = i + d2;
        if (j < 0 || j >= w2.cum.length) continue;
        const nx = w2.xy[j * 2] - x0, nz = w2.xy[j * 2 + 1] - z0, sc = (nx * px + nz * pz) / ((Math.hypot(nx, nz) || 1) * pl);
        if (sc > bs) { bs = sc; best = {w: w2, d: d2, s: w2.cum[i]}; }
      }
    }
    if (!best) break;
    cur = best.w; used.add(cur); d = best.d; sCur = best.s;
  }
  const xy = new Float32Array(pts), cum = new Float32Array(pts.length / 2);
  for (let i = 1; i < cum.length; i++) cum[i] = cum[i - 1] + Math.hypot(xy[i * 2] - xy[i * 2 - 2], xy[i * 2 + 1] - xy[i * 2 - 1]);
  return {xy, cum, len: cum.at(-1) || 0};
}

// 行列はアトラクションにいちばん近い園路に作る。先頭をそこに置き、園路を乗り継いで長く伸ばせる側へ2人ずつ並べる。
// 列はアトラクションの側の路肩に寄せ、伸ばせる長さが尽きたら折り返す
function queueSpot(walks, net, px, pz) {
  let best = null, bd = Infinity;
  for (const w of walks) for (let i = 0; i < w.cum.length - 1; i++) {
    const ax = w.xy[i * 2], az = w.xy[i * 2 + 1], dx = w.xy[i * 2 + 2] - ax, dz = w.xy[i * 2 + 3] - az, l2 = dx * dx + dz * dz;
    if (!l2) continue;
    const t = clamp(((px - ax) * dx + (pz - az) * dz) / l2, 0, 1), x = ax + dx * t, z = az + dz * t, d = (x - px) ** 2 + (z - pz) ** 2;
    if (d < bd) { bd = d; best = {w, s0: w.cum[i] + Math.sqrt(l2) * t}; }
  }
  let line;
  if (best && bd <= 160 ** 2) {
    const a = followWalk(net, best.w, best.s0, 1, Q_ROOM), b = followWalk(net, best.w, best.s0, -1, Q_ROOM);
    line = a.len >= b.len ? a : b;
  }
  if (!line || line.len < 10) line = {xy: new Float32Array([px, pz + 18, px + Q_ROOM, pz + 18]), cum: new Float32Array([0, Q_ROOM]), len: Q_ROOM};  // 近くに園路がないときは、柱の手前にまっすぐ並べる
  const at = walkAt(line, 0, {}), side = (px - at.x) * -at.tz + (pz - at.z) * at.tx >= 0 ? 1 : -1;
  return {w: line, s0: 0, dir: 1, side, room: clamp(line.len, 30, Q_ROOM), n: 0, target: 0, speed: 1};
}

const svgCache = new Map();

// トイレの看板の絵: 青地に白で「WC」。車いすで使える（♿）・おむつ替え台（🚼）なら、白い枠に入れて横に足す
const WC_ICON = {wheelchair: '♿', changing: '🚼'};
function wcTexture(flags) {
  const icons = flags.split(' ').map(f => WC_ICON[f]).filter(Boolean);
  const h = 64, w = 96 + icons.length * 52;
  const cv = Object.assign(document.createElement('canvas'), {width: w, height: h}), g = cv.getContext('2d');
  g.fillStyle = '#ffffff'; g.beginPath(); g.roundRect(0, 0, w, h, 14); g.fill();
  g.fillStyle = '#2f6fd6'; g.beginPath(); g.roundRect(4, 4, w - 8, h - 8, 11); g.fill();
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillStyle = '#ffffff'; g.font = '800 36px system-ui, sans-serif'; g.fillText('WC', 48, h / 2 + 2);
  icons.forEach((ic, i) => {
    const x = 92 + i * 52;
    g.fillStyle = '#ffffff'; g.beginPath(); g.roundRect(x, 10, 44, 44, 8); g.fill();
    g.font = '32px system-ui, sans-serif'; g.fillText(ic, x + 22, h / 2 + 2);
  });
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  return {tex, aspect: w / h};
}

// box の中に 3D の園内を作る。onPick(ids) は柱を押したとき（空いたところを押したときは null）、
// onSpin(on) はゆっくり回すかどうかが変わったときに呼ぶ。WebGL が使えないときは例外を投げる
export function createBoard3D(box, {onPick, onSpin} = {}) {
  const renderer = new THREE.WebGLRenderer({antialias: true});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.NeutralToneMapping;
  box.appendChild(renderer.domElement);
  const labelRenderer = new CSS2DRenderer();
  labelRenderer.domElement.className = 'labels';
  box.appendChild(labelRenderer.domElement);
  const msg = Object.assign(document.createElement('p'), {className: 'msg3'});
  box.appendChild(msg);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, 1, 5, 40000);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.maxPolarAngle = 1.38;
  controls.zoomSpeed = 2;
  controls.autoRotateSpeed = 0.35;
  // 2D の地図と同じく、ドラッグ（スマホは1本指）で移動する。回転は右ドラッグか Shift＋ドラッグ（スマホは2本指）
  controls.mouseButtons = {LEFT: THREE.MOUSE.PAN, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.ROTATE};
  controls.touches = {ONE: THREE.TOUCH.PAN, TWO: THREE.TOUCH.DOLLY_ROTATE};
  controls.screenSpacePanning = false;  // 移動は空へ浮かずに、地面に沿って動く
  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(1, 1, {type: THREE.HalfFloatType, samples: 4}));
  composer.setPixelRatio(renderer.getPixelRatio());
  composer.addPass(new RenderPass(scene, camera));
  const bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.12, 0.55, 0.95);  // 明るい所だけ、ごく弱くにじませる
  composer.addPass(bloom);
  composer.addPass(new OutputPass());

  // ふつうのスクロールはページを動かす。拡大は Ctrl／⌘＋スクロール（2D の地図と同じ）とトラックパッドのピンチだけ
  box.addEventListener('wheel', e => { if (!e.ctrlKey && !e.metaKey) e.stopPropagation(); }, {capture: true});

  // 空: 上から地平線へのグラデーション。夜は星を出す
  const skyCv = Object.assign(document.createElement('canvas'), {width: 2, height: 256});
  const skyTex = new THREE.CanvasTexture(skyCv);
  skyTex.colorSpace = THREE.SRGBColorSpace;
  scene.background = skyTex;
  scene.fog = new THREE.Fog('#a6d4f4', 3000, 12000);
  let skyKey = '';
  const paintSky = (top, hor) => {
    if (skyKey === top + hor) return;
    skyKey = top + hor;
    const g = skyCv.getContext('2d'), gr = g.createLinearGradient(0, 0, 0, 256);
    gr.addColorStop(0, top); gr.addColorStop(0.75, hor); gr.addColorStop(1, hor);
    g.fillStyle = gr; g.fillRect(0, 0, 2, 256);
    skyTex.needsUpdate = true;
    scene.fog.color.set(hor);
  };
  const stars = (() => {
    const r = rng(11), n = 700, pos = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const a = r() * Math.PI * 2, y = 0.08 + r() * 0.92, s = Math.sqrt(1 - y * y);
      pos.set([Math.cos(a) * s * 15000, y * 15000, Math.sin(a) * s * 15000], i * 3);
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const p = new THREE.Points(g, new THREE.PointsMaterial({color: '#ffffff', size: 2.2, sizeAttenuation: false, fog: false, transparent: true, opacity: 0, depthWrite: false}));
    scene.add(p); return p;
  })();

  const hemi = new THREE.HemisphereLight('#d6ebff', '#6b5a44', 1.65);  // 光は一日じゅう昼のまま（paintTime を参照）
  const sunL = new THREE.DirectionalLight('#fff6e8', 2.85);
  sunL.castShadow = true;
  const coarse = matchMedia('(pointer: coarse)').matches;
  sunL.shadow.mapSize.set(coarse ? 2048 : 4096, coarse ? 2048 : 4096);
  sunL.shadow.bias = -0.0004;
  sunL.shadow.normalBias = 0.8;
  scene.add(hemi, sunL, sunL.target);

  // 全パークで使い回す形と色
  const colGeo = new THREE.CylinderGeometry(7, 7, 1, 24, 1); colGeo.translate(0, 0.5, 0);
  const gemGeo = new THREE.OctahedronGeometry(8.5, 0);
  const baseGeo = new THREE.CylinderGeometry(13, 14, 2.4, 28);
  const levelMats = Object.fromEntries(Object.entries(LEVEL_COLOR).map(([k, c]) => [k, new THREE.MeshStandardMaterial({color: c, emissive: c, emissiveIntensity: 0.3, roughness: 0.35, metalness: 0.1})]));
  const baseMat = new THREE.MeshStandardMaterial({color: '#ffffff', roughness: 0.5});
  // 人の形。体（服）・ズボン・頭（肌）・髪は全員にあり、カチューシャ（リボン・ネコ耳）・帽子・風船は一部の人だけが持つ。
  // 足もとが y = 0、頭のてっぺんが y ≒ 5.1。耳が2つ丸く付いたカチューシャはディズニーの商標の形なので作らない
  const part = (geo, x = 0, y = 0, z = 0, sx = 1, sy = 1, sz = 1, rz = 0) => {
    const g = geo.index ? geo.toNonIndexed() : geo; if (g !== geo) geo.dispose();
    g.scale(sx, sy, sz); if (rz) g.rotateZ(rz); g.translate(x, y, z); return g;
  };
  const merge = (...gs) => { const g = mergeGeometries(gs); gs.forEach(x => x.dispose()); return g; };
  const bodyGeo = part(new THREE.CapsuleGeometry(0.9, 1.8, 2, 6), 0, 1.8, 0);
  const pantsGeo = merge(part(new THREE.SphereGeometry(0.94, 8, 3, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), 0, 0.9, 0),
    part(new THREE.CylinderGeometry(0.94, 0.94, 0.8, 8, 1, true), 0, 1.3, 0));
  const headGeo = part(new THREE.SphereGeometry(0.8, 8, 6), 0, 4.3, 0);
  const hairGeo = part(new THREE.SphereGeometry(0.86, 8, 3, 0, Math.PI * 2, 0, Math.PI * 0.52), 0, 4.32, -0.04);
  const band = () => part(new THREE.TorusGeometry(0.9, 0.09, 4, 10, Math.PI), 0, 4.3, 0);
  const ACC_GEOS = [
    // 小物は、引いて見ても分かるように実物より大きめにしてある
    merge(band(), part(new THREE.SphereGeometry(0.48, 6, 4), 0.02, 5.4, 0, 1, 0.75, 0.5, 0.4),     // リボンのカチューシャ
      part(new THREE.SphereGeometry(0.48, 6, 4), 0.82, 5.12, 0, 1, 0.75, 0.5, -0.4), part(new THREE.SphereGeometry(0.2, 5, 4), 0.42, 5.27, 0)),
    merge(band(), part(new THREE.ConeGeometry(0.36, 0.85, 4), -0.6, 5.35, 0, 1, 1, 0.6, 0.5),      // ネコ耳のカチューシャ
      part(new THREE.ConeGeometry(0.36, 0.85, 4), 0.6, 5.35, 0, 1, 1, 0.6, -0.5)),
    merge(part(new THREE.SphereGeometry(0.9, 8, 3, 0, Math.PI * 2, 0, Math.PI * 0.5), 0, 4.42, 0),  // 帽子（キャップ）
      part(new THREE.BoxGeometry(1.1, 0.07, 0.75), 0, 4.45, 0.85)),
    merge(part(new THREE.SphereGeometry(1, 8, 6), 1.3, 8.9, 0, 1, 1.15, 1),                         // 風船
      part(new THREE.CylinderGeometry(0.05, 0.05, 5.4, 3), 1.15, 5.1, 0, 1, 1, 1, 0.03)),
  ];
  const ACC_SHARE = [0.16, 0.11, 0.1, 0.07];  // 持つ人の割合のめやす（入れ物の大きさに使う）
  const personMat = new THREE.MeshStandardMaterial({roughness: 0.7});
  const colorsOf = a => a.map(c => new THREE.Color(c));
  const SKIN = colorsOf(['#f6d5b8', '#f1c7a5', '#e0ac80', '#c68a5e', '#9c6644', '#6f4a33']);
  const HAIR = colorsOf(['#1f1b18', '#2b2220', '#3b2a20', '#5a3d2b', '#8a5a36', '#c9a26b', '#d8c39a', '#9a9a9a']);
  const PANTS = colorsOf(['#2f4a7a', '#3a3f4b', '#24324f', '#6b5b45', '#bfae8e', '#1f1f24', '#4f6d8f', '#7a4f6d']);
  const ACC_COLORS = [colorsOf(['#ff4f8b', '#e8344e', '#ff9ec4', '#b07cff', '#ffd43b', '#ffffff', '#1b1b1f']),
    colorsOf(['#1b1b1f', '#ff9ec4', '#ffffff', '#b07cff', '#ff922b']), colorsOf(['#e8344e', '#2f6fdb', '#1b1b1f', '#ffffff', '#2b8a3e']),
    colorsOf(['#ff6b6b', '#ffd43b', '#4dabf7', '#b197fc', '#69db7c', '#ff922b', '#f783ac'])];
  // ひとりずつの見た目。決まった順に並べておき、歩く人は番号で、並ぶ人は柱と列の番号で選ぶ（動いても同じ人は同じ見た目）
  const LOOKS = (() => {
    const r = rng(20261221), of = a => a[Math.floor(r() * a.length)];
    return Array.from({length: 1024}, () => {
      const kid = r() < 0.18, x = r();
      const acc = x < 0.16 ? 0 : x < 0.27 ? 1 : x < 0.37 ? 2 : -1;
      const balloon = r() < (kid ? 0.25 : 0.03);
      return {k: kid ? 0.72 : 0.94 + r() * 0.12, skin: of(SKIN), hair: of(HAIR), pants: of(PANTS),
        acc, accC: acc >= 0 ? of(ACC_COLORS[acc]) : null, balloon, balC: of(ACC_COLORS[3])};
    });
  })();
  const personColors = PEOPLE_COLORS.map(c => new THREE.Color(c));
  // 行列に並ぶ人の服は、柱と同じ混み具合の色にする（少しだけ元の服の色を混ぜて、ひとりずつ違って見せる）。
  // 列の長さと色で、どこがどのくらい混んでいるかが人からも読める
  const queueColors = Object.fromEntries(Object.entries(LEVEL_COLOR).map(([k, c]) => [k, personColors.map(pc => new THREE.Color(c).lerp(pc, 0.25))]));
  const shared = new Set([colGeo, gemGeo, baseGeo, bodyGeo, pantsGeo, headGeo, hairGeo, ...ACC_GEOS, personMat, baseMat, ...Object.values(levelMats)]);
  // 人の集まり。体・ズボン・頭・髪は同じ並びなので、置き場所（instanceMatrix）を体と共有し、色だけを別に持つ。
  // 小物は持つ人だけを前から詰めて描く
  const peopleSet = n => {
    const mk = (geo, cap) => {
      const m = new THREE.InstancedMesh(geo, personMat, cap);
      m.setColorAt(0, WHITE);
      m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); m.instanceColor.setUsage(THREE.DynamicDrawUsage);
      m.frustumCulled = false; m.count = 0;
      return m;
    };
    const body = mk(bodyGeo, n);
    const twins = [pantsGeo, headGeo, hairGeo].map(geo => { const m = mk(geo, n); m.instanceMatrix = body.instanceMatrix; return m; });
    const acc = ACC_GEOS.map((geo, k) => mk(geo, Math.ceil(n * ACC_SHARE[k] * 1.6) + 32));
    const group = new THREE.Group(); group.add(body, ...twins, ...acc);
    return {group, body, twins, acc, n: 0, na: [0, 0, 0, 0]};
  };
  const setC = (m, i, c) => { const a = m.instanceColor.array; a[i * 3] = c.r; a[i * 3 + 1] = c.g; a[i * 3 + 2] = c.b; };
  const place = (m, i, x, y, z, s) => { const a = m.instanceMatrix.array, o = i * 16; a[o] = a[o + 5] = a[o + 10] = s; a[o + 12] = x; a[o + 13] = y; a[o + 14] = z; };
  const putAcc = (set, k, x, y, z, s, c) => {
    const m = set.acc[k], j = set.na[k];
    if (j >= m.instanceColor.count) return;
    set.na[k]++; place(m, j, x, y, z, s); setC(m, j, c);
  };
  // 人をひとり置く。s は大きさ（子どもは小さく）、shirt は服の色
  const putPerson = (set, x, y, z, s, look, shirt) => {
    const i = set.n;
    if (i >= set.body.instanceColor.count) return;
    set.n++; s *= look.k;
    place(set.body, i, x, y, z, s);
    setC(set.body, i, shirt); setC(set.twins[0], i, look.pants); setC(set.twins[1], i, look.skin); setC(set.twins[2], i, look.hair);
    if (look.acc >= 0) putAcc(set, look.acc, x, y, z, s, look.accC);
    if (look.balloon) putAcc(set, 3, x, y, z, s, look.balC);
  };
  const flushPeople = set => {
    for (const m of [set.body, ...set.twins]) { m.count = set.n; m.instanceColor.needsUpdate = true; }
    set.body.instanceMatrix.needsUpdate = true;
    set.acc.forEach((m, k) => { m.count = set.na[k]; m.instanceMatrix.needsUpdate = true; m.instanceColor.needsUpdate = true; });
    set.n = 0; set.na.fill(0);
  };

  // ── 状態 ───────────────────────────────────────────
  let park = null, world = null, pins = [], crowd = null, envMats = [], wcs = null;  // wcs: トイレの看板をまとめた組
  let R = 1500, mapW = 2000, mapH = 2000, builtKey = null, loadingKey = null;
  let want = null, curData, curSel = null, lastPaint = 0, active = false, onScreen = true, zoomGoal = null;
  const fly = {to: null}, intro = {t: 1, from: 1, dist: 0};

  const resize = () => {
    const w = box.clientWidth, h = box.clientHeight;
    if (!w || !h) return;
    camera.aspect = w / h; camera.updateProjectionMatrix();
    renderer.setSize(w, h); composer.setSize(w, h); labelRenderer.setSize(w, h);
  };
  new ResizeObserver(resize).observe(box);
  const run = () => renderer.setAnimationLoop(active && onScreen ? frame : null);
  new IntersectionObserver(([e]) => { onScreen = e.isIntersecting; run(); }).observe(box);  // 画面の外では描かない

  // 夜に暗くする「周り」の素材（土台・建物・木・線路）。柱と人は入れず、昼と同じに見せる
  const envMat = m => (envMats.push([m, m.color.clone()]), m);
  const setSpin = on => { controls.autoRotate = on; onSpin?.(on); };
  controls.addEventListener('start', () => { fly.to = null; zoomGoal = null; intro.t = 1; if (controls.autoRotate) setSpin(false); });

  async function mapTexture(svgText) {
    const [W, H] = viewBox(svgText);
    const k = Math.min(renderer.capabilities.maxTextureSize, 4096) / Math.max(W, H), tw = Math.round(W * k), th = Math.round(H * k);
    const styled = svgText.replace(/<svg([^>]*)>/, `<svg$1 width="${tw}" height="${th}"><style>${MAP_CSS}</style>`);
    const url = URL.createObjectURL(new Blob([styled], {type: 'image/svg+xml'}));
    try {
      const img = new Image(); img.src = url;
      await img.decode();
      const cv = Object.assign(document.createElement('canvas'), {width: tw, height: th});
      cv.getContext('2d').drawImage(img, 0, 0, tw, th);
      const tex = new THREE.CanvasTexture(cv);
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
      // 土台の上面の UV は (x, -y)（SVG の座標で y を反転したもの）なので、それを 0〜1 に直す
      tex.repeat.set(1 / W, 1 / H); tex.offset.set(0, 1);
      return tex;
    } finally { URL.revokeObjectURL(url); }
  }

  function disposeWorld() {
    if (!world) return;
    world.traverse(o => {
      if (o.isCSS2DObject) o.element.remove();
      if (o.geometry && !shared.has(o.geometry)) o.geometry.dispose();
      for (const m of [].concat(o.material || [])) if (!shared.has(m)) { m.map?.dispose(); m.dispose(); }
    });
    scene.remove(world);
    world = null; pins = []; crowd = null; envMats = []; wcs = null; builtKey = null;
  }

  async function loadPark(p) {
    loadingKey = p.key;
    msg.textContent = '園内を組み立てています…'; msg.hidden = false;
    try {
      let svg = svgCache.get(p.key);
      if (!svg) {
        const res = await fetch(`map/${p.key}.svg`);
        if (!res.ok) throw new Error(res.status);
        svg = await res.text(); svgCache.set(p.key, svg);
      }
      const tex = await mapTexture(svg);
      if (loadingKey !== p.key) { tex.dispose(); return; }
      disposeWorld();
      park = p; world = buildWorld(svg, tex); scene.add(world);
      builtKey = p.key; loadingKey = null; curData = undefined; curSel = null;
      msg.hidden = true;
      frameCamera();
      apply();
    } catch {
      if (loadingKey === p.key) { loadingKey = null; msg.textContent = '地図を読み込めませんでした'; }
    }
  }

  // OpenStreetMap の高さ（Simple 3D Buildings）で建物を立てる。地図の <defs> の中の m-3d に、建物ごとの外形と
  // data-h（高さ m。屋根を含む）・data-mh（下端 m）・data-roof（屋根の形）・data-rh（屋根の高さ m）・data-c / data-rc（壁と屋根の色）がある。
  // data-h="0" は、部品（塔など）に分けて立てるので輪郭は立てない建物。返すのは、立てた（立てない印も含む）外形の範囲の集まり
  function realBuildings(svgText, W, H, inLand, g) {
    const skip = new Set();
    const src = svgText.match(/<g class="m-3d">([\s\S]*?)<\/g>/);
    if (!src) return skip;
    const parsed = new SVGLoader().parse(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}"><g transform="scale(1,-1)">${src[1]}</g></svg>`);
    const U = 1 / M_PER_UNIT, geos = [];
    for (const path of parsed.paths) {
      const at = k => path.userData.node.getAttribute(k);
      const shapes = path.toShapes();
      for (const sh of shapes) skip.add(boxKey(sh.getPoints()));
      const top = +at('data-h') * U;
      if (!top) continue;
      const bottom = (+at('data-mh') || 0) * U, given = at('data-roof');
      const wall = osmColor(at('data-c')) || new THREE.Color(at('data-ride') ? '#f2b884' : '#f3e5cb');
      for (const sh of shapes) {
        const pts = sh.getPoints();
        if (pts.length > 1 && pts[0].equals(pts[pts.length - 1])) pts.pop();
        if (pts.length < 3) continue;
        const area = Math.abs(THREE.ShapeUtils.area(pts));
        if (area < 4) continue;
        const cx = pts.reduce((a, q) => a + q.x, 0) / pts.length, cy = pts.reduce((a, q) => a + q.y, 0) / pts.length;
        if (!inLand(cx, cy)) continue;
        const ax = roofAxes(pts), total = top - bottom;
        if (total <= 0) continue;
        // 屋根の形が書かれていない細長い建物（高さが短い辺の1.5倍以上）は、城の塔のような、とがった屋根の塔とみなす。
        // 細いほど屋根を高くし、とても細いものは尖塔にする
        const slim = total / Math.max(ax.Wd, 1), tower = !given && slim >= 1.5;
        const roof = given || (tower ? 'pyramidal' : 'flat');
        const roofC = osmColor(at('data-rc')) || (roof === 'flat' ? wall.clone().lerp(WHITE, 0.25) : new THREE.Color(tower ? '#8fa6c9' : '#c98f6b'));
        let rh = at('data-rh') != null ? +at('data-rh') * U : tower ? total * clamp((slim - 1.5) / 4, 0.25, 0.85) : roof === 'flat' ? 0 : defaultRoof(roof, ax, total);
        rh = Math.min(rh, total * 0.85);
        const walls = new THREE.ExtrudeGeometry(sh, {depth: Math.max(0.5, total - rh), bevelEnabled: false, curveSegments: 1});
        walls.translate(0, 0, bottom); walls.deleteAttribute('uv');
        // 面の組 0 が上下のふた、1 が壁。平らな屋根なら、ふたを屋根の色にする
        const col = new Float32Array(walls.attributes.position.count * 3);
        for (const gr of walls.groups) {
          const c = gr.materialIndex === 0 && roof === 'flat' ? roofC : wall;
          for (let i = gr.start; i < gr.start + gr.count; i++) col.set([c.r, c.g, c.b], i * 3);
        }
        walls.setAttribute('color', new THREE.BufferAttribute(col, 3));
        geos.push(walls);
        if (rh > 0) geos.push(roofGeometry(pts, roof, ax, bottom + total - rh, rh, roofC));
      }
    }
    if (geos.length) {
      const geo = mergeGeometries(geos); geos.forEach(x => x.dispose());
      geo.rotateX(-Math.PI / 2);
      const m = new THREE.Mesh(geo, envMat(new THREE.MeshStandardMaterial({vertexColors: true, roughness: 0.8, side: THREE.DoubleSide})));
      m.castShadow = m.receiveShadow = true; g.add(m);
    }
    return skip;
  }

  function buildWorld(svgText, tex) {
    const [W, H] = viewBox(svgText);
    R = Math.hypot(W, H) / 2; mapW = W; mapH = H;
    const g = new THREE.Group();
    g.position.set(-W / 2, 0, -H / 2);
    // SVG の y は下向きなので、y を反転してから寝かせる。寝かせた後は three の z = SVG の y になる
    const parsed = new SVGLoader().parse(svgText.replace(/(<svg[^>]*>)/, '$1<g transform="scale(1,-1)">').replace('</svg>', '</g></svg>'));
    const layer = {};
    for (const path of parsed.paths) {
      const cls = path.userData.node.getAttribute?.('class');
      if (cls) (layer[cls] ||= []).push(path);
    }
    const shapesOf = cls => (layer[cls] || []).flatMap(p => p.toShapes());
    const lay = geo => { geo.rotateX(-Math.PI / 2); return geo; };
    const r = rng(park.key.length * 97 + 5);

    // 土台: 敷地の形の厚い板。上面に園内マップの絵を貼る
    const land = shapesOf('m-land');
    const landPts = land.map(s => s.getPoints());
    const inLand = (x, y) => landPts.some(pts => pip(pts, x, y));
    const slabGeo = lay(new THREE.ExtrudeGeometry(land, {depth: SLAB, bevelEnabled: false, curveSegments: 1}));
    slabGeo.translate(0, -SLAB, 0);
    const slab = new THREE.Mesh(slabGeo, [
      envMat(new THREE.MeshStandardMaterial({map: tex, roughness: 0.95})),
      envMat(new THREE.MeshStandardMaterial({color: '#a3825a', roughness: 1})),
    ]);
    slab.receiveShadow = true;
    g.add(slab);

    // 建物（OpenStreetMap に高さがあるもの）: 実際の高さ・屋根の形・色で立てる。立てた建物の外形は skip に入れ、下の作りものでは立てない
    const skip = realBuildings(svgText, W, H, inLand, g);

    // 建物（高さがないもの）: 形を押し出す。高さは実物ではなく見た目のための作りもの（大きい建物ほど少し高い）
    const extrude = (cls, base, vary, color) => {
      const geos = [];
      shapesOf(cls).forEach((sh, i) => {
        const pts = sh.getPoints();
        if (pts.length < 3 || skip.has(boxKey(pts))) return;
        const area = Math.abs(THREE.ShapeUtils.area(pts));
        if (area < 25) return;
        const cx = pts.reduce((a, q) => a + q.x, 0) / pts.length, cy = pts.reduce((a, q) => a + q.y, 0) / pts.length;
        if (!inLand(cx, cy)) return;
        const h = base + hash(i + cls.length * 1000) * vary + Math.min(Math.sqrt(area) * 0.06, 10);
        geos.push(new THREE.ExtrudeGeometry(sh, {depth: h, bevelEnabled: false, curveSegments: 1}));
      });
      if (!geos.length) return;
      const geo = lay(mergeGeometries(geos)); geos.forEach(x => x.dispose());
      const m = new THREE.Mesh(geo, envMat(new THREE.MeshStandardMaterial({color, roughness: 0.8}))); m.castShadow = m.receiveShadow = true; g.add(m);
    };
    // 低めにしておく。高いと、園路の行列や人が建物の陰に隠れる
    extrude('m-bldg', 5, 6, '#f3e5cb');
    extrude('m-ride', 8, 8, '#f2b884');

    // 木: 森と芝生の中に、ころんとした木を植える
    const trees = [];
    const plant = (cls, per) => {
      for (const sh of shapesOf(cls)) {
        const pts = sh.getPoints(), holes = sh.holes.map(h => h.getPoints());
        let n = Math.round(Math.abs(THREE.ShapeUtils.area(pts)) / per);
        if (!n) continue;
        let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
        for (const q of pts) { x0 = Math.min(x0, q.x); x1 = Math.max(x1, q.x); y0 = Math.min(y0, q.y); y1 = Math.max(y1, q.y); }
        for (let tries = n * 4; n > 0 && tries > 0; tries--) {
          const x = x0 + r() * (x1 - x0), y = y0 + r() * (y1 - y0);
          if (pip(pts, x, y) && !holes.some(h => pip(h, x, y)) && inLand(x, y)) { trees.push([x, y]); n--; }
        }
      }
    };
    plant('m-wood', 420); plant('m-grass', 2600);
    if (trees.length > 7000) trees.length = 7000;
    if (trees.length) {
      const tm = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1, 0), envMat(new THREE.MeshStandardMaterial({roughness: 0.9, flatShading: true})), trees.length);
      const greens = ['#5aa95a', '#4a9650', '#74bb5e', '#3f8a52', '#88c766'].map(c => new THREE.Color(c));
      const o = new THREE.Object3D();
      trees.forEach(([x, y], i) => {
        const s = 5 + r() * 7;
        o.position.set(x, s * 0.9, -y); o.scale.set(s, s * (1.1 + r() * 0.5), s); o.rotation.set(0, r() * 6.3, 0); o.updateMatrix();
        tm.setMatrixAt(i, o.matrix); tm.setColorAt(i, greens[i % greens.length]);
      });
      tm.castShadow = tm.receiveShadow = true;
      g.add(tm);
    }

    // ジェットコースターの線路: 地図の線を宙に浮かせて管にする（高さの上下は作りもの）
    const tubes = [];
    (layer['m-track'] || []).forEach((p, k) => p.subPaths.forEach((sp, j) => {
      const len = sp.getLength();
      if (len < 40) return;
      const n = Math.max(8, Math.round(len / 14)), q = sp.getSpacedPoints(n);
      if (!inLand(q[0].x, q[0].y)) return;
      const ph = hash(k * 31 + j) * 6;
      const pts = q.map((v, i) => new THREE.Vector3(v.x, 16 + 10 * Math.sin(i * 0.32 + ph) + 6 * Math.sin(i * 0.11 + ph * 2), -v.y));
      tubes.push(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), n * 3, 1.5, 6, false));
      pts.forEach((v, i) => {
        if (i % 3) return;
        const c = new THREE.CylinderGeometry(0.55, 0.55, v.y, 4); c.translate(v.x, v.y / 2, v.z); tubes.push(c);
      });
    }));
    if (tubes.length) {
      const m = new THREE.Mesh(mergeGeometries(tubes), envMat(new THREE.MeshStandardMaterial({color: '#e0523f', roughness: 0.35, metalness: 0.4})));
      tubes.forEach(x => x.dispose());
      m.castShadow = true; g.add(m);
    }

    // 歩く人のための園路の折れ線（three の x, z と、始点からの長さ）
    const walks = [];
    for (const p of layer['m-path'] || []) for (const sp of p.subPaths) {
      const q = sp.getPoints();
      if (q.length < 2 || !inLand(q[0].x, q[0].y)) continue;
      const xy = new Float32Array(q.length * 2), cum = new Float32Array(q.length);
      q.forEach((v, i) => { xy[i * 2] = v.x; xy[i * 2 + 1] = -v.y; if (i) cum[i] = cum[i - 1] + Math.hypot(v.x - q[i - 1].x, v.y - q[i - 1].y); });
      if (cum.at(-1) >= 20) walks.push({xy, cum, len: cum.at(-1)});
    }
    const net = walkIndex(walks), gw = Math.ceil(W / BUSY_CELL) + 1, gh = Math.ceil(H / BUSY_CELL) + 1;
    const acc = []; let tot = 0;
    for (const w of walks) acc.push(tot += w.len);
    const nWalk = walks.length ? clamp(Math.round(tot / WALK_PER), WALK_MIN, WALK_MAX) : 0;
    crowd = {walk: peopleSet(Math.max(nWalk, 1)), queue: peopleSet(QUEUE_MAX), walkers: [], busy: new Float32Array(gw * gh), cellPark: new Array(gw * gh), gw, gh};
    if (nWalk) {
      const pick = () => { const v = r() * tot; let lo = 0, hi = acc.length - 1; while (lo < hi) { const m = (lo + hi) >> 1; if (acc[m] < v) lo = m + 1; else hi = m; } return walks[lo]; };
      crowd.walkers = Array.from({length: nWalk}, () => { const w = pick(); return {w, s: r() * w.len, dir: r() < 0.5 ? -1 : 1, v: 2.5 + r() * 3.5, lat: (r() - 0.5) * 4.6, seg: 0, ph: r() * 6.3, u: r(), f: 0}; });
    }
    g.add(crowd.walk.group, crowd.queue.group);

    // 待ち時間の柱: 地図の <circle data-rides> の位置に立てる。どのアトラクションを出すかは記録を読んでから決める
    const doc = new DOMParser().parseFromString(svgText, 'image/svg+xml');
    doc.querySelectorAll('[data-rides]').forEach((a, i) => {
      const x = +a.getAttribute('cx'), z = +a.getAttribute('cy');
      const grp = new THREE.Group(); grp.position.set(x, 0, z); grp.visible = false;
      const base = new THREE.Mesh(baseGeo, baseMat); base.position.y = 1.2; base.receiveShadow = true;
      const col = new THREE.Mesh(colGeo, levelMats.off); col.castShadow = true;
      const gem = new THREE.Mesh(gemGeo, levelMats.off); gem.castShadow = true;
      const el = document.createElement('button');
      el.type = 'button'; el.className = 'p3 off'; el.innerHTML = '<b></b><span class="nm"></span>';
      const label = new CSS2DObject(el); label.center.set(0.5, 1); label.visible = false;
      grp.add(base, col, gem, label);
      const pin = {all: a.getAttribute('data-rides').split(' '), ids: [], key: '', grp, col, gem, el, b: el.firstChild, nm: el.lastChild, label,
        h: 0, target: 0, lvl: 'off', phase: hash(i) * 6.3, x, z, q: queueSpot(walks, net, x, z)};
      col.userData.pin = gem.userData.pin = pin;
      el.addEventListener('click', e => { e.stopPropagation(); if (pin.key) onPick?.(pin.key); });
      pins.push(pin); g.add(grp);
    });
    // 「全パーク」の地図では、パークの名前を敷地の上の端に浮かべる
    doc.querySelectorAll('[data-park]').forEach(a => {
      const name = park.parts?.find(p => p.key === a.getAttribute('data-park'))?.tab;
      if (!name) return;
      const el = Object.assign(document.createElement('div'), {className: 'park3', textContent: name});
      const label = new CSS2DObject(el); label.position.set(+a.getAttribute('cx'), 60, +a.getAttribute('cy'));
      g.add(label);
    });
    // トイレ: 細い柱の上に看板を立てる。看板はいつもこちらを向き、夜も明るいまま
    wcs = new THREE.Group();
    const poles = [], signs = {};
    doc.querySelectorAll('[data-wc]').forEach(a => {
      const x = +a.getAttribute('cx'), z = +a.getAttribute('cy'), f = a.getAttribute('data-wc') || '';
      if (!signs[f]) { const {tex, aspect} = wcTexture(f); signs[f] = {mat: new THREE.SpriteMaterial({map: tex}), aspect}; }
      const sp = new THREE.Sprite(signs[f].mat);
      sp.position.set(x, 0, z); sp.userData.aspect = signs[f].aspect;  // 大きさと高さは毎フレーム sizeSigns で決める
      wcs.add(sp);
      const c = new THREE.CylinderGeometry(0.6, 0.6, WC_POLE, 6); c.translate(x, WC_POLE / 2, z); poles.push(c);
    });
    if (poles.length) {
      const m = new THREE.Mesh(mergeGeometries(poles), envMat(new THREE.MeshStandardMaterial({color: '#dfe3ea', roughness: 0.6})));
      poles.forEach(c => c.dispose());
      m.castShadow = true; wcs.add(m);
    }
    g.add(wcs);
    return g;
  }

  // ふだんは入口（地図の下）の側から見下ろす。縦長の画面で横長の地図のときは、横から見て長い辺を縦に置く
  function frameCamera(from = 1.7) {
    resize();
    controls.target.set(0, R * 0.12, 0);
    const t = Math.tan(camera.fov * Math.PI / 360), a = camera.aspect, side = a < 1 && mapW > mapH * 1.15;
    const across = (side ? mapH : mapW) / 2, deep = (side ? mapW : mapH) / 2;
    const dist = Math.max(across / (t * a), deep * 0.8 / t), az = side ? Math.PI / 2 : 0, pol = 0.92;
    controls.minDistance = 120; controls.maxDistance = Math.max(R * 4, dist * 2);
    intro.dist = dist; intro.from = reduceMotion ? 1 : from; intro.t = 0;
    const d0 = dist * intro.from;
    camera.position.set(Math.sin(pol) * Math.sin(az) * d0, Math.cos(pol) * d0, Math.sin(pol) * Math.cos(az) * d0).add(controls.target);
    fly.to = null; zoomGoal = null;
    scene.fog.near = R * 2.5; scene.fog.far = R * 9;
    const sc = sunL.shadow.camera;
    sc.left = sc.bottom = -R * 1.05; sc.right = sc.top = R * 1.05; sc.near = 10; sc.far = R * 6;
    sc.updateProjectionMatrix();
  }

  // 現地の太陽の高さと方位で、空の色・影の向き・周りの暗さを決める。
  // 光そのものはいつも昼のままにして、柱と人は夜でも昼と同じ色で見せる。夕方と夜は、周りの素材の色だけを沈める
  const tintDusk = new THREE.Color('#ffd2a6'), tintNight = new THREE.Color('#3b4570'), tint = new THREE.Color();
  function paintTime(ms) {
    const {alt, altR, az} = sun(ms, park.lat, park.lon);
    const [top, hor] = skyColors(alt);
    paintSky(top, hor);
    const night = 1 - clamp((alt + 3) / 9, 0, 1);
    // 方位は「東 = SVG の右、南 = SVG の下」で出し、地図を回した角度（rot）だけ回す
    const rot = (park.rot || 0) * Math.PI / 180, ca = Math.cos(rot), sa = Math.sin(rot);
    let e, s, h;
    if (alt > -3) {
      const a = Math.max(altR, 22 * Math.PI / 180);  // 夕方は影の向きだけ合わせ、光は高めから当てる
      e = -Math.sin(az) * Math.cos(a); s = Math.cos(az) * Math.cos(a); h = Math.sin(a);
    } else {  // 夜は月の向きから
      e = -0.35; s = 0.45; h = 0.82;
    }
    sunL.position.set(e * ca - s * sa, h, e * sa + s * ca).normalize().multiplyScalar(R * 3);
    tint.set('#ffffff').lerp(tintDusk, 1 - clamp(alt / 15, 0, 1)).lerp(tintNight, night);
    for (const [m, c] of envMats) m.color.copy(c).multiply(tint);
    stars.material.opacity = clamp((-alt - 4) / 8, 0, 1);
    lastPaint = Date.now();
  }

  // index.html から渡された状態（パーク・記録・時刻・選んだアトラクション）に合わせる
  function apply() {
    const w = want;
    if (!w || !world || w.park.key !== builtKey) return;
    wcs.visible = w.wc !== false;
    if (w.data !== curData) {
      curData = w.data;
      for (const p of pins) {
        p.ids = w.data ? p.all.filter(id => w.data.byId.has(id)) : [];
        p.key = p.ids.join(' ');
        p.grp.visible = p.label.visible = p.ids.length > 0;
        p.nm.textContent = p.ids.length ? w.data.byId.get(p.ids[0]).name : '';
        p.park = p.ids.length ? w.data.byId.get(p.ids[0]).park : undefined;
      }
      // 升目がどのパークにあるか（いちばん近い柱のパーク）。「全パーク」の地図では、人の多さをパークごとに決める
      const has = pins.filter(p => p.ids.length);
      for (let j = 0, n = 0; j < crowd.gh; j++) for (let i = 0; i < crowd.gw; i++, n++) {
        let best = null, bd = Infinity;
        for (const p of has) { const d = (p.x - i * BUSY_CELL) ** 2 + (p.z - j * BUSY_CELL) ** 2; if (d < bd) { bd = d; best = p; } }
        crowd.cellPark[n] = best?.park;
      }
    }
    const s = w.data?.snaps[w.idx];
    for (const p of pins) {
      if (!p.ids.length) { p.target = 0; p.q.target = 0; continue; }
      const x = s?.v.get(p.ids[0]), open = !!x?.open, lvl = open ? level(x.wait) : 'off';
      p.target = open ? Math.max(6, x.wait * PER_MIN) : 0;
      if (lvl !== p.lvl) { p.lvl = lvl; p.col.material = p.gem.material = levelMats[lvl]; }
      p.el.className = `p3 ${lvl}${p.key === w.selected ? ' sel' : ''}`;
      p.b.textContent = open ? x.wait : x ? '休止' : '—';
      p.el.setAttribute('aria-label', `${p.nm.textContent} ${open ? x.wait + '分' : x ? '休止' : '記録なし'}`);
      p.el.hidden = !open && p.key !== w.selected && (w.hideClosed || !s?.open);  // 閉園中は「休止」を並べない
      p.gem.visible = open;
      p.q.target = open && x.wait > 0 ? Math.min(Q_CAP, Math.round(x.wait * Q_PER_MIN)) : 0;
      p.q.speed = clamp(30 / ((open ? x.wait : 0) + 10), 0.25, 2.2);  // 待ちが長いほど、列はゆっくり進む
    }
    // 歩く人の混み具合（升目ごとに、用意した人のうち何割を見せるか）は、パーク全体と近くの混み具合で決める。
    // 全体: ボードに出す「平均待ち」（営業中のアトラクションの平均）で、園内の人の多さが決まる。5分でほぼ無人、60分で最大。
    //       「全パーク」の地図では、パークごとの平均待ちで決める。営業していないパークには誰も歩いていない。
    // 近く: 待ち時間を距離で薄めて足し、全体の多さのうち、待ちの長いアトラクションのまわりへ人を寄せる
    const busy = crowd.busy, near = [], sum = new Map();
    if (s) for (const [id, x] of s.v) {
      const r = w.data.byId.get(id);
      if (!x.open || !r || r.sr || r.food) continue;  // ボードの平均待ちと同じく、シングルライダーとレストランは数えない
      const a = sum.get(r.park) || [0, 0]; a[0] += x.wait; a[1]++; sum.set(r.park, a);
    }
    const all = new Map([...sum].map(([k, [t, n]]) => [k, clamp((t / n - 5) / 55, 0, 1) ** 0.8]));
    busy.fill(0);
    if (s?.open) for (const p of pins) {
      const x = p.ids.length && s.v.get(p.ids[0]);
      if (x?.open && x.wait > 0) near.push([p.x, p.z, x.wait]);
    }
    if (s?.open) for (let j = 0; j < crowd.gh; j++) for (let i = 0; i < crowd.gw; i++) {
      const cx = i * BUSY_CELL, cz = j * BUSY_CELL;
      let b = 0;
      for (const [x, z, wt] of near) { const d2 = (x - cx) ** 2 + (z - cz) ** 2; if (d2 < 9 * BUSY_REACH ** 2) b += wt * Math.exp(-d2 / BUSY_REACH ** 2); }
      // アトラクションから離れた所は全体の多さの3割、待ちの長いアトラクションが集まる所はほぼ全体の多さのまま
      const n = j * crowd.gw + i, a = all.get(crowd.cellPark[n]);
      busy[n] = a == null ? 0 : 0.03 + 0.9 * a * (0.3 + 0.7 * (1 - Math.exp(-b / 80)));
    }
    if (w.selected !== curSel) {
      curSel = w.selected;
      const p = curSel && pins.find(p => p.key === curSel);
      if (p) { fly.to = new THREE.Vector3(p.x, 0, p.z).add(world.position); zoomGoal = null; intro.t = 1; setSpin(false); }
    }
    paintTime(w.ms);
  }

  // 押したところに柱があれば選ぶ。ドラッグ（回す・動かす）のときは何もしない
  const ray = new THREE.Raycaster(), down = {x: 0, y: 0};
  renderer.domElement.addEventListener('pointerdown', e => { down.x = e.clientX; down.y = e.clientY; });
  renderer.domElement.addEventListener('pointerup', e => {
    if (Math.hypot(e.clientX - down.x, e.clientY - down.y) > 6 || !pins.length) return;
    const b = renderer.domElement.getBoundingClientRect();
    ray.setFromCamera(new THREE.Vector2((e.clientX - b.left) / b.width * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1), camera);
    const hit = ray.intersectObjects(pins.filter(p => p.grp.visible).flatMap(p => [p.col, p.gem]), false)[0];
    if (hit) onPick?.(hit.object.userData.pin.key); else if (curSel) onPick?.(null);
  });

  // トイレの看板は、引いて見るときほど大きくする（人と同じ考え方。寄ったときは人より少し大きい程度）
  function sizeSigns() {
    if (!wcs?.visible) return;
    const s = WC_SIGN * clamp(camera.position.distanceTo(controls.target) / 600, 1, 3);
    for (const sp of wcs.children) if (sp.isSprite) { sp.scale.set(s * sp.userData.aspect, s, 1); sp.position.y = WC_POLE + s / 2; }
  }

  // 毎フレーム、柱の高さと人の位置を動かす
  function moveCrowd(dt, t) {
    if (!crowd) return;
    const ps = P_SCALE * clamp(camera.position.distanceTo(controls.target) / 800, 1, 2.6);  // 引いて見るときは人を大きくする
    const k = reduceMotion ? 1 : 1 - Math.exp(-dt * 1.2);
    // 行列: 先頭（アトラクションのそば）へ少しずつ進み、先頭の2人はアトラクションに入って最後尾に回る
    const at = {x: 0, z: 0, tx: 0, tz: 0};
    let n = 0, pi = 0;
    for (const p of pins) {
      pi++;
      const q = p.q;
      q.n += (q.target - q.n) * k;
      const m = Math.min(Math.round(q.n), QUEUE_MAX - n);
      if (m <= 0) continue;
      const span = Math.ceil(m / 2) * Q_STEP, sh = reduceMotion ? 0 : (t * q.speed) % span, cols = queueColors[p.lvl];
      for (let i = 0; i < m; i++) {
        let a = (i >> 1) * Q_STEP - sh; if (a < 0) a += span;
        const lane = Math.floor(a / q.room), u = a - lane * q.room;
        walkAt(q.w, q.s0 + q.dir * (lane % 2 ? q.room - u : u), at);
        const lat = q.side * (Q_SIDE + lane * Q_LANE + (i & 1) * Q_PAIR);
        putPerson(crowd.queue, at.x - at.tz * lat, 0, at.z + at.tx * lat, ps, LOOKS[(pi * 131 + i) % LOOKS.length], cols[i % cols.length]); n++;
      }
    }
    flushPeople(crowd.queue);
    // 歩く人: 園路を行ったり来たりする。混んでいる所に入ると現れ、空いている所へ出ると消える（ひとりずつ決まった「現れやすさ」u を持つ）
    // 見えている人だけを前から詰めて描く。服の色はひとりずつ決まっている
    const busy = crowd.busy, kf = reduceMotion ? 1 : 1 - Math.exp(-dt * 1.5);
    for (let i = 0; i < crowd.walkers.length; i++) {
      const h = crowd.walkers[i], w = h.w, c = w.cum;
      if (!reduceMotion) {
        h.s += h.dir * h.v * dt;
        if (h.s > w.len) { h.s = w.len; h.dir = -1; } else if (h.s < 0) { h.s = 0; h.dir = 1; }
      }
      let j = h.seg;
      while (j < c.length - 2 && h.s > c[j + 1]) j++;
      while (j > 0 && h.s < c[j]) j--;
      h.seg = j;
      const L = c[j + 1] - c[j] || 1, f = (h.s - c[j]) / L, ax = w.xy[j * 2], az = w.xy[j * 2 + 1], dx = w.xy[j * 2 + 2] - ax, dz = w.xy[j * 2 + 3] - az;
      const x = ax + dx * f - dz / L * h.lat, z = az + dz * f + dx / L * h.lat;
      const gi = clamp(Math.round(x / BUSY_CELL), 0, crowd.gw - 1), gj = clamp(Math.round(z / BUSY_CELL), 0, crowd.gh - 1);
      h.f += ((h.u < busy[gj * crowd.gw + gi] ? 1 : 0) - h.f) * kf;
      if (h.f < 0.02) continue;
      putPerson(crowd.walk, x, reduceMotion ? 0 : Math.abs(Math.sin(t * 9 + h.ph)) * 0.7, z, ps * h.f, LOOKS[i % LOOKS.length], personColors[i % personColors.length]);
    }
    flushPeople(crowd.walk);
  }

  const clock = new THREE.Clock(), tmp = new THREE.Vector3();
  function frame() {
    const dt = Math.min(clock.getDelta(), 0.1), t = clock.elapsedTime, k = reduceMotion ? 1 : 1 - Math.exp(-dt * 5);
    for (const p of pins) {
      p.h += (p.target - p.h) * k;
      p.col.visible = p.h > 0.5; p.col.scale.y = Math.max(p.h, 0.01);
      p.gem.position.y = p.h + 16 + (reduceMotion ? 0 : Math.sin(t * 1.8 + p.phase) * 3);
      p.gem.rotation.y = reduceMotion ? 0 : t * 0.9 + p.phase;
      p.label.position.y = p.h + (p.gem.visible ? 32 : 10);
    }
    moveCrowd(dt, t); sizeSigns();
    if (want?.live && park && Date.now() - lastPaint > 60e3) paintTime(Date.now());  // LIVE のときは空と光を1分ごとに今に合わせる
    if (intro.t < 1) {  // パークを開いたときに、少し遠くから寄っていく
      intro.t = Math.min(1, intro.t + dt / 1.8);
      const e = 1 - Math.pow(1 - intro.t, 3);
      tmp.copy(camera.position).sub(controls.target).setLength(intro.dist * (intro.from + (1 - intro.from) * e));
      camera.position.copy(controls.target).add(tmp);
    }
    if (zoomGoal != null) {  // ＋－ ボタンの拡大・縮小
      const d = camera.position.distanceTo(controls.target), nd = d + (zoomGoal - d) * (1 - Math.exp(-dt * 6));
      tmp.copy(camera.position).sub(controls.target).setLength(nd);
      camera.position.copy(controls.target).add(tmp);
      if (Math.abs(zoomGoal - nd) < 1) zoomGoal = null;
    }
    if (fly.to) {  // 選んだ柱へ、カメラごと滑らかに寄せる
      tmp.copy(fly.to).sub(controls.target).multiplyScalar(1 - Math.exp(-dt * 3));
      controls.target.add(tmp); camera.position.add(tmp);
      if (controls.target.distanceTo(fly.to) < 1) fly.to = null;
    }
    controls.update(dt);
    const cx = clamp(controls.target.x, -mapW / 2, mapW / 2), cz = clamp(controls.target.z, -mapH / 2, mapH / 2);
    if (cx !== controls.target.x || cz !== controls.target.z) {  // 移動しても、見ている先は地図の外へ出さない
      tmp.set(cx - controls.target.x, 0, cz - controls.target.z);
      controls.target.add(tmp); camera.position.add(tmp);
    }
    composer.render();
    labelRenderer.render(scene, camera);
  }

  setSpin(!reduceMotion);
  return {
    update(state) {
      want = state;
      if (state.park.key !== builtKey) { if (loadingKey !== state.park.key) loadPark(state.park); return; }
      apply();
    },
    setActive(on) { active = on; if (on) { clock.getDelta(); resize(); } run(); },
    zoom(f) { zoomGoal = clamp(camera.position.distanceTo(controls.target) / f, controls.minDistance, controls.maxDistance); intro.t = 1; fly.to = null; },
    home() { if (world) frameCamera(1.25); },
    spin(on = !controls.autoRotate) { setSpin(on); },
  };
}
