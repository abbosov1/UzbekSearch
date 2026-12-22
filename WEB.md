# UzbekSearch · web

[Online demo](https://abbosov-uzbeksearch.static.hf.space/) · [ML Studio](https://abbosov-ml-portfolio.static.hf.space/lab.html#shopping) · [GitHub](https://github.com/abbosov1/UzbekSearch)

8 671 ta taklif orasida narx va model bo‘yicha qidirish, rasm orqali toifani aniqlash va narx tarixini solishtirish.

Search 8,671 offers by budget and memory, compare historical prices and identify a category from a photo.

## Run the web app

Python 3.11+ and curl are sufficient. Run from the repository root.

```bash
./start-web.sh
```

Open http://127.0.0.1:8911/ in a recent browser. Ctrl+C stops this server. To change the port use `PORT=9000 ./start-web.sh`. Windows users can run `python serve_web.py`.

Large browser assets live outside Git. The launcher retrieves missing assets on demand from [the manifest](web-assets.json) and checks SHA-256. `./start-web.sh --prepare` downloads and verifies the declared files in advance. Third-party models, maps and voice services loaded directly by browser code can still require an internet connection. The server listens on loopback only. The demo processes inputs in the browser. Optional browser speech recognition can use the platform's voice service.

See [webapp/README.md](webapp/README.md) for deployment notes and credits.
