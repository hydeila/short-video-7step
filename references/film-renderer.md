# film.html 渲染器架构（film-renderer）

单页 HTML + three.js (r160, 本地 `./lib/`) + DOM 排版，用无头 Chrome 逐帧截图。最小可跑版本见 `assets/templates/film_skeleton.html`；本文说明完整版（6 镜、多模型、数字滚动）的模式与坑。

## 1. 页面结构

```html
<style> … 1080×1920 固定尺寸、@font-face、各镜版式 … </style>
<div id="stage">
  <div id="bg">…背景 glow 层（每条背景 CSS 径向渐变；可多 id 按镜透明度切换）…</div>
  <canvas id="gl"></canvas>          <!-- 透明 WebGL 层 -->
  <div id="tint"></div>              <!-- 可选色调叠层 -->
  <div id="shade"></div>             <!-- 顶部压暗渐变（高度 ~1020px，按镜调整 opacity） -->
  <div id="grain"></div>             <!-- 胶片颗粒（background-position 每帧按 frame 偏移） -->
  <div id="flash"></div>             <!-- 切镜白闪 -->
  <div id="ui">
    <section class="shot" data-s="0">…元素…</section>
    …
    <section class="shot" data-s="5">…</section>
  </div>
  <div id="subs"></div>
  <div id="fade"></div>              <!-- 开场 0.3s 由黑淡入 -->
  <div id="boot">正在加载…</div>
</div>
<script type="importmap">{ "imports": { "three": "./lib/three.module.js" } }</script>
<script type="module"> … </script>
```

- `.shot { position:absolute; inset:0; visibility:hidden } .shot.active { visibility:visible }`，`renderAt` 里按当前镜切 `active`。
- 字体：`@font-face` 引 `../assets/fonts/`（Barlow Condensed 900 italic/700 + NotoSansSC-VF 100–900）；启动时 `document.fonts.load('900 100px NotoSC', '规则')` 与 `'italic 900 100px Barlow'`，否则首帧数字用回退字体。
- 所有坐标用绝对 px（left/top/width），画面宽 1080，左右安全边距 54–76 px，顶部 kicker ~top 92，底部脚注 `bottom:52px`，字幕容器 `bottom:218px`。

## 2. 时间与确定性

- `const TL = await (await fetch('./timeline.json')).json();` `CUTS = TL.cuts, TOTAL = TL.total, FPS = 30`；`frame` 范围 `0 .. TL.frames-1`。
- 所有动效都是 `t` 的纯函数：`renderAt(t, frame)`。**禁止** CSS `transition/animation`、`setTimeout`、`Date.now()` 驱动；`requestAnimationFrame` 只在 `__renderFrame` 里用来保证一帧已合成。
- 缓动工具：
  ```js
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const mix = (a, b, e) => a + (b - a) * e;
  const ease = { out: p => 1 - (1 - p) ** 3, out4: …, out5: …, inout: p => p < .5 ? 4*p*p*p : 1 - (-2*p+2)**3/2, in: p => p*p*p,
    back: p => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3*(p-1)**3 + c1*(p-1)**2; }, lin: p => p };
  const ramp = (t, a, d, e = 'out') => ease[e](clamp((t - a) / d));
  ```
- 三种动效载体：
  1. **DOM 声明式**：元素加 `data-in="2.78" data-dy="30" data-dx="" data-sc="0.82" data-dur="0.45" data-ease="back" data-out="9.0"`，由 `applyAnims(t, s)` 统一算 `opacity/translate/scale`。适合标题、chip、卡片、badge。
  2. **CUSTOM 函数数组**：`CUSTOM[s](t, lt)` 处理数字滚动、划线、比例条、颜色渐变、脉冲光晕。用 `ramp()` 取值后写 `textContent/style`。典型：
     ```js
     // 数字滚动（从真实旧值到新值）+ 落定 pop
     const p = ramp(t, 9.42, 1.34, 'inout');
     s3num.textContent = String(Math.round(mix(180, 300, p)));
     const pop = ramp(t, 10.82, 0.26, 'back'); s3num.style.transform = `scale(${(0.9 + 0.1 * pop).toFixed(4)})`;
     // 比例条：两个 flex 子项 width 百分比 + 分界竖线 left
     s2f1.style.width = (53 + 5 * ramp(t, 7.58, 0.34, 'inout')).toFixed(2) + '%';
     s2cut.style.left = s2f1.style.width;
     // 颜色/边框随某时码点亮（如卡片变橙、文字变橙、面板加蓝光）
     const bp = ramp(t, 22.39, 0.42, 'out');
     p5m.style.borderColor = `rgba(${Math.round(mix(255, 95, bp))},…,${(0.14 + 0.42 * bp).toFixed(3)})`;
     p5m.style.backgroundImage = `radial-gradient(…rgba(45,150,255,${0.20*bp})…),` + P5_BG_BASE;
     ```
  3. **WebGL 内**：相机、灯光强度、模型缩放/旋转、藏显，在 `renderAt` 里按 `s, lt, t` 计算（见下）。
