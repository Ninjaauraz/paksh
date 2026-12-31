"""test_browser.py - the reader's journey through the finished build, in both views (Focus and Wall), in a real browser.
Serves _site on this computer with the host's own address rules, then runs tools/ux/test_reader.py against it. Outside hosts are blocked there.

    py test_browser.py [chromium|firefox|webkit] [part of a check's name]
"""
import subprocess
import sys
import threading
from pathlib import Path

try:
    import playwright  # noqa: F401
except ImportError:
    print("SKIPPED: Playwright is not installed, nothing was checked")
    raise SystemExit(0)
import preview_site

if not (preview_site.SITE / "data" / "search-index.json").exists():
    print("SKIPPED: no finished build in _site")
    raise SystemExit(0)
srv = preview_site.server(0)
threading.Thread(target=srv.serve_forever, daemon=True).start()
rc = subprocess.run([sys.executable, str(Path(__file__).parent / "tools" / "ux" / "test_reader.py"), "http://127.0.0.1:%d" % srv.server_port, *(sys.argv[1:] or ["chromium"])]).returncode
srv.shutdown()
print("ALL ASSERTIONS PASSED" if rc == 0 else "FAILED")
raise SystemExit(rc)
