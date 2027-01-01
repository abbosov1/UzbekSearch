# UzbekSearch

[Try the browser demo](https://abbosov-uzbeksearch.static.hf.space/) · [Watch the walkthrough](https://abbosov-ml-portfolio.static.hf.space/search.mp4)

Search 6,061 offers in Uzbek Latin, Uzbek Cyrillic and Russian. [Try “mackbook 1000 dollargacha”](https://abbosov-uzbeksearch.static.hf.space/?q=mackbook%201000%20dollargacha). The demo corrects the product name and applies the dollar ceiling before ranking. The walkthrough shows the original version.

## What changed in December

The original catalog had no MacBooks. A dollar budget could inadvertently match a product weight like 1,000 grams. The new parser separates currencies, scales and model numbers. A query for a MacBook Pro also needs a matching product family. A Neo with an A18 Pro chip is a different laptop.

| Source | Offers | Snapshot |
|---|---:|---|
| [Uzum via Kaggle](https://www.kaggle.com/datasets/kaggledotnet1/uzum-dataset) | 2,260 | October 2026 |
| [Asaxiy](https://asaxiy.uz/) | 1,840 | December 20, 2026 |
| [Olcha](https://olcha.uz/oz/) | 1,961 | December 20, 2026 |

A product offered by two stores counts twice. Colors and storage capacities can have separate offers. The new cards link to their original stores. Some source pages failed or redirected during collection. Prices and availability can change.

Dollar conversion uses the [Central Bank of Uzbekistan](https://cbu.uz/uz/arkhiv-kursov-valyut/) rate of 12,118.67 UZS per USD dated December 19. In this snapshot, 15 of the 90 MacBook offers cost at most 12,118,670 UZS. They are all Neo variants. A request for an Air at the same budget gives an empty result and displays the minimum Air price separately. These checks are covered in [test_search.py](test_search.py).

## Retrieval experiment

The system extracts an upper price bound and filters eligible products before ranking. The CPU index uses a pinned [multilingual E5 small ONNX conversion](https://huggingface.co/Xenova/multilingual-e5-small), mean pooling with a padding mask and separate query and passage prefixes. The hybrid stage combines normalized character similarity and dense scores. A final pass rewards term coverage and phrase matches among up to 70 candidates.

| Method | Recall@20 | NDCG@10 | Warm CPU p95 |
|---|---:|---:|---:|
| Word TF-IDF | 0.201 | 0.403 | 2.40 ms |
| E5 | 0.219 | 0.519 | 11.56 ms |
| Hybrid + vocabulary | 0.429 | 0.826 | 22.92 ms |
| Hybrid + reranking | 0.443 | 0.850 | 22.69 ms |

[Measurements and slices](metrics.json) cover 40 authored intents with six variations each. Each query has binary relevance derived from title prefixes and an optional price ceiling. The same vocabulary influences matching and scoring, which favors the lexical rules. The set includes development examples. These numbers measure a proxy on this catalog. They cannot establish user preference, commercial lift or performance at larger scale. Timing excludes index construction and HTTP.

The [first run](metrics-v1.json) used 2,260 products and scored 0.873 for reranked NDCG@10. The expanded catalog changes the relevance sets. For example, Recall@20 necessarily falls for queries with many more than 20 relevant offers. The two scores describe different catalogs. The dollar and MacBook cases are separate regression tests.

The main error to investigate is a title that mentions the requested object as an accessory. The engine also lacks a calibrated no-result threshold for unfamiliar products. The next evaluation uses the shuffled candidate pool in `data/blind-pool-v2.csv`. Grade each product as irrelevant, partially relevant or directly relevant and reconcile disagreements before comparing methods on judged queries.

## Run locally

Python 3.12, uv and curl are used in this workspace.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.lock
.venv/bin/python fetch.py
OPENBLAS_NUM_THREADS=1 .venv/bin/python benchmark.py
.venv/bin/python -m pytest -q
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8792
```

Open [the demo](http://127.0.0.1:8792/) or try the [OpenAPI explorer](http://127.0.0.1:8792/docs). Use `GET /search?q=krosovka&mode=rerank&k=5`. Setting `PORTFOLIO_ASSETS` overrides the default asset directory. The checksum-pinned downloads include the merged December supplement and the October source archive. The [source archive](https://www.kaggle.com/datasets/kaggledotnet1/uzum-dataset) stays local. Its embedded metadata and listing differ on license labels, so this repository ships no catalog records or vectors.


## Collect another snapshot

The standard setup above uses the pinned release. Collection is optional. Install the additional packages in `requirements-collect.txt` to use the two store adapters. The collector visits public category pages at a limited rate. It skips unavailable pages and stops on authorization or rate-limit responses. The merge keeps one offer per store and normalized title, and records the listed full price, URL, synthetic ID and shop. The resulting file stays local until reviewed.

```bash
uv pip install --python .venv/bin/python -r requirements-collect.txt
.venv/bin/python collect_catalog.py
.venv/bin/python merge_catalog.py
```

The next snapshot is written to `data/retail.json`. To promote it, publish the reviewed public cards, update the pinned source URL and checksum in `sources.json`, then rebuild the index and rerun the tests and benchmark. Never merge successive snapshots without reconciling duplicate offers.

## Browser and container versions

The public demo runs a lightweight word and trigram ranker immediately. Turn on E5 and press the search button to download the pinned tokenizer, quantized model, WASM runtime and precomputed title vectors (around 150 MB). Queries stay in the browser. This approximation uses a simpler lexical score and lacks the Python spelling correction. The benchmark above is for the Python implementation only.

To generate the static site after fetching the Python inputs, use Node.js 22 or later and run the following commands from the repository root.

```bash
npm ci --prefix browser
.venv/bin/python browser/build.py
python -m http.server 8793 --bind 127.0.0.1 --directory data/site
```

The local build includes the model and tokenizer. Remote pages fetch those two files from the pinned Hugging Face revision and check their hashes. The browser stores one signed byte per embedding component and a separate scale per product. The 6,061 title vectors take about 2.35 MB. Kaggle's API labels the archive Apache 2.0, while the template packaged inside reports CC0. Review the dataset terms before redistributing data.

The Dockerfile builds the FastAPI service on port 7860. Building requires outbound access to PyPI, Kaggle and Hugging Face. Do not include private datasets or credentials in the build context.

## Local shopping assistant

The reproducible browser benchmark remains pinned. The local assistant merges observations by shop and product URL, keeping the latest known price and the prior dates. Old offers can still appear. Check each store for availability.

```bash
.venv/bin/python shopping.py "mackbook 1000 dollargacha"
.venv/bin/python shopping.py "800 dollargacha 16 GB RAM noutbuk"
.venv/bin/python shopping.py
```

Run both collectors after installing `requirements-collect.txt` to add local observations. `collect_catalog.py` records the official exchange rate and reads Asaxiy and Olcha. `storefronts.py` reads public category pages at Idea, MediaPark and Texnomart. The snapshot loader rejects mismatched dates and does not mix rate dates. Color, SIM type, chip variations and seller terms can differ in suggested comparisons. RAM limits are based on explicit title specifications. Battery runtime is unverified.

The December 22 local run produced 8,671 offers across six sources and 41 comparison groups. The additional observations are local. Results from a fresh checkout depend on the collection dates. `shopping.py --watch ID UZS` adds a local price watch, with zero to remove it. No Telegram message is sent unless you explicitly configure SHOP_TELEGRAM_TOKEN and SHOP_CHAT_ID and run `shopping.py --notify`. Never commit credentials or raw data.

The optional `vision_lab.py` module accepts an already decoded image. It uses the quantized Xenova CLIP ViT-B/32 text and vision ONNX encoders and tokenizer under `data/clip`. Its category scores are similarities. They are unsuitable for identifying an exact model from a photo.

## Qidiruvda RAM va disk talablari

`MacBook Air 16GB/1TB` yoki `noutbuk 16/512` deb yozing. RAM va disk alohida filtrlanadi. Qo‘lda tanlangan talab kattaroq bo‘lsa, o‘sha chegara saqlanadi. Python va brauzer kodlari bir xil 10 ta misol bilan tekshiriladi.

Bu sinovlar talablarni matndan ajratishga tegishli. Katalogdagi qurilma xususiyatlari va narxlar yangilanmagan. Ma’lumoti yetishmagan taklif filtrdan o‘tmaydi.

```bash
python -m unittest test_memory && node --test test_memory.mjs
```


## Aniq Galaxy modeli va "g‘ilof emas" so‘rovlari

`Samsung Galaxy A55` kabi aniq, ketma-ket yozilgan Galaxy A/M/S ikki xonali model kodi mahsulot nomida aynan bo‘lishi kerak; boshqa alfanumerik so‘zlar umumiy majburiy filtrga aylanmaydi. Telefon so‘rovida aniq `g‘ilof emas` / `чехол эмас` juftligi qopqoqni ijobiy talab deb talqin qilinmaydi. Boshqa aksessuar ham so‘ralgan aralash holatda avvalgi xatti-harakat saqlanadi. Bu umumiy inkor yoki niyat tushunish modeli emas.

Oldindan belgilangan 7 yangi so‘rov va 6 nazorat so‘rovi, aynan 8,671 ta eski hosted katalog yozuvi bilan: 571→12 jami taklif, 559 noto‘g‘ri model/aksessuar chiqishi yo‘qoldi, manba nomi bilan tasdiqlangan 12 mos taklifning barchasi saqlandi (top5 slotlarda 11→12), 6 nazorat ro‘yxati aynan o‘zgarmadi va budjetdan oshmagan. Bu nomga asoslangan kichik diagnostika, real xaridor relevanti, yangi E5 inferensi yoki yangi model sifati emas. Ichki `verify_hosted_intent_browser.py` PR sinovi muzlatilgan katalog bilan haqiqiy Chromium tasdiqlovini bajaradi. Katalog/model aktivlari o‘zgarmagan.

Monthly installment amounts (`oyiga 500 ming so‘m`, `500 ming so‘m/oy`, `в месяц`) are explicitly unsupported: catalog prices are full listed prices, not payment plans. Mixed cash and monthly requirements are rejected rather than dropping either constraint. Bare repayment terms and ordinary cash ceilings retain their existing behavior.

### Oddiy «simsiz quloqchin» talabi

Faqat umumiy `simsiz quloqchin` / `simsiz quloqchinlar` (ruscha va kirill variantlari, ixtiyoriy budjet) so‘rovlarida sarlavhada quloqchin/garnitura va simsiz ulanish belgisi yoki aniq tanish quloqchin oilasi talab qilinadi. Simli modellar, boshqa mahsulotlar va alohida g‘ilof/adapterlar mos natija deb ko‘rsatilmaydi; ikki rejimli mahsulotlar hamda g‘ilofli to‘plamlar saqlanadi. Simli, aksessuar, nomlangan model yoki aralash so‘rovlar avvalgi reytingda qoladi. Sarlavhasi yetarli bo‘lmagan taklif simsiz deb tasdiqlanmaydi; do‘kon xususiyatlarini tekshiring. Narx, xotira chegaralari, skor va katalog o‘zgarmadi. Bu umumiy aniqlik metrikasi emas.
