# 踩坑清单：症状 → 原因 → 处理

> 全部为 2026-12-24 实际批次（80 篇 Ka 上下变频竞品论文，DOI 落在 JSSC/ISSCC/IEEE Access/MDPI/JOS 等）踩过的真实问题。

## A. 判读类（最贵）
1. **把跳转到 sci-net.xyz 当成“题录、没全文”**
   - 症状：`tab_goto` 返回 URL=`sci-net.xyz/...`、title 为论文标题；DOM 快照只看到 3 个链接（DOI / Я, робот / sci net）→ 以为只有题录，批量标 unavailable。
   - 实际：页面右侧是 Edge 原生 PDF 阅读器，PDF 在 `<iframe src="/storage/...pdf">`，14 页全文。
   - 处理：**任何“像但不是”的页面，截图或查 iframe**；用 `fetch.py scinet` 直接下。本批 18 篇未获取里有 12 篇因此找回来了。
   - 教训：不要只看 DOM 可见链接判“有没有全文”，尤其 iframe / PDF viewer 不进入 DOM 快照。

2. **sci-hub.al 有 `⇓ save` 链接但实际 404**
   - 症状：结果页 DOM 有 `pdf.bban.top/<DOI>.pdf`；点开 iframe 是 `404 Not Found nginx`。
   - 原因：.al 的题录库比文件库全。
   - 判定：必须 `GET pdf.bban.top/...` 看状态码（206/200+PDF 才算）。页面先“访问过”不改变 404。
   - 别用 “页面有 save 链接” 当命中。

3. **sci-hub.su 出现“你是机器人吗？”altcha**
   - 症状：DOM 只剩一个 `<div>不是</div>`；DOM click 无效。
   - 处理：截图定位按钮坐标（视口 1272×586 时约 x=120,y=214），`cua_click(x,y)`；点完重新 `dom_cua_get_visible_dom`。
   - 连续查太多或请求太快容易被弹；分批/间隔。

4. **DOM 快照只有半截**
   - 症状：刚 `tab_goto` 完就取 DOM，只看到 `返回首页` + `Scientific mutual aid community`，或相反先看到空。
   - 原因：结果页前端异步渲染。等 3–10 秒再取；或者连取两次 DOM（第二次即完整）。
   - title 也不可靠：加载中是 `Sci-Hub - search proxy to download article` / `Sci-Hub`。

5. **忽略 title 就能判断的状态**
   - `Sci-Hub: 该文章在 Sci-Hub 上不可用。我该怎么办？` → 无
   - `Sci-Hub: 未找到与您的请求匹配的文章` → 无
   - `Sci-Hub. <文章标题> / <期刊>, <年>` → 有（链接在 DOM node 6）
   - `Sci-Net: <标题>` → 有全文（见 A1）
   - 页面跳 `sci-net.xyz` 而不是 sci-hub 域名 → 有全文（见 A1）

## B. 下载与文件类
6. **sci-hub 下载链接的第一次点击有时不触发下载**
   - 症状：click node 6 后 Downloads 没文件，`finish` 轮询 75 秒超时（NOFILE）。
   - 处理：隔 3–5 秒再 click 一次通常就出 `.crdownload`；或直接确认页面完全加载后再点。
7. **`.crdownload` 残留卡住轮询**
   - 症状：Downloads 有一个旧的 `xxx.pdf.crdownload`（DDL 中断），之后的轮询一直认为“还在下载”。
   - 处理：确认进程已死（大小/时间不再变）后删掉 `.crdownload`，再跑下一轮；或脚本轮询忽略 stale cr。
8. **大文件下载慢/超时**
   - Edge 下载 5–10 MB 偶尔 >75s（本批 xzhang2022 卡 1.3MB 后 stall）；重新点一次链接即可重下。
   - 自己用 curl 设 `-m 120~150`；github 风格的“等 90 秒”不够用。
9. **文件名里的 `$` / `+` / 非法字符**
   - title 含 MathML 时会出现 `$2 times 4$`（本批 Sys25 出现）、`/` 会把目录名切断（如 “TX/LNA”）。
   - 处理：统一命名前 `re.sub(r'[\\/:*?"<>|\s]+',' ', title)`；`$` 也建议删；最后统一扫描重命名。
10. **同名冲突**
    - 同名文件已存在时会覆盖/产生 `(2)`；脚本里加 ` (n)` 后缀或用唯一编号前缀（Sys03_…/Mod01_…）。
11. **把文件留在用户 Downloads**
    - Edge 默认存 `C:\Users\xiazh\Downloads`；收尾必须移到目标目录并清掉多余 `(1)` 副本/`.tmp`。
    - Polimi 案例：Ctrl+S 保存出 `FINAL_VERSION_merged+(2)+(1).pdf`；再按一次出现 `(1).pdf` 副本 → 删多余。

## C. Cloudflare / 网络
12. **坏系统代理**
    - 旧工具描述：本机有坏代理。curl 一律 `--noproxy "*"`；Python `urllib.request.build_opener(ProxyHandler({}))`。
