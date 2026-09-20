"""Brother Bot Platform.

`__version__` is a RE-EXPORT of `app.version.VERSION`, which has been this
platform's build identity since v4.33. It is not a second marker: v5.52
added one here in the belief that none existed, having looked in three
files and not in the fourth. Two version strings is the failure the older
file already warned about — "a version that lies is worse than none" —
so this one is an alias and a test asserts they are the same object.

It exists under this name for one reason: the post-deploy check

    docker compose exec -T app python -c "import app; print(app.__version__)"

**A failed `docker compose up --build` leaves the OLD container running**,
and every symbol the new code added then raises an ImportError or an
AttributeError that reads exactly like a bug in the code. It is not — it
is yesterday's image. Reading the version INSIDE the container, before
anything that uses the new code, separates "the code is wrong" from "the
code is not there", which have nothing in common except how they look at
a terminal.

Keep `import app` cheap: no settings, no database, no router. The check
runs on a box where those are exactly what may be failing.
"""

from app.version import VERSION as __version__

__all__ = ["__version__"]
