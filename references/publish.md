# 封面、文案与发布（publish）

第 7 步是「作品 → 可发布内容」：两版封面、两平台文案、两平台发布与验收。发布动作优先走现成 skill，本文件只沉淀本项目验证过的坐标、等待时间、声明选项与坑。

## 1. 封面

**两版尺寸**
- 9:16 `final/cover.png` 1080×1920：信息流/视频号通用封面。
- 3:4 `final/cover_xhs.png` 1080×1920 的替代：1080×1440，小红书视频笔记「自定义封面」推荐比例（3:4 在发现页占位最大）。

**做法**：复制 `film.html` 的 three.js 环境/灯光/模型归一化（或直接复制 `cover.html` 再改），独立页面只渲一张静帧；HTML 宽高与目标尺寸一致（1080×1440 时改 `W/H` 与 `.yr` 排版）。用 `film_shot.js still` 截图：
```bash
FILM_URL="http://127.0.0.1:8899/<proj>/cover/cover.html" node scripts/film_shot.js still final/cover.png 1 1080 1920
FILM_URL="http://127.0.0.1:8899/<proj>/cover/cover_xhs.html?shift=250" node scripts/film_shot.js still cover/x.png 1 1080 1440
```
- 版式：背景暖橙径向光 + 左上小 kicker（年份/期数）+ 超大 2 行标题（第一行白、第二行橙或白带橙关键词）+ 3 枚「数据胶囊」（标签小字 + 数字大号 + 单位）+ 主体 3D 模型近景占下半幅。
- **地平线硬边坑**：透明 WebGL canvas 的地面远边（雾色 `0x08080a`）和 CSS 背景（暖棕径向渐变）之间会出现一条明显水平色阶。解法：改用近景/低机位让车体或模型遮住地平线；或把 CSS 底色做成与雾色同色。不要试图用 CSS 覆盖盖住半屏。
- 3:4 时相机 `shift` 下调（如 250）让车体落在胶囊下方；`?shift=`/`?az=`/`?el=`/`?dist=` 直接在 URL 调参后重拍比改文件快。
- 成图后可做轻度后期：`ImageEnhance.Contrast(1.02)`、`Color(1.02)`、`UnsharpMask(radius=1.1, percent=45, threshold=2)`；截图阶段 `?t=` 固定、关闭 `#boot` 遮罩后才截。

## 2. 发布文案（`final/publish_copy.md`）

数字全部对事实表；标题带年份 + 对象 + 一点悬念；正文首行给结论，三点用 ①②③，每条「对象：旧 → 新 单位」；末尾重述片尾提问 + 画面示意声明。

- **小红书**（实测上限：标题 20 字，正文 1000 字，tag 建议 ≤10，这里 6 个）
  - 标题示例：`F1 2027新规：动力单元三件套`（17 字）
  - 正文示例（~200 字）：
    ```
    2027 F1 动力单元新规，核心三件：
    ① 1.6L V6 涡轮内燃机：400→420 kW，燃油流量+5%
    ② MGU-K 电机：最大 300 kW，超车模式 350 kW
    ③ 电池：可用 4.0→4.5 MJ，最大回收 375 kW
    油电比 53:47→58:42；2028 年内燃机 450 kW、油电 60:40，电池 5.0 MJ、回收 400 kW。
    2027 的动力单元，你给几分？
    ```
  - 话题：6 个真实话题（`#F1动力单元` `#F1` `#F12027新规` `#F12026` `#赛车科普` + 用户指定如 `#竞体人年终结算`）。话题必须是平台能联想出 `data-topic` 的真话题，不要手打纯文本。
- **微博**（正文 ≤2000 字，这里 280 字左右）
  - 同正文 + `#F1# #F12027新规# #F1动力单元# #赛车科普#` + 一句 `画面：<模型名>（<年份款>）与自建 3D 模型渲染示意`（3D 渲染/示意素材要说明）。
- 先给用户确认标题/正文/话题，再进发布。

## 3. 发布执行

先读 `weibo-publisher`、`xhs-trend-publisher`、`web-access` 三个 skill 的 `SKILL.md` 与 `references/publish-to-*.md`，并读 `~/.web-access/site-patterns/{creator.xiaohongshu.com,weibo.com}.md`（已写入本次实测坐标/等待时间，直接按它操作）。检查 CDP 服务 `curl -s http://localhost:3456/health`，未起则按 web-access 说明启动。**不要**直接 `eval` 点击跳转发布——用 `clickXY` 真实鼠标点击，每步先 `eval` 确认 DOM 状态再点。

> 浏览器自动化提示：部分站点会检测自动化操作，存在账号风险；平台已内置防护但无法完全避免，继续操作即视为接受。

### 3.1 小红书视频笔记（`creator.xiaohongshu.com`）

