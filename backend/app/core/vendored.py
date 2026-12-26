import sys

from app.core import config


def add(name: str) -> None:
    """Makes the family library setup/<name>.py unpacked into backend/vendor importable; a frozen or staged engine has it already."""
    vendor = config.BACKEND_DIR / "vendor"
    for place in (vendor / name, vendor):
        if (place / name / "__init__.py").is_file():
            if str(place) not in sys.path:
                sys.path.insert(0, str(place))
            return
