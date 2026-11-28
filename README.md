# US bank counterparty ratings

Rates 15 US banks from their FDIC Call Reports in the way a counterparty credit team would. Each bank gets scores for capital, asset quality, earnings and liquidity, an A-F grade with an outlook, and an exposure limit and tenor. One bank, Western Alliance, also gets a two-page credit memo.

I wanted to see how far a consistent, written-down rating can go on public regulatory data alone. The 2023 regional bank failures turned on funding and uninsured deposits more than on reported capital, so liquidity is scored alongside capital rather than left out.

[![One-page overview of the results](docs/overview.png)](docs/overview.pdf)

## What it found

Call Report data for the quarter to 30 June 2026, from an FDIC BankFind snapshot taken on 1 November 2026. All 19 requested FDIC fields came back from the live field check.

- **Most banks land in one grade, so the letters depend on the calibration.** Twelve of the 15 are grade B, with composites between 1.89 and 2.23 on a 1-5 scale. With every metric threshold 10% tighter, 3 banks keep their grade; 10% looser, 4; with the grade bands moved 0.10 points tighter, 11; looser, all 15. No bank keeps its grade in all four cases. The order holds up better when thresholds tighten (rank correlation with the base case 0.88) than when they loosen (0.38). I treat the grades as a screen for where to start the credit work.
- **Capital One is the only A** (composite 1.75, Positive outlook, $500m limit for 5 years), on capital: Tier 1 leverage 10.6%, CET1 13.2%, equity to assets 14.9%. Its net charge-offs of 3.45% of loans are the highest in the group and score 5 on that metric.
- **Goldman Sachs Bank USA and Western Alliance are the two C grades** (2.43 and 2.53). Goldman's Negative outlook cuts its limit from $150m to $50m and its tenor from 2 years to 1.
- **Western Alliance is a C because of asset quality and liquidity** (3.00 each); earnings is its strongest area (1.67). Brokered deposits are 18.8% of deposits against a peer median of 3.7%, the loan-loss allowance is 0.74% of loans against 1.46%, and construction and land loans are 51% of equity against 9%. The proposed limit is $150m for 2 years. The tier cap binds, because 5% of its $7.9bn of equity would be $397m.
- **Three outlooks compare two different balance sheets.** Fifth Third (assets up 39% in the quarter to 31 March 2026, Negative), Huntington (up 27%, Stable) and Goldman Sachs Bank USA (up 17%, Negative) had a one-quarter jump in total assets above 10% inside the four-quarter outlook window. The ranking flags them. The outlook is still computed, not adjusted.

Outputs: the ranking (`outputs/ranking.md`, `.csv`), the quarterly ratios (`outputs/metrics_panel.csv`), the grade sensitivity table (`outputs/grade_sensitivity.csv`) and the memo (`outputs/credit_memo_western_alliance_bank.pdf`).

## How the rating works

1. **Data.** `bankcredit snapshot` resolves each bank in `config/banks.yml` to its FDIC certificate number, pulls eight quarters of Call Report fields from the BankFind API (no key needed) and saves them with a SHA-256 manifest, so every run after that is reproducible offline.
2. **Ratios.** Fifteen ratios: capital (Tier 1 leverage, CET1, equity to assets), asset quality (noncurrent assets, 30-89 days past due, net charge-offs, construction and land loans to equity, allowance to loans), earnings (ROA, net interest margin, efficiency) and liquidity (loans to deposits, uninsured deposits, brokered deposits, cash to assets). Year-to-date income items are annualised.
3. **Scores.** Each ratio maps to 1 (strong) to 5 (weak) through four thresholds in `config/rating.yml`. The 5% Tier 1 leverage and 6.5% CET1 "well capitalised" levels and the 100%-of-capital construction lending screen are regulatory reference points. The other thresholds are my own calibration and are labelled that way in the config. The composite weights capital and asset quality 30% each and earnings and liquidity 20% each.
4. **Grade and outlook.** The composite maps to A-F. The outlook compares it with four quarters earlier: a move of more than 0.25 makes it Negative or Positive.
5. **Limit.** The limit is the smaller of a share of the bank's equity and a cap for its grade, with a maximum tenor. A Negative outlook moves it down one tier; an F means no new exposure. The tiers are illustrative, not any institution's policy.
6. **Sensitivity.** Every run regrades all banks with the thresholds 10% tighter and looser and the grade bands 0.10 tighter and looser, and reports who keeps their grade.

Management and sensitivity to market risk, the other two CAMELS components, need supervisory information and are not scored.

## Run it

```bash
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
bankcredit check-fields          # confirm the FDIC field codes against the live API
bankcredit snapshot              # pull eight quarters for the configured banks into snapshot/
bankcredit run                   # ranking, sensitivity table and credit memo into outputs/
python scripts/build_overview.py # the one-page overview in docs/
bankcredit run --synthetic       # the same on 15 invented banks, marked SYNTHETIC
pytest
```

## Limits

- US banks only, on FDIC data for the insured bank rather than its holding company.
- No market signals (CDS spreads, equity prices, agency ratings).
- Thresholds other than the regulatory ones, the weights, the grade bands and the limit tiers are assumptions set in `config/rating.yml`. The sensitivity table shows how much the grades move when they change.

Python 3.11+, requests, pandas, matplotlib, reportlab, pytest. MIT licence.
