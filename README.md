# scihub-paper-fetch

> WorkBuddy 技能：按 DOI 列表批量获取论文 PDF —— 覆盖 sci-hub 各镜像、sci-hub.al、sci-net.xyz 内嵌阅读器、Unpaywall/OpenAlex 开放版本、IEEE 混合 OA（CC-BY）、出版社/机构库直链；附 CLI 工具与踩坑手册。

2026-12-24 从一次真实批次（80 篇 K/Ka 波段变频收发芯片竞品论文，最终 74/80 拿到全文）沉淀而来。

## 仓库地址

- GitHub：https://github.com/aix6988zk/scihub-paper-fetch
- Release：`v1.0`（附 `scihub-paper-fetch.zip`，可直接解压/安装）
- License：[MIT](LICENSE)

## 目录

```
scihub-paper-fetch/
├── SKILL.md                              # 主 SOP：各源关系、四阶段流程、汇报口径
├── scripts/
│   └── fetch.py                          # 纯标准库 CLI：oa / scinet / al / ieee / probe / verify
├── references/
│   ├── mirrors-and-endpoints.md          # 各端点、响应语义、实测覆盖排序
│   └── pitfalls.md                       # 29 条「症状 → 原因 → 处理」
└── docs/
    └── SOP.html                          # 可读版 SOP（浏览器直接打开）
```

## 2026-12 的关键事实（别踩）

| 源 | 事实 |
|---|---|
| `sci-hub.su / .ru / .red / .box` | 四站**同一数据库**，查一个≈查全部；2022 及更早命中高，2023+ 缺很多 |
| `sci-hub.al` | 独立后端，2023–2025 覆盖更多；页面 `⇓ save` **≠** 有全文，真实文件在 `https://pdf.bban.top/<DOI>.pdf`，必须带 `Referer: https://sci-hub.al/`，`206/200 + %PDF` 才算有，`404` 就是没有 |
| `sci-net.xyz` | **全文阅读器**（不是题录！）：左侧题录 + 右侧 PDF，文件在 `<iframe src="/storage/...pdf">`，带 Referer 可直接下 |
| Unpaywall / OpenAlex | Unpaywall 要求**真实邮箱**（占位邮箱 422）；IEEE 混合 OA（CC-BY）OpenAlex 常直接给 `ieeexplore.ieee.org/ielx.../xxxx.pdf` |
| IEEE hybrid OA 无直链 | `doi.org` → `ieeexplore.../document/<arnumber>` → `stamp.jsp?tp=&arnumber=<id>` 页面里的 `ielx` 直链 |
| 机构仓储被 Cloudflare 挡（如 Polimi IRIS 403） | 用浏览器打开 PDF URL → `Ctrl+S` 保存到 Downloads |
| 报错 `%PDF` 校验总失败 | 头是 4 字节：`read(4) == b"%PDF"`，写成 `read(5) != b"%PDF"` 会恒真 |

## 安装

把整个目录放到 WorkBuddy 用户技能目录（Windows 示例）：

```powershell
Copy-Item -Recurse scihub-paper-fetch "$env:USERPROFILE\.workbuddy\skills\"
```

macOS / Linux：

```bash
cp -R scihub-paper-fetch ~/.workbuddy/skills/
```

重启 WorkBuddy / 开新会话后，直接说「用 scihub-paper-fetch 技能批量下载这些 DOI」+ DOI 清单即可触发。

## 命令行快速开始（无需 WorkBuddy 也能单独用）

```bash
python scripts/fetch.py -h

# 1) 探测一个 DOI 在 OA / sci-net / .al 三通道的状态
python scripts/fetch.py probe 10.1109/jssc.2024.3399125 --email you@your-domain.com

# 2) 逐通道下载（--out 为输出目录，--name 可指定文件名）
python scripts/fetch.py oa     10.1109/jssc.2022.3223095 --email you@your-domain.com --try-download --out papers
python scripts/fetch.py scinet 10.1109/jssc.2024.3399125 --out papers
python scripts/fetch.py al     10.1109/isscc49661.2025.10904500 --out papers
python scripts/fetch.py ieee   10.1109/jssc.2026.3677432 --out papers

# 3) 校验一个目录的 PDF（%PDF 头 + 大小，装了 pymupdf 还看页数）
python scripts/fetch.py verify papers
```

成功打印 `SAVED <path> <bytes>`；无全文打印 `*_NOT_FOUND / *_FAIL`。只用 Python 标准库，内置 `ProxyHandler({})` 绕过坏系统代理，Win/mac/Linux 通用。

## 推荐流程（详见 SKILL.md）

1. **准备**：DOI 归一（小写、去 `https://doi.org/`）、断点状态文件、统一命名 `<编号>_<年>_<刊>_<姓> - <短标题>.pdf`（注意：WPS 加密 xlsx 的 `%TSD-Header` openpyxl 打不开，读原始表或 WPS 另存）。
2. **脚本阶段**：`oa` → `scinet` → `al` → `ieee`（多数论文在这里就拿到了）。
3. **浏览器阶段**（剩余才做）：Edge 查 `sci-hub.su/<doi>` 等镜像，按 title/DOM 判读；altcha 弹“你是机器人吗”用坐标点击；点击下载第一次可能不生效；`.crdownload` 残留；Cloudflare 仓储 `Ctrl+S`。
4. **校验交付**：`verify`；产出全量 CSV（来源拆分）+ 未获取清单 HTML/CSV（DOI / IEEE Xplore / Google Scholar / arXiv / Semantic Scholar / OpenAlex 入口）。

## 免责声明

本仓库仅记录作者在**自身有权获取的文献**范围内整理的技术流程与工具；sci-hub 等第三方站点的可用性、合法性因地区与机构而异。使用者应自行遵守所在机构规定与当地法律，优先使用 Open Access、机构订阅、馆际互借等合法渠道。仓库不含任何论文 PDF 内容。

## 版本

- v1.0 — 2026-12-24 — MIT License，打 tag 并发布 Release zip

- v1.0 — 2026-12-24 — initial（SKILL.md、fetch.py 六子命令、两份 references、SOP.html）

## License

[MIT](LICENSE) © 2026 aix6988zk
