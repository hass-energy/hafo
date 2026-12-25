"""The command that the model sees and controls the browser with. It asks the session to do it."""

import json
import os
import sys
import urllib.request


def main() -> None:
    """Send a command to the session, and print its reply."""
    request = urllib.request.Request(
        f"http://127.0.0.1:{os.environ['UX_BENCH_PORT']}", data=json.dumps(sys.argv[1:]).encode()
    )
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 (it is on this computer)
        print(response.read().decode())


if __name__ == "__main__":
    main()
