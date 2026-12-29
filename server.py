"""سيرفر MCP صغير يربط Claude بالـCodespace.
أي أحد معه الرابط يقدر يشغل أوامر هنا: لا ترسله لأحد."""
import os, secrets, signal, subprocess, sys, threading
from pathlib import Path
from mcp.server.fastmcp import FastMCP

PORT = 8000
TOKEN_FILE = Path.home() / ".claude_box_token"   # برا المستودع عشان ما ينرفع
if not TOKEN_FILE.exists():
    TOKEN_FILE.touch(mode=0o600)
    TOKEN_FILE.write_text(secrets.token_urlsafe(32))
TOKEN = TOKEN_FILE.read_text().strip()

mcp = FastMCP("codespace", host="0.0.0.0", port=PORT,
              streamable_http_path=f"/{TOKEN}/mcp", stateless_http=True, json_response=True)

HIDDEN = ("TOKEN", "SECRET", "KEY", "PASSWORD")


@mcp.tool()
def run_command(command: str, timeout: int = 100) -> str:
    """Run a bash command in the codespace and return its output (max 600 s).
    For long jobs use: nohup CMD > job.log 2>&1 &"""
    env = {k: v for k, v in os.environ.items() if not any(h in k.upper() for h in HIDDEN)}
    p = subprocess.Popen(["bash", "-c", command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, errors="replace", env=env, start_new_session=True)
    try:
        out, _ = p.communicate(timeout=max(1, min(timeout, 600)))
        status = f"exit code {p.returncode}"
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate()
        status = "stopped: timeout"
    return f"{out[-20000:]}\n[{status}]"


@mcp.tool()
def write_file(path: str, content: str) -> str:
    """Create or overwrite a text file."""
    f = Path(path).expanduser()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(content, encoding="utf-8")
    return f"saved {f} ({len(content)} characters)"


def make_public(name):
    r = subprocess.run(["gh", "codespace", "ports", "visibility", f"{PORT}:public", "-c", name],
                       capture_output=True, text=True)
    if r.returncode == 0:
        print("\n✅ الـport صار Public\n", flush=True)
    else:
        print(f"\n⚠️ خلّه Public بيدك: تبويب PORTS ثم {PORT} ثم Port Visibility ثم Public\n", flush=True)


if __name__ == "__main__":
    name = os.environ.get("CODESPACE_NAME")
    domain = os.environ.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
    base = f"https://{name}-{PORT}.{domain}" if name else f"http://127.0.0.1:{PORT}"
    print("\nالرابط السري (حطه في Claude بس):\n")
    print(f"{base}/{TOKEN}/mcp\n", flush=True)
    if name:
        threading.Timer(5, make_public, [name]).start()   # بعد ما يشتغل السيرفر
    mcp.run(transport="streamable-http")
