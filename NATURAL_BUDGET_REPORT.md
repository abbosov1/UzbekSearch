# Native Uzbek upper-price wording — 2026-12-27

Before main `ef573745b7ddf888c8dc52accbde5c4008a79202`, the parser ignored contiguous currency suffixes such as “1000 dollardan oshmasin” and “10 mln so‘mdan qimmat bo‘lmasin”; the leftover numeric token was treated as a MacBook model indicator. A separated suffix (“1000 USD dan oshmasin”) gave the right ceiling but left budget words in the product query. The patch normalizes narrowly supported, explicitly quantified currency/scale ceiling phrases into the existing `gacha` grammar before the amount parser. No change to E5, indices, money arithmetic, title filters or RAM/storage handling. Both browser variants normalize before the existing parser; no catalog rebuild or HF deployment required for the source change.

## Pinned-catalog reproduction (before and after)
Existing catalog sources and checksums in `sources.json` (6,061 offers, Kaggle Uzum and December Asaxiy/Olcha public snapshot; CBU rate 12,118.67 UZS/USD dated December 19). Local keyword ranking from actual old source and verified catalog, with aggregate-only output:

| Query | Parsed cap UZS | Returned offers | Above intended cap |
|---|---:|---:|---:|
| macbook 1000 dollardan oshmasin | none | 0 | 0 |
| macbook 10 mln so‘mdan qimmat bo‘lmasin | none | 0 | 0 |
| макбук 1000 доллардан ошмасин | none | 0 | 0 |
| macbook 1000 dollargacha (control) | 12,118,670 | 15 | 0 |
| macbook 10 mln so‘mgacha (control) | 10,000,000 | 3 | 0 |

After, on the same checksum-verified 6,061-offer catalog and actual keyword code at `76636589e8edd5c7f032f2242420ef9f5aae836a`, the first query returned 15 results (cap 12,118,670), the second returned 3 (cap 10,000,000), and the Cyrillic query correctly parsed cap 12,118,670 but still returned zero because keyword mode matches the literal Cyrillic words. Both canonical controls stayed at 15 and 3; all returned offers were at or below the intended ceiling. The three caps were corrected; two false-empty queries recovered. The Cyrillic keyword limitation remains; default rerank is checked separately by the real-catalog differential tests. This is a false-empty and missing-ceiling bug, not observed over-budget real-catalog results for these three branded queries. A separate deterministic fictional four-laptop catalog reproduced two above-ceiling offers in the unbranded rerank with “noutbuk 800 mingdan ortiq bo'lmasin”; after normalization the two eligible offers remain and zero are above budget. On the prior six-offer fictional MacBook fixture, three branded affixed queries returned no offers; after normalization each returns exactly its four qualifying offers. Explicit 16/512 with budget returns only the qualifying offer. Four modes are tested. These scenarios are functional assertions on hard constraints and not estimated NDCG or user satisfaction.

## Tests
- `python -m unittest test_memory test_rank_memory test_budget_language` (asset-free, authored test cases and stub neural scores)
- `node --test test_memory.mjs test_budget_language.mjs` (13 wording cases; both browser HTML parse functions replay the same frozen legacy rules, 39 new tests).
- `python fetch.py && OPENBLAS_NUM_THREADS=1 python -m pytest -q` (existing pinned catalog and actual E5 assets; new differential test compares three natural-language queries with same-language canonical queries).

No new product collection, records, conversion rate, model training, or benchmark lift is claimed. Explicit minimum-price queries, arbitrary negation, unsupported currency spellings and other natural-language requirements remain out of scope; user should verify price and stock with seller.
