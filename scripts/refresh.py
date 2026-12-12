"""Refresh the report's data from public APIs.

Run from the repo root:  python scripts/refresh.py
Writes updated CSVs in site/data/ and a summary to refresh-summary.md.

Rules, so a refresh can never break a page:
- Columns and file layouts never change.
- Existing rows are updated in place when the source has a value.
- Time series (China charts, growth, inflation) also gain new years.
- Anything that needs a person (new year for a fixed-year column, a new
  country, a source that failed) goes in the summary instead.
"""
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'site', 'data')

COUNTRIES = {
    'United States': 'USA', 'China': 'CHN', 'Germany': 'DEU', 'Japan': 'JPN',
    'India': 'IND', 'Mexico': 'MEX', 'Brazil': 'BRA', 'United Kingdom': 'GBR',
    'South Korea': 'KOR', 'Vietnam': 'VNM', 'Saudi Arabia': 'SAU', 'Nigeria': 'NGA',
}
ISO_TO_NAME = {v: k for k, v in COUNTRIES.items()}
ISO_TO_NAME['WLD'] = 'World'

log = []        # lines for the summary
changes = {}    # file -> number of values changed
problems = []   # things a person should look at


# ---------------------------------------------------------------- helpers

def get_json(url, data=None, tries=3):
    body = json.dumps(data).encode() if data is not None else None
    headers = {'User-Agent': 'Mozilla/5.0 (compatible; world-economies-refresh; +https://github.com/bdavey619/world-economies)',
               'Accept': 'application/json'}
    if body:
        headers['Content-Type'] = 'application/json'
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=body, headers=headers)
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode())
        except Exception as e:  # retry on network errors and rate limits
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


def read_csv(name):
    with open(os.path.join(DATA, name), newline='') as f:
        rows = list(csv.DictReader(f))
        return rows, (rows[0].keys() if rows else [])


