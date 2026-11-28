"""Turn CI failures into GitHub annotations (readable through the public API, unlike raw logs).

python tools/ci_annotate.py junit pytest.xml      # one ::error per failed/errored test
python tools/ci_annotate.py junit pw.xml head     # keeps the start (Playwright: error first)
python tools/ci_annotate.py pwjson pw.json       # every failed Playwright attempt, incl. flaky
python tools/ci_annotate.py text <title> <file>   # the file's last 60 lines as one ::error
"""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def esc(s: str) -> str:
    return s.replace("%", "%25").replace("\r", "").replace("\n", "%0A")


def junit(path: str, keep: str = "tail") -> None:
    root = ET.parse(path).getroot()  # noqa: S314 - our own file
    n = 0
    for case in root.iter("testcase"):
        for tag in ("failure", "error"):
            el = case.find(tag)
            if el is None:
                continue
            n += 1
            if n > 40:
                return
            name = f"{case.get('classname')}::{case.get('name')}"
            body = (el.get("message") or "") + "\n" + (el.text or "")
            tail = "\n".join(body.strip().splitlines()[-25:])
            print(f"::error title={esc(name)}::{esc(tail[:3500])}")


def pwjson(path: str) -> None:
    """Playwright's JSON report: a test that failed and then passed on retry ("flaky") has no
    failure in the JUnit file, but CI fails on it (failOnFlakyTests). Annotate every failed try."""
    n = 0

    def walk(suite: dict, trail: list[str]) -> None:
        nonlocal n
        here = [*trail, suite.get("title", "")]
        for spec in suite.get("specs", []):
            for t in spec.get("tests", []):
                for r in t.get("results", []):
                    if r.get("status") in ("failed", "timedOut", "interrupted") and n < 20:
                        n += 1
                        name = " > ".join(x for x in [*here, spec["title"]] if x)
                        project, attempt = t.get("projectName"), r.get("retry", 0) + 1
                        name += f" [{project}] try {attempt} ({t.get('status')})"
                        msg = "\n".join((e.get("message") or "") for e in r.get("errors", []))
                        print(f"::error title={esc(name)}::{esc(msg[:3500] or r['status'])}")
        for child in suite.get("suites", []):
            walk(child, here)

    for suite in json.loads(Path(path).read_text(encoding="utf-8")).get("suites", []):
        walk(suite, [])


def text(title: str, path: str) -> None:
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()[-60:]
    print(f"::error title={esc(title)}::{esc(chr(10).join(lines)[:3500])}")


if __name__ == "__main__":
    if sys.argv[1] == "junit":
        junit(sys.argv[2], *sys.argv[3:4])
    elif sys.argv[1] == "pwjson":
        pwjson(sys.argv[2])
    else:
        text(sys.argv[2], sys.argv[3])
