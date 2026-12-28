import json
import logging
import os
import sys
from pathlib import Path

import engine_mcp
import engine_start

if sys.stdin is None:
    sys.stdin = open(os.devnull, encoding="utf-8")
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

LAST_PORT_FILE = "window.port"
MODULES = ("PIL", "fastapi", "uvicorn", "pptx", "pypdf", "pypdfium2", "pdfplumber", "docx", "openpyxl", "reportlab", "pyhanko")


def resource_dir() -> str:
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def selfcheck() -> int:
    info = {"python": sys.version.split()[0]}
    missing = False
    for name in MODULES:
        try:
            module = __import__(name)
            info[name.lower()] = str(getattr(module, "__version__", "ok"))
        except Exception as exc:
            info[name.lower()] = f"missing: {exc}"
            missing = True
    from app import __version__

    info["formpdf"] = __version__
    info["dist_bundled"] = os.path.isdir(os.path.join(resource_dir(), "frontend_dist"))
    from app.services.pdf import fontkit

    info["fonts"] = sum(len(f["styles"]) for f in fontkit.available())
    from app.services.pdf import ocr

    info["ocr"] = ocr.status()["available"]
    from app.services.translate import lib

    info["translation"] = lib.present()
    info["machineTranslation"] = lib.present() and not lib.missing()
    print(json.dumps(info))
    return 1 if missing else 0


def watch_shell(data) -> None:
    from app.core import runtime, startup

    shell = startup.shell_pid()
    if shell <= 1:
        return

    def leave() -> None:
        logging.getLogger("formpdf").info("the app that started this engine is gone (process %s), stopping", shell)
        runtime.release(data)
        os._exit(0)

    startup.watch(shell, leave)


def free_port(wanted: int = 0) -> int:
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if os.name == "posix":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", wanted))
        return probe.getsockname()[1]


def window_port(data: Path) -> int:
    kept = data / LAST_PORT_FILE
    try:
        last = int(kept.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        last = 0
    port = 0
    if 1024 <= last <= 65535:
        try:
            port = free_port(last)
        except OSError:
            pass
    port = port or free_port()
    try:
        kept.write_text(str(port), encoding="utf-8")
    except OSError:
        pass
    return port


def fresh_pages(app):
    async def served(scope, receive, send):
        async def marked(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                page = any(name.lower() == b"content-type" and value.startswith(b"text/html") for name, value in headers)
                if page and not any(name.lower() == b"cache-control" for name, _ in headers):
                    message = {**message, "headers": [*headers, (b"cache-control", b"no-cache")]}
            await send(message)

        await app(scope, receive, marked if scope["type"] == "http" else send)

    return served


def run(data, starting) -> int:
    import signal

    import uvicorn

    from app.core import runtime
    from app.main import app as fastapi_app

    port = int(os.environ.get("FORMPDF_PORT", "0") or 0) or window_port(data)
    os.environ["FORMPDF_PORT"] = str(port)
    from app.core import window_key

    if window_key.stdout_mode():
        print(window_key.LINE + window_key.KEY, flush=True)

    def leave(_signum, _frame) -> None:
        runtime.release(data)
        os._exit(0)

    signal.signal(signal.SIGTERM, leave)
    starting.set()
    uvicorn.run(fresh_pages(fastapi_app), host="127.0.0.1", port=port, log_level="info", timeout_graceful_shutdown=1)
    return 0


def serve() -> int:
    bundled = os.path.join(resource_dir(), "frontend_dist")
    if os.path.isdir(bundled):
        os.environ.setdefault("FORMPDF_DIST", bundled)
    os.environ.setdefault("FORMPDF_DESKTOP", "1")
    from app.core import config, runtime, startup

    try:
        data = config.data_dir()
        logs = runtime.start_logging(data).parent
    except OSError as err:
        print(f"formpdf cannot use its data folder: {err}", file=sys.stderr)
        return 5
    startup.keep_errors(logs)
    log = logging.getLogger("formpdf")
    starting = engine_start.watch_start("formpdf")
    if startup.alone():
        beside = startup.app_beside(Path(sys.executable))
        if beside is not None and startup.open_app(beside):
            log.info("started without its app, so it opened %s and stopped", beside)
            return 0
        log.error("started without its app, and no app program was found near %s", sys.executable)
        print("formpdf-engine is a part of FormPDF and serves nothing on its own. Open FormPDF instead.", file=sys.stderr)
        return 4
    try:
        runtime.claim(data)
    except runtime.AlreadyRunning as err:
        log.error("%s", err)
        print(err, file=sys.stderr)
        return 2
    watch_shell(data)
    try:
        return run(data, starting)
    finally:
        runtime.release(data)


def mcp() -> int:
    from app.core import startup

    def route():
        from app.routers import mcp

        return mcp.router

    return engine_mcp.serve("FormPDF", route, startup)


def main() -> int:
    if engine_start.prepare():
        return mcp()
    if "--selfcheck" in sys.argv:
        return selfcheck()
    try:
        return serve()
    except Exception:
        logging.getLogger("formpdf").exception("the engine stopped on an error")
        raise


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    sys.exit(main())