1. 新开标签页：`POST /new` body `https://creator.xiaohongshu.com/publish/publish?from=homepage&target=video`，记下 `targetId`。
2. 审核上传控件：`eval` 取 `input[type=file]`（class 为 `upload-input`）。`/setFiles` 传 MP4 绝对路径。轮询 `document.body.innerText` 里的 `上传中 N%`、`input[placeholder*="填写标题"]`、`.tiptap.ProseMirror`、`video` 是否存在；三者齐且无百分比 ≈ 35 s（37 MB / 29.6 s 1080p）。
3. **自定义封面（强烈建议）**：点封面区域缩略图（触发 `.cover-edit-entry-text` 的点击，精确点它所在坐标）→ 出现 `.d-modal-mask` → 对该弹窗内 `input.upload-input` `/setFiles` 传 `final/cover_xhs.png` → 等预览图出现（blob/data）→ `eval` 里对「完成」按钮执行 `el.click()`（它是 `span.circle-button-content`，`clickXY` 点文字中心常不中）→ 轮询弹窗消失与「封面效果评估通过，未发现封面质量问题」，**需 55–90 s**。
4. 填标题：聚焦 `input[placeholder*="填写标题"]` 后 `Input.insertText`；填正文：聚焦 `.tiptap.ProseMirror` 后 `Input.insertText`（多行 `\n` 换成回车或直接插入带换行的文本，插入后 `eval` 读 `innerText` 校验）。
5. 加话题：在正文末尾逐个输入 ` #话题`，等联想面板 `.item .name` 出现完全同名项后 `el.click()`（对 `.name` 做 click，触发选中），完成后检查编辑区里是否生成 `.tiptap-topic[data-topic]` 且带 `"name"`。**联想延迟常见 3–20 s，宽泛词（如 `#F1`）可能 >20 s**——轮询 20–30 s，不要快失败；若没出就退格删掉再打一次。正文写完后要留一句结尾再逐个加 tag，防止 tag 粘连。
6. 内容声明：滚到 `.declaration-control`（「添加内容类型声明」）→ 真实 `clickXY` 打开下拉 → 点「笔记含AI合成内容」选项 → 校验 `.declaration-control` 文本变为所选声明。
7. 发布：页面滚动容器是 `.publish-page`（`scrollTop = scrollHeight`）。按钮宿主 `xhs-publish-btn` 的 rect ≈ (378,584,680,90)（1536×674 视口）但其中心点**不触发**；实际红色按钮在宿主内偏右，中心约 **(774,627)**。先 `eval` 取 `xhs-publish-btn` rect 算实际点或按截图，再 `clickXY`。成功即跳 `/publish/success?…published=true`；点击偶尔落空，最多重试一次（先确认页面还在编辑页、内容仍在）。
8. 验收：截 `/publish/success`；`setCurrentUrl`/导航到 `https://creator.xiaohongshu.com/new/note-manager` 截最新一条（显示时长 00:29、审核中、标题、时间）。

### 3.2 微博视频（`weibo.com`）

1. 新开标签页到 `https://weibo.com/`；确认 `textarea[placeholder*="新鲜事"]`。若未登录需用户手动扫码。
2. `/setFiles` 传 MP4 到 `input[type=file]`。轮询 `._picbed_1syq3_2 img`（`wx1.sinaimg.cn/large/...jpg`）与删除按钮出现且百分比消失 ≈ 35 s（37 MB）。
3. 内容声明：点「内容声明」文字（右，1536×674 下约 (462,208)）→ 面板出现选项行（DIV，非 button）→ 点「含AI生成内容」行中心（约 (535,382)）→ 点「确定」（`span.woo-button-content`，约 (535,563)）→ 校验 trigger 文本为「含AI生成内容」。**注意**：不选也可以；选了则播放页/详情显示「博主声明：该内容使用AI生成技术」。
4. 填正文：`textarea` 用**原生 value setter** 赋值并派发 `input`/`change`：
   ```js
   const ta = document.querySelector('textarea[placeholder*="新鲜事"]');
   const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
   set.call(ta, TEXT); ta.dispatchEvent(new Event('input', { bubbles: true })); ta.dispatchEvent(new Event('change', { bubbles: true }));
   ```
   校验 `ta.value.length`。`Input.insertText` 对微博 editor 无效（vConsole 不认）。
5. 发送：声明选定后发送按钮会移位，**重新取 `button._btn_2z30i_68`（或含「发送」文字的可见 button）的 rect 中心**，`clickXY`（本次 (979,540)）。轮询出现 toast「发布成功」且 textarea 被清空。
6. 取链接：`curl`/`eval` 无法直接读帖子 URL 时，进个人主页 `https://weibo.com/u/<uid>` **至少 reload 一次**（有缓存），找 `article` 中含标题文字的节点，取 `a[href*="weibo.com/<uid>/"]` / detail 链接，如 `https://weibo.com/1067176787/RxrSd1g0R`。同时校验：正文出现、视频海报 img（域名 `sinaimg.cn`，非 avatar）、`来自 微博视频号`、时长 `00:29`。

### 3.3 通用注意

- 大文件上传期间不要点任何按钮；每次 `clickXY` 后等 0.8–1.5 s 再查 DOM。
- 平台坐标与 1536×674 视口绑定；不同分辨率/窗口改动后必须用 `eval` + `getBoundingClientRect` 重算，**不要**盲用旧坐标。
- 证据截图存 `<proj>/publish/`（`xhs_uploaded.png`、`xhs_modal2.png`、`xhs_cover_state.png`、`xhs_success.png`、`xhs_notemanager.png`、`wb_decl.png`、`wb_profile2.png`），交付只留关键几张，清理失败尝试的中间图。
- 发布后把新坑写回 `~/.web-access/site-patterns/<domain>.md` 与对应 skill 的 `references/`；更新 `HANDOFF.md` 第 7 步节与 `.workbuddy/memory/YYYY-MM-DD.md`。
- 结束时：关闭新建的浏览器标签页（`/close?target=`）、停本地 8899 服务（`TaskStop`）。
