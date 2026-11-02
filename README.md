# bank-credit-lab

Counterparty credit analysis of US banks from public regulatory data: quarterly Call Report figures for 15 banks from the FDIC BankFind API, CAMELS-style scores for capital, asset quality, earnings and liquidity, an A-F rating with an outlook, a proposed exposure limit and tenor, and a two-page credit memo for one bank.

## Problem

A bank's counterparty credit team sets limits on other banks: how much exposure (money-market placements, derivatives, trade finance) it will take on each, and for how long. The judgement rests on capital, asset quality, earnings and liquidity, and on which way they are moving. The question here is how far a consistent, documented version of that judgement can go on public data alone.

## Why it matters

The 2023 US regional bank failures turned on liquidity and uninsured deposits more than on reported capital. A screen that reads every quarter's Call Report, scores the same measures for every bank, compares each with its peers and flags the trend gives a counterparty analyst a defensible starting point before the qualitative work.

## What was built

| Step | What it does |
|---|---|
| FDIC client (`fdic.py`) | BankFind `/institutions` search and `/financials` quarters; retries, rate limit, cache |
| Snapshot (`snapshot.py`) | Resolves each configured bank name to its FDIC certificate (CERT), checks any configured CERT, pulls eight quarters, records problems and fields the API did not return, saves JSON with a SHA-256 manifest |
| Ratios (`metrics.py`) | 15 ratios from Call Report fields; year-to-date income items annualised by quarter |
| Rating (`rating.py`) | Each ratio scored 1-5 against thresholds; component and weighted composite scores; A-F grade; outlook from the four-quarter change; limit and tenor from illustrative tiers |
| Memo (`memo.py`, `charts.py`) | Two pages: rating, outlook and limit; basis for the rating; scores against peers; trends; strengths, weaknesses, limit conditions with early-warning triggers; caveats |
| Ranking (`run.py`) | All banks ranked, with grade, outlook, component scores and limits (Markdown and CSV) |

## Data and tools

- **Source:** FDIC BankFind API (`https://api.fdic.gov/banks`), Call Report data for FDIC-insured banks. No key is needed.
- **Banks:** 15 US banks in `config/banks.yml`, from the largest (JPMorgan Chase, Bank of America, Wells Fargo, Citibank) to regionals (Western Alliance, East West); the memo is written for Western Alliance Bank.
- **Offline:** `bankcredit run --synthetic` uses 15 invented banks in the same layout, one of them deteriorating; every output is marked SYNTHETIC.
- **Stack:** Python 3.11+, requests, pandas, matplotlib, reportlab, pytest.

## Methodology

**Scored components.** Capital (tier 1 leverage, CET1, equity to assets), asset quality (noncurrent assets, 30-89 days past due, annualised net charge-offs, construction and land loans to equity, allowance to loans), earnings (ROA, net interest margin, efficiency ratio) and liquidity (loans to deposits, uninsured deposits, brokered deposits, cash to assets). Management and sensitivity to market risk, the other two CAMELS components, need supervisory information and are not scored.

**Scores.** Each ratio maps to 1 (strong) to 5 (weak) through four thresholds in `config/rating.yml`. The prompt-corrective-action levels (5% tier 1 leverage and 6.5% CET1 for "well capitalised") and the 100%-of-capital construction lending screen are regulatory reference points; every other threshold is this project's assumption and is labelled as such. Component scores average the available ratios; the composite weights capital and asset quality 30% each and earnings and liquidity 20% each, renormalised when a component has no data.

**Grade and outlook.** The composite maps to A-F through bands in the config. The outlook compares the composite with four quarters earlier: a deterioration of more than 0.25 is Negative, an improvement of more than 0.25 Positive. A jump of more than 10% in total assets in one quarter inside that window (an acquisition, for example) is flagged in the ranking, because the comparison is then between two different balance sheets; the outlook is still computed, not adjusted.

**Sensitivity.** `bankcredit run` regrades every bank with all metric thresholds 10% tighter and 10% looser (each metric in its own direction) and with the grade bounds moved 0.10 composite points either way, and reports how many banks keep their grade and how well the composite order holds (Spearman). The regulatory cut-offs are scaled too, so this stresses the whole scorecard, not only the assumed thresholds.

**Limit.** For each grade, the limit is the smaller of a share of the counterparty's equity capital and a cap, with a maximum tenor; a Negative outlook moves the limit one tier down; grade F means no new exposure. **The tiers are illustrative assumptions, not any institution's policy.**

