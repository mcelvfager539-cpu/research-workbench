#!/usr/bin/env python3
"""Loopback-only static server for the single canonical WorkBuddy workbench.

Also proxies Zotero's local HTTP API (http://127.0.0.1:23119/api) so the
workbench's "我的文献库" can pull references straight from Zotero.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


WORKBENCH_ROOT = Path(__file__).resolve().parent
SERVICE_NAME = "WorkBuddy 科研工作台"
ZOTERO_API = "http://127.0.0.1:23119/api"
ZOTERO_HINT = (
    "Zotero 没在运行，或本地接口未开启。请先打开 Zotero，"
    "再到「设置 → 高级 → 允许其他应用与本机 Zotero 通信」勾选后重试。"
)
# 这些 itemType 不是文献本体，跳过
ZOTERO_SKIP_TYPES = {"attachment", "note", "annotation"}

# 文献库实体根目录——优先读环境变量 RESEARCH_LIBRARY_ROOT，否则用脚本同目录下的 library/
import os
LIBRARY_ROOT = Path(os.environ.get("RESEARCH_LIBRARY_ROOT", Path(__file__).resolve().parent / "library"))


def _zotero_get(path: str, params=None):
    url = ZOTERO_API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(
        url, headers={"User-Agent": "workbuddy-zotero-sync/1.0"}
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise RuntimeError(ZOTERO_HINT)
        raise RuntimeError(
            "Zotero 返回错误（HTTP %s）。%s" % (exc.code, ZOTERO_HINT)
        )
    except (urllib.error.URLError, ConnectionError, TimeoutError):
        raise RuntimeError(ZOTERO_HINT)


def _creators_text(data):
    creators = data.get("creators") or []
    picks = [c for c in creators if c.get("creatorType") == "author"]
    if not picks:
        picks = creators
    names = [((c.get("lastName") or c.get("name") or "").strip()) for c in picks]
    names = [n for n in names if n]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return "%s & %s" % (names[0], names[1])
    return "%s et al." % names[0]


def _journal(data):
    itype = data.get("itemType")
    if itype == "journalArticle":
        return data.get("publicationTitle") or ""
    if itype == "conferencePaper":
        return data.get("proceedingsTitle") or data.get("conferenceName") or ""
    if itype == "bookSection":
        return data.get("bookTitle") or ""
    if itype == "book":
        return data.get("publisher") or ""
    if itype == "thesis":
        return data.get("university") or ""
    if itype == "preprint":
        return data.get("repository") or "Preprint"
    if itype == "report":
        return data.get("institution") or ""
    return ""


# ---------- 期刊影响因子（2024 JCR 参考值，全称/缩写都收录） ----------
JOURNAL_IF = {
    "nature": 50.5, "science": 44.8, "cell": 45.5, "immunity": 25.8,
    "nature immunology": 27.8, "nat immunol": 27.8,
    "journal of experimental medicine": 15.2, "j exp med": 15.2,
    "journal of clinical investigation": 15.3, "j clin invest": 15.3,
    "nature communications": 14.7, "nat commun": 14.7,
    "science immunology": 17.6, "sci immunol": 17.6,
    "cellular and molecular immunology": 21.8, "cell mol immunol": 21.8,
    "experimental and molecular medicine": 12.1, "exp mol med": 12.1,
    "signal transduction and targeted therapy": 40.8, "signal transduct target ther": 40.8,
    "advanced science": 14.3, "adv sci": 14.3,
    "cell reports medicine": 11.7, "cell rep med": 11.7,
    "cell metabolism": 27.7, "cell metab": 27.7,
    "nature cell biology": 17.3, "nat cell biol": 17.3,
    "nature aging": 17.0, "nat aging": 17.0,
    "blood": 20.3,
    "trends in immunology": 13.1, "trends immunol": 13.1,
    "nature reviews immunology": 67.6, "nat rev immunol": 67.6,
    "annual review of immunology": 26.9, "annu rev immunol": 26.9,
    "nature structural and molecular biology": 12.2, "nat struct mol biol": 12.2,
    "autophagy": 14.6, "theranostics": 12.4,
    "embo journal": 11.4, "embo j": 11.4,
    "science translational medicine": 15.8, "sci transl med": 15.8,
    "nature medicine": 58.2, "nat med": 58.2,
    "molecular cell": 14.5, "mol cell": 14.5,
    "protein and cell": 13.6, "protein cell": 13.6,
}


def _norm_journal(s):
    s = (s or "").lower()
    s = re.sub(r"\s*\([^)]*\)", " ", s)  # 剥掉 "(Weinheim...)" 这类地区后缀
    s = s.replace("&", " and ").replace(".", " ")
    s = " ".join(s.split())
    if s.startswith("the "):
        s = s[4:]
    return s


def _impact_factor(journal):
    key = _norm_journal(journal)
    if not key:
        return None
    v = JOURNAL_IF.get(key)
    return v


def _status(data):
    tags = [t.get("tag", "") for t in (data.get("tags") or [])]
    raw = " ".join(tags)
    low = raw.lower()
    if "read" in low or "已读" in raw:
        return "已读"
    if "reading" in low or "在读" in raw:
        return "在读"
    return "未读"


def _relevance(data):
    """从标签里提取相关度（RIS 导入时写的是 naiveT核心 / naiveT泛相关）。"""
    tags = [t.get("tag", "") for t in (data.get("tags") or [])]
    for t in tags:
        if "核心" in t:
            return "核心"
        if "泛相关" in t:
            return "泛相关"
    return ""


def _tags_text(data):
    return " ".join(
        t.strip()
        for t in [x.get("tag", "") for x in (data.get("tags") or [])]
        if t.strip() and "核心" not in t and "泛相关" not in t
    )


def _to_ref(item):
    data = item.get("data") or {}
    key = item.get("key") or data.get("key") or ""
    journal = _journal(data)
    return {
        "id": "zotero:" + key,
        "zkey": key,
        "title": (data.get("title") or "").strip(),
        "authors": _creators_text(data),
        "year": (data.get("date") or "")[:4],
        "journal": journal,
        "if": _impact_factor(journal),
        "relevance": _relevance(data),
        "tag": _tags_text(data),
        "status": _status(data),
        "note": "",
        "source": data.get("url")
        or ("https://doi.org/" + data["DOI"] if data.get("DOI") else ""),
    }


def fetch_zotero_refs():
    items = []
    start = 0
    limit = 100
    while True:
        page = _zotero_get(
            "/users/0/items", {"format": "json", "limit": limit, "start": start}
        )
        # Zotero 本地 API 返回纯数组（不是 {"items": [...]} 包装），两者都兼容
        batch = page if isinstance(page, list) else (page.get("items") or [])
        items.extend(batch)
        if len(batch) < limit:
            break
        start += limit
    refs = []
    for it in items:
        data = it.get("data") or {}
        if data.get("itemType") in ZOTERO_SKIP_TYPES:
            continue
        refs.append(_to_ref(it))
    return refs


# ---------- 本地文献文件夹扫描（文稿/文献总结） ----------

def _mdls_value(path, key):
    try:
        out = subprocess.run(
            ["mdls", "-raw", "-name", key, str(path)],
            capture_output=True, text=True, timeout=10,
        ).stdout
        return out.strip()
    except Exception:
        return ""


def _mdls_wherefroms(path):
    raw = _mdls_value(path, "kMDItemWhereFroms")
    if not raw:
        return []
    try:
        val = ast.literal_eval(raw)
        return [str(x) for x in val] if isinstance(val, (list, tuple)) else []
    except Exception:
        return re.findall(r'"(https?://[^"]+)"', raw)


def _docx_text(path):
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "ignore")
        texts = re.findall(r"<w:t[^>]*>(.*?)</w:t>", xml)
        return "".join(texts)
    except Exception:
        return ""


def _parse_note_meta(text, pdf_title=""):
    """从笔记全文里提取 作者 / 年份 / 期刊（格式约定：作者 (年份) 标题 期刊）。"""
    year = authors = journal = ""
    m = re.search(r"\((\d{4})\)", text)
    if m:
        year = m.group(1)
        before = text[: m.start()]
        fm = re.search(r"([A-Z][A-Za-z\-]+(?:\s+[A-Z][A-Za-z\-]*)?)", before)
        if fm:
            authors = fm.group(1).strip()
            if "et al" in before.lower():
                authors += " et al."
        rest = text[m.end():]
        # 期刊在标题之后：剥掉已知标题，剩下 "期刊, 卷(期): ..."
        if pdf_title:
            for cand in (pdf_title, pdf_title[:60]):
                idx = rest.find(cand)
                if idx >= 0:
                    rest = rest[idx + len(cand):]
                    break
        jm = re.match(r"\s*([^,]+)", rest)
        if jm:
            journal = jm.group(1).strip()
    return authors, year, journal


def _tokens(s):
    return re.findall(r"[a-z0-9\u4e00-\u9fff]+", s.lower())


def _match(pdf_title, docx_text):
    """PDF 标题的前 8 个词在笔记全文里连续出现，即认为匹配。"""
    a = _tokens(pdf_title)
    b = _tokens(docx_text)
    if not a:
        return False
    n = min(8, len(a))
    prefix = a[:n]
    for i in range(len(b) - n + 1):
        if b[i : i + n] == prefix:
            return True
    return False


def scan_library():
    pdf_dir = LIBRARY_ROOT / "文献"
    note_dir = LIBRARY_ROOT / "文献笔记"
    pdfs = sorted(pdf_dir.glob("*.pdf")) if pdf_dir.exists() else []
    docx_files = sorted(note_dir.glob("*.docx")) if note_dir.exists() else []

    notes = []
    for d in docx_files:
        txt = _docx_text(d)
        if txt:
            notes.append((d, txt))

    refs = []
    for pdf in pdfs:
        title = _mdls_value(pdf, "kMDItemTitle") or pdf.stem
        urls = _mdls_wherefroms(pdf)
        source = urls[0] if urls else ""
        mm = re.search(r"PMC\d+", " ".join(urls))
        pmcid = mm.group(0) if mm else ""

        authors = year = journal = ""
        note_file = ""
        for d, txt in notes:
            if _match(title, txt):
                authors, year, journal = _parse_note_meta(txt, title)
                note_file = str(d)
                break

        refs.append(
            {
                "id": "lib:" + pdf.stem,
                "title": title,
                "authors": authors,
                "year": year,
                "journal": journal,
                "if": _impact_factor(journal),
                "tag": "文献总结",
                "status": "未读",
                "note": ("详读笔记已关联" if note_file else ""),
                "pdf": str(pdf),
                "source": source,
                "pmcid": pmcid,
                "noteFile": note_file,
            }
        )
    return refs


class WorkBuddyHandler(SimpleHTTPRequestHandler):
    def _send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        # 允许预览面板/其他本地页面跨域调用（仅监听 127.0.0.1，无安全风险）
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802 - stdlib handler API
        path = urlsplit(self.path).path
        if path == "/healthz":
            self._send_json(
                {
                    "service": SERVICE_NAME,
                    "status": "ok",
                    "host": self.server.server_address[0],
                    "port": self.server.server_address[1],
                }
            )
            return
        if path == "/api/zotero/refs":
            try:
                refs = fetch_zotero_refs()
                self._send_json({"ok": True, "count": len(refs), "refs": refs})
            except RuntimeError as exc:
                self._send_json({"ok": False, "error": str(exc)})
            return
        if path == "/api/library/scan":
            try:
                refs = scan_library()
                self._send_json(
                    {
                        "ok": True,
                        "count": len(refs),
                        "root": str(LIBRARY_ROOT),
                        "refs": refs,
                    }
                )
            except Exception as exc:  # noqa: BLE001 - 兜底返回给前端
                self._send_json({"ok": False, "error": "扫描失败：" + str(exc)})
            return
        super().do_GET()

    def end_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=SERVICE_NAME)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.host not in {"127.0.0.1", "::1", "localhost"}:
        raise SystemExit("refusing non-loopback host")

    handler = partial(WorkBuddyHandler, directory=str(WORKBENCH_ROOT))
    server = ThreadingHTTPServer((args.host, args.port), handler)
    server.daemon_threads = True
    print(
        f"{SERVICE_NAME} listening on http://{args.host}:{args.port}/",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
