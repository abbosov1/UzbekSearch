---
title: UzbekSearch
emoji: 🔎
colorFrom: blue
colorTo: green
sdk: static
app_file: index.html
pinned: false
---

# UzbekSearch

Public browser demo by Abbosov.

E5 model and tokenizer from [Xenova/multilingual-e5-small](https://huggingface.co/Xenova/multilingual-e5-small/tree/761b726dd34fb83930e26aab4e9ac3899aa1fa78), based on intfloat/multilingual-e5-small. Browser runtime uses ONNX Runtime Web.

The initial 2,260 rows contain title, ID and price only, selected from products.csv from [kaggledotnet1, Uzbekistan E-Commerce Uzum Market Dataset](https://www.kaggle.com/datasets/kaggledotnet1/uzum-dataset). The Kaggle API lists Apache 2.0, included here, and the embedded template lists CC0. All order, user and review records are omitted. Vectors were computed locally. Prices are snapshots. This demo is independent of Uzum.

22 December 2026 snapshot. 8,671 offers across Uzum, Asaxiy, Olcha, Idea, MediaPark and Texnomart. Public titles, amounts, dates, IDs and vendor links. These are historical full prices and stock is unverified. The catalogue records the Central Bank USD rate and date. CLIP runs on device. Voice search may use the speech service of the browser.\n