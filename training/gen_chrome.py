"""Synthetic training PDFs rendered by Chrome, with labels encoded in decoration colours.

    python3 gen_chrome.py OUT_DIR N [--seed S] [--procs P]

Every drawn line carries its label in the blue channel modulo 4 (invisible: at most 3/255 off the intended colour):
  1 = strikeout, 2 = underline, 0 = anything else (borders, links, rules, boxes, form lines).
Text is never coloured with those codes; only decoration and rule colours are. The trainer (train.py) labels each
word by the rule it pairs with (same pairing as at inference).
"""
from __future__ import annotations

import argparse
import gzip
import html
import os
import random
from multiprocessing import Pool

# Moby word list (public domain), as shipped in Fedora's "words" package, filtered to 2-12 letters
WORDS = gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "words.txt.gz"), "rt").read().split()
LATIN_FONTS = ["Liberation Serif", "Liberation Sans", "Liberation Mono", "Noto Sans", "Noto Serif", "Nimbus Roman",
               "Nimbus Sans", "Nimbus Sans Narrow", "Carlito", "Caladea", "C059", "Montserrat", "Cantarell", "Droid Sans",
               "Bitstream Charter", "Courier 10 Pitch", "Comfortaa"]
SCRIPTS = {  # font, a run of letters to sample "words" from
    "Noto Sans Devanagari": "कखगघचछजझटठडढणतथदधनपफबभमयरलवशसहािीुूेैोौं",
    "Noto Sans Tamil": "கஙசஞடணதநபமயரலவழளறனாிீுூெேைொோ",
    "Noto Sans Bengali": "কখগঘচছজঝটঠডঢণতথদধনপফবভমযরলশষসহািীুূেৈোৌ",
    "Noto Sans Arabic": "ابتثجحخدذرزسشصضطظعغفقكلمنهوي",
    "Noto Sans Hebrew": "אבגדהוזחטיכלמנסעפצקרשת",
    "Noto Sans Georgian": "აბგდევზთიკლმნოპჟრსტუფქღყშჩცძწჭხჯჰ",
    "Noto Sans Armenian": "աբգդեզէըթժիլխծկհձղճմյնշոչպջռսվտրցւփքօֆ",
    "Noto Sans CJK SC": "的一是不了人我在有他这中大来上国个到说们为子和你地出道也时年得就那要下以生会自着去之过家学对可",
    "Noto Sans Thai": "กขคงจฉชซญดตถทธนบปผพฟภมยรลวศษสหอฮะาิีึืุู",
}
COLORS = [(0, 0, 0), (0, 0, 0), (0, 0, 0), (40, 40, 40), (200, 0, 0), (180, 20, 20), (0, 0, 200), (0, 100, 0),
          (120, 0, 140), (90, 90, 90)]


def code(rgb, k):
    """rgb with blue channel nudged so blue % 4 == k."""
    r, g, b = rgb
    b = min(255, max(0, b - (b % 4) + k))
    if b % 4 != k:
        b -= 4
    return f"rgb({r},{g},{b})"


def text_color(rgb):
    r, g, b = rgb
    if b % 4 in (1, 2):
        b = b - (b % 4)
    return f"rgb({r},{g},{b})"


