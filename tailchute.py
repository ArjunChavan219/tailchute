#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "fastapi",
#     "uvicorn",
#     "python-multipart",
# ]
# ///
"""
tailchute — drop files and pasted screenshots straight into a remote Claude Code session.

Run it on the machine where Claude Code lives. Open the URL from any other device
on your tailnet, paste or drag, and the file lands in a directory you control —
with the absolute path handed back, ready to paste into your prompt.

    uv run tailchute.py
    uv run tailchute.py --dir ~/Projects/foo/inbox --port 8787
"""

from __future__ import annotations

import argparse
import json
import re
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import uvicorn
from fastapi import FastAPI, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse

__version__ = "0.1.0"

DROP_DIR = Path.home() / "tailchute"
MAX_RECENT = 12

recent: list[dict[str, str]] = []
app = FastAPI(title="tailchute")


def tailnet_host() -> str | None:
    """This machine's MagicDNS name, so we can print a URL you can actually click.

    Returns None whenever Tailscale isn't installed, isn't running, or isn't using
    MagicDNS — all of which are fine, they just mean we stay quiet about it.
    """
    try:
        out = subprocess.run(
            ["tailscale", "status", "--json"],
            capture_output=True, text=True, timeout=3, check=True,
        ).stdout
        name = json.loads(out).get("Self", {}).get("DNSName", "").rstrip(".")
        return name or None
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, AttributeError):
        return None


