"""Real-world test: Texas Legislature bills, whose HTML version marks every addition <u>...</u> and every deletion
<s>...</s>, and whose PDF (the official copy) prints the same text with page and line numbers.

    python3 eval/eval_bills.py --bills DIR [--pages 8] [--model MODEL.json] [--scan] [--markdown_dir DIR]

DIR holds BILL.htm + BILL.pdf pairs (capitol.texas.gov/tlodocs/<session>/billtext/{html,pdf}/). Labels come from the
HTML: each line carries <META name="PGLN" contents="page-line">, so a line's words are matched (difflib, on lower-cased
word tokens) to the words of PDF page `page`. Scoring is word-token level precision / recall / F1 for strikeout and
underline over the matched tokens; tokens of punctuation-only marks ("[,]") are not counted.

  default         shrike on the PDF (text layer)
  --scan          shrike on the page rendered at 200 dpi and degraded like a scan (OCR path, own Tesseract)
  --markdown_dir  another tool's output instead: DIR/BILL.p<N>.md (N = 1-based page), with ~~x~~ / <s>x</s> / <del>
                  and <u>x</u> / <ins> marks
"""
import argparse
import difflib
import glob
import html as htmllib
import json
import os
import random
import re
import sys
from multiprocessing import Pool

os.environ.setdefault("OMP_THREAD_LIMIT", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, os.path.join(HERE, "..", "training"))
import pypdfium2 as pdfium                                   # noqa: E402
from shrike.detect import load_model, page_words         # noqa: E402
from shrike.features import page_features                # noqa: E402

TOK = re.compile(r"\w+", re.U)
ROW = re.compile(r'<META name="PGLN" contents="(\d+)-(\d+)">.*?</td>\s*<td[^>]*>(.*?)</td>', re.S | re.I)
TAG = re.compile(r"<(/?)(\w+)[^>]*>")


def html_lines(path):
    """{page: [(token, label)]} in line order; label '' / 's' / 'u'."""
    raw = open(path, encoding="latin-1", errors="ignore").read()
    out = {}
    for page, _line, cell in ROW.findall(raw):
        chars, state, pos = [], [], 0
        for m in TAG.finditer(cell):
            chars += [(c, state[-1] if state else "") for c in htmllib.unescape(cell[pos:m.start()])]
            closing, name = m.group(1) == "/", m.group(2).lower()
            if name in ("u", "s", "strike", "del", "ins"):
                k = "s" if name in ("s", "strike", "del") else "u"
                if closing:
                    if k in state:
                        state.remove(k)
                else:
                    state.append(k)
            pos = m.end()
        chars += [(c, state[-1] if state else "") for c in htmllib.unescape(cell[pos:])]
        text = "".join(c for c, _ in chars)
        for m in TOK.finditer(text):
            labs = [chars[i][1] for i in range(m.start(), m.end())]
            lab = max(set(labs), key=labs.count)
            out.setdefault(int(page), []).append((m.group(0).lower(), lab))
    return out


VOID = {"br", "img", "meta", "link", "hr", "input", "col", "area", "base", "wbr", "source"}
STYLE_DECO = re.compile(r"text-decoration\s*:\s*([a-z -]+)", re.I)


def html_doc(path):
    """[(token, label)] for a whole bill whose HTML marks changes with <u>/<s> tags or inline
    text-decoration styles (Washington: <span style="text-decoration:line-through;">), no page/line metadata."""
    raw = open(path, encoding="utf-8", errors="ignore").read()
    raw = re.sub(r"(?is)<(head|script|style)\b.*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<!--.*?-->", " ", raw)
    chars, stack, pos = [], [], 0

    def label():
        for _name, lab in reversed(stack):
            if lab:
                return lab
        return ""
    for m in re.finditer(r"<(/?)(\w+)([^>]*)>", raw):
        lab = label()
        chars += [(c, lab) for c in htmllib.unescape(raw[pos:m.start()])]
        closing, name, attrs = m.group(1) == "/", m.group(2).lower(), m.group(3)
        if name in ("div", "p", "br", "td", "tr", "li"):
            chars.append((" ", ""))
        if closing:
            for k in range(len(stack) - 1, -1, -1):
                if stack[k][0] == name:
                    del stack[k:]
                    break
        elif name not in VOID and not attrs.rstrip().endswith("/"):
            lab = "s" if name in ("s", "strike", "del") else "u" if name in ("u", "ins") else ""
            st = STYLE_DECO.search(attrs)
            if st:
                lab = "s" if "line-through" in st.group(1) else "u" if "underline" in st.group(1) else lab
            stack.append((name, lab))
        pos = m.end()
    chars += [(c, label()) for c in htmllib.unescape(raw[pos:])]
    text = "".join(c for c, _ in chars)
    out = []
    for m in TOK.finditer(text):
        labs = [chars[i][1] for i in range(m.start(), m.end())]
        out.append((m.group(0).lower(), max(set(labs), key=labs.count)))
    return out