- 关键：**入场时码一律写绝对秒**（与 `timeline.json` 的词时码对齐），元素在 `<a` 时 `visibility:hidden`，避免提前露边。

## 3. three.js 初始化（照抄骨架即可）

```js
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.06;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const MAX_ANISO = renderer.capabilities.getMaxAnisotropy();
```
- **环境贴图**：用 canvas 画一张 1024×512 的「摄影棚」等距柱状图（顶灯大白块 + 左侧橙条 + 右侧蓝条 + 中性亮条，`filter: blur(…)`），`texture.mapping = THREE.EquirectangularReflectionMapping`，经 `PMREMGenerator.fromEquirectangular` 设到 `scene.environment`。让金属/碳纤有暖橙和冷蓝反光，和深色背景统一。
- **灯光**：`HemisphereLight(0xdde6ff, 0x1b130d, hemi)` + 主光 `DirectionalLight(0xfff2e4, key)` 带阴影（2048，正交范围 ±2.9，bias −0.0006 / normalBias 0.035 / radius 5，位置 ~(3.4,7,4.6)）+ 补光 `(0xc9dcff, fill)` 左前 + 橙色轮廓 `rimO (0xff7a1a)` 左后 + 白轮廓 `rimW` 右后 + 蓝色轮廓 `rimB (0x2e9bff)` 左后（先 0，S5 后段/电相关镜头亮起）。每镜 6 元组 `LIGHT[s] = [hemi,key,fill,rimO,rimW,rimB]`，例：
  ```js
  const LIGHT = [
    [0.42,2.35,0.70,2.40,1.15,0.00],  // S1 车
    [0.55,2.62,0.92,3.00,1.35,0.00],  // S2 暖硬光
    [0.50,2.40,0.90,1.10,1.20,1.45],  // S3 冷蓝电机
    [0.52,2.45,0.86,1.90,1.25,1.05],  // S4 冷暖
    [0.55,2.50,0.90,2.90,1.35,0.35],  // S5 三件同台，后段 rimB → ~2.1
    [0.42,2.35,0.70,2.40,1.15,0.00],  // S6 车
  ];
  ```
  加轻微呼吸：`rimO.position.x = -3.2 + 0.9*Math.sin(t*0.5)`、`rimW.intensity = L[4] + 0.12*Math.sin(t*1.9)`。
- **地面**：`CircleGeometry(26,72)`，`MeshStandardMaterial({color:0x060608, roughness:0.94, metalness:0, envMapIntensity:0.06})` 水平放在 `FLOOR_Y=-0.5`，`receiveShadow`；叠一张 additive 的径向渐变 `glowPool` 平面（暖橙光池，236×190 区域），只在有车镜头显示。
- **雾**：`const FOG_MCL = new THREE.Fog(0x08080a, 7.5, 30)`；`renderAt` 里 `scene.fog = (s === 0 || s === 5) ? FOG_MCL : null;`——非车镜头必须 `null`，否则雾把 40 MB 大模型洗灰。

## 4. 模型加载、归一化与多模型同台

```js
const FILES = { mcl: '../../mcl40_model/MCL40.glb', engine: '../models/engine/ENGINE.glb', … };
const loader = new GLTFLoader();                         // import { GLTFLoader } from './lib/GLTFLoader.js'
const loadGLB = url => new Promise((res, rej) => loader.load(url, res, undefined, rej));
```
- 启动：`Promise.all` 并行加载，全部成功 → `setupModels` → `bootEl.classList.add('hide')` → `window.__ready = true; document.title = 'READY'`；失败 `window.__error = String(e); document.title = 'ERROR'`。调试用 `?only=mcl,engine` 只载需要的模型。
- **归一化**（所有 GLB 统一到最长边 = 4 单位并居中）：
  ```js
  const box = new THREE.Box3().setFromObject(m);
  const size = box.getSize(new THREE.Vector3()), center = box.getCenter(new THREE.Vector3());
  const s = 4 / Math.max(size.x, size.y, size.z);
  m.position.copy(center).multiplyScalar(-s); m.scale.setScalar(s); m.updateMatrixWorld(true);
  ```
  返回一个 `wrap = new THREE.Group()` 包住 `m`，以后只动 `wrap`。车辆模型（MCL40）再落地面：`wrap.position.y += FLOOR_Y - new Box3().setFromObject(wrap).min.y`（模型内置前向/中心决定 `wrap.rotation`，车头朝 +Z 之类）。