def write_csv(name, rows, fields):
    with open(os.path.join(DATA, name), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(fields), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def fmt(v, dec):
    if v is None:
        return ''
    return ('%.' + str(dec) + 'f') % v if dec > 0 else str(int(round(v)))


def same(old, new):
    try:
        return abs(float(old) - float(new)) < 1e-9
    except (TypeError, ValueError):
        return (old or '') == (new or '')


def setcell(name, row, col, new):
    """Set a cell if the new value differs; count the change."""
    if new == '' or same(row.get(col), new):
        return
    row[col] = new
    changes[name] = changes.get(name, 0) + 1


# ---------------------------------------------------------------- World Bank

def wb(indicator, isos, start, end):
    """{(iso3, year): value} from the World Bank API."""
    url = ('https://api.worldbank.org/v2/country/%s/indicator/%s?format=json&per_page=20000&date=%d:%d'
           % (';'.join(isos), indicator, start, end))
    js = get_json(url)
    out = {}
    if not isinstance(js, list) or len(js) < 2 or js[1] is None:
        return out
    for r in js[1]:
        if r.get('value') is not None:
            out[(r['countryiso3code'], int(r['date']))] = float(r['value'])
    return out


def refresh_panel(name, indicator, valcol, dec, start, append=False, isos=None):
    """Country-year files: growth.csv, inflation.csv, gdp_size.csv."""
    rows, fields = read_csv(name)
    isos = isos or list(COUNTRIES.values())
    end = dt.date.today().year
    vals = wb(indicator, isos, start, end)
    scale = 1e9 if valcol == 'gdp_b' else 1
    have = set()
    for r in rows:
        iso = COUNTRIES.get(r['country'], 'WLD' if r['country'] == 'World' else None)
        y = int(r['year'])
        have.add((r['country'], y))
        if (iso, y) in vals:
            setcell(name, r, valcol, fmt(vals[(iso, y)] / scale, dec))
    newest = {}
    for (iso, y), v in vals.items():
        c = ISO_TO_NAME.get(iso)
        if c and (c, y) not in have and y > max(int(r['year']) for r in rows if r['country'] == c):
            newest.setdefault(y, []).append(c)
            if append:
                rows.append({'country': c, 'year': str(y), valcol: fmt(v / scale, dec)})
                changes[name] = changes.get(name, 0) + 1
    if newest:
        for y, cs in sorted(newest.items()):
            verb = 'Added' if append else 'Available but not added'
            log.append('- %s: %s %d for %s (%s).' % (name, verb, y, '1 country' if len(cs) == 1 else '%d countries' % len(cs), ', '.join(sorted(cs))))
    if append and newest:
        order = []
        for r in rows:  # keep the file's country order; put each country's years in order
            if r['country'] not in order:
                order.append(r['country'])
        rows.sort(key=lambda r: (order.index(r['country']), int(r['year'])))
    write_csv(name, rows, fields)


def refresh_gdp_mix():
    name = 'gdp_mix.csv'
    rows, fields = read_csv(name)
    cols = {'consumers_pct': 'NE.CON.PRVT.ZS', 'investment_pct': 'NE.GDI.TOTL.ZS', 'government_pct': 'NE.CON.GOVT.ZS'}
    for col, ind in cols.items():
        vals = wb(ind, list(COUNTRIES.values()), 2000, dt.date.today().year)
        for r in rows:
            k = (COUNTRIES[r['country']], int(r['year']))
            if k in vals:
                setcell(name, r, col, fmt(vals[k], 1))
    write_csv(name, rows, fields)


def refresh_world_sectors():
    name = 'world_sectors.csv'
    rows, fields = read_csv(name)
    iso = {'United States': 'USA', 'United Kingdom': 'GBR', 'Canada': 'CAN', 'France': 'FRA', 'Japan': 'JPN',
           'Germany': 'DEU', 'South Korea': 'KOR', 'Brazil': 'BRA', 'Mexico': 'MEX', 'Indonesia': 'IDN',
           'Nigeria': 'NGA', 'China': 'CHN', 'Vietnam': 'VNM', 'India': 'IND', 'World': 'WLD'}
    cols = {'agriculture_pct': 'SL.AGR.EMPL.ZS', 'industry_pct': 'SL.IND.EMPL.ZS', 'services_pct': 'SL.SRV.EMPL.ZS'}
    year = 2025  # the page says 2025; a newer year is noted for a person to switch over
    for col, ind in cols.items():
        vals = wb(ind, list(iso.values()), year, year + 1)
        if any(k[1] == year + 1 for k in vals):
            log.append('- world_sectors.csv: %d estimates are out; the page still shows %d.' % (year + 1, year))
        for r in rows:
            k = (iso.get(r['country']), year)
            if k in vals and r.get(col) not in (None, ''):
                setcell(name, r, col, fmt(vals[k], 2))
    write_csv(name, rows, fields)


def refresh_vitals_wb():
    name = 'vitals.csv'
    rows, fields = read_csv(name)
    isos = list(COUNTRIES.values())
    g = wb('NY.GDP.MKTP.KD.ZG', isos, 2025, 2025)
    u = wb('SL.UEM.TOTL.ZS', isos, 2024, 2024)
    old = wb('SP.POP.65UP.TO.ZS', isos, 2000, 2000)
    new = wb('SP.POP.65UP.TO.ZS', isos, 2024, 2024)
    inf = wb('FP.CPI.TOTL.ZG', isos, 2024, 2025)
    for r in rows:
        iso = COUNTRIES[r['country']]
        if (iso, 2025) in g:
            setcell(name, r, 'gdp_growth_2025', fmt(g[(iso, 2025)], 1))
        if (iso, 2024) in u:
            setcell(name, r, 'unemployment_2024', fmt(u[(iso, 2024)], 1))
        if (iso, 2000) in old:
            setcell(name, r, 'pop_65plus_2000', fmt(old[(iso, 2000)], 1))
        if (iso, 2024) in new:
            setcell(name, r, 'pop_65plus_2024', fmt(new[(iso, 2024)], 1))
        # Inflation: move a country from 2024 to 2025 once its 2025 figure exists.
        if (iso, 2025) in inf:
            if r['inflation_year'] != '2025':
                log.append('- vitals.csv: %s inflation now uses 2025.' % r['country'])
                r['inflation_year'] = '2025'
            setcell(name, r, 'inflation_pct', fmt(inf[(iso, 2025)], 1))
        elif (iso, 2024) in inf and r['inflation_year'] == '2024':
            setcell(name, r, 'inflation_pct', fmt(inf[(iso, 2024)], 1))
    write_csv(name, rows, fields)


def refresh_china():
    isos = ['CHN']
    end = dt.date.today().year

    def series(ind, start):
        return {y: v for (_, y), v in wb(ind, isos, start, end).items()}

    def update(name, cols, start, need=None):
        rows, fields = read_csv(name)
        by = {int(r['year']): r for r in rows}
        got = {col: f() for col, f in cols.items()}
        years = sorted(set().union(*[set(v.keys()) for v in got.values()]))
        for y in years:
            if y < start:
                continue
            r = by.get(y)
            if r is None:
                if not all(y in got[c] for c in (need or got)):
                    continue  # add a year only once every needed column has it
                r = {f: '' for f in fields}
                r['year'] = str(y)
                rows.append(r)
                by[y] = r
                log.append('- %s: added %d.' % (name, y))
            for col, vals in got.items():
                if y in vals:
                    setcell(name, r, col, vals[y])
        rows.sort(key=lambda r: int(r['year']))
        write_csv(name, rows, fields)

    agri = series('SL.AGR.EMPL.ZS', 1991)
    ind = series('SL.IND.EMPL.ZS', 1991)
    update('china_jobs_mix.csv', {
        'farming_pct': lambda: {y: fmt(v, 1) for y, v in agri.items()},
        'industry_pct': lambda: {y: fmt(v, 1) for y, v in ind.items()},
        'services_pct': lambda: {y: fmt(100 - agri[y] - ind[y], 1) for y in agri if y in ind},
    }, 1991)
    urb = series('SP.URB.TOTL.IN.ZS', 1960)
    update('china_cities.csv', {'urban_pct': lambda: {y: fmt(v, 1) for y, v in urb.items()}}, 1960)
    gr = series('NY.GDP.MKTP.KD.ZG', 1961)
    update('china_growth_history.csv', {'growth_pct': lambda: {y: fmt(v, 1) for y, v in gr.items()}}, 1961)
    wa = series('SP.POP.1564.TO', 1960)
    fe = series('SP.DYN.TFRT.IN', 1960)
    update('china_people.csv', {
        'working_age_m': lambda: {y: fmt(v / 1e6, 1) for y, v in wa.items()},
        'births_per_woman': lambda: {y: ('%.3f' % v) for y, v in fe.items()},
    }, 1960)
    hh = series('NE.CON.PRVT.ZS', 1980)
    inv = series('NE.GDI.TOTL.ZS', 1980)
    update('china_spending.csv', {
        'households_pct': lambda: {y: fmt(v, 1) for y, v in hh.items()},
        'investment_pct': lambda: {y: fmt(v, 1) for y, v in inv.items()},
    }, 1980)
    pc = wb('NY.GDP.PCAP.CD', ['CHN', 'USA'], 1980, end)
    cn = {y: v for (i, y), v in pc.items() if i == 'CHN'}
    us = {y: v for (i, y), v in pc.items() if i == 'USA'}
    update('china_catch_up.csv', {
        'china_usd': lambda: {y: fmt(v, 0) for y, v in cn.items() if y in us},
        'us_usd': lambda: {y: fmt(us[y], 0) for y in cn if y in us},
        'china_pct_of_us': lambda: {y: fmt(100 * cn[y] / us[y], 1) for y in cn if y in us},
    }, 1980)
    mf = wb('NV.IND.MANF.CD', ['CHN', 'USA', 'WLD'], 2004, end)
    world = {y: v for (i, y), v in mf.items() if i == 'WLD'}
    update('china_factory_share.csv', {
        'china_pct': lambda: {y: fmt(100 * v / world[y], 1) for (i, y), v in mf.items() if i == 'CHN' and y in world},
        'us_pct': lambda: {y: fmt(100 * v / world[y], 1) for (i, y), v in mf.items() if i == 'USA' and y in world},
    }, 2004, need=['china_pct'])  # US figures stop in 2021


# ---------------------------------------------------------------- IMF

def imf(indicator):
    js = get_json('https://www.imf.org/external/datamapper/api/v1/%s/%s'
                  % (indicator, '/'.join(COUNTRIES.values())))
    return js.get('values', {}).get(indicator, {})


def refresh_vitals_imf():
    name = 'vitals.csv'
    rows, fields = read_csv(name)
    plan = [('GGXWDG_NGDP', '2025', 'gov_debt_pct_gdp_2025', 1),
            ('BCA_NGDPD', '2025', 'current_account_pct_gdp_2025', 1),
            ('NGDPDPC', '2026', 'gdp_per_capita_usd_2026', 0)]
    for ind, year, col, dec in plan:
        vals = imf(ind)
        for r in rows:
            v = vals.get(COUNTRIES[r['country']], {}).get(year)
            if v is not None:
                setcell(name, r, col, fmt(float(v), dec))
    write_csv(name, rows, fields)


# ---------------------------------------------------------------- BLS

MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
LONG = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September',
        'October', 'November', 'December']


