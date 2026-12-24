#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scihub-paper-fetch helper: DOI -> PDF via Sci-Hub mirrors, sci-net.xyz, OA APIs, IEEE OA.

Stdlib only. Windows + macOS + Linux. (Uses ProxyHandler({}) so a broken system proxy won't matter.)

Subcommands:
  oa     <doi>  [--out DIR] [--email EMAIL] [--try-download] [--name NAME]
  scinet <doi>  [--out DIR] [--name NAME]
  al     <doi>  [--out DIR] [--name NAME]
  ieee   <doi>  [--out DIR] [--name NAME]
  probe  <doi>                 # quick status of oa / scinet / al
  verify <DIR>

Only download what you are entitled to; follow your institution's rules and local law.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0")
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
MIN_PDF = 30_000


def log(*a):
    print(*a, flush=True)


def _get(url, referer=None, timeout=40, headers=None, limit=None):
    h = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8"}
    if referer:
        h["Referer"] = referer
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    try:
        with OPENER.open(req, timeout=timeout) as r:
            body = r.read(limit) if limit else r.read()
            return r.status, r.geturl(), body
    except urllib.error.HTTPError as e:
        try:
            body = e.read(limit) if limit else e.read()
        except Exception:
            body = b""
        return e.code, url, body
    except Exception as e:  # timeout / DNS / TLS
        return 0, url, str(e).encode()


def is_pdf(data):
    return bool(data) and len(data) > MIN_PDF and data[:4] == b"%PDF"


def safe_name(doi, name=None):
    if name:
        return name if name.lower().endswith(".pdf") else name + ".pdf"
    return re.sub(r"[^A-Za-z0-9._-]+", "_", doi.strip().lower()) + ".pdf"


def save_pdf(data, out_dir, name):
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, name)
    n = 2
    while os.path.exists(dst):
        dst = os.path.join(out_dir, f"{name[:-4]} ({n}).pdf")
        n += 1
    with open(dst, "wb") as f:
        f.write(data)
    log("SAVED", os.path.abspath(dst), len(data))
    return dst