- **材质**：`envMapIntensity` 车辆 0.55、自建模型 1.05；`tuneMaps(mm)` 对 `map/normalMap/roughnessMap/metalnessMap/emissiveMap/aoMap` 设 `anisotropy = MAX_ANISO` 并 `needsUpdate`（不做则贴花小字发糊）。`castShadow = true`（车辆）/ `false`（自建小模型按镜定）。
- **每镜显隐/摆位** `layoutForShot(s)`（切镜时调用一次）：
  - 单车镜头：`w.parent !== scene` 则 `scene.add(w)`；`position(0,0,0); rotation(0,0,0); scale 1; visible = true`；其余隐藏；`floor/glowPool.visible` 跟车走。
  - 多模型同台（如三件套）：建 `trioGroup` + 三个 pivot `pE/pM/pB`，各模型 `piv.add(w)`；参数表 `TRIO = {engine:{x,y,ry,rx,s}, …}`；用 `OrthographicCamera(-5.4,5.4,9.6,-9.6,0.1,100)` 置 `(0,0,30)` 当舞台（正交无透视，三件都清晰）；每帧：
    ```js
    const e = ease.inout(clamp(lt / D));
    trioGroup.scale.setScalar(1 + 0.035 * e); trioGroup.position.y = -0.10 * e;
    const ent = t0 => { const p = clamp((t - t0) / 0.30); return p <= 0 ? 0.0001 : 0.86 + 0.14 * ease.back(p); };
    pE.scale.setScalar(TRIO.engine.s * ent(19.40)); …   // 依次 19.40 / 19.52 / 19.64 弹入
    ```
  - 切换模型的 `parent` 前先 `scene.updateMatrixWorld` 不需要，因为 wrap 自身 position 被重置为 0。

## 5. 相机编排

约定：`az` 度（0 = +Z 正前，90 = +X 右侧），`el` 仰角，`dist` 距离，`tx/ty/tz` 注视点，`fov` 30，`shift` 顶部留白量（px）。

```js
function applyCamera(s, lt, D) {
  const p = CAM[s](lt, D);
  if (p.ortho) { cam.active = camOrtho; return; }
  const phi = p.az * Math.PI / 180, th = p.el * Math.PI / 180;
  camPersp.fov = p.fov;
  camPersp.position.set(p.tx + p.dist*Math.cos(th)*Math.sin(phi), p.ty + p.dist*Math.sin(th), p.tz + p.dist*Math.cos(th)*Math.cos(phi));
  camPersp.lookAt(p.tx, p.ty, p.tz); camPersp.updateMatrixWorld(true);
  camPersp.setViewOffset(W, H, 0, -p.shift, W, H);     // 正 shift = 把画面上推，给顶部标题留空间
  camPersp.updateProjectionMatrix(); cam.active = camPersp;
}
```
- `CAM[s](lt, D)` 返回上式的参数对象，用 `mix(a, b, ease.inout(clamp(lt / (D + 0.4))))` 做缓慢推拉/弧移（如 `az: mix(23, 11, e), el: mix(5.5, 12, e), dist: mix(3.20, 4.90, e), shift: mix(230, 120, e)`）。
- 典型：钩子镜 = 低机位 3/4 缓慢后退上升；单品镜 = 侧面 3/4 绕行或正面推进；三件同台 = 正交。车体模型 `dist ≈ 3.2–4.9`，归一化后单品 `dist ≈ 8–16`（模型尺寸 4 单位、越拉远越小，靠 `tz/tx` 微调构图）。
- `?t=` 调试时固定取 `lt > 0 ? …`，避免除零。

## 6. renderAt 与截图协议

