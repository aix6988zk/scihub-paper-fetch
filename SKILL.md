---
name: scihub-paper-fetch
description: 按 DOI 批量获取/归档论文 PDF 的完整流程与脚本。适用于：用户给一批 DOI、Excel/CSV 论文表或竞品论文清单要求「批量下载/找全文/查 sci-hub」；需要试 sci-hub 各镜像（sci-hub.su / .ru / .red / .box / .al）、sci-net.xyz、Unpaywall/OpenAlex OA、IEEE 混合 OA（CC-BY）、arXiv 等来源；或需要产出一份「未获取论文 + DOI/Xplore/Google Scholar 检索入口」清单时。内含单文件工具 scripts/fetch.py 与踩坑手册。
agent_created: true
license: MIT. See LICENSE
---

# Sci-Hub / OA 按 DOI 批量取论文

仓库：https://github.com/aix6988zk/scihub-paper-fetch

把一串 DOI 变成落地 PDF：先跑不需要浏览器的直链通道，再用浏览器查 sci-hub 镜像并收下载，最后校验、命名、出汇总。只用于你有权获取的文献，遵守所在机构规定与当地法律。

## 结论先行：2026-12 各源真实关系

| 源 | 怎么用 | 判读要点 |
|---|---|---|
| sci-hub **.su / .ru / .red / .box** | 浏览器（Edge）打开 `https://<mirror>/<DOI>` | **四站同一库**，同一 DOI 结果一致，查一个≈查全部；2022 及更早命中高，2023+ 缺得多 |
| sci-hub **.al** | Edge 打开 `https://sci-hub.al/<DOI>`（本机命令行连不上 443，但 Edge 能通） | 页面出现 `⇓ save` **≠** 有全文；真实文件在 `https://pdf.bban.top/<DOI>.pdf`，必须带 `Referer: https://sci-hub.al/`；`206/200 + %PDF` 才算有，**404 就是没有** |
| **sci-net.xyz** | `https://sci-net.xyz/<DOI>`，或 `fetch.py scinet` | **它是全文阅读器，不是只有题录！** 左侧题录右侧 Edge PDF；文件在 `<iframe src="/storage/...pdf">`。很多 sci-hub 说「不可用」的 2023–2025 JSSC 在这里有全文 |
| **OA（Unpaywall / OpenAlex / S2）** | `fetch.py oa` | Unpaywall 要求**真实邮箱**（占位 example.com 会 422）；IEEE 混合 OA（CC-BY）OpenAlex 常直接给 `ieeexplore.ieee.org/ielx.../xxxx.pdf`，带 UA/Referer 可下；只给 doi.org 时用 `fetch.py ieee`（doi→arnumber→stamp.jsp→ielx 直链） |
| 出版社/仓储直链 | MDPI、JOS、arXiv（**https**） 等 | curl/Python 直下；Cloudflare 仓储（如 Polimi IRIS 403）改用 Edge 打开 PDF 后 `tab_focus`+`Ctrl+S` |

**黄金规则**：任何“像是题录/找不到”的页面，先**截图**确认（iframe/PDF 阅读器不进 DOM 快照）；任何“有 save 链接”都要以直链响应为准。误判成本是整批论文的假阴性。

## 工具

```bash
python scripts/fetch.py -h
python scripts/fetch.py probe  <doi> [--email you@x.com]          # 一眼看 OA/sci-net/.al 三通道
python scripts/fetch.py oa     <doi> --email you@x.com [--try-download] --out DIR [--name XX.pdf]
python scripts/fetch.py scinet <doi> --out DIR [--name XX.pdf]    # sci-net.xyz 内嵌 PDF
python scripts/fetch.py al     <doi> --out DIR [--name XX.pdf]    # sci-hub.al (pdf.bban.top)
python scripts/fetch.py ieee   <doi> --out DIR [--name XX.pdf]    # IEEE 混合 OA 兜底
python scripts/fetch.py verify DIR                                # %PDF + 大小（+pymupdf 页数）
```

只依赖 Python 标准库；`ProxyHandler({})` 绕坏代理，跨 Win/mac/Linux。脚本成功打印 `SAVED <path> <bytes>`，失败打印 `*_NOT_FOUND / *_FAIL`。

## SOP

### 0. 准备（一次性）
1. 拿到 DOI 清单：xlsx/csv/md 都行。读 xlsx 用 `openpyxl(read_only=True, data_only=True)`——**WPS 加密 xlsx（`%TSD-Header-###%`）打不开**，改用 WPS 另存普通 xlsx 或读原始未加密大表。
2. DOI 归一：小写、去 `https://doi.org/`、`strip()`、去重。记录 `编号 / 年份 / 期刊 / 标题 / 作者 / DOI`（编号如 `Sys03` / `Mod07`，便于对表）。
3. 建输出目录与状态文件 `progress.json`：`{doi: {status: "ok"|"unavailable", file, size, time, note, src}}`。**已 ok 的必须跳过**（断点续跑）。文件名先统一规划：`<编号>_<年>_<期刊>_<通讯/首作者姓> - <标题≤80>.pdf`，去掉 `\/:*?"<>|$` 和多余空白。
4. 保留一份 `nodes.csv`（编号→DOI→标题），后面出「未获取清单」直接复用。

### 1. 脚本阶段（快，无需浏览器）
对每个未 ok 的 DOI，依次：
1. `fetch.py oa --try-download`（合法 OA 优先，IEEE CC-BY 最香；Polimi 类会失败属正常）
2. `fetch.py scinet --out DIR`（很多新文在这里，**别跳过**）
3. `fetch.py al --out DIR`（2023–2025 补漏）
4. `fetch.py ieee --out DIR`（Unpaywall 说是 hybrid 但 OpenAlex 没给 pdf 时）
5. 每条成功立刻更新 progress（脚本不写 state，由批处理外壳记录最稳；也可保存 SAVED 输出为映射）。arXiv 直链把 `oa_url` 的 `/abs/` 改 `/pdf/` 且用 https。

