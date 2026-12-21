"""Ask AI assistants for local business recommendations, the way a customer would.

Each question is a new conversation, run from an empty scratch folder with a throwaway settings
folder that holds only the login file. Writes one line per attempt to data/results.jsonl and each
answer to data/raw/. Re-running skips answers already collected, so a crash or usage stop just resumes.

As it ran on 22 November 2026, this script took its three engine calls (make_clean_home, run_codex,
run_claude) from a private helper script and its settings from a JSON file. For publication on
20 December 2026 the three calls were copied in below unchanged, apart from their comments, and the
settings moved to study_config.py; nothing else changed.

Usage: python run.py [--limit N] [--workers N]
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(HERE))
from study_config import CONFIG  # noqa: E402

DATA = STUDY / "data"
RAW = DATA / "raw"
RESULTS = DATA / "results.jsonl"
write_lock = threading.Lock()


def log(msg):
    print(datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds") + " " + msg, flush=True)


def make_clean_home(source_dir, auth_name, label):
    """Temp settings folder holding only the login file, so the user's own instruction files in the
    normal settings folder are not loaded. For Codex this does not hide instruction files kept
    elsewhere in the home folder (see the paper, Section 2.1)."""
    clean = Path(tempfile.mkdtemp(prefix="findable-%s-home-" % label))
    shutil.copy2(Path(source_dir).expanduser() / auth_name, clean / auth_name)
    return clean


def run_codex(question, engine, scratch, timeout, clean_home):
    answer_file = Path(scratch) / "answer.txt"
    if answer_file.exists():
        answer_file.unlink()
    cmd = ["codex", "--search", "exec", "--skip-git-repo-check", "-s", "read-only",
           "-m", engine["model"], "-c", "model_reasoning_effort=" + engine["reasoning_effort"],
           "-o", str(answer_file), question]
    env = dict(os.environ, CODEX_HOME=str(clean_home))
    proc = subprocess.run(cmd, cwd=scratch, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=timeout,
                          env=env, encoding="utf-8", errors="replace", shell=(os.name == "nt"))
    if answer_file.exists():
        return answer_file.read_text(encoding="utf-8", errors="replace"), proc.returncode, proc.stderr[-500:]
    return "", proc.returncode, (proc.stderr or proc.stdout)[-500:]


def run_claude(question, engine, scratch, timeout, retry_wait, clean_home):
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}  # never bill per token
    env["CLAUDE_CONFIG_DIR"] = str(clean_home)
    cmd = ["claude", "-p", "--model", engine["model"], "--output-format", "json",
           "--no-session-persistence", "--strict-mcp-config", "--setting-sources", "",
           "--tools", "WebSearch,WebFetch", "--allowedTools", "WebSearch", "WebFetch", "--", question]  # "--" so the prompt is not eaten as a tool name
    for attempt in (1, 2):
        proc = subprocess.run(cmd, cwd=scratch, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=timeout,
                              env=env, encoding="utf-8", errors="replace", shell=(os.name == "nt"))
        text, err = "", ""
        try:
            data = json.loads(proc.stdout)
            text = data.get("result", "") or ""
        except json.JSONDecodeError as exc:
            err = "bad json: %s; stdout=%r" % (exc, proc.stdout[:200])
        if text:
            return text, proc.returncode, ""
        err = err or (proc.stderr or proc.stdout)[-500:]
        if attempt == 1 and "onfiguration error" in (proc.stderr + proc.stdout):
            log("claude config error (another chat writing ~/.claude.json), retrying once")
            time.sleep(retry_wait)
            continue
        return "", proc.returncode, err
    return "", 1, "unreachable"


def build_jobs():
    questions = []
    for place in CONFIG["places"]:
        for trade in CONFIG["trades"]:
            questions.append({"qid": "%s-%s" % (trade["id"], place["id"]), "set": "local",
                              "trade": trade["id"], "place": place["id"],
                              "text": CONFIG["wording"].format(trade=trade["name"], place=place["name"])})
    for q in CONFIG["case_study_questions"]:
        questions.append({"qid": "case-" + q["id"], "set": "case", "trade": None, "place": None,
                          "text": q["text"]})
    jobs = [dict(q, engine=e, rep=r) for q in questions for e in CONFIG["engines"]
            for r in range(1, CONFIG["reps"] + 1)]
    random.Random(CONFIG["seed"]).shuffle(jobs)
    return jobs


def answer_id(job):
    return "%s__%s__r%d" % (job["qid"], job["engine"], job["rep"])


def done_ids():
    if not RESULTS.exists():
        return set()
    done = set()
    for line in RESULTS.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("answer_chars", 0) > 0:
            done.add(row["answer_id"])
    return done


def ask(job, homes):
    engine = CONFIG["engines"][job["engine"]]
    scratch = tempfile.mkdtemp(prefix="aifind-scratch-")
    start = time.time()
    try:
        if engine["kind"] == "codex":
            text, rc, err = run_codex(job["text"], engine, scratch, CONFIG["timeout_seconds"], homes["codex"])
        else:
            text, rc, err = run_claude(job["text"], engine, scratch, CONFIG["timeout_seconds"],
                                       CONFIG["claude_retry_wait_seconds"], homes["claude"])
    except Exception as exc:  # one bad call must not stop the run; it is logged and re-run later
        text, rc, err = "", -1, "%s: %s" % (type(exc).__name__, exc)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    secs = round(time.time() - start, 1)
    aid = answer_id(job)
    if text:
        (RAW / (aid + ".txt")).write_text(text, encoding="utf-8")
    row = {"answer_id": aid, "qid": job["qid"], "set": job["set"], "trade": job["trade"],
           "place": job["place"], "engine": job["engine"], "model": engine["model"], "rep": job["rep"],
           "question": job["text"], "seconds": secs, "return_code": rc, "answer_chars": len(text),
           "error": "" if text else str(err)[-400:], "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    with write_lock:
        with RESULTS.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
    log("%s %s in %ss%s" % ("ok" if text else "FAILED", aid, secs, "" if text else ": " + row["error"][:200]))
    return bool(text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="ask at most N (a smoke test)")
    parser.add_argument("--workers", type=int, default=CONFIG["workers"])
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    done = done_ids()
    jobs = [j for j in build_jobs() if answer_id(j) not in done]
    if args.limit:
        jobs = jobs[:args.limit]
    log("%d answers to collect (%d already done)" % (len(jobs), len(done)))
    homes = {"codex": make_clean_home("~/.codex", "auth.json", "codex"),
             "claude": make_clean_home("~/.claude", ".credentials.json", "claude")}
    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            results = list(pool.map(lambda j: ask(j, homes), jobs))
    finally:
        for folder in homes.values():  # login copies must not linger
            shutil.rmtree(folder, ignore_errors=True)
    failed = results.count(False)
    log("finished: %d ok, %d failed" % (results.count(True), failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