def bls(series, start, end):
    payload = {'seriesid': series, 'startyear': str(start), 'endyear': str(end)}
    key = os.environ.get('BLS_API_KEY')
    if key:
        payload['registrationkey'] = key
    js = get_json('https://api.bls.gov/publicAPI/v2/timeseries/data/', payload)
    if js.get('status') != 'REQUEST_SUCCEEDED':
        raise RuntimeError('BLS: %s' % js.get('message'))
    out = {}
    for s in js['Results']['series']:
        d = {}
        for p in s['data']:
            if not p['period'].startswith('M') or p['period'] == 'M13' or p['value'] in ('-', ''):
                continue
            d[(int(p['year']), int(p['period'][1:]))] = float(p['value'])
        out[s['seriesID']] = d
    return out


def refresh_bls():
    y = dt.date.today().year
    s = bls(['CES0000000001', 'LNS14000000', 'CES0500000003'], y - 2, y)
    jobs, unemp, pay = s['CES0000000001'], s['LNS14000000'], s['CES0500000003']
    months = sorted(jobs)
    latest = months[-1]

    def prev(k, n=1):
        yy, mm = k
        mm -= n
        while mm <= 0:
            mm += 12
            yy -= 1
        return (yy, mm)

    # monthly.csv: the last 14 monthly changes, in thousands
    rows = []
    for k in months[-14:]:
        p = prev(k)
        if p in jobs:
            rows.append({'month': '%s %d' % (MONTHS[k[1] - 1], k[0]), 'change_k': str(int(round(jobs[k] - jobs[p])))})
        else:
            rows.append({'month': '%s %d' % (MONTHS[k[1] - 1], k[0]), 'change_k': ''})
            log.append('- monthly.csv: no payroll figure for the month before %s %d.' % (MONTHS[k[1] - 1], k[0]))
    old_rows, _ = read_csv('monthly.csv')
    if [(r['month'], r['change_k']) for r in old_rows] != [(r['month'], r['change_k']) for r in rows]:
        changes['monthly.csv'] = changes.get('monthly.csv', 0) + 1
    write_csv('monthly.csv', rows, ['month', 'change_k'])

    lk = latest
    ya = prev(lk, 12)
    new = {
        'month': '%s %d' % (MONTHS[lk[1] - 1], lk[0]),
        'month_long': '%s %d' % (LONG[lk[1] - 1], lk[0]),
        'unemployment_pct': fmt(unemp.get(lk), 1),
        'unemployment_year_ago_pct': fmt(unemp.get(ya), 1),
        'hourly_pay': fmt(pay.get(lk), 2),
        'pay_growth_pct': fmt(100 * (pay[lk] / pay[ya] - 1), 1) if lk in pay and ya in pay else '',
        'jobs_change_k': rows[-1]['change_k'],
    }
    old, fields = read_csv('latest.csv')
    if old and old[0].get('month') != new['month']:
        log.append('- latest.csv: US jobs data moved to %s. Check the US page headline "Hiring has slowed to a crawl" still fits.' % new['month_long'])
    if not old or any(not same(old[0].get(k), v) for k, v in new.items()):
        changes['latest.csv'] = changes.get('latest.csv', 0) + 1
    write_csv('latest.csv', [new], list(new.keys()))