```js
function renderAt(t, frame) {
  t = clamp(t, 0, TOTAL - 1e-4);
  let s = 0; while (s < 5 && t >= CUTS[s + 1]) s++;
  if (s !== shotIdx) { shotIdx = s; shots.forEach((el, i) => el.classList.toggle('active', i === s)); layoutForShot(s); }
  const lt = t - CUTS[s], D = CUTS[s + 1] - CUTS[s];
  applyCamera(s, lt, D);
  scene.fog = (s === 0 || s === 5) ? FOG_MCL : null;
  setLighting(s, t);
  if (s === 4) updateTrio(t, lt);
  let fl = 0; for (let i = 1; i < 6; i++) { const d = (t - CUTS[i]) / 0.07; fl = Math.max(fl, Math.exp(-d * d)); }
  renderer.toneMappingExposure = 1.06 + 0.17 * fl;      // 切镜曝光脉冲
  flashEl.style.opacity = (0.11 * fl).toFixed(3);
  renderer.render(scene, cam.active);
  applyAnims(t, s); CUSTOM[s](t, lt);
  /* 字幕：区间 [vs - 0.14, ve + 0.24]，pin 0.16s 上移 20px，ve + 0.08 起 0.15s 淡出 */
  /* 顶部 shade：按镜 SHADE 数组在切点前后 0.18s 混合 opacity */
  grainEl.style.backgroundPosition = `${(frame*37)%256}px ${(frame*71)%256}px`;
  fadeEl.style.opacity = (1 - clamp(t / 0.30)).toFixed(3);
}
window.__renderFrame = async i => { renderAt(i / 30, i); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); return true; };
```
- `film_shot.js` 的 `still` 模式加载 `?t=<t>`，等 `__ready` → 走 boot 末尾的 `renderAt(dbgT)` → `Page.captureScreenshot(png)`；`seq` 模式循环 `Runtime.evaluate('window.__renderFrame(i)')` + `captureScreenshot(jpeg q95)` 写 `f_%05d.jpg`。
- 首帧前必须 `await document.fonts.ready` + 预热关键字体。

## 7. 字幕与版式细节

- `film.html` 启动时由 `TL.lines[].rows` 生成：
  ```js
  L.rows.forEach((row, ri) => { const s = span.subbg; row.forEach(([txt, hl]) => { const sp = document.createElement('span'); if (hl) sp.className = 'hl'; sp.textContent = txt; s.appendChild(sp); }); });
  ```
  `.subbg { padding:8px 24px 10px; border-radius:16px; background:rgba(5,5,8,.80); font:800 50px/1.32 NotoSC; } .hl { color:#FF8A33; }`；某行太长时在 JS 里按 `(lineIdx, rowIdx)` 打补丁 `fontSize='46px'`、`padding='8px 22px 10px'`，或直接改 `timeline.py` 的 `rows` 断行。
- **背景遮罩**：`#shade` 顶部线性渐变 `rgba(5,5,7,.97) → 透明`，`SHADE = [0.95, 0.92, 0.86, 0.86, 0.04, 0.92]`（三件同台镜几乎不压暗，否则顶部模型发灰）；`#bg` 每镜一个径向暖/冷光斑 `id="g-s2"…`，切镜时同 `layoutForShot` 切换 `opacity`。
- **顶部文字与模型的层级**：`#ui` 在 canvas 之上，文字自带 `text-shadow`；需要压住模型时用 `.glass`（半透明深色 + 1px 亮边 + backdrop 不需要）卡片，或 `#shade`。
- **数据可视化小件**：比例条 = 外层深色圆角条 + 两个内层 `div`（橙 / 蓝）宽度百分比 + 分界竖线 `left = 第一段宽度`；时间线 chip = 三个等宽圆角胶囊，当前年份高亮/变橙底黑字；对比数字 = 旧值灰色 + 划线/箭头 + 新值橙色大号 + 单位小号。

## 8. 调试清单

| 检查 | 方法 |
|---|---|
| 页面是否起来 | 看 `film_shot.js` 输出 `ready in Xs`；否则看终端 `[console.error]/[exception]`、请求 404、`window.__error` |
| 单帧版式 | `FILM_URL="...film.html" node film_shot.js still _chk/x.png <t>`（页面 `?t=` 也能直接看）；逐镜选 1–2 个关键时刻 |
| 某元素何时入/出 | 读 `data-in` 与 `CUSTOM` 的 `ramp(t, a, d)`，与 `timeline.json` 的 `words` 对齐 |
| 文字是否超宽 | 截 PNG 后 `PIL` 量像素或直接算 `len(文本)*字号*1.0 + padding*2 ≤ 1080`；中文全角按 1 字号、数字/英文约 0.58 字号 |
| 切镜是否干净 | 对每个 cut 帧 n=cuts[i]*30 抽 n-2…n+4 拼一条看 |
| 模型发糊/发灰 | 查 anisotropy、`scene.fog`、`toneMappingExposure`、灯光是否被其它镜覆盖 |
