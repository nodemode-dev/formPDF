import asyncio
import json
import mimetypes
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core import config
from app.core.local_guard import LocalGuard
from app.core.window_key import WindowKeyGuard
from app.routers import agentdock, ai, batch, cite, commands, connect, extensions, identity, lists, live, mcp, media, pdf, reviews, scan, system, translate
from app.services import events, plugins, terminal

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")


def _inapp(token) -> bool:
    from app.services import claude_code

    return claude_code.is_inapp(token)


def _write_discovery() -> None:
    info = {"port": config.port(), "pid": os.getpid(), "version": config.VERSION, "desktop": config.is_desktop(), "started": time.time()}
    try:
        config.discovery_path().write_text(json.dumps(info), encoding="utf-8")
    except OSError:
        pass


def _clear_discovery() -> None:
    try:
        info = json.loads(config.discovery_path().read_text(encoding="utf-8"))
        if info.get("pid") == os.getpid():
            config.discovery_path().unlink()
    except (OSError, ValueError):
        pass


@asynccontextmanager
async def lifespan(_: FastAPI):
    from app.core import runtime

    try:
        runtime.start_logging(config.data_dir())
    except OSError:
        pass
    _write_discovery()
    from app.core import agent_key, window_key
    from app.services import agent_programs

    agent_key.issue(config.data_dir())
    window_key.restore(config.data_dir())
    window_key.announce(os.environ.get("FORMPDF_WINDOW_URL", "").rstrip("/") or f"http://127.0.0.1:{config.port()}")

    for kind in agent_programs.TAB_FILES:
        try:
            agent_programs.sweep_tab_folders(kind)
        except OSError:
            pass
    loop = asyncio.get_running_loop()
    events.bind(loop)
    terminal.bind(loop)
    plugins.start()
    yield
    terminal.close_all()
    from app.services.translate import lib as translation

    translation.close()
    agent_key.withdraw()
    _clear_discovery()


app = FastAPI(title=config.APP_NAME, version=config.VERSION, lifespan=lifespan)
app.add_middleware(WindowKeyGuard, tab_token=lambda h: _inapp(h.get("x-formpdf-inapp")))
app.add_middleware(CORSMiddleware, allow_origins=config.cors_origins(), allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Slides", "X-Text-Boxes"])
app.add_middleware(LocalGuard, origins=config.cors_origins())
app.include_router(system.router, prefix="/api")
app.include_router(media.router, prefix="/api")
app.include_router(pdf.router, prefix="/api")
app.include_router(batch.router, prefix="/api")
app.include_router(scan.router, prefix="/api")
app.include_router(identity.router, prefix="/api")
app.include_router(lists.router, prefix="/api")
app.include_router(reviews.router, prefix="/api")
app.include_router(ai.router, prefix="/api")
app.include_router(translate.router, prefix="/api")
app.include_router(connect.router)
app.include_router(cite.router)
app.include_router(live.router)
app.include_router(agentdock.router)
app.include_router(commands.router)
app.include_router(extensions.router)
app.include_router(mcp.router)

_dist = config.dist_dir()
if _dist is not None:
    app.mount("/", StaticFiles(directory=str(_dist), html=True), name="frontend")
