import logging
import threading
import time
import uuid

from app.services import events

KEEP = 30
EVERY = 0.25
_jobs: dict[str, "Job"] = {}
_lock = threading.Lock()


class Job:
    def __init__(self, kind: str, **about) -> None:
        self.id = uuid.uuid4().hex[:10]
        self.kind = kind
        self.about = about
        self.state = "running"
        self.done = 0
        self.total = 0
        self.text = ""
        self.result: dict = {}
        self.started = time.time()
        self.finished: float | None = None
        self.stop = threading.Event()
        self._told = 0.0

    def entry(self) -> dict:
        return {"id": self.id, "job": self.id, "kind": self.kind, **self.about, "state": self.state, "done": self.done, "total": self.total, "text": self.text,
                "started": self.started, "finished": self.finished, "result": self.result}

    def cancelled(self) -> bool:
        return self.stop.is_set()

    def progress(self, done: int, total: int | None = None, text: str | None = None) -> None:
        self.done = done
        self.total = total if total is not None else self.total
        self.text = text if text is not None else self.text
        now = time.monotonic()
        if now - self._told >= EVERY:
            self._told = now
            self.tell()

    def tell(self) -> None:
        events.publish("translate.job", **self.entry())


def _work(job: Job, fn) -> None:
    try:
        job.result = fn(job) or {}
        job.state = "cancelled" if job.cancelled() and not job.result else "done"
    except InterruptedError:
        job.state, job.text = "cancelled", "Stopped."
    except Exception as err:
        job.state = "cancelled" if job.cancelled() else "failed"
        job.text = str(err) or type(err).__name__
        if not isinstance(err, (ValueError, OSError, RuntimeError)):
            logging.getLogger("formpdf").exception("translation job %s failed", job.kind)
    job.finished = time.time()
    job.tell()


def start(kind: str, fn, **about) -> dict:
    with _lock:
        busy = next((j for j in _jobs.values() if j.state == "running" and j.kind == kind and j.about == about), None)
        if busy is not None:
            return busy.entry()
        job = Job(kind, **about)
        _jobs[job.id] = job
        for old in sorted((j for j in _jobs.values() if j.state != "running"), key=lambda j: j.started)[:-KEEP]:
            _jobs.pop(old.id, None)
    threading.Thread(target=_work, args=(job, fn), name=f"translate-{kind}", daemon=True).start()
    return job.entry()


def get(job_id: str) -> Job | None:
    return _jobs.get(job_id)


def listing() -> list[dict]:
    with _lock:
        return [j.entry() for j in sorted(_jobs.values(), key=lambda j: -j.started)]


def cancel(job_id: str) -> dict | None:
    job = _jobs.get(job_id)
    if job is None:
        return None
    job.stop.set()
    return job.entry()


class Quiet(Job):
    """The same progress shape for work done in the caller's own thread (the command line, an agent's call)."""

    def __init__(self, say=None) -> None:
        super().__init__("inline")
        self._say = say

    def tell(self) -> None:
        if self._say:
            self._say(self)
