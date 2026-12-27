# Local API memory constraints — 2026-12-27

Reproduced using the actual `Search.rank` logic from main, a frozen six-offer synthetic catalog and deterministic stub encoder. No real prices, model weights or catalog quality claims. Four explicit budget+memory queries across Uzbek/Russian/English forms.

| Query | Prior rerank result | Fixed result |
|---|---|---|
| MacBook Air 16/512 1000 USD | none | qualifying offer |
| MacBook Air 16GB RAM 512GB SSD 1000 USD | qualifying + 3 nonqualifying | qualifying offer |
| макбук air ОЗУ 16 ГБ SSD 512 ГБ до 1000 долларов | none | qualifying offer |
| mackbook air 16GB/512GB 1000 dollargacha | qualifying + 3 nonqualifying | qualifying offer |

Recall of the single intended qualifying offer was 2/4 -> 4/4; false hard-constraint results 6 -> 0. All four local ranking modes are regression tested (16 checks). This is a targeted fictional hard-constraint test, not NDCG or real-catalog assessment.

The API parses RAM/storage before price, applies minimum filters to the candidate set, treats missing title evidence as unknown, and includes the parsed limits in the response. The minimum MacBook price uses same memory constraint. This does not change the published web catalog, existing shopping title parser, model or HF deployment. Explicit pairs/labels are favored over ambiguous bare RAM sizes, so true products with incomplete titles may be conservatively omitted; users should verify product specs at the store.
