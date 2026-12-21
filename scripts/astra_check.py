"""An outside check of the study's name and link sorting, added on 21 December 2026, after the run.

The study's names and links were sorted by Claude Sonnet 5.5, and the same model re-checked a sample
of its own work, so the sorting was never checked by anyone outside Claude. This script draws a
fixed random sample of 20 answers, 10 per assistant, has GPT-6.3 Astra (OpenAI) sort them by the
same rules the study used, and counts where the two agree.

The sample: the 120 local answers of each assistant, sorted by name, then random.Random(20261221)
.sample(answers, 10) for GPT-6.2 Sol first and Claude Sonnet 5.5 second; the 20 are then shuffled
with the same generator and labelled A01 to A20, so Astra is not told which assistant wrote which.
Astra sees only the answers and the same instructions the study's extractor had (scripts/extract.py),
asked for all 20 at once.

Steps:
  python scripts/astra_check.py prompt     writes data/astra-check/prompt.txt and sample.json
  then, from an empty folder holding a copy of prompt.txt:
  codex exec -m gpt-6.3-astra -c model_reasoning_effort=high -s read-only --skip-git-repo-check - < prompt.txt > out.txt 2> out.err
  copy out.txt and out.err into data/astra-check/, then
  python scripts/astra_check.py compare    writes data/astra_check.csv (counts only) and
                                           data/astra-check/comparison.json (private: holds names)

The answers and the names in them are not published (see README), so this script will not run on
the published repository; data/astra_check.csv, which it writes, is published.
"""
import csv
import json
import random
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze  # noqa: E402  (the same name rules as the paper's figures)

DATA = HERE.parent / "data"
RAW = DATA / "raw"
CHECK = DATA / "astra-check"
SEED = 20261221
PER_ASSISTANT = 10
ENGINES = (("chatgpt", "GPT-6.2 Sol"), ("claude", "Claude Sonnet 5.5"))
KINDS = ("directory", "own_site", "best_of_list", "other")
MODEL_LINE = re.compile(r"^model:\s*(\S+)", re.M)

# The study's extractor rules (scripts/extract.py), reworded only to cover 20 answers in one batch.
PROMPT_HEAD = """Below are 20 answers, labelled A01 to A20. Each is an AI assistant's answer to a customer asking for a local business recommendation.
For each answer separately, do the following, using only that answer's text. Do not search the web or read any file.
List every organisation the answer names. Do not judge, add or correct anything.
For each give: "name" exactly as written, and "kind": "business" (a firm the customer could hire or visit),
"directory" (a listing, review or booking site such as Checkatrade, Yell, Google Maps, Treatwell, Which?,
TrustATrader, Bark, NHS find a dentist, Law Society find a solicitor), or "other" (a trade body or anything else).
Also list every web link the answer cites, with "source": "own_site" (the named firm's own website),
"directory" (listing, review or booking site), "best_of_list" (an article or list ranking local firms,
written by someone else), or "other".
Reply with JSON only, no prose before or after it, in this form:
{"A01": {"names": [{"name": "...", "kind": "..."}], "links": [{"url": "...", "source": "..."}]}, "A02": {...}, ...}
with all 20 labels. Use empty lists when there are none.
"""


def log(message):
    print(datetime.now().astimezone().isoformat(timespec="seconds") + " " + message, flush=True)


def draw_sample():
    rng = random.Random(SEED)
    picked = []
    for eng, _label in ENGINES:
        pool = sorted(p.stem for p in RAW.glob("*__%s__*.txt" % eng) if not p.name.startswith("case-"))
        if len(pool) != 120:
            raise ValueError("expected 120 local answers for %s, found %d" % (eng, len(pool)))
        picked += [(answer_id, eng) for answer_id in rng.sample(pool, PER_ASSISTANT)]
    rng.shuffle(picked)
    return [{"label": "A%02d" % (i + 1), "answer_id": a, "engine": e} for i, (a, e) in enumerate(picked)]


def make_prompt():
    CHECK.mkdir(parents=True, exist_ok=True)
    sample = draw_sample()
    parts = [PROMPT_HEAD]
    for item in sample:
        text = (RAW / (item["answer_id"] + ".txt")).read_text(encoding="utf-8").strip()
        parts.append("\n===== %s =====\n%s\n" % (item["label"], text))
    (CHECK / "prompt.txt").write_text("".join(parts), encoding="utf-8", newline="\n")
    (CHECK / "sample.json").write_text(json.dumps({"seed": SEED, "method": __doc__.split("Steps:")[0].strip(),
                                                   "sample": sample}, indent=2) + "\n", encoding="utf-8")
    log("wrote prompt.txt (%d characters) and sample.json (%d answers)"
        % (len("".join(parts)), len(sample)))


def url_key(url):
    """Links compared after lowercasing, without the scheme, a leading www. or a trailing slash."""
    u = url.strip().lower()
    u = re.sub(r"^https?://", "", u)
    u = re.sub(r"^www\.", "", u)
    return u.rstrip("/")


