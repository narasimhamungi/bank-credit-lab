# Claims ledger

Generated 2026-11-04 from the live run (FDIC Call Reports to 2026-06-30, 15 banks). Tags: Demonstrated / Inferred / Assumed / Unsupported.

| Claim | Tag | Evidence |
|---|---|---|
| A documented, repeatable bank-rating and limit framework on Call Report data | Demonstrated (synthetic and live) | 19 tests, `outputs/` |
| Ratings of 15 named US banks from FDIC Call Reports to 2026-06-30 | Demonstrated; thresholds other than the PCA levels are assumptions | `snapshot/`, memo |
| "CAMELS rating" | Unsupported as stated — it is CAMELS-style, 4 of 6 components (C, A, E, L); M and S are not scored | README must say "CAMELS-style" throughout, never bare "CAMELS" |
| Limits reflect any institution's policy | Unsupported, and README already states this | memo caveats |
| Fifth Third, Huntington or Goldman had an acquisition | Unsupported by the data — only an asset jump is shown; acquisition is an inference, not a finding | README must flag this as inference, not fact |
| Grade stability: 0 of 15 banks keep their grade under all four threshold shifts (2 Nov upgrade) | Demonstrated | grade sensitivity output, rank correlation 0.88 tighter / 0.38 looser |

## Action
Confirm every README instance reads "CAMELS-style," not "CAMELS" — this is the single highest-risk overclaim in this repo (claiming a real regulatory rating methodology when only 4 of 6 components are scored and no supervisory data is used).
