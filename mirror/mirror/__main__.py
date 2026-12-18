import sys

from .cli import main

try:
    raise SystemExit(main())
except BrokenPipeError:  # e.g. `mirror probes | head`
    sys.stderr.close()
