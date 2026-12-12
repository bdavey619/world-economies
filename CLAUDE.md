# World Economies: notes for Claude

A living report on 12 economies, published from `site/` to https://bdavey.co/world-economies/ by GitHub Pages. Read README.md for the layout. Brett owns it. Changes reach the site through pull requests; only labeled editorial pull requests that pass every check are merged automatically.

## Rules that always apply

- **Never push straight to `main`, and never merge a pull request yourself.** Work on a branch and open a pull request. The monthly editorial task may add the `automerge` label to its own pull request (see step 4 below); the repo then merges and publishes it once every check passes. Anything else waits for Brett.
- **Every number on a page comes from `site/data/`.** A number in a sentence is an element with `data-draw='cell'` (or `qcell` on the front page), `data-source`, `data-field` and `data-where` or `data-row`. Never type a figure into prose. If a number isn't in the data yet, add it to a CSV first, with its source and year in the caption.
- **Don't change the columns of an existing CSV**; the monthly refresh and the pages depend on them. New data goes in a new file, listed in that page's `window.DASH_SOURCES`.
- **Plain words for a general reader.** Short sentences, no jargon, sentence case. Say what a number means ("so any trade war reaches it"), not just what it is. Name the year of every figure in a caption.
- **Stay neutral.** Describe policies and their likely effects on each economy; don't argue for or against them.
- **Before opening a pull request**, run `python scripts/check.py` and `python scripts/render_check.py` (it needs Playwright; if the d3 CDN is blocked, install d3 with `npm install d3@7` and it will use the local copy). Both must pass.

The 12 economies and their types are in `site/assets/lens.js` and `site/data/personalities.csv`.

## Monthly editorial update

Run once a month, after the data refresh on the 12th. The goal: one timely question on the front page that this report's data can answer, and the matching event card featured on the Play page. One pull request, titled `Monthly question: <Month YYYY>`.

### 1. Pick the question

1. Search the news from the past 30 days for the biggest economic story that touches several of the 12 economies: tariffs and trade deals, oil and energy, China's economy, interest rates and debt, currencies, a recession scare, a big election result with economic effects.
2. Keep only stories you can confirm in at least two reputable sources (wire services, major newspapers, official statistics agencies, the IMF, World Bank or central banks).
3. Choose the one whose "who gets hurt?" answer the report's data can show. The best questions have a surprising answer (for example, China gets the headlines, but Vietnam and Mexico are far more exposed).
4. If the same story is still the biggest, keep the topic but update the facts and the date.

### 2. Update the front page (`site/index.html`, section `#question`)

- The badge: `This month's question · <Month YYYY>`.
- The `h2`: the question in under ten words.
- One paragraph: what happened (with the date), why it matters, and the answer, using `qcell` elements for every number.
- The chart: use the generic bar chart, which can read any dataset or calc on the page:

  ```html
  <div class='tw-chart dash-skeleton' id='question-chart' data-draw='q_bars'
       data-source='DATASET' data-value='FIELD' data-highlight='FIELD=VALUE'
       data-unit='% of GDP' data-dec='1' data-note='FIELD'
       data-aria='One sentence describing the chart for screen readers.'
       style='min-height:280px'></div>
  ```

  `data-highlight` colors matching rows red and the rest grey; update the legend above the chart to match (`data-qsw='c'` is red, `'m'` grey). If no existing dataset fits, add a small CSV (`country,value,...`) with sourced figures, add it to `DASH_SOURCES`, and say its source in the caption. You can also add a `dash.calc` in `site/js/start-news.js` that works one out from existing data, as `us_sales_gdp` does.
- The caption: what the figures are, their year and source, and any caveat.
- The "Also in the news" line: one or two sentences on the second-biggest story, or remove it.
- Leave the "Use it when the news hits" box alone unless it no longer fits.

### 3. Feature an event card (Play page)

- Edit `site/data/play_news.csv`: one row with `month`, `card` (the id of the card that matches the story) and `news` (one sentence, starting lowercase, that follows "In the news: ").
- The six cards and their ids are the `CARDS` list in `site/js/play-app.js`: `tariffs`, `china`, `oil`, `tradewar`, `rates`, `aging`.
- If the story needs a new card, add one only if its measure can be worked out from data already on the page: add it to `CARDS` (id, name, story, metric, unit, hi and med cutoffs) and add its rows in the `cards` calc, following the existing ones. Add its button to the deck in `site/play.html`, and add its cutoffs to the caption under the board. Keep it to seven cards at most.

### 4. Log it and open the pull request

- Add a row to `site/data/changelog.csv`: today's date and "New monthly question: <the question>".
- Run both checks.
- Open the pull request. In its description: the question and the answer in two sentences, why you chose this story over the runners-up, every source you used (with links), what files changed, and anything you weren't sure about.
- If you are confident in every fact and source, add the `automerge` label. The **Check pull request** workflow then merges and publishes it once the data and page checks pass. Watch that run and report whether it merged and published.
- Don't add the label, and say why in the pull request, if: a check fails and you can't fix it; a key fact is confirmed by only one source; the story is politically sensitive in a way that needs a human call; or you changed anything outside the question section, `play_news.csv`, a new question CSV, the `cards` list or the changelog.
