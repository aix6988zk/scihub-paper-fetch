# 各通道端点与判读（2026-12 实测）

所有 curl / Python 请求在本机需绕过坏代理；脚本已用 `ProxyHandler({})`，手写 curl 时加 `--noproxy "*" --ssl-no-revoke`。

## 1. Sci-Hub 官方镜像：sci-hub.su / .ru / .red / .box
- 网页查询：`https://<mirror>/<DOI>`，浏览器可访问；curl 常被 altcha 人机验证拦（200 但 7 KB 左右“你是机器人吗？”）。
- **四个镜像同一数据库**：同 DOI 返回逐字一致（同一题批量对比过 .su/.box/.ru/.red 的 title）。
- 命中：页面出现 `a[href^="/download/...pdf"]`（DOM 常见 node_id=6，空文本链接/图标）。点击后 Edge 下载到 `~/Downloads/<hash>.pdf`，需靠文件列表收。
- 未命中三种页：
  - `Sci-Hub: 该文章在 Sci-Hub 上不可用。我该怎么办？`
  - `Sci-Hub: 未找到与您的请求匹配的文章`
  - 302 到 `https://sci-net.xyz/<DOI>` —— **这是有全文的阅读页**（见下）
- 覆盖率倾向：老论文（≤2022）高；2023+ 逐年下降；2025/2026 新文多数没有。

## 2. sci-hub.al（独立后端）
- 网页查询：`https://sci-hub.al/<DOI>`（浏览器可开；本机 curl 直连 443 超时，必须走 Edge）。
- 页面异步渲染，首次 DOM 可能只有 2 个链接，等 3–10 秒再取。命中时 DOM 有：
  `<a href="https://pdf.bban.top/<DOI>.pdf">⇓ save</a>`
- **注意：有 ⇓ save 链接 ≠ 有全文**。文档流实际在 `pdf.bban.top`；部分条目 iframe 显示 `404 Not Found nginx`。
- 判定（脚本 `fetch.py al`）：
  `GET https://pdf.bban.top/<DOI>.pdf`，请求头 `Referer: https://sci-hub.al/` + 浏览器 UA。
  - `206 / 200` + 内容 `%PDF` → 有全文
  - `404`（548 B html）→ 无全文
- 覆盖：2023–2025 JSSC/ISSCC 明显多于 .su 系（本批 29 篇补到 7 篇）。

## 3. sci-net.xyz（全文阅读器）
- `https://sci-net.xyz/<DOI>`：
  - 有全文：HTML 左侧题录 + `<iframe src = "/storage/.../xxx.pdf#view=FitH&navpanes=0">`，Edge 里直接显示论文 PDF（原生阅读器，可看页数）。
  - 无记录：302 回 `https://sci-net.xyz/` 首页（Python 会自动 follow，得到首页/重定向页，无 iframe）。
- 取 PDF（脚本 `fetch.py scinet`）：
  1. GET `https://sci-net.xyz/<DOI>`，正则 `<iframe[^>]*src\s*=\s*"([^"]+)"`
  2. 去掉 `#` 后片段；相对路径拼 `https://sci-net.xyz`
  3. GET 该 PDF，带 `Referer: https://sci-net.xyz/<DOI>`
- 覆盖：大量 2022–2025 JSSC（本批 12/18），含页码正常（10–18 页）。**以前被误当“只有题录”**。

## 4. 合法 OA 通道
### Unpaywall
`https://api.unpaywall.org/v2/<DOI>?email=<真实邮箱>`
- 用 `example.com` 之类占位会 422："Please use your own email address in API calls." 填自己邮箱即可。
- 返回 `is_oa / oa_status / best_oa_location.url_for_pdf`。

### OpenAlex
`https://api.openalex.org/works/doi:<DOI>?mailto=<email>`
- `locations[]` 中 `is_oa` 的项看 `pdf_url`；IEEE 混合 OA（CC-BY）常直接给：
  `https://ieeexplore.ieee.org/ielx7/4/10051119/09969579.pdf`（带 UA+Referer 可下）。

### Semantic Scholar
`https://api.semanticscholar.org/graph/v1/paper/DOI:<DOI>?fields=openAccessPdf`

### IEEE 混合 OA 兜底（`fetch.py ieee`）
当 Unpaywall/OpenAlex 只给 `https://doi.org/<DOI>`：
1. `GET https://doi.org/<DOI>`（curl -L，看最终 URL）→ 拿到 `ieeexplore.ieee.org/document/<arnumber>`
2. `GET https://ieeexplore.ieee.org/stamp/stamp.jsp?tp=&arnumber=<arnumber>`，`Referer: https://ieeexplore.ieee.org/`
3. 页面里正则 `https://ieeexplore.ieee.org/ielx[^"&]+\.pdf`
4. 带 `Referer: https://ieeexplore.ieee.org/` GET 直链（200 application/pdf）

### arXiv
- 表里给的 `http://arxiv.org/abs/<id>` 要用 `https://arxiv.org/pdf/<id>`；`http://` 常 000，https 稳定 200。

### 出版社/机构库直链
- MDPI (`mdpi-res.com/...pdf`)、JOS (`jos.ac.cn/...pdf`)、IEEE EWH 等直链直接 curl 即可。
- 学术仓储 Cloudflare（Polimi `re.public.polimi.it`）：curl / curl_cffi 都 403（Just a moment / HTML 200）。用 Edge 打开 PDF URL（阅读器加载后）→ `tab_focus` + `cua_keypress Ctrl+S` → 文件进 Downloads。

## 5. 经验覆盖排序（2024–2026 IEEE 射频/JSSC 类）
1. OpenAlex/Unpaywall 查 CC-BY（IEEE hybrid 逐年增多）
2. sci-net.xyz
3. sci-hub.al（bban.top）
4. sci-hub.su/.box/.ru/.red + 浏览器
5. 出版社机构库/arXiv
6. 都没有 → IEEE Xplore 机构订阅/馆际互借/联系作者（编入未获取清单）