批量外壳（示例，按你的环境改 `PY` 与 EMAIL）：
```bash
for d in $(cat dois.txt); do
  for ch in "oa --email you@x.com --try-download" "scinet" "al"; do
    python scripts/fetch.py $ch "$d" --out ./papers && break
  done
done
python scripts/fetch.py verify ./papers
```

### 2. 浏览器阶段（仅处理脚本没拿到的）
工具：MCP browser（Edge 扩展，`browser_id` 以 `browsers_list`/`user_open_tabs` 为准）、`tab_goto`、`dom_cua_get_visible_dom`、`tab_screenshot`、`dom_cua_click`、`cua_click`、`tabs_new/tabs_claim`。

1. 选一个镜像（`.su` 或 `.box`），逐 DOI：`tab_goto("https://sci-hub.su/<doi>")`。从返回的 title 判：
   - `Sci-Hub. <标题> ...` → 有：取 DOM，`<a href="/download/...">` 通常是 node 6，`dom_cua_click` 点它 → Edge 下载到 `~/Downloads/<hash>.pdf`。
   - `Sci-Hub: 该文章在 Sci-Hub 上不可用...` / `未找到与您的请求匹配的文章` → 无。
   - `Sci-Hub - search proxy to download article` → 还在加载，等 3–10 秒再取 DOM/截图。
   - 被重定向到 `sci-net.xyz/<DOI>` → **有全文**（用 `fetch.py scinet` 取，别标无）。
   - `Sci-Hub: 你是机器人吗？`（altcha）→ 截图，用**坐标** `cua_click` 点“不是”（1272×586 视口约 x=120,y=214；DOM click 无效）。
2. 若想用 `.al`：`tab_goto("https://sci-hub.al/<DOI>")`，等异步渲染后看 DOM 是否含 `bban.top`；有则跑 `fetch.py al` 验证（404 就真的没有）。`.su` 结果已经代表 .box/.ru/.red。
3. 点击下载常第一次不生效 → 隔 3–5 秒再 `dom_cua_click` 同一链接一次；出现 `.crdownload` 继续等（大文件 10–90 秒）；旧 `.crdownload` 会卡住轮询，确认死了就删。
4. 拿到 Downloads 的新 PDF：**移出**到目标目录并改用规划好的名字。清掉余下的重复副本/`.tmp`。
5. 仓储 403（Cloudflare）：`tab_goto(pdf_url)` 等阅读器加载 → `tab_focus` → `cua_keypress("Ctrl+S")` → 去 Downloads 取。
6. tab 被关会报 `Browser 2 tab 7 does not exist` / `tab is not available`：`user_open_tabs` / `tabs_list` 重新拿 tab，`tabs_claim`，或 `tabs_new` 再 go。

### 3. 校验 + 交付
1. `fetch.py verify DIR`：`%PDF` 头（read(4)）与大小；抽样用 pymupdf 看页数和首页刊名/卷期（防下到 landing HTML/别的文）。
2. 输出三份：
   - `下载结果汇总_<date>.csv`：全量 80 行，列：编号/层级/序号/年份/期刊/标题/作者/DOI/结果/来源/文件名/备注；来源拆分（sci-hub.su N、sci-hub.al N、sci-net N、IEEE OA N、原归档 N、未获取 N）。
   - `未获取论文_检索入口_<date>.html` + `.csv`：每篇：DOI 解析、IEEE Xplore 页面、Google Scholar、arXiv、Semantic Scholar、OpenAlex 记录；顶部注明「sci-hub 全镜像 + sci-net + OA 均无；建议 Xplore 机构订阅/馆际互借/邮件作者」。
   - 报告数字务必用脚本现算（总数/ok/缺），别手打出错。

## 踩坑 Top（完整版 `references/pitfalls.md`）
- **sci-net.xyz 是全文页**（iframe PDF），别当题录丢掉——本批 18 缺里 12 篇靠它找回。
- `.al` 的 `⇓ save` 不等于有文件；`pdf.bban.top` 404 = 无。判定用 HEAD/GET 状态 + `%PDF`。
- `sci-net` 无记录时是 302 回首页（follow 后 body 无 iframe）。
- 镜像查询首次 DOM 不完整/加载慢；title 只认最终形态。
- 点击下载第一次可能不触发；`.crdownload` 残留会卡死等待。
- curl 在本机：`--noproxy "*" --ssl-no-revoke`；Python 用 `ProxyHandler({})`。
- Unpaywall 必须真实邮箱；arXiv 用 https；IEEE 直链需 `Referer: https://ieeexplore.ieee.org/`。
- `%PDF` 头是 4 字节（`read(4)==b"%PDF"`），别写 `read(5)!=b"%PDF"`（恒真→全部误判失败）。
- WPS 加密 xlsx 打不开（`%TSD-Header`）；读原始大表。
- 表里“已下载”的文件可能已不在磁盘，别只信状态列。
- 别只报“成功/失败”两个数：要报来源拆分与剩余编号；不要让 Downloads 留垃圾。

## 资源
- `scripts/fetch.py` — 下载/探测/校验（`oa`, `scinet`, `al`, `ieee`, `probe`, `verify`）
- `references/mirrors-and-endpoints.md` — 各端点、响应语义、实测覆盖策略
- `references/pitfalls.md` — 症状→原因→处理手册（含浏览器自动化与表格坑）
- 仓库 / 更新：https://github.com/aix6988zk/scihub-paper-fetch （MIT License）
