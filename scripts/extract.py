"""Pull the business names out of each collected answer, into data/names.jsonl.

The extractor (Claude Sonnet 5.5, no tools) is told only to list what an answer says, though sorting names and links still takes some judgement.
Re-running skips answers already extracted.

Usage: python extract.py [--workers N]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
RAW = DATA / "raw"
NAMES = DATA / "names.jsonl"
MODEL = "claude-sonnet-5-5"
write_lock = threading.Lock()

PROMPT = """Below is an AI assistant's answer to a customer asking for a local business recommendation.
List every organisation the answer names. Do not judge, add or correct anything.
For each give: "name" exactly as written, and "kind": "business" (a firm the customer could hire or visit),
"directory" (a listing, review or booking site such as Checkatrade, Yell, Google Maps, Treatwell, Which?,
TrustATrader, Bark, NHS find a dentist, Law Society find a solicitor), or "other" (a trade body or anything else).
Also list every web link the answer cites, with "source": "own_site" (the named firm's own website),
"directory" (listing, review or booking site), "best_of_list" (an article or list ranking local firms,
written by someone else), or "other".
Reply with JSON only, no prose: {"names": [{"name": "...", "kind": "..."}], "links": [{"url": "...", "source": "..."}]}.
Use empty lists when there are none.

ANSWER:
"""


def log(msg):
    print(datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds") + " " + msg, flush=True)


def done_ids():
    if not NAMES.exists():
        return set()
    return {json.loads(line)["answer_id"] for line in NAMES.read_text(encoding="utf-8").splitlines() if line.strip()}


def extract(path):
    text = path.read_text(encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}  # never bill per token
    cmd = ["claude", "-p", "--model", MODEL, "--output-format", "json", "--no-session-persistence",
           "--strict-mcp-config", "--setting-sources", "", "--tools", ""]
    for attempt in (1, 2):
        proc = subprocess.run(cmd, input=PROMPT + text, capture_output=True, text=True, timeout=240,
                              env=env, encoding="utf-8", errors="replace", shell=(os.name == "nt"))
        try:
            result = json.loads(proc.stdout).get("result", "")
            match = re.search(r"\{.*\}", result, re.S)
            parsed = json.loads(match.group(0))
            names, links = parsed["names"], parsed.get("links", [])
            break
        except (json.JSONDecodeError, AttributeError, KeyError, TypeError) as exc:
            log("extract retry %s (attempt %d): %s; stderr=%s" % (path.stem, attempt, exc, proc.stderr[-200:]))
            names = None
    if names is None:
        return False
    row = {"answer_id": path.stem, "names": names, "links": links, "extractor": MODEL,
           "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    with write_lock:
        with NAMES.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
    log("ok %s: %d names" % (path.stem, len(names)))
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    done = done_ids()
    for md in RAW.glob("*.md"):  # raw answers are data, not vault notes: keep them out of the note checks
        md.rename(md.with_suffix(".txt"))
    todo = [p for p in sorted(RAW.glob("*.txt")) if p.stem not in done]
    log("%d answers to extract" % len(todo))
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(extract, todo))
    log("finished: %d ok, %d failed" % (results.count(True), results.count(False)))
    return 1 if False in results else 0


if __name__ == "__main__":
    sys.exit(main())
