"""Brother Bot Platform.

`__version__` exists for one reason: **a failed `docker compose up --build`
leaves the OLD container running**, and every symbol added by the new code
then raises an ImportError or an AttributeError that reads exactly like a
bug in the code. It is not — it is yesterday's image.

So the first command after any rebuild reads the version INSIDE the
container, before anything that uses the new code:

    docker compose exec -T app python -c "import app; print(app.__version__)"

One line, and it separates "the code is wrong" from "the code is not
there", which have nothing to do with each other and nothing in common
except how they look at a terminal.

It was missing until 5.52, and `main.py` carried a hardcoded "1.1.0" that
had not moved in fifty releases — a version that never changes cannot
answer the only question a version is asked here. A test keeps this string
equal to the newest heading in docs/CHANGELOG.md, because a marker nobody
updates is worse than none: it answers confidently and wrongly.
"""

__version__ = "5.52"
