# UzbekSearch

[Try the browser demo](https://abbosov-uzbeksearch.static.hf.space/) · [Watch the walkthrough](https://abbosov-ml-portfolio.static.hf.space/search.mp4)

Find Uzbek product listings from Latin Uzbek, Cyrillic Uzbek, Russian and imperfect spelling. A buyer can type “300 minggacha simsiz quloqchin” to look for wireless headphones priced up to 300,000 UZS. The catalog contains 2,260 products from an October 2026 snapshot. Prices can change.

## Retrieval experiment

The system extracts an upper price bound and filters eligible products before ranking. The CPU index uses a pinned [multilingual E5 small ONNX conversion](https://huggingface.co/Xenova/multilingual-e5-small), mean pooling with a padding mask and separate query and passage prefixes. The hybrid stage combines normalized character similarity and dense scores. A final pass rewards term coverage and phrase matches among up to 70 candidates.

| Method | Recall@20 | NDCG@10 | Warm CPU p95 |
|---|---:|---:|---:|
| Word TF-IDF | 0.284 | 0.391 | 1.35 ms |
| E5 | 0.323 | 0.476 | 9.41 ms |
| Hybrid + vocabulary | 0.681 | 0.847 | 15.55 ms |
| Hybrid + reranking | 0.706 | 0.873 | 17.54 ms |

[Measurements and slices](metrics.json) cover 40 authored intents with six variations each. Each query has binary relevance derived from title prefixes and an optional price ceiling. The same vocabulary influences matching and scoring, which favors the lexical rules. The set includes development examples. These numbers measure a proxy on this catalog. They cannot establish user preference, commercial lift or performance at larger scale. Timing excludes index construction and HTTP.

The main error to investigate is a title that mentions the requested object as an accessory. The engine also lacks a calibrated no-result threshold for unfamiliar products. The next evaluation uses the shuffled candidate pool in `data/blind-pool.csv`. Grade each product as irrelevant, partially relevant or directly relevant and reconcile disagreements before comparing methods on judged queries.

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

Open [the demo](http://127.0.0.1:8792/) or try the [OpenAPI explorer](http://127.0.0.1:8792/docs). Use `GET /search?q=krosovka&mode=rerank&k=5`. Setting `PORTFOLIO_ASSETS` overrides the default asset directory. Only catalog IDs, titles and prices from products.csv enter the index. The [source archive](https://www.kaggle.com/datasets/kaggledotnet1/uzum-dataset) stays local. Its embedded metadata and listing differ on license labels, so this repository ships no catalog records or vectors.


## Browser and container versions

The public demo runs a lightweight word and trigram ranker immediately. Turn on E5 and press the search button to download the pinned tokenizer, quantized model, WASM runtime and precomputed title vectors (around 150 MB). Queries stay in the browser. This approximation uses a simpler lexical score and lacks the Python spelling correction. The benchmark above is for the Python implementation only.

To generate the static site after fetching the Python inputs, use Node.js 22 or later and run the following commands from the repository root.

```bash
npm ci --prefix browser
.venv/bin/python browser/build.py
python -m http.server 8793 --bind 127.0.0.1 --directory data/site
```

The local build includes the model and tokenizer. Remote pages fetch those two files from the pinned Hugging Face revision and check their hashes. The catalog view contains only public product titles, prices and IDs. Kaggle's API labels the archive Apache 2.0, while the template packaged inside reports CC0. Review the dataset terms before redistributing data.

The Dockerfile builds the FastAPI service on port 7860. Building requires outbound access to PyPI, Kaggle and Hugging Face. Do not include private datasets or credentials in the build context.
