# World Economies

A living report on how 12 of the world's biggest economies make a living, who they depend on, and what could knock them over. It reads each economy the way an analyst reads a company: the workforce, the income statement (GDP mix), the customer list (trade), the vital signs, and the history.

**Live site:** https://bdavey619.github.io/world-economies/

| Page | File | Answers |
|---|---|---|
| Start here | `site/index.html` | The five types of economy, who's exposed to which shock, this month's question, what changed |
| Inside | `site/inside.html` | What drives each economy, and how healthy is it? |
| Trade | `site/trade.html` | Who does each economy depend on? |
| Deep dive: US | `site/us.html` | How American work has changed |
| Deep dive: China | `site/china.html` | Farms to factories, the building boom, and what could knock it over |
| Play | `site/play.html` | Event cards and a civ screen for each country |

The 12 economies: United States, China, Germany, Japan, India, Mexico, Brazil, United Kingdom, South Korea, Vietnam, Saudi Arabia, Nigeria.

## How it's built

```
site/
  *.html          the six pages (plain HTML; no build step)
  assets/dash.js  a small runtime: loads each page's CSVs and runs its charts
  assets/lens.js  the five economy types and their colors, shared by every chart
  assets/site.css colors, type and dark mode
  js/             each page's chart code (d3)
  data/           every number on the site, one CSV per dataset
scripts/
  refresh.py      pulls new figures from the World Bank, IMF and BLS APIs
  check.py        checks the data and every number on the pages
  render_check.py opens every page in a headless browser and checks it draws
.github/workflows/
  pages.yml       publishes site/ to GitHub Pages on every push to main
  refresh.yml     monthly refresh that opens a pull request
  check.yml       runs both checks on every pull request; merges and publishes
                  editorial pull requests labeled automerge once they pass
```

Each page lists its data at the top (`window.DASH_SOURCES`), and every number in a sentence is tied to a cell in a CSV, so text can't drift from the data.

## Keeping it current

On the 12th of each month, the **Monthly data refresh** workflow:

1. Fetches the latest figures (`scripts/refresh.py`). It updates values in place and adds new years to time series, but never changes a file's columns, so a refresh can't break a page.
2. Runs `scripts/check.py`, which fails on missing countries, broken numbers in the text, or values that aren't numbers, and flags every value that moved more than 25%.
3. Opens every page in a headless browser to make sure it still draws (`scripts/render_check.py`).
4. If everything passes and nothing moved more than 25%, commits the new data to `main` and publishes it. Otherwise it opens a pull request explaining what needs a look.

You can also run it any time from the Actions tab (**Monthly data refresh → Run workflow**).

| Source | What | How often it really changes |
|---|---|---|
| BLS | US jobs, unemployment, pay | Monthly |
| World Bank | Growth, inflation, GDP, GDP mix, jobs by sector, population, China series | A few times a year |
| IMF World Economic Outlook | Government debt, current account, GDP per person | April and October |
| WITS (World Bank) | Trade partners and top exports | Yearly; updated by hand |

Each month a Claude scheduled task also drafts the front page's monthly question and features a matching Play card, following `CLAUDE.md`. When it is confident, it labels its pull request `automerge`, and the repo merges and publishes it once all checks pass; otherwise the pull request waits for review. Updated by hand for now: trade (WITS) and the US industry, occupation, state and employer tables. The refresh summary says when a new year is available for a column the pages show by name (for example, `gdp_2025`).

Optional: add a free [BLS API key](https://data.bls.gov/registrationEngine/) as a repository secret named `BLS_API_KEY` for higher rate limits.

## Run it locally

```
python -m http.server -d site 8000      # then open http://localhost:8000
python scripts/check.py                  # check data and pages
python scripts/refresh.py                # fetch new data (needs internet)
```

## Notes

The five economy types, the event-card cutoffs and the game labels are judgment calls, not official classifications; each page says so. Data comes from the World Bank, IMF, BLS, OECD and WITS, and each chart names its source and year.

Built with Claude.
