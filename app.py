#!/usr/bin/env python3
"""YouTube -> MP3: jednoduchý webový server (bez extra závislostí).

Dva režimy:
  1) Odkazy   – vlož jeden nebo víc odkazů na videa.
  2) Playlist – vlož odkaz na celý playlist a stáhnou se všechny skladby.
MP3 se ukládají rovnou do zvolené složky.
Potřebuje nainstalované `yt-dlp` a `ffmpeg`.
"""

import http.server
import socketserver
import subprocess
import tempfile
import shutil
import json
import os
import glob
import urllib.parse

# Na cloud hostingu (Render, Railway, Fly...) se port předává přes proměnnou PORT.
PORT = int(os.environ.get("PORT", "8500"))
HOST = "0.0.0.0"

# Kam se defaultně ukládají MP3 (dá se změnit ve webu).
DEFAULT_FOLDER = os.path.expanduser("~/Desktop/MP3")


def download_mp3(url, folder):
    """Stáhne jedno video jako MP3 do složky. Vrací (True, nazev) nebo (False, chyba)."""
    if not url:
        return False, "Chybí odkaz."
    folder = os.path.expanduser(folder) if folder else DEFAULT_FOLDER
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError as e:
        return False, f"Nelze vytvořit složku: {e}"

    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "%(title)s.%(ext)s")
        cmd = [
            "yt-dlp",
            "-x", "--audio-format", "mp3",
            "--audio-quality", "0",
            "--no-playlist",
            "-o", out,
            "--", url,
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        except subprocess.TimeoutExpired:
            return False, "Vypršel časový limit."
        except FileNotFoundError:
            return False, "Na serveru chybí yt-dlp."
        if proc.returncode != 0:
            tail = (proc.stderr or "neznámá chyba").strip().splitlines()
            return False, tail[-1] if tail else "Stažení selhalo."

        files = glob.glob(os.path.join(tmp, "*.mp3"))
        if not files:
            return False, "MP3 se nepodařilo vytvořit."

        src = files[0]
        name = os.path.basename(src)
        base, ext = os.path.splitext(name)
        dest = os.path.join(folder, name)
        i = 1
        while os.path.exists(dest):
            dest = os.path.join(folder, f"{base} ({i}){ext}")
            i += 1
        try:
            shutil.move(src, dest)
        except OSError as e:
            return False, f"Nelze uložit: {e}"
        return True, os.path.basename(dest)


def playlist_entries(url):
    """Vrátí seznam (id, titulek) skladeb v playlistu. Při chybě vrací ([], chyba)."""
    cmd = ["yt-dlp", "--flat-playlist", "--print", "%(id)s\t%(title)s", "--", url]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return [], "Vypršel časový limit při načítání playlistu."
    except FileNotFoundError:
        return [], "Na serveru chybí yt-dlp."
    if proc.returncode != 0:
        tail = (proc.stderr or "neznámá chyba").strip().splitlines()
        return [], tail[-1] if tail else "Playlist se nepodařilo načíst."
    entries = []
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        vid, _, title = line.partition("\t")
        entries.append((vid.strip(), title.strip() or vid.strip()))
    return entries, None


PAGE = r"""<!doctype html>
<html lang="cs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>YouTube → MP3</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  :root {
    --accent: #8b5cf6; --accent2: #ec4899;
    --card: rgba(255,255,255,.06); --border: rgba(255,255,255,.12);
    --text: #f1f5f9; --muted: #94a3b8; --field: rgba(0,0,0,.25);
  }
  html, body { min-height: 100%; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
    color: var(--text);
    display: flex; align-items: flex-start; justify-content: center;
    min-height: 100vh; padding: 40px 20px;
    background: linear-gradient(-45deg, #0b1020, #1a1035, #2a1245, #0f172a);
    background-size: 400% 400%; animation: gradient 18s ease infinite;
  }
  @keyframes gradient { 0%{background-position:0% 50%} 50%{background-position:100% 50%} 100%{background-position:0% 50%} }
  .blob { position: fixed; border-radius: 50%; filter: blur(70px); opacity: .45; z-index: 0;
    animation: float 20s ease-in-out infinite; pointer-events: none; }
  .blob.a { width: 340px; height: 340px; background: #8b5cf6; top: -80px; left: -60px; }
  .blob.b { width: 300px; height: 300px; background: #ec4899; bottom: -90px; right: -70px; animation-delay: -7s; }
  @keyframes float { 0%,100%{transform:translate(0,0) scale(1)} 50%{transform:translate(30px,-40px) scale(1.15)} }
  .card { position: relative; z-index: 1; background: var(--card);
    backdrop-filter: blur(20px) saturate(140%); -webkit-backdrop-filter: blur(20px) saturate(140%);
    border: 1px solid var(--border); padding: 40px 36px; border-radius: 24px;
    width: 100%; max-width: 560px; box-shadow: 0 20px 60px rgba(0,0,0,.45);
    animation: rise .6s cubic-bezier(.2,.8,.2,1); }
  @keyframes rise { from{opacity:0;transform:translateY(20px)} to{opacity:1;transform:none} }
  .head { display: flex; align-items: center; gap: 14px; margin-bottom: 6px; }
  .logo { width: 54px; height: 54px; border-radius: 16px; flex: none;
    display: flex; align-items: center; justify-content: center; font-size: 28px;
    background: linear-gradient(135deg, var(--accent), var(--accent2)); box-shadow: 0 10px 30px rgba(139,92,246,.4); }
  h1 { font-size: 24px; font-weight: 700; letter-spacing: -.5px; }
  p.sub { color: var(--muted); font-size: 13px; margin-top: 2px; }
  label { display: block; font-size: 12px; color: var(--muted); margin: 22px 0 7px; font-weight: 600; text-transform: uppercase; letter-spacing: .5px; }
  input { width: 100%; padding: 13px 14px; border-radius: 12px; border: 1px solid var(--border);
    background: var(--field); color: var(--text); font-size: 14px; transition: border-color .2s, box-shadow .2s; }
  input::placeholder { color: #64748b; }
  input:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px rgba(139,92,246,.22); }
  .tabs { display: flex; gap: 8px; margin-top: 22px; background: rgba(0,0,0,.2); padding: 5px; border-radius: 13px; }
  .tab { flex: 1; padding: 11px; border: none; border-radius: 9px; background: none; color: var(--muted);
    font-size: 14px; font-weight: 600; cursor: pointer; transition: background .2s, color .2s; }
  .tab.active { background: linear-gradient(135deg, var(--accent), var(--accent2)); color: #fff; box-shadow: 0 6px 16px rgba(139,92,246,.35); }
  .row { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }
  .row input { flex: 1; }
  .dot { width: 20px; flex: none; text-align: center; font-size: 15px; }
  .rm { flex: none; width: 30px; height: 30px; border-radius: 8px; cursor: pointer;
    background: rgba(255,255,255,.06); border: 1px solid var(--border); color: var(--muted);
    font-size: 16px; line-height: 1; transition: background .15s, color .15s; }
  .rm:hover { background: rgba(244,63,94,.18); color: #fb7185; }
  .addbtn { background: none; border: 1px dashed var(--border); color: var(--muted); padding: 10px;
    border-radius: 12px; width: 100%; cursor: pointer; font-size: 13px; transition: border-color .2s, color .2s; margin-top: 2px; }
  .addbtn:hover { border-color: var(--accent); color: var(--text); }
  .hint { font-size: 12px; color: var(--muted); margin-top: 8px; line-height: 1.5; }
  .go { width: 100%; padding: 15px; border: none; border-radius: 13px; margin-top: 22px;
    background: linear-gradient(135deg, var(--accent), var(--accent2)); color: white; font-size: 16px; font-weight: 700; cursor: pointer;
    display: flex; align-items: center; justify-content: center; gap: 9px;
    transition: transform .12s, box-shadow .2s, opacity .2s; box-shadow: 0 8px 24px rgba(139,92,246,.35); }
  .go:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 12px 30px rgba(139,92,246,.5); }
  .go:disabled { opacity: .6; cursor: not-allowed; }
  .spinner { width: 18px; height: 18px; border: 2.5px solid rgba(255,255,255,.35); border-top-color: #fff;
    border-radius: 50%; animation: spin .7s linear infinite; display: none; }
  @keyframes spin { to { transform: rotate(360deg); } }
  #plprogress { margin-top: 14px; max-height: 260px; overflow-y: auto; }
  .plhead { font-size: 13px; color: var(--muted); margin-bottom: 8px; font-weight: 600; }
  .plitem { font-size: 13px; padding: 6px 0; border-top: 1px solid rgba(255,255,255,.06);
    display: flex; gap: 8px; align-items: baseline; }
  .plitem .idx { color: var(--muted); flex: none; }
  .plitem .ttl { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  #summary { margin-top: 18px; font-size: 14px; text-align: center; min-height: 20px; }
  .err { color: #fb7185; }
  .ok { color: #4ade80; }
  footer { margin-top: 24px; text-align: center; font-size: 12px; color: #64748b; line-height: 1.6; }
</style>
</head>
<body>
  <div class="blob a"></div>
  <div class="blob b"></div>
  <div class="card">
    <div class="head">
      <div class="logo">🎵</div>
      <div>
        <h1>YouTube → MP3</h1>
        <p class="sub">Ulož skladby jako MP3 rovnou do složky.</p>
      </div>
    </div>

    <label>📁 Ukládat do složky</label>
    <input id="folder" type="text" value="__FOLDER__" placeholder="~/Desktop/MP3">

    <div class="tabs">
      <button class="tab active" id="tab-links" onclick="setMode('links')">🔗 Odkazy</button>
      <button class="tab" id="tab-playlist" onclick="setMode('playlist')">📃 Playlist</button>
    </div>

    <!-- REŽIM: jednotlivé odkazy -->
    <div id="panel-links">
      <label>Odkazy z YouTube</label>
      <div id="rows"></div>
      <button class="addbtn" onclick="addRow()">+ přidat další odkaz</button>
    </div>

    <!-- REŽIM: playlist -->
    <div id="panel-playlist" style="display:none">
      <label>Odkaz na playlist</label>
      <input id="plurl" type="text" placeholder="https://www.youtube.com/playlist?list=...">
      <p class="hint">Vlož odkaz na celý playlist — stáhnou se všechny skladby po sobě.</p>
      <div id="plprogress"></div>
    </div>

    <button class="go" id="go" onclick="go()">
      <span class="spinner" id="spin"></span>
      <span id="goText">Stáhnout vše</span>
    </button>
    <div id="summary"></div>
    <footer>Ukládá se přímo do zvolené složky v tvém počítači.<br>Jen pro osobní použití obsahu, ke kterému máš práva.</footer>
  </div>
<script>
const rowsEl = document.getElementById('rows');
const go_ = document.getElementById('go');
const spin = document.getElementById('spin');
const goText = document.getElementById('goText');
const summary = document.getElementById('summary');
const folderEl = document.getElementById('folder');
const plurlEl = document.getElementById('plurl');
const plprogress = document.getElementById('plprogress');
let mode = 'links';

function setMode(m) {
  mode = m;
  document.getElementById('tab-links').classList.toggle('active', m === 'links');
  document.getElementById('tab-playlist').classList.toggle('active', m === 'playlist');
  document.getElementById('panel-links').style.display = m === 'links' ? '' : 'none';
  document.getElementById('panel-playlist').style.display = m === 'playlist' ? '' : 'none';
  summary.textContent = '';
}

function addRow(value = '') {
  const row = document.createElement('div');
  row.className = 'row';
  row.innerHTML =
    '<span class="dot"></span>' +
    '<input type="text" class="url" placeholder="https://www.youtube.com/watch?v=...">' +
    '<button class="rm" title="Odebrat" onclick="this.parentElement.remove()">×</button>';
  row.querySelector('input').value = value;
  rowsEl.appendChild(row);
}
addRow(); addRow(); addRow();

function setLoading(on) {
  go_.disabled = on;
  spin.style.display = on ? 'block' : 'none';
  goText.textContent = on ? 'Zpracovávám…' : 'Stáhnout vše';
}

function go() { mode === 'playlist' ? goPlaylist() : goLinks(); }

async function goLinks() {
  const folder = folderEl.value.trim();
  const rows = [...rowsEl.querySelectorAll('.row')].filter(r => r.querySelector('.url').value.trim());
  if (!rows.length) { summary.className='err'; summary.textContent='Vlož aspoň jeden odkaz.'; return; }
  setLoading(true); summary.className=''; summary.textContent='';
  let ok = 0, fail = 0;
  for (const row of rows) {
    const input = row.querySelector('.url');
    const dot = row.querySelector('.dot');
    dot.textContent = '⏳'; input.disabled = true;
    try {
      const resp = await fetch('/save?url=' + encodeURIComponent(input.value.trim()) + '&folder=' + encodeURIComponent(folder));
      const data = await resp.json();
      if (data.ok) { dot.textContent='✅'; dot.title=data.name; ok++; }
      else { dot.textContent='❌'; dot.title=data.error||'chyba'; fail++; }
    } catch (e) { dot.textContent='❌'; dot.title=e.message; fail++; }
  }
  setLoading(false);
  summary.className = fail ? 'err' : 'ok';
  summary.textContent = '✅ Hotovo: ' + ok + ' MP3' + (fail ? ('  •  ❌ ' + fail + ' selhalo') : '  uloženo.');
}

async function goPlaylist() {
  const folder = folderEl.value.trim();
  const url = plurlEl.value.trim();
  if (!url) { summary.className='err'; summary.textContent='Vlož odkaz na playlist.'; return; }
  setLoading(true); summary.className=''; summary.textContent='';
  plprogress.innerHTML = '<div class="plhead">⏳ Načítám playlist…</div>';
  let ok = 0, fail = 0, total = 0;
  try {
    const resp = await fetch('/playlist?url=' + encodeURIComponent(url) + '&folder=' + encodeURIComponent(folder));
    const reader = resp.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let nl;
      while ((nl = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, nl); buf = buf.slice(nl + 1);
        if (!line.trim()) continue;
        const ev = JSON.parse(line);
        if (ev.type === 'start') {
          total = ev.total;
          plprogress.innerHTML = '<div class="plhead">Skladby: 0/' + total + '</div>';
        } else if (ev.type === 'item') {
          if (ev.ok) ok++; else fail++;
          plprogress.querySelector('.plhead').textContent = 'Skladby: ' + (ok + fail) + '/' + total;
          const div = document.createElement('div');
          div.className = 'plitem';
          div.innerHTML = '<span class="idx">' + (ev.ok ? '✅' : '❌') + ' ' + ev.index + '.</span>' +
                          '<span class="ttl">' + (ev.title || '') + '</span>';
          if (!ev.ok) div.title = ev.error || 'chyba';
          plprogress.appendChild(div);
          plprogress.scrollTop = plprogress.scrollHeight;
        } else if (ev.type === 'error') {
          summary.className = 'err'; summary.textContent = '❌ ' + ev.error;
        }
      }
    }
  } catch (e) { summary.className='err'; summary.textContent = '❌ ' + e.message; }
  setLoading(false);
  if (total) {
    summary.className = fail ? 'err' : 'ok';
    summary.textContent = '✅ Hotovo: ' + ok + ' MP3' + (fail ? ('  •  ❌ ' + fail + ' selhalo') : '  uloženo.');
  }
}
</script>
</body>
</html>
"""


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # tichý log

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/":
            self._send_page()
            return
        if parsed.path in ("/health", "/healthz"):
            self._text("ok", code=200)
            return
        qs = urllib.parse.parse_qs(parsed.query)
        url = (qs.get("url") or [""])[0].strip()
        folder = (qs.get("folder") or [""])[0].strip()
        if parsed.path == "/save":
            ok, res = download_mp3(url, folder)
            self._json({"ok": ok, "name": res} if ok else {"ok": False, "error": res})
            return
        if parsed.path == "/playlist":
            self._playlist(url, folder)
            return
        self.send_response(404)
        self.end_headers()

    def _send_page(self):
        html = PAGE.replace("__FOLDER__", DEFAULT_FOLDER)
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _text(self, msg, code=200):
        body = msg.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _playlist(self, url, folder):
        """Postupně stáhne celý playlist a průběžně streamuje JSON řádky."""
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()

        def emit(obj):
            # při odpojení klienta vyhodí výjimku a stahování se ukončí
            self.wfile.write((json.dumps(obj) + "\n").encode("utf-8"))
            self.wfile.flush()

        try:
            if not url:
                emit({"type": "error", "error": "Chybí odkaz na playlist."})
                return
            entries, err = playlist_entries(url)
            if err:
                emit({"type": "error", "error": err})
                return
            if not entries:
                emit({"type": "error", "error": "Playlist je prázdný nebo nedostupný."})
                return
            emit({"type": "start", "total": len(entries)})
            for i, (vid, title) in enumerate(entries, 1):
                vurl = f"https://www.youtube.com/watch?v={vid}"
                ok, res = download_mp3(vurl, folder)
                emit({
                    "type": "item", "index": i, "total": len(entries),
                    "title": title, "ok": ok,
                    **({} if ok else {"error": res}),
                })
            emit({"type": "done"})
        except (BrokenPipeError, ConnectionResetError):
            return  # klient zavřel stránku – končíme


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


if __name__ == "__main__":
    with ThreadingHTTPServer((HOST, PORT), Handler) as httpd:
        print(f"✅ Bĕží na  http://localhost:{PORT}")
        print(f"   MP3 se ukládají do:  {DEFAULT_FOLDER}")
        print("   (zastavíš stiskem Ctrl+C)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nUkončeno.")