# ------------------------------------------------------------------ OA lookup
def lookup_oa(doi, email):
    out = {"doi": doi, "openalex": None, "unpaywall": None, "s2": None}
    s, _, b = _get(f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi)}?mailto={email}")
    if s == 200:
        try:
            d = json.loads(b)
            out["openalex"] = {
                "is_oa": (d.get("open_access") or {}).get("is_oa"),
                "id": d.get("id"),
                "title": d.get("title"),
                "locations": [
                    {"pdf": l.get("pdf_url"), "landing": l.get("landing_page_url"),
                     "source": (l.get("source") or {}).get("display_name"),
                     "version": l.get("version"), "license": l.get("license")}
                    for l in (d.get("locations") or []) if l.get("is_oa")
                ],
            }
        except Exception:
            pass
    s, _, b = _get(f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?email={email}")
    if s == 200:
        try:
            d = json.loads(b)
            best = d.get("best_oa_location") or {}
            out["unpaywall"] = {
                "is_oa": d.get("is_oa"), "oa_status": d.get("oa_status"),
                "best": {"url": best.get("url_for_pdf") or best.get("url"),
                         "host": best.get("host_type"), "version": best.get("version"),
                         "license": best.get("license")} if best else None,
            }
        except Exception:
            pass
    s, _, b = _get(f"https://api.semanticscholar.org/graph/v1/paper/DOI:{urllib.parse.quote(doi)}?fields=title,isOpenAccess,openAccessPdf")
    if s == 200:
        try:
            d = json.loads(b)
            out["s2"] = {"is_oa": d.get("isOpenAccess"), "pdf": (d.get("openAccessPdf") or {}).get("url")}
        except Exception:
            pass
    return out


def candidate_oa_pdfs(info):
    urls = []
    for loc in ((info.get("openalex") or {}).get("locations") or []):
        if loc.get("pdf"):
            urls.append(loc["pdf"])
    up = (info.get("unpaywall") or {}).get("best") or {}
    if up.get("url"):
        urls.append(up["url"])
    if (info.get("s2") or {}).get("pdf"):
        urls.append(info["s2"]["pdf"])
    seen, res = set(), []
    for u in urls:
        if u in seen:
            continue
        seen.add(u)
        # landing page / DOI resolver is not a PDF; skip unless it is an IEEE ielx link
        if "doi.org/" in u or "/document/" in u:
            continue
        res.append(u)
    return res


def cmd_oa(args):
    info = lookup_oa(args.doi, args.email)
    log("OA_SUMMARY", json.dumps(info, ensure_ascii=False))
    if not args.try_download:
        return 0
    cands = candidate_oa_pdfs(info)
    if not cands:
        log("OA_NO_DIRECT_PDF (maybe IEEE hybrid OA: try `ieee` subcommand)")
        return 1
    for u in cands:
        s, _, body = _get(u, referer="https://ieeexplore.ieee.org/" if "ieee" in u else None, timeout=90)
        if s == 200 and is_pdf(body):
            save_pdf(body, args.out, safe_name(args.doi, args.name))
            return 0
        log("OA_TRY_FAIL", s, len(body) if isinstance(body, bytes) else 0, u[:110])
    return 1


# --------------------------------------------------------------- sci-net.xyz
def scinet_pdf_url(doi):
    """sci-net.xyz/<DOI> is a FULL-TEXT viewer: PDF is an iframe -> /storage/...pdf."""
    s, url, body = _get(f"https://sci-net.xyz/{urllib.parse.quote(doi)}", timeout=40)
    html = body.decode("utf-8", "ignore")
    m = re.search(r'<iframe[^>]*src\s*=\s*"([^"]+)"', html)
    if not m:
        return None, s, url
    src = m.group(1).split("#")[0]
    return (src if src.startswith("http") else "https://sci-net.xyz" + src), s, url


def cmd_scinet(args):
    pdf_url, status, final = scinet_pdf_url(args.doi)
    if not pdf_url:
        log("SCINET_NOT_FOUND", status, final)
        return 1
    s, _, body = _get(pdf_url, referer=f"https://sci-net.xyz/{args.doi}", timeout=120)
    if s == 200 and is_pdf(body):
        save_pdf(body, args.out, safe_name(args.doi, args.name))
        return 0
    log("SCINET_PDF_FAIL", s, len(body), pdf_url[:120])
    return 1


# ---------------------------------------------------------------- sci-hub.al
def cmd_al(args):
    """sci-hub.al lists a '⇓ save' link on many pages, but the file lives at pdf.bban.top
    and needs a Referer. 206/200 + %PDF = real; 404 = no full text."""
    url = f"https://pdf.bban.top/{args.doi}.pdf"
    s, _, body = _get(url, referer="https://sci-hub.al/", timeout=120)
    if s in (200, 206) and is_pdf(body):
        save_pdf(body, args.out, safe_name(args.doi, args.name))
        return 0
    log("AL_NOT_FOUND", s, len(body))
    return 1


# ------------------------------------------------------------------- IEEE OA
def cmd_ieee(args):
    """Hybrid-OA (CC-BY) JSSC papers: DOI -> IEEE document id -> stamp.jsp -> ielx PDF."""
    s, eff, _ = _get("https://doi.org/" + args.doi, timeout=30, limit=1)
    m = re.search(r"ieeexplore\.ieee\.org/document/(\d+)", eff)
    if not m:
        log("IEEE_NO_DOC_ID", s, eff[:120])
        return 1
    arn = m.group(1)
    s, _, page = _get(f"https://ieeexplore.ieee.org/stamp/stamp.jsp?tp=&arnumber={arn}",
                      referer="https://ieeexplore.ieee.org/", timeout=40)
    html = page.decode("utf-8", "ignore")
    m2 = re.search(r'https://ieeexplore\.ieee\.org/ielx[^"&]+\.pdf', html)
    if not m2:
        log("IEEE_NO_IELX (not open access or page blocked)", s, arn)
        return 1
    pdf_url = m2.group(0)
    s, _, body = _get(pdf_url, referer="https://ieeexplore.ieee.org/", timeout=150)
    if s == 200 and is_pdf(body):
        save_pdf(body, args.out, safe_name(args.doi, args.name))
        return 0
    log("IEEE_PDF_FAIL", s, len(body), pdf_url[:120])
    return 1


# --------------------------------------------------------------------- probe
def cmd_probe(args):
    r = lookup_oa(args.doi, args.email)
    oa = bool(r["openalex"] and r["openalex"].get("is_oa")) or bool(r["unpaywall"] and r["unpaywall"].get("is_oa"))
    log("probe", args.doi, "OA=", oa, "| cands=", len(candidate_oa_pdfs(r)))
    pdf_url, s, final = scinet_pdf_url(args.doi)
    log("  scinet:", "IFRAME" if pdf_url else "no", s, final[:80])
    if pdf_url:
        s2, _, body = _get(pdf_url, referer=f"https://sci-net.xyz/{args.doi}", timeout=120, limit=2048)
        log("  scinet pdf head:", s2, body[:5])
    s3, _, body3 = _get(f"https://pdf.bban.top/{args.doi}.pdf", referer="https://sci-hub.al/", timeout=60, limit=2048)
    log("  al pdf head:", s3, body3[:5] if isinstance(body3, bytes) else body3)
    return 0


# -------------------------------------------------------------------- verify
def cmd_verify(args):
    d = args.dir
    pdfs = sorted(f for f in os.listdir(d) if f.lower().endswith(".pdf"))
    bad, total = [], 0
    for f in pdfs:
        p = os.path.join(d, f)
        total += os.path.getsize(p)
        with open(p, "rb") as fh:
            if fh.read(4) != b"%PDF":
                bad.append(f)
    log(f"VERIFY pdfs={len(pdfs)} total_MB={total/1048576:.1f} bad={len(bad)}")
    for b in bad:
        log("  BAD", b)
    try:
        import pymupdf as fitz
        pages = {}
        for f in pdfs:
            pages[f] = fitz.open(os.path.join(d, f)).page_count
        small = [f for f, n in pages.items() if n < 4]
        log("  page counts OK via pymupdf; suspicious(<4p):", len(small))
    except Exception:
        pass
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("oa", "scinet", "al", "ieee"):
        p = sub.add_parser(name)
        p.add_argument("doi")
        p.add_argument("--out", default=".")
        p.add_argument("--name", default=None)
        p.add_argument("--email", default=os.environ.get("UNPAYWALL_EMAIL", ""), help="your real email for OpenAlex/Unpaywall")
        if name == "oa":
            p.add_argument("--try-download", action="store_true")
    p = sub.add_parser("probe")
    p.add_argument("doi")
    p.add_argument("--email", default=os.environ.get("UNPAYWALL_EMAIL", ""))
    p = sub.add_parser("verify")
    p.add_argument("dir")
    a = ap.parse_args()
    if a.cmd == "oa" and not a.email:
        log("ERROR: --email is required for Unpaywall/OpenAlex (they reject placeholder addresses)")
        return 2
    if getattr(a, "email", "") == "" and a.cmd == "oa":
        return 2
    return {"oa": cmd_oa, "scinet": cmd_scinet, "al": cmd_al, "ieee": cmd_ieee,
            "probe": cmd_probe, "verify": cmd_verify}[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main())