def port_is_free(host: str, port: int) -> bool:
    """Check before uvicorn does, so we can fail with advice instead of a stack trace."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port))
            return True
        except OSError:
            return False


def safe_name(name: str) -> str:
    """Reduce an arbitrary client-supplied filename to a single safe path segment."""
    name = Path(name).name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name).strip("._")
    return name or "drop"


def destination(name: str) -> Path:
    """Date-foldered, timestamp-prefixed, never overwrites."""
    now = datetime.now()
    folder = DROP_DIR / now.strftime("%Y-%m-%d")
    folder.mkdir(parents=True, exist_ok=True)

    stem = f"{now.strftime('%H%M%S')}-{safe_name(name)}"
    path = folder / stem
    counter = 2
    while path.exists():
        path = folder / f"{Path(stem).stem}-{counter}{Path(stem).suffix}"
        counter += 1
    return path


@app.post("/drop")
async def drop(file: UploadFile):
    path = destination(file.filename or "drop")
    path.write_bytes(await file.read())

    size_kb = max(1, path.stat().st_size // 1024)
    print(f"  ↓ {path}  ({size_kb} KB)", flush=True)

    entry = {
        "path": str(path),
        "name": path.name,
        "size": f"{size_kb} KB",
        "at": datetime.now().strftime("%H:%M:%S"),
    }
    recent.insert(0, entry)
    del recent[MAX_RECENT:]
    return JSONResponse(entry)


@app.get("/recent")
async def list_recent():
    """Only report drops still on disk — the list must never hand back a dead path."""
    live = [e for e in recent if Path(e["path"]).exists()]
    recent[:] = live
    return JSONResponse(live)


@app.get("/", response_class=HTMLResponse)
async def index():
    return PAGE.replace("__DROP_DIR__", str(DROP_DIR))


# Palette and type follow tailscale.com: warm neutrals (#F9F7F6 / #2E2D2D / #EEEBEA),
# a periwinkle accent (#ADC7FC), Inter for text, monospace for paths. The dot grid is
# a nod to their mark, drawn here rather than lifted.
PAGE = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>tailchute</title>
<style>
  :root {
    color-scheme: light dark;
    --bg: #F9F7F6;
    --panel: #FFFFFF;
    --ink: #2E2D2D;
    --ink-soft: #5C5C5C;
    --ink-faint: #7F7F7F;
    --line: #DEDAD8;
    --accent: #3B6FD4;
    --hot: #EEF3FE;
    --fail: #BF3F3F;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #181717;
      --panel: #232222;
      --ink: #EEEBEA;
      --ink-soft: #BCBCBC;
      --ink-faint: #7F7F7F;
      --line: #3A3838;
      --accent: #ADC7FC;
      --hot: #2A2E38;
      --fail: #DD9B9B;
    }
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 3rem 1.25rem; min-height: 100vh;
    font: 15px/1.6 Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    background: var(--bg); color: var(--ink);
    -webkit-font-smoothing: antialiased;
  }
  main { max-width: 660px; margin: 0 auto; }

  header { display: flex; align-items: center; gap: .7rem; margin-bottom: .3rem; }
  header svg { flex: none; }
  h1 { font-size: 1.25rem; font-weight: 600; letter-spacing: -.015em; margin: 0; }
  .sub {
    color: var(--ink-faint); margin: 0 0 2rem; font-size: 13px; word-break: break-all;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  }

  #zone {
    border: 1.5px dashed var(--line); border-radius: 14px; padding: 3.5rem 1.5rem;
    text-align: center; color: var(--ink-soft); cursor: pointer; background: var(--panel);
    transition: border-color .15s, background .15s;
  }
  #zone:hover, #zone.hot { border-color: var(--accent); background: var(--hot); }
  #zone:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
  #zone strong { display: block; color: var(--ink); font-size: 16px; font-weight: 600; margin-bottom: .45rem; }
  #zone span { font-size: 13.5px; }
  kbd {
    background: var(--bg); border: 1px solid var(--line); border-bottom-width: 2px;
    border-radius: 5px; padding: .1rem .4rem; font-size: 12px; font-family: inherit; color: var(--ink);
  }

  #list { margin-top: 1.5rem; display: flex; flex-direction: column; gap: .5rem; }
  .row {
    display: flex; align-items: center; gap: .8rem; padding: .65rem .85rem;
    background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
  }
  .row .path {
    flex: 1; min-width: 0; overflow-x: auto; white-space: nowrap;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    font-size: 12.5px; color: var(--ink); scrollbar-width: thin;
  }
  .row .meta { color: var(--ink-faint); font-size: 12px; white-space: nowrap; }
  .row.fail .path { color: var(--fail); }

  button {
    font: inherit; font-size: 12.5px; font-weight: 500; padding: .32rem .75rem; cursor: pointer;
    background: var(--bg); color: var(--ink-soft);
    border: 1px solid var(--line); border-radius: 7px; transition: .15s;
  }
  button:hover { border-color: var(--accent); color: var(--accent); }
  button.ok { border-color: var(--accent); color: var(--accent); background: var(--hot); }

  #hint { margin-top: 1.75rem; color: var(--ink-faint); font-size: 12.5px; text-align: center; }
</style>
</head>
<body>
<main>
  <header>
    <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">
      <g fill="currentColor">
        <circle cx="3.5"  cy="3.5"  r="2.6" opacity=".25"/>
        <circle cx="11"   cy="3.5"  r="2.6"/>
        <circle cx="18.5" cy="3.5"  r="2.6" opacity=".25"/>
        <circle cx="3.5"  cy="11"   r="2.6"/>
        <circle cx="11"   cy="11"   r="2.6"/>
        <circle cx="18.5" cy="11"   r="2.6"/>
        <circle cx="3.5"  cy="18.5" r="2.6" opacity=".25"/>
        <circle cx="11"   cy="18.5" r="2.6"/>
        <circle cx="18.5" cy="18.5" r="2.6" opacity=".25"/>
      </g>
    </svg>
    <h1>tailchute</h1>
  </header>
  <p class="sub">__DROP_DIR__</p>

  <div id="zone" tabindex="0">
    <strong>Paste, drop, or click</strong>
    <span><kbd>&#8984;V</kbd> a screenshot &middot; drag a file &middot; tap to browse</span>
  </div>
  <input id="picker" type="file" multiple hidden>

  <div id="list"></div>
  <p id="hint">Path is copied automatically &mdash; paste it straight into your prompt.</p>
</main>

<script>
const zone = document.getElementById('zone');
const picker = document.getElementById('picker');
const list = document.getElementById('list');

zone.addEventListener('click', () => picker.click());
zone.addEventListener('keydown', e => {
  if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); picker.click(); }
});
picker.addEventListener('change', () => { send([...picker.files]); picker.value = ''; });

for (const evt of ['dragenter', 'dragover']) {
  zone.addEventListener(evt, e => { e.preventDefault(); zone.classList.add('hot'); });
}
for (const evt of ['dragleave', 'drop']) {
  zone.addEventListener(evt, e => { e.preventDefault(); zone.classList.remove('hot'); });
}
zone.addEventListener('drop', e => send([...e.dataTransfer.files]));

// The whole point: a pasted screenshot never touches the filesystem.
document.addEventListener('paste', e => {
  const files = [...(e.clipboardData?.files || [])];
  if (files.length) { e.preventDefault(); send(files); }
});

async function send(files) {
  for (const file of files) {
    // Clipboard images arrive unnamed or as "image.png"; the server does the timestamping.
    const generic = !file.name || file.name === 'image.png';
    const named = generic
      ? new File([file], `paste.${file.type.split('/')[1] || 'png'}`, { type: file.type })
      : file;

    // Show the row before uploading, so a big file doesn't look like nothing happened.
    const row = addRow();
    row.path.textContent = named.name;
    row.meta.textContent = 'uploading…';

    const body = new FormData();
    body.append('file', named);
    try {
      const res = await fetch('/drop', { method: 'POST', body });
      if (!res.ok) throw new Error(res.statusText);
      settle(row, await res.json(), true);
    } catch (err) {
      row.el.classList.add('fail');
      row.path.textContent = named.name + ' — ' + err.message;
      row.meta.textContent = 'failed';
    }
  }
}

function addRow() {
  const el = document.createElement('div');
  el.className = 'row';
  const path = document.createElement('div');
  path.className = 'path';
  const meta = document.createElement('div');
  meta.className = 'meta';
  el.append(path, meta);
  list.prepend(el);
  return { el, path, meta };
}

function settle(row, entry, copyIt) {
  row.path.textContent = entry.path;
  row.meta.textContent = [entry.size, entry.at].filter(Boolean).join(' · ');

  const btn = document.createElement('button');
  btn.textContent = 'copy';
  btn.onclick = () => copy(entry.path, btn);
  row.el.append(btn);

  if (copyIt) copy(entry.path, btn);
}

// navigator.clipboard needs a secure context; plain HTTP over a tailnet is not one,
// so fall back to the legacy path rather than silently doing nothing.
function copy(text, btn) {
  const done = () => {
    btn.textContent = 'copied'; btn.classList.add('ok');
    setTimeout(() => { btn.textContent = 'copy'; btn.classList.remove('ok'); }, 1400);
  };
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(() => legacy(text, done));
  } else {
    legacy(text, done);
  }
}

function legacy(text, done) {
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
  document.body.append(ta);
  ta.select();
  try { document.execCommand('copy'); done(); } catch {}
  ta.remove();
}

fetch('/recent').then(r => r.json()).then(rows => rows.reverse().forEach(r => settle(addRow(), r, false)));
</script>
</body>
</html>
"""


