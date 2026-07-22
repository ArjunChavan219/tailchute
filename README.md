<div align="center">

<img src="docs/logo.svg" width="64" alt="">

# tailchute

**Paste screenshots and drop files straight into a remote Claude Code session.**

[![License: MIT](https://img.shields.io/badge/license-MIT-3B6FD4.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3B6FD4)](https://www.python.org/)
[![Single file](https://img.shields.io/badge/install-single%20file-3B6FD4)](tailchute.py)
[![Tests](https://img.shields.io/badge/tests-8%20passing-3B6FD4)](test_tailchute.py)

<img src="docs/screenshot.png" width="760" alt="tailchute in a browser: a paste-drop-or-click zone above a dropped file's absolute path with a copy button">

</div>

---

## The problem

Claude Code runs on one machine. You're sitting at another.

Over a Tailscale SSH session that works beautifully for code — and falls apart the
moment you want to show Claude a screenshot. On macOS, <kbd>⌘</kbd><kbd>⌃</kbd><kbd>⇧</kbd><kbd>4</kbd>
copies the image to your **clipboard**. There is no file. So there is nothing for
Taildrop to send.

The workaround is a small ritual you repeat all day:

> screenshot to a file → Taildrop it → it lands in `~/Downloads` → find it →
> type the absolute path into your prompt → remember to delete it later

Taildrop moves files, and only ever into `~/Downloads`. It can't help with something
that only exists on a clipboard, and it can't put anything where your project actually is.

## The fix

<div align="center">

<kbd>⌘</kbd><kbd>⌃</kbd><kbd>⇧</kbd><kbd>4</kbd> &nbsp;→&nbsp; <kbd>⌘</kbd><kbd>V</kbd> on the page &nbsp;→&nbsp; <kbd>⌘</kbd><kbd>V</kbd> in your prompt

</div>

The screenshot uploads to the machine running Claude Code, lands in a directory you
choose, and its absolute path is copied to your clipboard automatically.

No file to name. No `~/Downloads`. No path to type. Nothing to clean up later.

Documents, PDFs, decks and everything else work the same way — drag them in, or tap to
browse from your phone.

## Why "tailchute"

Because it's built for [Tailscale](https://tailscale.com/), and it's named after the
gap it fills.

**Taildrop** is the drop — it moves a *file* between devices and puts it in `~/Downloads`.
**tailchute** is the chute — it takes whatever you have, including a clipboard image that
was never a file, and delivers it exactly where your session is working.

This is written for, and tested on, Tailscale. It should work over any private network
that lets one machine reach a port on another, but Tailscale is the setup it was built
around and the only one it's been verified on.

## Quick start

On the machine where Claude Code lives:

```sh
uv run tailchute.py
```

```
tailchute 0.1.0 → /Users/you/tailchute

  http://localhost:8787
  http://your-machine.tailnet.ts.net:8787   ← open this from your other devices
```

It detects your MagicDNS name and prints the URL, so you can copy it straight across.

That's the entire install. [uv](https://docs.astral.sh/uv/) reads the dependencies out of
the script header — no virtualenv, nothing to `pip install`. It's one file; you can copy
`tailchute.py` onto a machine on its own and run it.

## Options

| Flag | Default | What it does |
|---|---|---|
| `--dir` | `~/tailchute` | Where drops land. Point it at a project. |
| `--port` | `8787` | Port to listen on. |
| `--host` | `0.0.0.0` | Reachable across your tailnet. `127.0.0.1` for local only. |
| `--version` | | Print the version. |

One alias per project keeps it to a single word:

```sh
alias chute-foo='uv run ~/Projects/tailchute/tailchute.py --dir ~/Projects/foo/inbox'
```

## Where files land

```
~/tailchute/2026-07-22/160130-paste.png
~/tailchute/2026-07-22/151158-quarterly-deck.pptx
            └─ date ─┘ └time┘ └── name ──┘
```

Date-foldered, timestamp-prefixed, and **never overwritten** — a second `paste.png` in
the same second becomes `paste-2.png`. Names coming from the browser are reduced to a
single path segment, so a hostile filename can't escape the drop directory.

## Keeping it running

<details>
<summary>macOS — launchd agent</summary>

Save as `~/Library/LaunchAgents/com.tailchute.plist` (replace `YOU`), then
`launchctl load ~/Library/LaunchAgents/com.tailchute.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.tailchute</string>
  <key>ProgramArguments</key>
  <array>
    <string>/opt/homebrew/bin/uv</string>
    <string>run</string>
    <string>/Users/YOU/Projects/tailchute/tailchute.py</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>/tmp/tailchute.log</string>
  <key>StandardErrorPath</key><string>/tmp/tailchute.log</string>
</dict>
</plist>
```

</details>

<details>
<summary>Linux — systemd user unit</summary>

Save as `~/.config/systemd/user/tailchute.service`, then
`systemctl --user enable --now tailchute`:

```ini
[Unit]
Description=tailchute

[Service]
ExecStart=%h/.local/bin/uv run %h/Projects/tailchute/tailchute.py
Restart=always

[Install]
WantedBy=default.target
```

</details>

## Security

**tailchute has no authentication.** Anyone who can reach the port can write files into
that directory. That's a deliberate trade for a tool this small, and it means:

- Keep it on your tailnet, or use `--host 127.0.0.1`.
- **Never expose it to the public internet.**
- Prefer a disposable `--dir` over pointing it at your home directory.

Filenames are sanitised against path traversal — `../` and absolute paths cannot escape
the drop directory — and there is no execution path anywhere: files are written, never run.

## Development

```sh
uv run test_tailchute.py     # 8 tests, no setup
```

They cover filename sanitisation, collision handling, binary round-tripping, the
absolute-path guarantee, and the rule that `/recent` never hands back a path that has
since been deleted from disk.

## Notes

- Clipboard copy-back prefers `navigator.clipboard` and falls back to `execCommand`,
  because a plain-HTTP origin isn't a secure context and the modern API is blocked there.
  Serving over HTTPS — `tailscale serve`, for instance — enables the modern path.
- The interface borrows Tailscale's palette and typography so it doesn't feel foreign
  next to the rest of your tailnet, and follows your system light/dark setting.
  **Not affiliated with or endorsed by Tailscale.**

## License

MIT — see [LICENSE](LICENSE).

<div align="center"><sub>Built by Arjun Chavan</sub></div>