# ---------------------------------------------------------------- main

STEPS = [
    ('World Bank growth', lambda: refresh_panel('growth.csv', 'NY.GDP.MKTP.KD.ZG', 'growth_pct', 1, 2015, append=True)),
    ('World Bank inflation', lambda: refresh_panel('inflation.csv', 'FP.CPI.TOTL.ZG', 'inflation_pct', 1, 2020, append=True)),
    ('World Bank GDP', lambda: refresh_panel('gdp_size.csv', 'NY.GDP.MKTP.CD', 'gdp_b', 0, 1990,
                                             isos=list(COUNTRIES.values()) + ['WLD'])),
    ('World Bank GDP mix', refresh_gdp_mix),
    ('World Bank jobs by sector', refresh_world_sectors),
    ('World Bank vital signs', refresh_vitals_wb),
    ('IMF vital signs', refresh_vitals_imf),
    ('World Bank China series', refresh_china),
    ('BLS US jobs', refresh_bls),
]


def main():
    for label, fn in STEPS:
        try:
            fn()
            print('ok  ', label)
        except Exception as e:
            problems.append('- %s failed: %s' % (label, e))
            print('FAIL', label, e)
    today = dt.date.today().isoformat()
    if changes:
        parts = []
        if 'latest.csv' in changes or 'monthly.csv' in changes:
            month = read_csv('latest.csv')[0][0].get('month_long')
            parts.append('US jobs data through %s' % month)
        if any(k.startswith('china_') for k in changes):
            parts.append('the China deep dive charts')
        NAMES = {'growth.csv': 'growth', 'inflation.csv': 'inflation', 'gdp_size.csv': 'GDP',
                 'gdp_mix.csv': 'GDP mix', 'world_sectors.csv': 'jobs by sector', 'vitals.csv': 'vital signs'}
        other = [NAMES.get(k, k.replace('.csv', '')) for k in NAMES if k in changes]
        if other:
            parts.append('figures for ' + (', '.join(other[:-1]) + ' and ' + other[-1] if len(other) > 1 else other[0]))
        rows, fields = read_csv('changelog.csv')
        rows.append({'date': today, 'summary': 'Automatic refresh: updated %s.' % (', '.join(parts[:-1]) + (' and ' if len(parts) > 1 else '') + parts[-1])})
        write_csv('changelog.csv', rows, fields)
    with open(os.path.join(ROOT, 'refresh-summary.md'), 'w') as f:
        f.write('## Data refresh, %s\n\n' % today)
        f.write('**Files changed:** %s\n\n' % (', '.join('`%s` (%d values)' % kv for kv in sorted(changes.items())) or 'none'))
        if log:
            f.write('**Notes**\n\n' + '\n'.join(log) + '\n\n')
        if problems:
            f.write('**Sources that failed** (their files were left as they were)\n\n' + '\n'.join(problems) + '\n\n')
    print('changed:', changes or 'nothing')
    return 0


if __name__ == '__main__':
    sys.exit(main())