**Field codes.** FDIC field codes for the inputs are in `config/rating.yml`. Two (`IDT1CER`, CET1 ratio, and `EEFFR`, efficiency ratio) were not confirmed in FDIC's published definitions when this was built; `bankcredit check-fields` requests every code live and lists any the API does not return, and a missing ratio is dropped from its component rather than guessed.

## Key findings

Fifteen US banks, Call Report data for the quarter ended 2026-06-30 (FDIC BankFind snapshot taken 2026-11-01); the live field check returned 19 of 19 requested FDIC fields. The ranking is `outputs/ranking.md`, the quarterly ratios are `outputs/metrics_panel.csv`, and the memo is `outputs/credit_memo_western_alliance_bank.pdf`.

- **The letter grades depend on the calibration more than on the banks.** Twelve of the fifteen banks are grade B, in a 0.34-point band (composite 1.89 to 2.23 on a 1-5 scale). Moving every metric threshold 10% tighter leaves 3 banks with their grade; 10% looser leaves 4; moving the grade bounds 0.10 tighter leaves 11 and 0.10 looser all 15; no bank keeps its grade in all four cases (`outputs/grade_sensitivity.csv`). The order is steadier when thresholds tighten (rank correlation of the composite with the base case 0.88) than when they loosen (0.38). Read the grades as a calibrated screen, not a measurement.
- **Capital One, N.A. is the only A** (composite 1.75, Positive outlook, $500m limit, 5 years), on capital: Tier 1 leverage 10.6%, CET1 13.2%, equity/assets 14.9%. Its net charge-offs of 3.45% of loans score 5 (weakest) on that metric, and its asset-quality component is 2.60.
- **Goldman Sachs Bank USA and Western Alliance are the two C grades** (composite 2.43 and 2.53). Goldman carries a Negative outlook, which cuts its limit from $150m to $50m and its tenor from 2 years to 1.
- **Western Alliance, the memo bank, is graded C on asset quality and liquidity (3.00 each); earnings is its strongest area (1.67).** Brokered deposits are 18.8% of deposits against a peer median of 3.7%, the allowance is 0.74% of loans against 1.46%, and construction and land loans are 51% of equity against 9%. Its net interest margin of 3.52% scores 1 (strongest). The proposed limit is $150m for 2 years; the tier cap binds, since 5.0% of its $7.9bn equity would be $397m. The outlook is Stable (composite 2.59 four quarters earlier).
- **Three outlooks rest on a balance sheet that changed shape.** Fifth Third (assets +39% in 2026-03-31, Negative), Huntington (+27%, Stable) and Goldman Sachs Bank USA (+17%, Negative) had a one-quarter move in total assets above 10% inside the four-quarter window. The ranking flags them, because the outlook then compares two different balance sheets. The outlook is computed, not adjusted.

**Limits.** The Tier 1 leverage and CET1 cut-offs for "well capitalised" are the prompt-corrective-action levels; every other threshold, the grade bands and the limit tiers are assumptions in `config/rating.yml`, not any institution's policy. The data is the insured bank's Call Report, not the holding company's. Management and sensitivity to market risk are not scored. The synthetic snapshot (`bankcredit run --synthetic`) exists to test the pipeline and is marked SYNTHETIC on every output.

## Insight demonstrated

- Liquidity and funding (uninsured and brokered deposits, loans to deposits) belong in a bank counterparty score beside capital, as the 2023 failures showed.
- The direction of travel matters as much as the level: the outlook and the limit notch act on the four-quarter change.
- Separating regulatory reference points from house assumptions, and showing which inputs are missing, keeps the rating auditable.

## Employer takeaway

Relevant to counterparty and financial institutions credit roles: a repeatable bank-rating framework on regulatory data, a limit methodology tied to the rating and its trend, and a memo in the shape a credit committee reads.

## Scope limits

- US banks only, on US regulatory and accounting definitions. A global counterparty book covers banks under other regimes (IFRS reporting, different Basel implementations) that this data does not reach.
- FDIC data covers the insured bank, not its holding company.
- No market signals (CDS, equity, ratings) and no management or market-risk assessment.
- Thresholds, weights, grade bands and limit tiers are assumptions set in `config/rating.yml`.

## Quick start

```bash
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
bankcredit check-fields                              # confirm the field codes against the live API
bankcredit snapshot                                  # resolve the banks and pull eight quarters into snapshot/
bankcredit run                                       # ranking and the credit memo into outputs/
bankcredit run --synthetic                           # the same on invented banks
pytest
```
