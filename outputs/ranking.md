# Bank counterparty ranking

Source: FDIC BankFind API (api.fdic.gov/banks): /institutions, /financials. Snapshot 2026-11-01. Limits use illustrative tiers (config/rating.yml).

| Bank | CERT | Quarter | Assets ($bn) | Grade | Composite | Outlook | C | A | E | L | Limit ($m) | Tenor (y) | Flag |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Capital One, National Association | 4297 | 2026-06-30 | 662.2 | A | 1.75 | Positive | 1.00 | 2.60 | 1.33 | 2.00 | 500 | 5 |  |
| East West Bank | 31628 | 2026-06-30 | 84.3 | B | 1.89 | Stable | 2.00 | 1.40 | 1.33 | 3.00 | 300 | 3 |  |
| Citibank, National Association | 7213 | 2026-06-30 | 1,976.2 | B | 1.93 | Stable | 2.33 | 1.60 | 2.00 | 1.75 | 300 | 3 |  |
| JPMorgan Chase Bank, National Association | 628 | 2026-06-30 | 4,091.3 | B | 1.93 | Stable | 2.33 | 1.60 | 2.00 | 1.75 | 300 | 3 |  |
| Fifth Third Bank, National Association | 6672 | 2026-06-30 | 299.2 | B | 1.97 | Negative | 1.67 | 1.80 | 2.67 | 2.00 | 150 | 2 | assets +39% in 2026-03-31 |
| PNC Bank, National Association | 6384 | 2026-06-30 | 609.8 | B | 1.98 | Stable | 2.00 | 1.60 | 2.00 | 2.50 | 300 | 3 |  |
| The Huntington National Bank | 6560 | 2026-06-30 | 283.1 | B | 2.04 | Stable | 2.00 | 1.80 | 2.00 | 2.50 | 300 | 3 | assets +27% in 2026-03-31 |
| Wells Fargo Bank, National Association | 3511 | 2026-06-30 | 1,907.9 | B | 2.08 | Stable | 2.33 | 2.00 | 1.67 | 2.25 | 300 | 3 |  |
| KeyBank National Association | 17534 | 2026-06-30 | 188.6 | B | 2.09 | Stable | 2.33 | 1.80 | 2.00 | 2.25 | 300 | 3 |  |
| Truist Bank | 9846 | 2026-06-30 | 548.3 | B | 2.10 | Stable | 2.00 | 2.00 | 2.00 | 2.50 | 300 | 3 |  |
| U.S. Bank National Association | 6548 | 2026-06-30 | 705.6 | B | 2.20 | Stable | 2.33 | 1.60 | 2.33 | 2.75 | 300 | 3 |  |
| Bank of America, National Association | 3510 | 2026-06-30 | 2,654.6 | B | 2.21 | Stable | 2.67 | 1.80 | 2.33 | 2.00 | 300 | 3 |  |
| Citizens Bank, National Association | 57957 | 2026-06-30 | 232.5 | B | 2.23 | Stable | 2.00 | 2.00 | 2.67 | 2.50 | 300 | 3 |  |
| Goldman Sachs Bank USA | 33124 | 2026-06-30 | 758.8 | C | 2.43 | Negative | 2.67 | 2.00 | 2.67 | 2.50 | 50 | 1 | assets +17% in 2026-03-31 |
| Western Alliance Bank | 57512 | 2026-06-30 | 98.6 | C | 2.53 | Stable | 2.33 | 3.00 | 1.67 | 3.00 | 150 | 2 |  |

Flag: total assets moved by more than 10% in one quarter inside the outlook window, so the four-quarter change compares two different balance sheets (an acquisition is the usual cause). Read that bank's outlook with care.

## How much of the grading is the calibration

Banks keeping their grade out of 15: 3 under thresholds 10% tighter, 4 under thresholds 10% looser, 11 under grade bands 0.10 tighter, 15 under grade bands 0.10 looser; 0 keep it in all four. Thresholds move every metric together, grade bands move the composite cut-offs.

Rank correlation of the composite with the base case: thresholds 10% tighter 0.88; thresholds 10% looser 0.38.

| Bank | Grade | Composite | thresholds 10% tighter | thresholds 10% looser | grade bands 0.10 tighter | grade bands 0.10 looser |
|---|---|---|---|---|---|---|
| Capital One, National Association | A | 1.75 | B | A | B | A |
| East West Bank | B | 1.89 | B | A | B | B |
| Citibank, National Association | B | 1.93 | C | A | B | B |
| JPMorgan Chase Bank, National Association | B | 1.93 | B | A | B | B |
| Fifth Third Bank, National Association | B | 1.97 | C | A | B | B |
| PNC Bank, National Association | B | 1.98 | C | B | B | B |
| The Huntington National Bank | B | 2.04 | C | A | B | B |
| Wells Fargo Bank, National Association | B | 2.08 | C | A | B | B |
| KeyBank National Association | B | 2.09 | C | A | B | B |
| Truist Bank | B | 2.10 | C | A | B | B |
| U.S. Bank National Association | B | 2.20 | C | A | C | B |
| Bank of America, National Association | B | 2.21 | C | B | C | B |
| Citizens Bank, National Association | B | 2.23 | C | A | C | B |
| Goldman Sachs Bank USA | C | 2.43 | C | B | C | C |
| Western Alliance Bank | C | 2.53 | D | C | C | C |

## Snapshot notes

- Citizens Bank: name search's largest match is CERT 11063 (First-Citizens Bank & Trust Company); configured CERT 57957 kept