class Doc:
    def __init__(self, rnd):
        self.r = rnd
        self.script = rnd.random() < 0.15 and rnd.choice(list(SCRIPTS)) or None
        self.font = self.script or rnd.choice(LATIN_FONTS)
        self.ink = rnd.choice([(0, 0, 0)] * 6 + [(40, 40, 40), (60, 60, 60), (20, 30, 80)])
        self.accounts = ACCOUNTS     # extra set only: financial tables (the base set never draws for this)

    def word(self):
        r = self.r
        if self.script:
            al = SCRIPTS[self.script]
            if "CJK" in self.script:
                return "".join(r.choice(al) for _ in range(r.randint(2, 6)))
            return "".join(r.choice(al) for _ in range(r.randint(2, 7)))
        w = r.choice(WORDS)
        x = r.random()
        if x < 0.08:
            w = w.capitalize()
        elif x < 0.11:
            w = w.upper()
        elif x < 0.16:
            w = str(r.randint(1, 99999)) if r.random() < 0.6 else f"{r.randint(1, 999)}.{r.randint(0, 99):02d}"
        if r.random() < 0.08:
            w += r.choice([",", ".", ";", ":", ")"])
        return w

    def words(self, a, b):
        return " ".join(self.word() for _ in range(self.r.randint(a, b)))

    # ------------------------------------------------------------------ inline decorations
    def deco_span(self, text, kind, rgb):
        r = self.r
        if r.random() < 0.75:
            rgb = self.ink          # most decorations take the text colour
        thick = r.choice(["auto", "auto", "1px", "1.5px", "2px", "0.5px"])
        style = r.choice(["solid"] * 8 + ["double"])
        if kind == "strike":
            css = f"text-decoration:line-through;text-decoration-color:{code(rgb, 1)};text-decoration-thickness:{thick};text-decoration-style:{style}"
        else:
            off = r.choice(["auto", "auto", "1px", "2px", "3px"])
            css = (f"text-decoration:underline;text-decoration-color:{code(rgb, 2)};text-decoration-thickness:{thick};"
                   f"text-decoration-style:{style};text-underline-offset:{off};text-decoration-skip-ink:{r.choice(['auto', 'none'])}")
        if rgb != self.ink and r.random() < 0.6:   # redline: the text takes the decoration colour too
            css += f";color:{text_color(rgb)}"
        return f'<span style="{css}">{html.escape(text)}</span>'

    def both_span(self, text, rgb):
        """Underlined and struck (an insertion later deleted): an underlined span around a struck one, each line with
        its own colour code, so both are labelled."""
        r = self.r
        if r.random() < 0.6:
            rgb = self.ink
        inner = self.deco_span(text, "strike", rgb)
        off = r.choice(["auto", "auto", "1px", "2px"])
        css = f"text-decoration:underline;text-decoration-color:{code(rgb, 2)};text-underline-offset:{off}"
        if rgb != self.ink and r.random() < 0.6:
            css += f";color:{text_color(rgb)}"
        return f'<span style="{css}">{inner}</span>'

    def link(self, text):
        r = self.r
        c = r.choice([(0, 0, 238), (6, 69, 173), (0, 102, 204), (85, 26, 139)])
        under = r.random() < 0.8
        css = f"color:{text_color(c)};" + (f"text-decoration:underline;text-decoration-color:{code(c, 0)}" if under else "text-decoration:none")
        href = r.choice(["https://example.org/", "https://docs.example.com/page", "mailto:a@example.com"])
        return f'<a href="{href}" style="{css}">{html.escape(text)}</a>'

    def paragraph(self):
        r = self.r
        parts = []
        for _ in range(r.randint(8, 40)):
            x = r.random()
            t = self.words(1, r.choice([1, 2, 3, 5, 9]))
            if x < 0.18 and DOUBLE and r.random() < 0.3:          # extra set only
                parts.append(self.both_span(t, r.choice(COLORS)))
            elif x < 0.10:
                parts.append(self.deco_span(t, "strike", r.choice(COLORS)))
            elif x < 0.18:
                parts.append(self.deco_span(t, "under", r.choice(COLORS)))
            elif x < 0.21:
                parts.append(self.link(t))
            elif x < 0.23:
                parts.append(f"<b>{html.escape(t)}</b>")
            elif x < 0.25:
                parts.append(f"<i>{html.escape(t)}</i>")
            else:
                parts.append(html.escape(t))
        if r.random() < 0.05:   # a whole struck or underlined paragraph
            return f"<p>{self.deco_span(self.words(15, 60), r.choice(['strike', 'under']), r.choice(COLORS))}</p>"
        return "<p>" + " ".join(parts) + "</p>"

    # ------------------------------------------------------------------ block elements (many are look-alike negatives)
    def heading(self):
        r = self.r
        lvl = r.randint(1, 4)
        t = self.words(1, 7)
        x = r.random()
        rule = code(self.ink if r.random() < 0.5 else r.choice(COLORS), 0)
        if x < 0.22:
            inner = self.deco_span(t, "under", r.choice(COLORS))          # underlined heading: positive
            return f"<h{lvl}>{inner}</h{lvl}>"
        if x < 0.40:                                                       # full-width rule under heading: negative
            return f'<h{lvl} style="border-bottom:{r.choice([1, 1, 2, 3])}px solid {rule};padding-bottom:{r.randint(0, 6)}px">{html.escape(t)}</h{lvl}>'
        if x < 0.50:                                                       # rule-flanked heading: negative
            ln = f'<span style="flex:1;border-top:{r.choice([1, 2])}px solid {rule};margin:0 8px"></span>'
            return (f'<div style="display:flex;align-items:center;font-size:{r.choice([14, 16, 18, 22])}px;font-weight:bold">'
                    f'{ln}<span>{html.escape(t)}</span>{ln}</div>')
        if x < 0.53:                                                       # heading ON a rule, background hides the line: negative
            return (f'<div style="position:relative;text-align:{r.choice(["center", "left"])};margin:10px 0">'
                    f'<div style="position:absolute;top:50%;left:0;right:0;border-top:{r.choice([1, 1, 2])}px solid {rule}"></div>'
                    f'<span style="position:relative;background:white;padding:0 {r.randint(0, 8)}px;font-weight:bold">{html.escape(t)}</span></div>')
        if x < 0.57:                                                       # fieldset legend on a box edge: negative
            return (f'<fieldset style="border:1px solid {rule};margin:8px 0"><legend>{html.escape(t)}</legend>'
                    f'{html.escape(self.words(5, 30))}</fieldset>')
        if x < 0.61:                                                       # banner box: negative
            return f'<div style="border:{r.choice([1, 2])}px solid {rule};padding:{r.randint(2, 10)}px;font-weight:bold">{html.escape(t)}</div>'
        return f"<h{lvl}>{html.escape(t)}</h{lvl}>"

    def table(self):
        r = self.r
        rows, cols = r.randint(2, 9), r.randint(2, 6)
        style = r.choice(["grid", "grid", "rows", "booktabs", "none"])
        rule = code(r.choice(COLORS[:4]), 0)
        out = [f'<table style="border-collapse:collapse;font-size:{r.choice([9, 10, 11, 12])}pt;margin:6px 0">']
        struck_rows = set(r.sample(range(rows), k=r.randint(0, max(1, rows // 3)))) if r.random() < 0.35 else set()
        for i in range(rows):
            out.append("<tr>")
            for j in range(cols):
                txt = self.words(1, 3) if (j == 0 or r.random() < 0.3) else f"{r.randint(0, 9999):,}"
                cell = html.escape(txt)
                if i in struck_rows or r.random() < 0.04:
                    cell = self.deco_span(txt, "strike", r.choice(COLORS))      # struck table content: positive
                elif r.random() < 0.03:
                    cell = self.deco_span(txt, "under", r.choice(COLORS))
                b = ""
                if style == "grid":
                    b = f"border:1px solid {rule};"
                elif style == "rows":
                    b = f"border-bottom:1px solid {rule};"
                elif style == "booktabs" and (i == 0 or i == rows - 1):
                    b = f"border-{'top' if i == 0 else 'bottom'}:{r.choice([1, 2])}px solid {rule};"
                tag = "th" if i == 0 else "td"
                pad = r.choice([0, 0, 1, 2, 4, 6])
                out.append(f'<{tag} style="{b}padding:{pad}px {r.randint(2, 10)}px;line-height:{r.choice([1.0, 1.2])}">{cell}</{tag}>')
            out.append("</tr>")
        out.append("</table>")
        return "".join(out)

    def accounts_table(self):
        """Financial-statement table: right-aligned figures with a rule under each figure cell of subtotal rows and a
        double rule under totals, cells separated by gaps (so each rule is its own piece). Rules: negative."""
        r = self.r
        rule = code(r.choice(COLORS[:4]), 0)
        cols, rows = r.randint(2, 6), r.randint(4, 12)
        gap, wmin = r.randint(3, 16), r.randint(55, 130)
        shade = r.random() < 0.4
        dollar = r.random() < 0.6
        out = [f'<table style="border-collapse:separate;border-spacing:{gap}px 0;font-size:{r.choice([8, 9, 10, 11])}pt;margin:8px 0">']
        for i in range(rows):
            kind = r.choice(["plain", "plain", "plain", "sub", "total"]) if i else "head"
            bg = "background:rgb(220,236,228);" if shade and i % 2 else ""
            out.append(f'<tr style="{bg}">')
            lab = self.words(1, 5) if i else ""
            indent = r.choice([0, 0, 10, 20])
            out.append(f'<td style="padding:1px 4px 1px {indent}px;font-weight:{"bold" if kind == "total" else "normal"}">'
                       f'{html.escape(lab)}</td>')
            for _ in range(cols):
                if kind == "head":
                    txt = r.choice(["FOURTH", "THIRD", "2025", "2024", "Q1", "Q2", "Notes", "Total"])
                else:
                    v = r.uniform(0, 9999) if r.random() < 0.8 else r.uniform(0, 99)
                    txt = f"{v:,.{r.choice([0, 1, 1, 2])}f}"
                    if r.random() < 0.15:
                        txt = f"({txt})"
                    if r.random() < 0.1:
                        txt += " %"
                    if dollar and (i == 1 or kind == "total") and r.random() < 0.7:
                        txt = "$ " + txt
                b = ""
                if kind == "sub" or (kind == "head" and r.random() < 0.5):
                    b = f"border-bottom:1px solid {rule};"
                elif kind == "total":
                    b = r.choice([f"border-bottom:3px double {rule};", f"border-top:1px solid {rule};",
                                  f"border-top:1px solid {rule};border-bottom:3px double {rule};"])
                cell = html.escape(txt)
                if r.random() < 0.02:
                    cell = self.deco_span(txt, "under", r.choice(COLORS))   # a genuinely underlined figure: positive
                out.append(f'<td style="{b}text-align:right;min-width:{wmin}px;padding:1px 3px">{cell}</td>')
            out.append("</tr>")
        out.append("</table>")
        return "".join(out)

    def form(self):
        r = self.r
        rule = code(r.choice(COLORS[:4]), 0)
        items = []
        for _ in range(r.randint(2, 6)):
            label = html.escape(self.words(1, 3)) + ":"
            filled = html.escape(self.words(1, 3)) if r.random() < 0.5 else "&nbsp;" * r.randint(10, 40)
            if r.random() < 0.3:
                items.append(f'<div style="margin:4px 0;border-bottom:1px solid {rule};display:inline-block;min-width:{r.randint(150, 400)}px">{label}</div><br>')
                continue
            items.append(f'<div style="margin:4px 0">{label} <span style="display:inline-block;min-width:{r.randint(80, 260)}px;'
                         f'border-bottom:1px solid {rule}">{filled}</span></div>')           # form line: negative
        return "".join(items)

    def hr(self):
        r = self.r
        return f'<hr style="border:none;border-top:{r.choice([1, 1, 2])}px solid {code(r.choice(COLORS), 0)}">'

    def track_html(self):
        """Word-style tracked changes exported with balloons: coloured insertions (underlined, positive), sometimes
        inline deletions (struck, positive), balloons in the right margin, and connector lines drawn later by JS from
        each change along its baseline to its balloon (negative)."""
        r = self.r
        rev = r.choice([(200, 0, 0), (0, 0, 200), (0, 128, 0), (180, 0, 120), (220, 60, 0)])
        conn = code(rev if r.random() < 0.7 else (120, 120, 120), 0)
        paras, n_chg = [], 0
        for _ in range(r.randint(4, 9)):
            parts = []
            for _ in range(r.randint(20, 60)):
                x = r.random()
                t = self.words(1, r.choice([1, 1, 2, 3]))
                if x < 0.10:
                    inner = html.escape(t)
                    if DOUBLE and r.random() < 0.3:                  # extra set only: inserted, then deleted
                        inner = f'<span style="text-decoration:line-through;text-decoration-color:{code(rev, 1)}">{inner}</span>'
                    parts.append(f'<span class="chg" data-i="{n_chg}" style="color:{text_color(rev)};text-decoration:underline;'
                                 f'text-decoration-color:{code(rev, 2)}">{inner}</span>'); n_chg += 1
                elif x < 0.14 and r.random() < 0.5:
                    parts.append(f'<span style="color:{text_color(rev)};text-decoration:line-through;'
                                 f'text-decoration-color:{code(rev, 1)}">{html.escape(t)}</span>')
                elif x < 0.19:
                    parts.append(f'<span class="chg" data-i="{n_chg}">{html.escape(t)}</span>'); n_chg += 1   # deletion point
                else:
                    parts.append(html.escape(t))
            paras.append("<p style='text-align:justify'>" + " ".join(parts) + "</p>")
        style = r.choice(["solid", "solid", "dashed", "dotted"])
        js = f"""
        () => {{
          const chg = Array.from(document.querySelectorAll('.chg'));
          const col = document.querySelector('#col').getBoundingClientRect();
          const bx = col.right + {r.randint(8, 30)};
          let lastY = -100;
          chg.forEach((el, k) => {{
            const rr = el.getClientRects(); if (!rr.length) return;
            const q = rr[rr.length - 1];
            let by = Math.max(q.top - 4, lastY + 18); lastY = by;
            const b = document.createElement('div');
            b.style.cssText = 'position:absolute;left:' + bx + 'px;top:' + by + 'px;width:{r.randint(110, 170)}px;font-size:7pt;' +
              'border:1px solid {conn};border-radius:{r.choice([0, 2, 4])}px;padding:1px 3px;background:white';
            b.textContent = ['Deleted: ', 'Formatted: Indent', 'Commented: ', 'Eliminado: '][k % 4] + (el.textContent || '').slice(0, 14);
            document.body.appendChild(b);
            const y = q.bottom + {r.choice([-1.5, -1, 0, 0.5, 1])};
            const h = document.createElement('div');
            const x0 = {r.choice(['q.left', 'q.right'])};
            h.style.cssText = 'position:absolute;left:' + x0 + 'px;top:' + y + 'px;width:' + (bx - x0) + 'px;border-top:1px {style} {conn}';
            document.body.appendChild(h);
          }});
        }}"""
        css = (f"font-family:'{self.font}';font-size:{r.choice([9, 10, 10.5, 11, 12])}pt;line-height:{r.choice([1.15, 1.3, 1.5])};"
               f"color:{text_color(self.ink)};margin:{r.randint(15, 35)}px")
        body = f'<div id="col" style="width:{r.randint(62, 74)}%">{"".join(paras)}</div>'
        return f'<html><head><meta charset="utf-8"></head><body style="{css}">{body}</body></html>', js

    def legal_html(self):
        """Legislation / contract-amendment style: often monospace and double spaced, whole sections underlined
        (new text) or bracketed and struck (deleted text), sometimes with printed line numbers. Underlines are drawn
        per line by JS as separate rules, a little wider than the text (as many legislative PDFs draw them), so a
        full-width rule under a full line is both a common underline and a lookalike of the separator rules and
        heading rules on the same pages (negative)."""
        r = self.r
        font = r.choice(["Liberation Mono", "Courier 10 Pitch", "Nimbus Mono PS", "Noto Sans Mono", "Liberation Serif",
                         "Nimbus Roman", "Liberation Sans"])
        ink = self.ink
        uc = code(ink if r.random() < 0.85 else r.choice(COLORS), 2)
        rule0 = code(r.choice(COLORS[:4]), 0)
        paras, n = [], 0
        for k in range(r.randint(3, 8)):
            x = r.random()
            if x < 0.15:
                paras.append(f'<div style="text-align:center;font-weight:bold;margin:8px 0">{html.escape(self.words(2, 6).upper())}</div>')
                if r.random() < 0.5:                     # separator / heading rule: negative
                    paras.append(f'<div style="border-top:{r.choice([1, 1, 2])}px solid {rule0};margin:{r.randint(0, 6)}px 0"></div>')
                continue
            parts = []
            whole = r.random() < 0.45
            for _ in range(r.randint(10, 45)):
                t = html.escape(self.words(1, r.choice([1, 2, 3, 6])))
                y = r.random()
                if whole:
                    parts.append(t)
                elif y < 0.12:
                    parts.append(f'<span class="ul" data-i="{n}">{t}</span>'); n += 1
                elif y < 0.18:
                    sc = code(ink if r.random() < 0.8 else r.choice(COLORS), 1)
                    parts.append(f'[<span style="text-decoration:line-through;text-decoration-color:{sc}">{t}</span>]')
                else:
                    parts.append(t)
            body = " ".join(parts)
            if whole:
                body = f'<span class="ul" data-i="{n}">{body}</span>'; n += 1
            ind = r.choice([0, 0, 24, 48])
            paras.append(f'<p style="text-indent:{ind}px;text-align:{r.choice(["justify", "justify", "left"])};margin:0 0 '
                         f'{r.choice([0, 0, 6, 12])}px 0">{"SECTION " + str(k + 1) + ". " if r.random() < 0.3 else ""}{body}</p>')
        lnum = r.random() < 0.6
        js = f"""
        () => {{
          const pad = () => {r.choice([0, 0.5, 1, 2, 3])} + Math.random() * {r.choice([0, 1, 2])};
          document.querySelectorAll('.ul').forEach(el => {{
            Array.from(el.getClientRects()).forEach(q => {{
              if (q.width < 2) return;
              const h = document.createElement('div');
              const x0 = q.left - pad(), x1 = q.right + pad();
              h.style.cssText = 'position:absolute;left:' + x0 + 'px;top:' + (q.bottom + {r.choice([-1, 0, 0.5, 1, 1.5])}) +
                'px;width:' + (x1 - x0) + 'px;border-top:{r.choice([1, 1, 1, 1.5])}px solid {uc}';
              document.body.appendChild(h);
            }});
          }});
          if ({str(lnum).lower()}) {{
            const col = document.querySelector('#col').getBoundingClientRect();
            const lh = parseFloat(getComputedStyle(document.querySelector('#col')).lineHeight) || 24;
            for (let y = col.top, i = 1; y < col.bottom - 4 && i < 60; y += lh, i++) {{
              const d = document.createElement('div');
              d.textContent = i;
              d.style.cssText = 'position:absolute;left:' + (col.left - 34) + 'px;top:' + y + 'px;width:22px;text-align:right;font-size:inherit';
              document.body.appendChild(d);
            }}
          }}
        }}"""
        css = (f"font-family:'{font}';font-size:{r.choice([10, 11, 12])}pt;line-height:{r.choice([1.5, 2.0, 2.0, 2.2])};"
               f"color:{text_color(ink)};margin:{r.randint(20, 40)}px {r.randint(20, 50)}px")
        body = f'<div id="col" style="margin-left:{r.randint(40, 70)}px">{"".join(paras)}</div>'
        return f'<html><head><meta charset="utf-8"></head><body style="{css}">{body}</body></html>', js

    def html(self):
        r = self.r
        blocks = []
        if r.random() < 0.3:   # running header with a rule: negative
            blocks.append(f'<div style="font-size:9pt;border-bottom:1px solid {code(r.choice(COLORS[:4]), 0)};margin-bottom:10px">{html.escape(self.words(2, 8))}</div>')
        n_acc = r.randint(1, 3) if self.accounts else 0
        for _ in range(r.randint(3, 10)):
            if n_acc and r.random() < 0.5:
                blocks.append(self.accounts_table()); n_acc -= 1
                continue
            x = r.random()
            if x < 0.50:
                blocks.append(self.paragraph())
            elif x < 0.68:
                blocks.append(self.heading())
            elif x < 0.84:
                blocks.append(self.table())
            elif x < 0.93:
                blocks.append(self.form())
            else:
                blocks.append(self.hr())
        cols = 2 if r.random() < 0.2 else 1
        css = (f"font-family:'{self.font}';font-size:{r.choice([8, 9, 10, 10.5, 11, 12, 13, 14])}pt;"
               f"line-height:{r.choice([1.0, 1.15, 1.3, 1.5])};letter-spacing:{r.choice(['0', '0', '0.2px', '-0.2px'])};"
               f"column-count:{cols};margin:{r.randint(10, 40)}px;color:{text_color(r.choice(COLORS[:4]))}")
        direction = ' dir="rtl"' if self.script in ("Noto Sans Arabic", "Noto Sans Hebrew") else ""
        return f'<html><head><meta charset="utf-8"></head><body{direction} style="{css}">{"".join(blocks)}</body></html>'


TRACK_SHARE = float(os.environ.get("TRACK_SHARE", "0.25"))   # share of documents in tracked-changes layout
ACCOUNTS = os.environ.get("ACCOUNTS", "0") == "1"            # extra set: add 1-3 financial-statement tables per page
DOUBLE = os.environ.get("DOUBLE", "0") == "1"                # extra set: some spans both underlined and struck
LEGAL = os.environ.get("LEGAL", "0") == "1"                  # extra set: legislation-style pages (Latin script)


PAPER_PX = {"A4": (794, 1123), "Letter": (816, 1056)}   # CSS pixels at 96 dpi


def render(args):
    out, seeds = args
    from playwright.sync_api import sync_playwright
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", os.path.expanduser("~/.cache/ms-playwright"))
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        for s in seeds:
            d = Doc(random.Random(s))
            fmt = random.Random(s).choice(["A4", "Letter"])
            js = None
            if LEGAL and d.script is None:
                content, js = d.legal_html()
            elif TRACK_SHARE and random.Random(s * 7 + 3).random() < TRACK_SHARE and d.script is None:
                content, js = d.track_html()
            else:
                content = d.html()
            if js:
                # lines drawn by JS must be placed in the print layout: lay the page out at paper width with print
                # media and print without margins, so screen and paper positions agree
                pg.set_viewport_size({"width": PAPER_PX[fmt][0], "height": PAPER_PX[fmt][1]})
                pg.emulate_media(media="print")
                pg.set_content(content)
                pg.evaluate(js)
                pg.pdf(path=os.path.join(out, f"c{s:06d}.pdf"), format=fmt, print_background=True, page_ranges="1",
                       margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
                pg.emulate_media(media="screen")
                pg.set_viewport_size({"width": 1280, "height": 720})
            else:
                pg.set_content(content)
                pg.pdf(path=os.path.join(out, f"c{s:06d}.pdf"), format=fmt, print_background=True, page_ranges="1")
        b.close()
    return len(seeds)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("n", type=int)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--procs", type=int, default=4)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    seeds = list(range(a.seed, a.seed + a.n))
    chunks = [(a.out, seeds[i::a.procs]) for i in range(a.procs)]
    with Pool(a.procs) as pool:
        print("rendered", sum(pool.map(render, chunks)))


if __name__ == "__main__":
    main()
