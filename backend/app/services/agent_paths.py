import os
import secrets
import shutil
import stat
import sys
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path

from app.core import config

SETTING = "agentFolders"
AGENT_FOLDER = "Agent"
WORK_FOLDER = ".agent-work"
FOLDERS_MAX = 50
NAME_LIMIT = 10000
CHUNK = 1 << 20
NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
NOFOLLOW_ANY = getattr(os, "O_NOFOLLOW_ANY", 0)
DIRECTORY = getattr(os, "O_DIRECTORY", 0)
CLOEXEC = getattr(os, "O_CLOEXEC", 0)
F_GETPATH = 50
MAXPATHLEN = 1024
NEW_FILE_MODE = 0o644


class OutsideAgentFolders(PermissionError):
    pass


class BadPath(ValueError):
    pass


@dataclass(frozen=True)
class Gate:
    folders: tuple[Path, ...]


@dataclass(frozen=True)
class Target:
    final: Path
    parent: tuple[str, int, int]
    overwrite: bool
    replaces: bool


_GATE: ContextVar[Gate | None] = ContextVar("formpdf_agent_gate", default=None)


def _private(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        os.chmod(folder, 0o700)
    return folder


def agent_dir() -> Path:
    return _private(config.data_dir() / AGENT_FOLDER)


def work_root() -> Path:
    return _private(config.data_dir() / WORK_FOLDER)


def new_work_dir() -> Path:
    return _private(work_root() / secrets.token_hex(8))


def drop_work_dir(folder: Path) -> None:
    if real(folder).parent == real(work_root()):
        shutil.rmtree(folder, ignore_errors=True)


def setting_folders(value) -> list[str]:
    if not isinstance(value, list) or len(value) > FOLDERS_MAX:
        raise BadPath(f"{SETTING} is a list of at most {FOLDERS_MAX} folders")
    out = []
    for item in value:
        if not isinstance(item, str) or not item or item != item.strip() or not Path(item).is_absolute() or ".." in Path(item).parts:
            raise BadPath(f"Each of {SETTING} is a full path to a folder, such as /Users/me/Documents/Contracts")
        found = real(item)
        if found == Path(found.anchor) or found == real(Path.home()) or _under(real(config.data_dir()), found):
            raise BadPath(f"{item} is too broad for agents: choose a folder inside it")
        out.append(item)
    return out


def granted() -> list[Path]:
    extra = config.read_settings().get(SETTING)
    named = [Path(x) for x in extra if isinstance(x, str) and x and Path(x).is_absolute()] if isinstance(extra, list) else []
    return [agent_dir(), config.exports_dir(), *named]


def real(path) -> Path:
    return Path(os.path.realpath(path))


def exact(raw, field: str = "path") -> Path:
    if not isinstance(raw, str) or not raw:
        raise BadPath(f"{field} must be a full path, such as /Users/me/Documents/report.pdf.")
    if raw != raw.strip() or "\x00" in raw:
        raise BadPath(f"{field} must be a plain full path, with no spaces around it.")
    p = Path(raw)
    if not p.is_absolute():
        raise BadPath(f"{field} must be a full path; {raw} is not one.")
    if ".." in p.parts or ".." in raw.replace("\\", "/").split("/"):
        raise BadPath(f"{field} must be a plain full path with no '..' in it.")
    return p


def engine_private(path) -> bool:
    return _engine_private(real(path))


def _engine_private(target: Path) -> bool:
    data = real(config.data_dir())
    try:
        target.relative_to(data)
    except ValueError:
        return False
    return not any(_under(target, real(f)) for f in (agent_dir(), config.exports_dir(), work_root()))


def _under(target: Path, folder: Path) -> bool:
    try:
        target.relative_to(folder)
        return True
    except ValueError:
        return False


def inside(path, folders: list[Path] | None = None) -> bool:
    target = real(path)
    if _engine_private(target):
        return False
    for folder in folders if folders is not None else granted():
        try:
            target.relative_to(real(folder))
            return True
        except ValueError:
            continue
    return False


def outside(paths: list[Path]) -> list[Path]:
    folders = granted()
    return [p for p in paths if not inside(p, folders)]


def identity(path) -> tuple[str, int, int]:
    target = real(path)
    st = os.stat(target)
    return str(target), st.st_dev, st.st_ino


def file_identity(path) -> tuple[str, int, int, int]:
    target = real(path)
    st = os.stat(target)
    return str(target), st.st_dev, st.st_ino, st.st_ctime_ns


def gate(folders: list[Path]):
    return _GATE.set(Gate(tuple(real(f) for f in folders)))


def ungate(token) -> None:
    _GATE.reset(token)


def active() -> bool:
    return _GATE.get() is not None


def _refused(path, why: str = "") -> OutsideAgentFolders:
    return OutsideAgentFolders(why or f"{path} is outside the folders agents may use. Put the file in formpdf's Agent folder ({agent_dir()}), "
                                      "or pass it as a tool argument so formpdf asks the person.")


def check(path) -> Path:
    g = _GATE.get()
    if g is None:
        return Path(path)
    if not inside(path, list(g.folders)):
        raise _refused(path)
    return real(path)


def fd_path(fd: int) -> Path | None:
    if sys.platform == "darwin":
        import fcntl

        try:
            raw = fcntl.fcntl(fd, F_GETPATH, b"\0" * MAXPATHLEN)
        except OSError:
            return None
        return Path(os.fsdecode(raw.split(b"\0", 1)[0]))
    if sys.platform.startswith("linux"):
        try:
            return Path(os.readlink(f"/proc/self/fd/{fd}"))
        except OSError:
            return None
    return None


def open_checked(path, folders: list[Path] | None = None, expect: tuple[str, int, int, int] | None = None) -> int:
    target = real(path)
    if folders is not None and not inside(target, folders):
        raise _refused(path)
    try:
        fd = os.open(target, os.O_RDONLY | (NOFOLLOW_ANY or NOFOLLOW) | CLOEXEC)
    except OSError as exc:
        raise _refused(path, f"{path} could not be opened: {exc.strerror or exc}.") from None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise _refused(path, f"{path} is not a regular file.")
        if st.st_nlink > 1:
            raise _refused(path, f"{path} has other names (a hard link), so formpdf cannot tell where it really lives; agents may not use it. Copy it into formpdf's Agent folder instead.")
        now = os.lstat(target)
        moved = (now.st_dev, now.st_ino) != (st.st_dev, st.st_ino) or real(path) != target
        if expect is not None and (str(target), st.st_dev, st.st_ino, st.st_ctime_ns) != expect:
            moved = True
        opened = fd_path(fd)
        if opened is not None and folders is not None and not inside(opened, folders):
            moved = True
        if moved:
            raise _refused(path, f"{path} changed while formpdf was reading it; agents may not use it now.")
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_bytes(path) -> bytes:
    g = _GATE.get()
    if g is None:
        return Path(path).read_bytes()
    fd = open_checked(path, list(g.folders))
    try:
        chunks = []
        while True:
            chunk = os.read(fd, CHUNK)
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def snapshot(path, expect: tuple[str, int, int, int], into: Path, limit: int) -> Path:
    fd = open_checked(path, None, expect)
    try:
        if os.fstat(fd).st_size > limit:
            raise _refused(path, f"{path} is larger than formpdf takes from an agent ({limit // 1048576} MB).")
        folder = _private(into / secrets.token_hex(4))
        copy = folder / Path(expect[0]).name
        out = os.open(copy, os.O_WRONLY | os.O_CREAT | os.O_EXCL | NOFOLLOW | CLOEXEC, 0o600)
        with os.fdopen(out, "wb") as handle:
            while True:
                chunk = os.read(fd, CHUNK)
                if not chunk:
                    break
                handle.write(chunk)
        return copy
    finally:
        os.close(fd)


def new_names(name: str):
    stem, suffix = Path(name).stem, Path(name).suffix
    yield name
    for n in range(2, NAME_LIMIT):
        yield f"{stem} ({n}){suffix}"


def free_name(folder: Path, name: str) -> Path:
    for candidate in new_names(name):
        if not os.path.lexists(folder / candidate):
            return folder / candidate
    raise BadPath(f"Every name for {name} in {folder} is taken.")


def target(path: Path, overwrite: bool) -> Target:
    name = path.name
    if name in ("", ".", "..") or os.sep in name or (os.altsep and os.altsep in name):
        raise BadPath(f"{path} does not name a file.")
    if not path.parent.is_dir():
        raise BadPath(f"The folder {path.parent} does not exist.")
    parent = real(path.parent)
    final = parent / name
    replaces = False
    if os.path.lexists(final):
        if not overwrite:
            final = free_name(parent, name)
        else:
            st = os.lstat(final)
            if not stat.S_ISREG(st.st_mode):
                raise BadPath(f"{final} is not a plain file (a folder or a link); formpdf does not replace it for an agent.")
            if st.st_nlink > 1:
                raise BadPath(f"{final} has other names (a hard link); formpdf does not replace it for an agent.")
            replaces = True
    return Target(final, identity(parent), overwrite, replaces)


def _open_parent(parent: tuple[str, int, int]) -> int:
    path, dev, ino = parent
    fd = os.open(path, os.O_RDONLY | DIRECTORY | NOFOLLOW | CLOEXEC)
    st = os.fstat(fd)
    if (st.st_dev, st.st_ino) != (dev, ino):
        os.close(fd)
        raise OutsideAgentFolders(f"{path} is not the folder that was approved; it was moved or replaced. Nothing was written.")
    return fd


def _place_by_name(source: Path, to: Target) -> Path:
    if identity(to.final.parent) != to.parent:
        raise OutsideAgentFolders(f"{to.final.parent} is not the folder that was approved; it was moved or replaced. Nothing was written.")
    part = to.final.parent / f".{to.final.name[:60]}.{secrets.token_hex(6)}.part"
    try:
        shutil.copyfile(source, part)
        if to.overwrite:
            if os.path.lexists(to.final) and (os.path.islink(to.final) or os.lstat(to.final).st_nlink > 1):
                raise OutsideAgentFolders(f"{to.final} is not a plain file with one name; formpdf does not replace it for an agent.")
            os.replace(part, to.final)
        else:
            try:
                os.link(part, to.final)
            except FileExistsError:
                raise OutsideAgentFolders(f"{to.final} appeared while formpdf was writing; nothing was written. Retry.") from None
        return to.final
    finally:
        part.unlink(missing_ok=True)


def place(source: Path, to: Target) -> Path:
    if os.open not in os.supports_dir_fd:
        return _place_by_name(source, to)
    name = to.final.name
    dfd = _open_parent(to.parent)
    part = f".{name[:60]}.{secrets.token_hex(6)}.part"
    try:
        out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | NOFOLLOW | CLOEXEC, NEW_FILE_MODE, dir_fd=dfd)
        with os.fdopen(out, "wb") as handle, open(source, "rb") as src:
            shutil.copyfileobj(src, handle, CHUNK)
            handle.flush()
            os.fsync(handle.fileno())
        if to.overwrite:
            try:
                st = os.stat(name, dir_fd=dfd, follow_symlinks=False)
                if not stat.S_ISREG(st.st_mode) or st.st_nlink > 1:
                    raise OutsideAgentFolders(f"{to.final} is not a plain file with one name; formpdf does not replace it for an agent.")
            except FileNotFoundError:
                pass
            os.replace(part, name, src_dir_fd=dfd, dst_dir_fd=dfd)
        else:
            try:
                os.link(part, name, src_dir_fd=dfd, dst_dir_fd=dfd, follow_symlinks=False)
            except FileExistsError:
                raise OutsideAgentFolders(f"{to.final} appeared while formpdf was writing; nothing was written. Retry.") from None
        return to.final
    finally:
        try:
            os.unlink(part, dir_fd=dfd)
        except OSError:
            pass
        os.close(dfd)
