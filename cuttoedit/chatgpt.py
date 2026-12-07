# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Run Cut To Edit for the ChatGPT app (web / desktop) through developer mode.

ChatGPT only talks to MCP servers on a public HTTPS address, while Cut To Edit has to run on your own computer (that is
where your video and the renderer are). So `cuttoedit chatgpt`:

  1. starts the same tools as an HTTP MCP server on 127.0.0.1 only,
  2. opens a free Cloudflare quick tunnel to it (downloads `cloudflared` the first time), and
  3. prints the address to paste into ChatGPT > Settings > Apps > Create.

Safety, because the address is reachable from the internet while it runs:
  - the address contains a long random secret (kept in <CUTTOEDIT_HOME>/chatgpt_token); any other path gets a 404,
  - only the tunnel's host name is accepted (DNS-rebinding protection is on),
  - file access is limited to your usual media folders (Downloads, Desktop, Movies, Videos, Documents, Pictures) and
    Cut To Edit's own data folder,
  - it stops the moment you close the window.
"""
import argparse, os, platform, re, secrets, shutil, subprocess, sys, tarfile, threading, time, urllib.request
from pathlib import Path

from cuttoedit import env

CF_BASE = "https://github.com/cloudflare/cloudflared/releases/latest/download/"
URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def token(reset: bool = False) -> str:
    f = env.HOME / "chatgpt_token"
    if f.exists() and not reset:
        t = f.read_text().strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{24,}", t): return t
    t = secrets.token_urlsafe(24)
    f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t)
    try: os.chmod(f, 0o600)
    except OSError: pass
    return t


def _cf_asset():
    s, m = platform.system(), platform.machine().lower()
    arm = m in ("arm64", "aarch64")
    if s == "Windows": return ("cloudflared-windows-arm64.exe" if arm else "cloudflared-windows-amd64.exe"), "cloudflared.exe"
    if s == "Darwin": return ("cloudflared-darwin-arm64.tgz" if arm else "cloudflared-darwin-amd64.tgz"), "cloudflared"
    return ("cloudflared-linux-arm64" if arm else "cloudflared-linux-amd64"), "cloudflared"


def cloudflared() -> str:
    """Path to cloudflared: the one on PATH, or a copy downloaded once from Cloudflare's GitHub releases."""
    found = shutil.which("cloudflared")
    if found: return found
    asset, name = _cf_asset(); dest = env.HOME / "bin" / name
    if dest.exists(): return str(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"  Downloading Cloudflare tunnel ({asset}), one time only...", flush=True)
    tmp = dest.with_suffix(".part")
    urllib.request.urlretrieve(CF_BASE + asset, tmp)
    if asset.endswith(".tgz"):
        with tarfile.open(tmp) as t:
            m = next(x for x in t.getmembers() if x.name.endswith("cloudflared"))
            with t.extractfile(m) as src, open(dest, "wb") as out: shutil.copyfileobj(src, out)
        tmp.unlink()
    else:
        tmp.replace(dest)
    dest.chmod(0o755)
    return str(dest)


def open_tunnel(port: int, timeout: float = 60):
    """Start a Cloudflare quick tunnel to 127.0.0.1:port. Returns (process, public https URL)."""
    exe = cloudflared()
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    p = subprocess.Popen([exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, creationflags=flags)
    found, log = [], []

    def read():
        for line in p.stdout:
            log.append(line)
            if not found:
                m = URL_RE.search(line)
                if m: found.append(m.group(0))
    threading.Thread(target=read, daemon=True).start()
    end = time.time() + timeout
    while time.time() < end and not found and p.poll() is None: time.sleep(0.2)
    if not found:
        p.terminate()
        raise RuntimeError("couldn't open the Cloudflare tunnel:\n" + "".join(log[-15:]))
    return p, found[0]


def build_app(tok: str, public_host: str | None):
    from mcp.server.transport_security import TransportSecuritySettings
    from cuttoedit import server
    server.enable_http_sandbox()
    hosts = ["127.0.0.1", "localhost", "127.0.0.1:*", "localhost:*"] + ([public_host] if public_host else [])
    sec = TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=hosts,
                                    allowed_origins=["https://chatgpt.com", "https://chat.openai.com",
                                                     "https://platform.openai.com"])
    return server.mcp.streamable_http_app(streamable_http_path=f"/{tok}/mcp", stateless_http=True,
                                          transport_security=sec, host="127.0.0.1")


def banner(url: str):
    line = "=" * 78
    print(f"""
{line}
  CUT TO EDIT IS READY FOR CHATGPT

  Your connector address (keep it private - it works like a password):

     {url}

  In ChatGPT (Plus, Pro, Business, Enterprise or Edu, on the web):
   1. Settings > Security and login (or Apps > Advanced) > turn on Developer mode
   2. Settings > Apps > Create  (or chatgpt.com/plugins > + > Add custom MCP server)
   3. Name: Cut To Edit    URL: the address above    Authentication: No authentication
   4. Tick "I understand", Create, then start a new chat, pick Cut To Edit from the + menu
      and say: "Edit my video with Cut To Edit"

  Keep this window open while you edit. Close it to switch Cut To Edit off.
  Free tunnel addresses change each time you start this - update the connector URL if so.
{line}
""", flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cuttoedit chatgpt", description="Use Cut To Edit from the ChatGPT app.")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--no-tunnel", action="store_true", help="only serve on 127.0.0.1 (bring your own tunnel)")
    ap.add_argument("--public-url", help="the https address of your own tunnel (ngrok, named Cloudflare tunnel...)")
    ap.add_argument("--new-secret", action="store_true", help="make a new secret address (old one stops working)")
    a = ap.parse_args(argv)
    import uvicorn
    tok = token(a.new_secret); proc = None
    if a.public_url:
        from urllib.parse import urlsplit
        u = urlsplit(a.public_url.strip()); base = f"{u.scheme or 'https'}://{u.netloc or u.path.split('/')[0]}"
    elif a.no_tunnel:
        base = f"http://127.0.0.1:{a.port}"
    else:
        print("  Opening a secure tunnel...", flush=True)
        proc, base = open_tunnel(a.port)
    host = re.sub(r"^https?://", "", base).split("/")[0]
    app = build_app(tok, host)
    banner(f"{base}/{tok}/mcp")
    try:
        uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")
    finally:
        if proc: proc.terminate()


if __name__ == "__main__":
    main()