13. **Windows schannel 吊销检查离线**
    - curl 报错就加 `--ssl-no-revoke`。Python 3.13 urllib 默认 OpenSSL 证书库正常，不涉及此坑。
14. **sci-hub.al 在命令行连不上（连接超时）**
    - 但 Edge 可以（用户环境有能通的出口/扩展）；命令行却可直连它的 `pdf.bban.top` 文件域（带 Referer）——**网页通道和直链通道要分开试**。
15. **Polimi IRIS 仓储 Cloudflare 403（curl / curl_cffi 都挡）**
    - 403 HTML 里是 "Just a moment..."。
    - 处理：Edge 打开 PDF URL → 等看到 PDF → `tab_focus` → `cua_keypress Ctrl+S` → 去 Downloads 收。别硬刚 TLS 指纹。
16. **doi.org 的 https 跳转诊断**
    - `curl -s -o /dev/null -w '%{url_effective}' -L https://doi.org/<doi>` 可拿 `ieeexplore.ieee.org/document/<id>`；有时返回 202+0 字节但 URL 仍有效。
    - IEEE `stamp.jsp?tp=&arnumber=<id>` 页面里有 `ielx` 直链，比 `/document/<id>` 好下。
17. **arXiv https vs http**
    - `http://arxiv.org/pdf/<id>.pdf` 可 000；用 `https://arxiv.org/pdf/<id>`（或 `/pdf/<id>.pdf`）200。
18. **Unpaywall 422**
    - 占位邮箱 `research@example.com` 被拒："Please use your own email address" → 换真实邮箱（可以只是参数，如 your.name@your-domain.com）。

## D. 浏览器自动化（MCP browser / Edge 扩展）
19. **`tab is not available` / `Browser 2 tab 7 does not exist`**
    - 原因：tab 被用户关闭或 `tabs_finalize` 之后释放了。
    - 处理：`user_open_tabs` / `tabs_list` 看当前 tab，`tabs_claim`；都没有就 `tabs_new` 新开或 `tab_goto` 到已有。别在代码里假设 tab_id 不变。
20. **`cua_keypress Ctrl+S` 没反应**
    - 需先 `tab_focus`；PDF viewer 要真正获得焦点；不行就点阅读器上的保存（软盘）图标/再试。
21. **PDF 阅读器里的工具栏截不到/坐标偏**
    - `tab_screenshot` 的截图可能被缩放；`clip` 坐标按缩放后算容易截偏；精细点击优先用 Ctrl+S 或直接直链下载，别用图标坐标猜。
22. **`tabs_finalize` 参数**
    - schema 是 `{browser_id, keep:[{tab_id,status}]}`；别额外传无关字段。
23. **tab 标题返回值也受加载影响**（见 A4/A5）。

## E. 表格 / 数据
24. **WPS 加密 xlsx 打不开**
    - 文件头 `%TSD-Header-###%`；openpyxl / 编辑器 SDK 均失败。
    - 处理：用户从 WPS 另存为普通 xlsx / 用 WPS 读原始大表；本批改读 `Ka上下变频_竞品工艺论文大表册.xlsx` 的 `06_论文_合并80篇`（openpyxl `read_only=True, data_only=True`）。
25. **“已下载”≠ 文件还在**
    - 表里 15 篇标已下载，但本机全盘按文件名 `where /r` 搜不到（可能临时目录被清）。
    - 处理：按 OA 直链/arXiv/zip 内副本/sci-hub 重新取回；不要迷信状态列。
26. **表内 oa_url 只是 `https://doi.org/...` 并非 OA**
    - 它可能只是 DOI 生成链接；是否 OA 必须 Unpaywall/OpenAlex 验。
27. **%PDF 头校验 bug（经典）**
    - `fh.read(5) != b"%PDF"` 永远 False（`%PDF-1.5` 前 5 字节是 `%PDF-`）→ 每篇都误判失败。
    - 用 `fh.read(4) == b"%PDF"` 或 `read(5).startswith(b"%PDF")`。
    - 另一个坑：`shutil.move` 已被前一次调用移走，重试时 FileNotFound；用 copyfile 或判断存在。
28. **报数前必须点数**
    - 别把“下载 12 个”说成“总 74 篇”都没问题；每批后 `ls | wc -l` + `%PDF` 校验 + 抽查首页文本（`pymupdf` 看刊名/卷期/页数）再报。
29. **不要漏报已成功**
    - 状态文件更新：每个通道成功后写 progress（doi→status/file/size/note/src），这样中间被中断能从断点继续，也能最后做来源统计（.su N + .al N + OA N + sci-net N + 原归档 N）。

## F. 反模式（禁止）
- 禁止仅凭“跳到第三方域名 / 页面只有几条链接”就断定无全文；至少截图一次。
- 禁止把 sci-hub.al 的 ⇓ 保存链接当作有效 PDF；以 `pdf.bban.top` 响应为准。
- 禁止用未校验的临时文件当成交付；交付前必须 `verify`。
- 禁止把过程中的多余文件留在用户 Downloads 不清理。