def md_tokens(md):
    """[(token, mark)] from Markdown / HTML with strike and underline marks."""
    chars, state, pos = [], [], 0
    pat = re.compile(r"~~|<(/?)(s|del|strike|u|ins)\b[^>]*>", re.I)
    for m in pat.finditer(md):
        chars += [(c, state[-1] if state else "") for c in md[pos:m.start()]]
        if m.group(0) == "~~":
            state.remove("s") if "s" in state else state.append("s")
        else:
            k = "s" if m.group(2).lower() in ("s", "del", "strike") else "u"
            if m.group(1):
                if k in state:
                    state.remove(k)
            else:
                state.append(k)
        pos = m.end()
    chars += [(c, state[-1] if state else "") for c in md[pos:]]
    text = re.sub(r"<[^>]+>", lambda m: " " * len(m.group(0)), "".join(c for c, _ in chars))
    res = []
    for m in TOK.finditer(text):
        labs = [chars[i][1] for i in range(m.start(), m.end())]
        res.append((m.group(0).lower(), max(set(labs), key=labs.count)))
    return res


CFG = {}


def init(model, scan, md_dir):
    CFG.update(model=load_model(model), scan=scan, md_dir=md_dir)


def predicted(pdf, index, W):
    """[(token, mark)] for one PDF page from shrike (printed line numbers in the left margin dropped)."""
    if CFG["scan"]:
        from scanify import degrade
        from shrike.scan import page_from_image, render
        img, wh = render(pdf, index, 200)
        img = degrade(img, random.Random(index * 7919 + len(pdf)))
        words, rules = page_from_image(img, wh, 200)
    else:
        words, rules, wh, _ = page_words(pdf, index, "text")
    preds = CFG["model"].predict(page_features(words, rules, wh)) if words else []
    out = []
    for w, p in zip(words, preds):
        if w["x1"] < 0.12 * W and w["text"].isdigit():
            continue
        mark = "s" if p[0] else ("u" if p[1] else "")
        out += [(t.lower(), mark) for t in TOK.findall(w["text"])]
    return out


def run(item):
    bill, pages = item
    pdf, lines = bill + ".pdf", html_lines(bill + ".htm")
    doc = pdfium.PdfDocument(pdf); n = len(doc); W = doc[0].get_size()[0]; doc.close()
    res = []
    if not lines:   # no page/line metadata (Washington): align the first pages' words to the whole bill
        pred = []
        for page in pages:
            if page > n:
                break
            if CFG["md_dir"]:
                f = os.path.join(CFG["md_dir"], f"{os.path.basename(bill)}.p{page}.md")
                pred += md_tokens(open(f, encoding="utf-8").read()) if os.path.exists(f) else []
            else:
                pred += predicted(pdf, page - 1, W)
        gold = html_doc(bill + ".htm")
        sm = difflib.SequenceMatcher(None, [t for t, _ in pred], [t for t, _ in gold], autojunk=False)
        pairs = [(pred[b.a + k][1], gold[b.b + k][1]) for b in sm.get_matching_blocks() for k in range(b.size)]
        return os.path.basename(bill), [(len(pred), pairs)]
    for page in pages:
        if page not in lines or page > n:
            continue
        if CFG["md_dir"]:
            f = os.path.join(CFG["md_dir"], f"{os.path.basename(bill)}.p{page}.md")
            pred = md_tokens(open(f, encoding="utf-8").read()) if os.path.exists(f) else []
        else:
            pred = predicted(pdf, page - 1, W)
        gold = lines[page]
        sm = difflib.SequenceMatcher(None, [t for t, _ in pred], [t for t, _ in gold], autojunk=False)
        pairs = [(pred[b.a + k][1], gold[b.b + k][1]) for b in sm.get_matching_blocks() for k in range(b.size)]
        res.append((len(gold), pairs))
    return os.path.basename(bill), res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bills", required=True)
    ap.add_argument("--pages", type=int, default=8, help="first N pages of each bill")
    ap.add_argument("--model")
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--markdown_dir")
    ap.add_argument("--procs", type=int, default=8)
    a = ap.parse_args()
    bills = sorted(p[:-4] for p in glob.glob(os.path.join(a.bills, "*.pdf")) if os.path.exists(p[:-4] + ".htm"))
    items = [(b, list(range(1, a.pages + 1))) for b in bills]
    with Pool(a.procs, initializer=init, initargs=(a.model, a.scan, a.markdown_dir)) as pool:
        out = pool.map(run, items, chunksize=1)
    n_pages = sum(len(r) for _, r in out); gold_n = sum(g for _, r in out for g, _ in r)
    pairs = [p for _, r in out for _, ps in r for p in ps]
    print(f"{len(out)} bills, {n_pages} pages (or bills, whole-bill mode), {gold_n} labelled tokens, {len(pairs)} matched ({100 * len(pairs) / max(gold_n, 1):.1f}%)")
    for k, name in (("s", "strikeout"), ("u", "underline")):
        tp = sum(1 for p, g in pairs if p == k and g == k); fp = sum(1 for p, g in pairs if p == k and g != k)
        fn = sum(1 for p, g in pairs if p != k and g == k)
        P, R = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
        print(f"  {name:10s} gold {tp + fn:6d}  P {P:.3f}  R {R:.3f}  F1 {2 * P * R / max(P + R, 1e-9):.3f}")
