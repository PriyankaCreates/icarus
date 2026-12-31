"""Send new Scoreboard files to CCMC by anonymous FTP.

    SEPSB_FTP_HOST=<host> SEPSB_FTP_DIR=<folder> python scripts/upload_scoreboard.py

CCMC creates a folder for each registered model and accepts the JSON files there by anonymous FTP. Until it
does, leave SEPSB_FTP_HOST unset: the script then does nothing. Files already sent are listed in
scoreboard/uploaded.txt, so each file goes once.
"""
from __future__ import annotations

import ftplib
import os
import sys

from _common import ROOT

OUT = ROOT / "scoreboard"
LOG = OUT / "uploaded.txt"


def main() -> int:
    host, folder = os.environ.get("SEPSB_FTP_HOST", ""), os.environ.get("SEPSB_FTP_DIR", "")
    if not host:
        print("SEPSB_FTP_HOST is not set; nothing sent.")
        return 0
    done = set(LOG.read_text().split()) if LOG.exists() else set()
    new = sorted(p for p in (OUT / "forecasts").rglob("*.json") if p.name not in done)
    if not new:
        print("No new files.")
        return 0
    with ftplib.FTP(host, timeout=60) as ftp:
        ftp.login()  # anonymous
        if folder:
            ftp.cwd(folder)
        for p in new:
            with open(p, "rb") as fh:
                ftp.storbinary(f"STOR {p.name}", fh)
            with open(LOG, "a") as log:
                log.write(p.name + "\n")
            print("sent", p.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
