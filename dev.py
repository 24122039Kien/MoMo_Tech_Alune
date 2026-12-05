"""
Run Backend (FastAPI) and Frontend (Next.js) concurrently in a single terminal.

Usage (from the repo root):
    python dev.py
    python dev.py --web-port 3001 --api-port 8000

If the default ports (3000 / 8000) are busy, the script automatically finds the next free
port and syncs ALLOWED_ORIGINS + NEXT_PUBLIC_API_URL for the dev session.
Press Ctrl+C to stop both servers.
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
WEB_DIR = ROOT / "web"


def _is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.3)
        return sock.connect_ex((host, port)) == 0


def _get_lan_ip() -> str | None:
    """Find the LAN IPv4 address for accessing from a phone on the same Wi-Fi."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    return None


def _pick_free_port(preferred: int, max_tries: int = 20) -> int:
    for offset in range(max_tries):
        candidate = preferred + offset
        if not _is_port_in_use(candidate):
            return candidate
    return preferred


def _find_backend_python() -> str:
    """Prefer Python inside backend/.venv (supports both Windows Scripts/ and Unix/MSYS bin/)."""
    candidates = [
        BACKEND_DIR / ".venv" / "Scripts" / "python.exe",
        BACKEND_DIR / ".venv" / "bin" / "python.exe",
        BACKEND_DIR / ".venv" / "bin" / "python",
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return sys.executable


def _ensure_env_files() -> None:
    """Auto-copy .env / .env.local from .example files if missing."""
    pairs = [
        (BACKEND_DIR / ".env.example", BACKEND_DIR / ".env"),
        (WEB_DIR / ".env.example", WEB_DIR / ".env.local"),
    ]
    for src, dst in pairs:
        if src.is_file() and not dst.exists():
            shutil.copyfile(src, dst)
            print(f"[DEV] Đã tạo {dst.relative_to(ROOT)} từ {src.name}")


def _read_dotenv_value(env_path: Path, key: str) -> str:
    if not env_path.is_file():
        return ""
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k.strip() == key:
            return v.strip().strip('"').strip("'")
    return ""


def _stream_output(proc: subprocess.Popen[str], prefix: str) -> None:
    if proc.stdout is None:
        return
    for line in proc.stdout:
        print(f"{prefix} {line}", end="", flush=True)


def _stop_process(proc: subprocess.Popen[str] | None, name: str) -> None:
    if proc is None or proc.poll() is not None:
        return
    print(f"[DEV] Đang dừng {name}...")
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def _cleanup_existing_next_dev() -> None:
    """Automatically stop an old `next dev` process for this `web` directory if it holds the lock file."""
    lock_file = WEB_DIR / ".next" / "dev" / "lock"
    if not lock_file.exists():
        return

    if sys.platform == "win32":
        web_marker = str(WEB_DIR).replace("'", "''")
        ps_cmd = (
            "Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*next*' -and $_.CommandLine -like '*{web_marker}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; $_.ProcessId }"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            check=False,
        )
        killed = [line.strip() for line in res.stdout.splitlines() if line.strip().isdigit()]
        if killed:
            print(f"[DEV] Đã tự động tắt tiến trình next dev cũ (PID: {', '.join(killed)})")
            threading.Event().wait(0.8)

    try:
        lock_file.unlink(missing_ok=True)
    except OSError:
        pass


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Chạy Backend + Frontend Alune cùng lúc.")
    parser.add_argument("--api-port", type=int, default=8000, help="Port backend (mặc định 8000)")
    parser.add_argument("--web-port", type=int, default=3000, help="Port frontend (mặc định 3000)")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    _ensure_env_files()
    _cleanup_existing_next_dev()

    if not (WEB_DIR / "node_modules").is_dir():
        print("[DEV] Thiếu web/node_modules. Hãy chạy trước:")
        print("      cd web && npm ci")
        return 1

    npm_cmd = shutil.which("npm")
    if npm_cmd is None:
        print("[DEV] Không tìm thấy 'npm' trong PATH.")
        return 1

    api_port = _pick_free_port(args.api_port)
    web_port = _pick_free_port(args.web_port)
    if api_port != args.api_port:
        print(f"[DEV] Port {args.api_port} đang bận → chuyển Backend sang port {api_port}")
    if web_port != args.web_port:
        print(f"[DEV] Port {args.web_port} đang bận → chuyển Frontend sang port {web_port}")

    lan_ip = _get_lan_ip()

    # Sync ALLOWED_ORIGINS so the backend does not block CORS if the frontend runs on a port other than 3000 or a LAN IP
    base_origins = os.environ.get("ALLOWED_ORIGINS") or _read_dotenv_value(
        BACKEND_DIR / ".env", "ALLOWED_ORIGINS"
    )
    origin_list = [o.strip() for o in base_origins.split(",") if o.strip()]
    allowed_candidates = [f"http://localhost:{web_port}", f"http://127.0.0.1:{web_port}"]
    if lan_ip:
        allowed_candidates.append(f"http://{lan_ip}:{web_port}")
    for origin in allowed_candidates:
        if origin not in origin_list:
            origin_list.append(origin)

    api_env = os.environ.copy()
    api_env["ALLOWED_ORIGINS"] = ",".join(origin_list)

    web_env = os.environ.copy()
    web_env["NEXT_PUBLIC_API_URL"] = f"http://localhost:{api_port}"
    if lan_ip:
        web_env["LAN_IP"] = lan_ip

    backend_py = _find_backend_python()
    print(f"[DEV] Backend Python: {backend_py}")
    print(f"[DEV] Backend : http://localhost:{api_port}")
    print(f"[DEV] Frontend: http://localhost:{web_port}")
    if lan_ip:
        print(f"[DEV] Điện thoại (cùng Wi-Fi): http://{lan_ip}:{web_port}")
    print("[DEV] Bấm Ctrl+C để dừng cả hai.\n")

    api_proc: subprocess.Popen[str] | None = None
    web_proc: subprocess.Popen[str] | None = None

    try:
        api_proc = subprocess.Popen(
            [
                backend_py,
                "-m",
                "uvicorn",
                "alune.main:app",
                "--reload",
                "--host",
                "0.0.0.0",
                "--port",
                str(api_port),
            ],
            cwd=BACKEND_DIR,
            env=api_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        web_proc = subprocess.Popen(
            [npm_cmd, "run", "dev", "--", "-H", "0.0.0.0", "-p", str(web_port)],
            cwd=WEB_DIR,
            env=web_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )

        threads = [
            threading.Thread(target=_stream_output, args=(api_proc, "[API]"), daemon=True),
            threading.Thread(target=_stream_output, args=(web_proc, "[WEB]"), daemon=True),
        ]
        for t in threads:
            t.start()

        while api_proc.poll() is None and web_proc.poll() is None:
            signal.pause() if hasattr(signal, "pause") else threading.Event().wait(0.5)

        if api_proc.poll() is not None:
            print(f"\n[DEV] Backend đã dừng (exit code {api_proc.returncode}).")
        if web_proc.poll() is not None:
            print(f"\n[DEV] Frontend đã dừng (exit code {web_proc.returncode}).")
        return 1
    except KeyboardInterrupt:
        print("\n[DEV] Nhận Ctrl+C, đang tắt cả 2 server...")
        return 0
    finally:
        _stop_process(web_proc, "Frontend")
        _stop_process(api_proc, "Backend")


if __name__ == "__main__":
    raise SystemExit(main())
