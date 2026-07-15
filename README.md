# 🎵 YouTube → MP3

Jednoduchá webová aplikace: vlož odkazy z YouTube a ulož si zvuk jako MP3.
Hezký design, žádné knihovny navíc — jen Python, [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) a `ffmpeg`.

**Umí:**
- 🔗 **Víc odkazů najednou** – tolik polí, kolik potřebuješ
- 📃 **Celý playlist** – vlož jeden odkaz na playlist a stáhnou se všechny skladby (s živým průběhem)
- 📁 **Ukládání přímo do složky** (defaultně `~/Desktop/MP3`), bez klikání na „stáhnout"

![web](https://img.shields.io/badge/python-3.9%2B-blue) ![license](https://img.shields.io/badge/licence-MIT-green)

---

## ⚠️ Důležité: tohle NENÍ statická stránka

GitHub Pages, Netlify apod. (statický hosting) tuhle appku **spustit neumí** — stahování z YouTube
potřebuje **server**, který na pozadí pustí `yt-dlp`. Kód klidně dej na GitHub, ale k reálnému
běhu ho musíš spustit na počítači nebo na serveru (VPS, Render, Railway, Fly.io, Wedos VPS…).

---

## 🖥️ Spuštění u sebe (nejrychlejší, funguje vždy)

Potřebuješ `yt-dlp` a `ffmpeg`:

**macOS (Homebrew):**
```bash
brew install yt-dlp ffmpeg
```

**Ubuntu / Debian:**
```bash
sudo apt install ffmpeg
pip install -U yt-dlp
```

Pak spusť:
```bash
python3 app.py
```
a otevři **http://localhost:8500** 🎉

---

## 🐳 Spuštění přes Docker (např. na serveru / VPS)

```bash
docker build -t yt-mp3 .
docker run -p 8500:8500 yt-mp3
```
Web pojede na portu **8500**.

---

## ☁️ Nasazení na Wedos VPS (krok za krokem)

> Pozor: obyčejný **Wedos WebHosting (PHP)** tohle NEumí. Potřebuješ **Wedos VPS** (root + SSH).

1. Připoj se na VPS: `ssh root@tvoje-ip`
2. Nainstaluj Docker:
   ```bash
   curl -fsSL https://get.docker.com | sh
   ```
3. Nahraj projekt (nebo `git clone` z GitHubu) a v jeho složce spusť:
   ```bash
   docker build -t yt-mp3 .
   docker run -d --restart always -p 80:8500 yt-mp3
   ```
4. Hotovo — appka běží na **http://tvoje-ip** a můžeš poslat odkaz kamarádům.

**Doména + HTTPS:** nasměruj doménu na IP VPS a před appku dej reverzní proxy
(Nginx nebo [Caddy](https://caddyserver.com/), který HTTPS udělá sám).

### ⚠️ YouTube blokuje servery
YouTube občas odmítne stahování z IP adres datacenter serverů hláškou
*„Sign in to confirm you're not a bot"*. U tebe doma se to nestává, na VPS ano.
Řeší se to předáním cookies z přihlášeného účtu do `yt-dlp` (`--cookies`).
Není to chyba appky, ale obrana YouTube.

---

## 🔒 Právní poznámka
Stahování z YouTube je proti jeho podmínkám. Používej jen pro **osobní** potřebu obsahu,
ke kterému máš práva (vlastní tvorba, díla bez autorské ochrany apod.).
Za použití zodpovídá provozovatel.

## Licence
MIT
