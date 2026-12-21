# Risk Monitor

One page that answers a single question every evening: **how unusual are market
conditions right now, and did anything change today?**

Everything we had scattered across separate tools — VIX term structure, VVIX,
MOVE, credit spreads, breadth, concentration, stock/bond correlation — is
gathered here and reduced to one number plus the reasons behind it.

---

## Setting it up (about ten minutes, once)

You do not need to read any of the code.

1. Make a new GitHub repository. Call it whatever you like. Set it to **public**
   — that is what makes the free web page work.
2. Upload these files, keeping the folder structure:

   ```
   risk_monitor.py
   backtest.py
   guide.py
   validate.py
   selftest.py
   plumbing.py
   thrusts.py
   lows.py
   inputs/manual.csv
   docs/index.html
   docs/data.json
   .github/workflows/risk_monitor.yml     <- rename risk_monitor_workflow.yml to this
   ```

3. In the repo, go to **Settings → Pages**. Under "Source" pick *Deploy from a
   branch*, choose branch `main` and folder `/docs`. Save.
4. Go to the **Actions** tab, click *Daily Risk Monitor*, then *Run workflow*.
   Give it two or three minutes.
5. Your page is live at `https://<your-username>.github.io/<repo-name>/`.
   Bookmark it on your phone.

From then on it updates itself every weekday at 00:30 German time, about half an
hour after the US close. You never touch it again.

The `data.json` that ships with this is **sample data** so the page is not blank
when you first open it. The page says so at the bottom until your first real run
replaces it.

---

## How to read the page

**The big number, 0 to 100.** Not a probability and not a forecast. It says how
unusual today is compared with the last three years. Every gauge is ranked
against its own history and then averaged, so a VIX of 22 and a credit spread of
340bp can be compared on the same footing.

- under 35 — calm
- 35 to 60 — elevated, worth a look, not a reaction
- 60 to 80 — several gauges stretched at once, this is when position size matters
- over 80 — broad simultaneous stress, the tail of the distribution

**The bars underneath.** Each gauge on the same 0–100 track, loudest at the top.
Far right means today is near the most extreme reading that gauge has produced
in three years. The value at the right of each row is the actual number; the
small grey figure below it is the ranking. The shape of the stack tells you
*what kind* of stress this is — all the volatility bars lit but credit quiet is a
very different situation from the reverse.

**Regime, in small type under the score.** Deliberately separate from the number.
The score measures stress level; regime measures trend health. They are different
questions and merging them hides information.

**Signals.** Yes/no conditions, not opinions. Green dot = historically a buying
condition, red = a warning. One firing alone is noise. Several at once, or a
signal that agrees with a high score, is the thing to notice.

---

## What is actually in it

Thirteen gauges across five families:

- **Volatility term structure** — VIX/VIX3M, VIX9D/VIX. Above 1.00 means near-term
  fear is priced above three-month fear, the classic risk-off trigger.
- **Volatility of volatility** — VIX, VVIX, VVIX/VIX, MOVE. Rises when people
  start paying up for tail protection and when the bond market gets nervous.
- **Credit** — high-yield spread level and its 20-day change. Credit is usually
  early to price real trouble.
- **Breadth** — advance/decline z-score, share of the index above its 20-day
  average, new highs minus new lows. Built directly from the 500 constituents,
  so no paid data feed is needed. Each stock only counts on the days it was
  actually in the index (public membership history), so companies that later
  dropped out still count in the past, and companies added later do not count
  before they joined. A **Breadth by sector** table splits today's count by
  GICS sector and industry group.
- **Structure** — cap-weight versus equal-weight over 63 days, and stock/bond
  correlation. The first tells you whether fewer names are carrying the index;
  the second tells you whether bonds are still cushioning equities.

If a data source fails, its weight is redistributed across the ones that
answered rather than quietly dragging the score toward zero. The page tells you
when that has happened.

---

## Funding plumbing (shown, not scored)

Six extra gauges in the **Liquidity** group answer one question: *is there
enough cash in the system, and can people get dollars?* They are in
`plumbing.py` and sit under a traffic-light box with a one-line verdict.

- **Bank cash cushion** — reserves plus reverse repo as a share of bank
  assets. Green from 11%, amber 10–11%, red below 10%.
- **Overnight funding cost vs the Fed's reserve rate** (SOFR minus IORB,
  5-day median). Above zero means cash is getting short.
- **Fed emergency repo use** (standing repo facility, 5-day average).
- **Fed dollar swap lines** to other central banks.
- **France minus Germany 10-year yield** — monthly OECD averages, so slow.
- **EUR/USD 3-month cross-currency basis** — no free feed exists, so you type
  it in: open `inputs/manual.csv` on GitHub, click the pencil, add one line
  (`2026-12-18,eurusd_basis_3m,-1.5,where you saw it`), commit. Weekly is plenty.

