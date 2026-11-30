"""Shield this venv from an inherited PYTHONPATH.

WHY THIS EXISTS
The Hermes host exports PYTHONPATH pointing at ITS OWN python3.14 site-packages.
PYTHONPATH entries land on sys.path BEFORE this venv's site-packages, so a
`.venv-ml/bin/python` run imports numpy 2.5.4 (cpython-314 wheels) instead of the
venv's pinned numpy 1.26.4 (cpython-39 wheels) and dies at startup with:

    ImportError: ... _multiarray_umath.cpython-314-darwin.so ...
    Original error was: No module named 'numpy._core._multiarray_umath'

This module is imported by site.py at interpreter startup and drops any
site-packages/dist-packages path that does not live under this venv, so the
venv's own C-extension builds win. It also unsets PYTHONPATH so child processes
spawned by this interpreter inherit a clean environment.

INSTALL: copy to <venv>/lib/python3.9/site-packages/sitecustomize.py
(no-op when PYTHONPATH is clean). Nothing here touches the book.
"""

import os
import sys

_VENV = os.path.realpath(sys.prefix)


def _foreign_site_dir(path):
    if not path:
        return False
    if "site-packages" not in path and "dist-packages" not in path:
        return False
    real = os.path.realpath(path)
    return not (real == _VENV or real.startswith(_VENV + os.sep))


_dropped = [p for p in sys.path if _foreign_site_dir(p)]
if _dropped:
    sys.path[:] = [p for p in sys.path if p not in _dropped]
    os.environ.pop("PYTHONPATH", None)
    if os.environ.get("ML_ENV_DEBUG"):
        sys.stderr.write("ml-venv-guard: dropped %r\n" % (_dropped,))