def main() -> None:
    global DROP_DIR

    parser = argparse.ArgumentParser(
        prog="tailchute",
        description="Drop files and pasted screenshots into a remote Claude Code session.",
    )
    parser.add_argument("--dir", type=Path, default=DROP_DIR, help="where drops land (default: ~/tailchute)")
    parser.add_argument("--port", type=int, default=8787, help="port to listen on (default: 8787)")
    parser.add_argument("--host", default="0.0.0.0", help="0.0.0.0 to reach it across your tailnet")
    parser.add_argument("--version", action="version", version=f"tailchute {__version__}")
    args = parser.parse_args()

    DROP_DIR = args.dir.expanduser().resolve()
    try:
        DROP_DIR.mkdir(parents=True, exist_ok=True)
    except OSError as err:
        sys.exit(f"tailchute: cannot use {DROP_DIR} — {err}")

    # uvicorn swallows a bind failure and exits before we could explain it, so check first.
    if not port_is_free(args.host, args.port):
        sys.exit(f"tailchute: port {args.port} is already in use. Try --port {args.port + 1}")

    lines = [f"tailchute {__version__} → {DROP_DIR}", "", f"  http://localhost:{args.port}"]
    if args.host != "127.0.0.1" and (host := tailnet_host()):
        lines.append(f"  http://{host}:{args.port}   ← open this from your other devices")

    # flush: uvicorn.run blocks forever, so a block-buffered stdout (a log file under
    # launchd, a pipe) would otherwise never show this at all.
    print("\n".join(lines) + "\n", flush=True)

    try:
        uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