All six have **weight 0**: they appear on the page and get history panels, but
they never change the stress score, its history, topping risk or the track
record. A missing plumbing feed shows as a note, not as a broken score. The
thresholds are starting points, not fitted. Whether any of these should ever
vote is a question for their history panels, not for the reasoning.

---

## Price state and "what happened next"

**Price state**, in the box under the regime line, says where the index sits
against its own year: at highs, pausing near highs, *range-bound near highs*
(within 5% of the high but no new one for a month or more), pullback,
correction, or a 20%+ drawdown. Several gauge notes say "while the index makes
new highs" — when the box says range-bound near highs, read them as applying.

**Show history** under each gauge opens its full record since 2016: the
gauge's reading drawn above the index, a table of what the index did over the
next month and three months after readings in each range, and a list of every
past spell in today's range. Three rules keep it honest:

- every past reading uses only data available on that day, and the self-test
  checks this (weekly series are also held back a week, to match publication);
- neighbouring days count as one spell, and the spell count is shown as the
  real sample size;
- every figure sits next to the same figure for *all* days, because the index
  rises most of the time.

It is a display only. Nothing in it changes the score, and thresholds should
not be adjusted to make the tables look better — that is how a monitor gets
fitted to the past.

The per-day history lives in `docs/gauges.json` (about 0.7 MB), which the page
loads only when a history panel is opened.

---

## Breadth thrusts

Six published thrust rules, each computed from the S&P 500 members since 2016
(`thrusts.py`): Zweig, Whaley breadth, Whaley up-volume, Deemer breakaway
momentum, Desmond/Lowry 90% days after a panic, and the 20-day-highs thrust.
For each: today's reading, the trigger level, every past occurrence and what
the index did 1, 3, 6 and 12 months later, next to the same figures for any
day. On top sits the count of how many *different* thrusts fired within the
last 21 sessions; three or more is shown as a cluster. Thresholds are the
authors' originals and are deliberately not re-tuned.

## Finding lows

About forty price conditions on the S&P 500, Nasdaq, Nasdaq 100,
semiconductors, Russell 2000 and VIX, written in the style of Milton Berg's
reports ("declined 10% and held its low for 5 days", "5-day gain the biggest
in 350 days", "VIX 3/45 deviation above 135%"). They need only index prices,
so they are tested back to 1950 (`lows.py`, history in `docs/lows.json`).
Split into panic signs (at the low) and recovery signs (after it); a setup is
a third or more of each at once. Includes a precedent finder: past days with
a similar set of active signs, and whether the market went below its low
first. Every setting is round or quoted, fixed before looking at results.

## Charts

Every chart can be zoomed (mouse wheel, trackpad or pinch), moved (drag) and
reset (double-click or "All"). Hover, or tap on a phone, to read the date,
the index price and each value for that day.

## Checking it still works

Run `python risk_monitor.py --selftest`. It needs no internet. It builds a fake
calm market and a fake crisis and checks that the crisis actually scores higher,
that a broken data feed does not corrupt the score, and that low breadth reads
as *high* danger rather than low. It prints PASSED or FAILED.

---

## Honest limits

- Companies that were taken over or went bankrupt are no longer served by
  Yahoo, so they are missing on the days they were members. The sector panel
  states what share of the index that leaves out on an average day.

- The score is descriptive. High readings cluster around bad periods, but they
  also occur without incident. It tells you when to check your position sizing,
  not when to sell.
- Three years of ranking history means the 2020 and 2022 extremes gradually drop
  out of the comparison window. Readings will drift higher over a long calm
  stretch simply because the yardstick shrinks.
- Yahoo occasionally returns gaps in `^VIX3M` and `^VVIX`. The monitor tolerates
  this, but if the warning banner appears several days running, something
  upstream has broken.
- Everything here was tested against synthetic data only, because the machine it
  was written on has no market-data access. The first live run is the real test.

## Value section (`#value`)

Shows, for each stock on the (encrypted) list `inputs/value_tickers.enc`, **what growth today's price assumes** and compares it with the growth the company actually delivered, with data checks (does the method fit, are the inputs complete). Add/remove stocks with the "+ ADD" / "×" buttons in the section (they open a pre-filled GitHub issue; only the repo owner's issues are acted on). Data: `value_robot.py` via `.github/workflows/value.yml` — prices every 30 min on weekdays, company figures nightly; Yahoo Finance and SEC. **Privacy:** the list and all value data are stored encrypted (AES-256-GCM, password in the `VALUE_KEY` secret); the page asks for the same password and decrypts in the browser; add/remove issue titles are encrypted too, and the robot's run log is hidden because it names the stocks. The SEC contact address comes from the `SEC_CONTACT` secret.