def read_astra():
    err = (CHECK / "out.err").read_text(encoding="utf-8", errors="replace")
    models = MODEL_LINE.findall(err)
    if models != ["gpt-6.3-astra"]:
        raise ValueError("out.err does not show one run of gpt-6.3-astra: %r" % models)
    out = (CHECK / "out.txt").read_text(encoding="utf-8", errors="replace")
    match = re.search(r"\{.*\}", out, re.S)
    if not match:
        raise ValueError("no JSON in out.txt")
    return json.loads(match.group(0))


def compare():
    sample = json.loads((CHECK / "sample.json").read_text(encoding="utf-8"))["sample"]
    astra = read_astra()
    missing = [s["label"] for s in sample if s["label"] not in astra]
    if missing:
        raise ValueError("Astra gave no result for %s" % missing)
    _rows, study = analyze.load()
    detail, totals = [], {eng: Counter() for eng, _ in ENGINES}
    for item in sample:
        mine, theirs = study[item["answer_id"]], astra[item["label"]]
        s_biz = {analyze.norm(n["name"]) for n in mine["names"] if n.get("kind") == "business"} - {""}
        a_biz = {analyze.norm(n["name"]) for n in theirs.get("names", []) if n.get("kind") == "business"} - {""}
        a_any = {analyze.norm(n["name"]): n.get("kind") for n in theirs.get("names", [])}
        s_any = {analyze.norm(n["name"]): n.get("kind") for n in mine["names"]}
        both = s_biz & a_biz
        # Near-matches (the study's loose rule) between the names each listed and the other did not.
        s_left, a_left = sorted(s_biz - both), sorted(a_biz - both)
        near = []
        for s in s_left:
            hit = next((a for a in a_left if analyze.same_firm(s, a)), None)
            if hit:
                near.append((s, hit))
                a_left.remove(hit)
        s_only = [s for s in s_left if s not in {p[0] for p in near}]
        s_links = {url_key(l["url"]): l.get("source", "other") for l in mine.get("links", [])}
        a_links = {url_key(l.get("url", "")): l.get("source", "other") for l in theirs.get("links", [])
                   if url_key(l.get("url", ""))}
        link_both = set(s_links) & set(a_links)
        same_kind = [u for u in link_both if s_links[u] == a_links[u]]
        t = totals[item["engine"]]
        t["answers"] += 1
        t["study_businesses"] += len(s_biz)
        t["astra_businesses"] += len(a_biz)
        t["businesses_in_both"] += len(both)
        t["businesses_in_both_near_match"] += len(near)
        t["businesses_study_only"] += len(s_only)
        t["businesses_astra_only"] += len(a_left)
        t["study_only_listed_by_astra_as_not_a_business"] += sum(1 for s in s_only if s in a_any)
        t["astra_only_listed_by_study_as_not_a_business"] += sum(1 for a in a_left if a in s_any)
        t["answers_with_the_same_businesses"] += (not s_only and not a_left)
        t["answers_with_a_business_left_out_by_astra"] += bool(s_only)
        t["answers_with_a_business_added_by_astra"] += bool(a_left)
        t["study_links"] += len(s_links)
        t["astra_links"] += len(a_links)
        t["links_in_both"] += len(link_both)
        t["links_in_both_same_kind"] += len(same_kind)
        for u in link_both:
            if s_links[u] != a_links[u]:
                t["kind_%s_vs_%s" % (s_links[u], a_links[u])] += 1
        detail.append({"label": item["label"], "answer_id": item["answer_id"], "engine": item["engine"],
                       "businesses_in_both": sorted(both), "near_matches": near, "study_only": s_only,
                       "astra_only": a_left,
                       "links_differing": [{"url": u, "study": s_links[u], "astra": a_links[u]}
                                           for u in sorted(link_both) if s_links[u] != a_links[u]],
                       "links_study_only": sorted(set(s_links) - link_both),
                       "links_astra_only": sorted(set(a_links) - link_both)})
    (CHECK / "comparison.json").write_text(json.dumps({"totals": {e: dict(c) for e, c in totals.items()},
                                                       "answers": detail}, indent=2) + "\n", encoding="utf-8")
    log("wrote astra-check/comparison.json (private)")
    measures = ["answers", "study_businesses", "astra_businesses", "businesses_in_both",
                "businesses_in_both_near_match", "businesses_study_only", "businesses_astra_only",
                "study_only_listed_by_astra_as_not_a_business", "astra_only_listed_by_study_as_not_a_business",
                "answers_with_the_same_businesses", "answers_with_a_business_left_out_by_astra",
                "answers_with_a_business_added_by_astra", "study_links", "astra_links", "links_in_both",
                "links_in_both_same_kind"]
    measures += sorted({k for c in totals.values() for k in c if k.startswith("kind_")})
    rows = []
    for m in measures:
        values = [totals[eng][m] for eng, _ in ENGINES]
        rows.append([m] + values + [sum(values)])
    path = DATA / "astra_check.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["measure"] + [label for _, label in ENGINES] + ["both"])
        writer.writerows(rows)
    log("wrote astra_check.csv (%d rows)" % len(rows))
    for row in rows:
        print(",".join(str(x) for x in row))


def main():
    if sys.argv[1:] == ["prompt"]:
        make_prompt()
    elif sys.argv[1:] == ["compare"]:
        compare()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
