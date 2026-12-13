"""Run one foreground command and keep a bounded native log."""
import logging
import subprocess
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path


def main() -> int:
    log, *command = sys.argv[1:]
    path = Path(log)
    if not command:
        raise SystemExit("Usage: server_log.py LOG COMMAND ...")
    handler = RotatingFileHandler(path, maxBytes=4 * 1024**2, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    logger = logging.Logger("studio")
    logger.addHandler(handler)
    try:
        with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as child:
            assert child.stdout
            while line := child.stdout.readline(65536):
                logger.info("%s", line.decode("utf-8", "replace").rstrip("\r\n"))
            return child.wait()
    finally:
        handler.close()


if __name__ == "__main__":
    sys.exit(main())
