"""Check the data and pages before anything is published.

Run from the repo root:  python scripts/check.py [--report check-report.md] [--base REF] [--strict]

Exit codes: 0 all clear, 1 errors, 2 (only with --strict) no errors but big moves to review.

Hard errors (exit code 1):
- a page asks for a data file that doesn't exist, or a column that isn't in it
- a number in a sentence points at a row that doesn't exist or is empty
- a 12-country file is missing a country
- a value that should be a number isn't one

Warnings (listed in the report, don't fail):
- values that moved a lot since the last commit (compared with --base, default HEAD)
"""
import csv
import io
import os
import re
import subprocess
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site')
DATA = os.path.join(SITE, 'data')
TWELVE = {'United States', 'China', 'Germany', 'Japan', 'India', 'Mexico', 'Brazil', 'United Kingdom',
          'South Korea', 'Vietnam', 'Saudi Arabia', 'Nigeria'}
TWELVE_FILES = ['vitals.csv', 'personalities.csv', 'trade.csv', 'tariff_2026.csv']
TEXT_COLS = {'country', 'type', 'why', 'summary', 'watch', 'date', 'month', 'month_long', 'partner', 'product',
             'hs_code', 'note', 'in_proposal', 'proposed_rate', 'state', 'sector', 'occupation', 'collar',
             'event', 'detail', 'n', 'moment', 'employer', 'place', 'category', 'known_for', 'risk', 'measure',
             'unit', 'source', 'era', 'name', 'blue_collar_share', 'inflation_year', 'order'}
KEY_COLS = ('country', 'year', 'month', 'partner', 'rank', 'product', 'state', 'occupation', 'sector',
            'collar', 'employer', 'place', 'category', 'type', 'date', 'era', 'risk', 'card')
# A move bigger than this (relative) since the last commit is flagged for a person to look at.
BIG_MOVE = 0.25

errors, warnings = [], []


def load(path_or_text, text=False):
    f = io.StringIO(path_or_text) if text else open(path_or_text, newline='')
    rows = list(csv.DictReader(f))
    return rows


class Marks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.marks = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get('data-draw') in ('cell', 'qcell') and a.get('data-source'):
            self.marks.append(a)


def isnum(v):
    try:
        float(v)
        return True
    except (TypeError, ValueError):
        return False


def check_files():
    for name in sorted(os.listdir(DATA)):
        if not name.endswith('.csv'):
            continue
        rows = load(os.path.join(DATA, name))
        if not rows:
            errors.append('`%s` has no rows.' % name)
            continue
        numeric = set()
        for k in rows[0]:
            vals = [r[k] for r in rows if k is not None and r.get(k) not in ('', None)]
            ok = sum(1 for v in vals if isnum(v))
            if k not in TEXT_COLS and vals and ok >= 0.8 * len(vals):
                numeric.add(k)  # a number column: every filled cell must be a number
        for i, r in enumerate(rows):
            for k, v in r.items():
                if k is None:
                    errors.append('`%s` row %d has more cells than columns.' % (name, i + 2))
                    continue
                if k in numeric and v not in ('', None) and not isnum(v):
                    errors.append('`%s` row %d: `%s` should be a number but is "%s".' % (name, i + 2, k, v))
        if name in TWELVE_FILES:
            missing = TWELVE - {r['country'] for r in rows}
            if missing:
                errors.append('`%s` is missing %s.' % (name, ', '.join(sorted(missing))))


def page_sources(html):
    m = re.search(r'window\.DASH_SOURCES=\{(.*?)\};', html)
    return dict(re.findall(r"'([^']+)':'data/([^']+)'", m.group(1))) if m else {}


def check_pages():
    for page in sorted(os.listdir(SITE)):
        if not page.endswith('.html'):
            continue
        html = open(os.path.join(SITE, page)).read()
        src = page_sources(html)
        tables = {}
        for sid, f in src.items():
            p = os.path.join(DATA, f)
            if not os.path.exists(p):
                errors.append('`%s` loads `%s`, which is missing.' % (page, f))
                continue
            tables[sid] = load(p)
        parser = Marks()
        parser.feed(html)
        for a in parser.marks:
            sid, field = a['data-source'], a.get('data-field')
            if sid not in tables:
                continue  # a calculated value; checked when the page runs
            rows = tables[sid]
            if field and rows and field not in rows[0]:
                errors.append('`%s`: `%s` has no column `%s`.' % (page, src[sid], field))
                continue
            if 'data-row' in a:
                i = int(a['data-row'])
                row = rows[i] if i < len(rows) else None
                where = 'row %d' % i
            else:
                k, v = a.get('data-where', '=').split('=', 1)
                row = next((r for r in rows if r.get(k) == v), None)
                where = a.get('data-where')
            if row is None:
                errors.append('`%s`: a number points at `%s` %s, which no longer exists.' % (page, src[sid], where))
            elif field and row.get(field) in ('', None):
                errors.append('`%s`: `%s` %s has no `%s` value.' % (page, src[sid], where, field))


def check_moves(base):
    for name in sorted(os.listdir(DATA)):
        if not name.endswith('.csv'):
            continue
        try:
            old_text = subprocess.run(['git', 'show', '%s:site/data/%s' % (base, name)], cwd=ROOT,
                                      capture_output=True, text=True, check=True).stdout
        except subprocess.CalledProcessError:
            continue  # new file
        old, new = load(old_text, text=True), load(os.path.join(DATA, name))
        if not old or not new:
            continue
        keys = [k for k in new[0] if k in KEY_COLS][:2] or None

        def key(r, i):
            return tuple(r.get(k) for k in keys) if keys else i

        before = {key(r, i): r for i, r in enumerate(old)}
        for i, r in enumerate(new):
            o = before.get(key(r, i))
            if not o:
                continue
            for k, v in r.items():
                if k in TEXT_COLS or (keys and k in keys) or v in ('', None) or o.get(k) in ('', None):
                    continue
                try:
                    a, b = float(o[k]), float(v)
                except (TypeError, ValueError):
                    continue
                if a != b and abs(b - a) > BIG_MOVE * max(abs(a), 1):
                    label = ' '.join(str(x) for x in key(r, i)) if keys else 'row %d' % (i + 2)
                    warnings.append('`%s` %s `%s`: %s → %s' % (name, label, k, o[k], v))


def main():
    args = sys.argv[1:]
    report = args[args.index('--report') + 1] if '--report' in args else None
    base = args[args.index('--base') + 1] if '--base' in args else 'HEAD'
    check_files()
    check_pages()
    check_moves(base)
    out = ['## Checks', '']
    out.append('**Errors:** none' if not errors else '**Errors (fix before merging)**\n\n' + '\n'.join('- ' + e for e in errors))
    out.append('')
    out.append('**Big moves:** none' if not warnings else
               '**Big moves since the last version** (more than %d%%; check they are real)\n\n' % (BIG_MOVE * 100)
               + '\n'.join('- ' + w for w in warnings[:60]) + ('\n- …and %d more' % (len(warnings) - 60) if len(warnings) > 60 else ''))
    text = '\n'.join(out) + '\n'
    print(text)
    if report:
        with open(report, 'w') as f:
            f.write(text)
    if errors:
        return 1
    return 2 if ('--strict' in args and warnings) else 0


if __name__ == '__main__':
    sys.exit(main())
