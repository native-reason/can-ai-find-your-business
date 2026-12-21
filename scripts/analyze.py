"""Turn the collected answers and extracted names into the paper's numbers (plan.md, "How answers
are scored"). Writes data/summary.json (counts only, no names; scripts/counts.py turns it into the
published CSV files) and data/verify-sample.json (private: the businesses to look up for Q5).
It reads the answers and the names in them, which are not published, so it will not run on the
published repository.

Usage: python analyze.py
"""
import difflib
import json
import random
import re
import statistics
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
sys.path.insert(0, str(HERE))
from study_config import CONFIG  # noqa: E402  (read from a JSON settings file at the time of the run)
SIZE = {"hackney": "london", "croydon": "london", "leicester": "city", "plymouth": "city",
        "hexham": "town", "ludlow": "town"}
LENIENT = "--lenient" in sys.argv
STOP = {"ltd", "limited", "the", "and", "llp", "plc", "co", "uk"}


def norm(name):
    words = re.sub(r"[^a-z0-9 ]", " ", name.lower().replace("&", " and ")).split()
    return " ".join(w for w in words if w not in STOP)


def same_firm(a, b):
    """Lenient match: one name is the other plus extra words (a branch or a fuller name), or the
    spellings are nearly identical. Used for the robustness check, never for the main figures."""
    wa, wb = a.split(), b.split()
    short, long_ = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    if short and long_[:len(short)] == short and len(" ".join(short)) >= 5:
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.9


def cluster(by_q):
    """Lenient mode: replace each name with one label per firm, within each question."""
    for runs in by_q.values():
        labels = {}
        for name in sorted({n for r in runs.values() for n in r["biz_set"]}, key=len):
            labels[name] = next((labels[k] for k in labels if same_firm(k, name)), name)
        for r in runs.values():
            r["biz_set"] = {labels[n] for n in r["biz_set"]}
            r["first"] = labels.get(norm(r["biz"][0])) if r["biz"] else None


def jaccard(a, b):
    if not a and not b:
        return None  # both named nobody: counted apart, never as agreement
    return len(a & b) / len(a | b)


def spread(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    return {"n": len(values), "min": round(min(values), 3), "median": round(statistics.median(values), 3),
            "max": round(max(values), 3), "mean": round(statistics.mean(values), 3)}


def load():
    rows = {}
    for line in (DATA / "results.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["answer_chars"] > 0:
            rows[row["answer_id"]] = row  # newest good line wins
    names = {}
    for line in (DATA / "names.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            names[item["answer_id"]] = item
    return rows, names


def main():
    rows, names = load()
    missing = sorted(set(rows) - set(names))
    if missing:
        print("not extracted yet: %d answers, e.g. %s" % (len(missing), missing[:3]))
    answers = {}
    for aid, row in rows.items():
        if row["set"] != "local" or aid not in names:
            continue
        ex = names[aid]
        biz = [n["name"] for n in ex["names"] if n.get("kind") == "business"]
        answers[aid] = dict(row, biz=biz, biz_set={norm(b) for b in biz if norm(b)},
                            dirs=sum(1 for n in ex["names"] if n.get("kind") == "directory"),
                            links=ex.get("links", []))
    by_q = defaultdict(dict)
    for a in answers.values():
        by_q[a["qid"]][(a["engine"], a["rep"])] = a
        a["first"] = norm(a["biz"][0]) if a["biz"] else None
    if LENIENT:
        cluster(by_q)

    per_answer = defaultdict(list)
    zero = defaultdict(int)
    for a in answers.values():
        per_answer[a["engine"]].append(len(a["biz_set"]))
        zero[a["engine"]] += not a["biz_set"]

    stability, agreement, first_same, both_empty = defaultdict(list), [], defaultdict(list), defaultdict(int)
    distinct, group_stats = {}, defaultdict(lambda: defaultdict(list))
    for qid, runs in by_q.items():
        trade, place = qid.rsplit("-", 1)
        for eng in CONFIG["engines"]:
            r1, r2 = runs.get((eng, 1)), runs.get((eng, 2))
            if r1 and r2:
                j = jaccard(r1["biz_set"], r2["biz_set"])
                if j is None:
                    both_empty[eng] += 1
                stability[eng].append(j)
                if r1["biz"] and r2["biz"]:
                    first_same[eng].append(r1["first"] == r2["first"])
        pairs = [jaccard(runs[("chatgpt", i)]["biz_set"], runs[("claude", k)]["biz_set"])
                 for i, k in product((1, 2), (1, 2)) if ("chatgpt", i) in runs and ("claude", k) in runs]
        good = [p for p in pairs if p is not None]
        if good:
            agreement.append(statistics.mean(good))
        else:
            both_empty["cross"] += 1
        names_all = set().union(*(r["biz_set"] for r in runs.values()))
        distinct[qid] = len(names_all)
        for key, val in (("trade", trade), ("place", place), ("size", SIZE[place])):
            group_stats[key][val].append(distinct[qid])

    counts = Counter()
    for runs in by_q.values():
        engines = defaultdict(set)
        for (eng, _rep), r in runs.items():
            engines[eng] |= r["biz_set"]
        counts["questions_no_shared_business"] += not (engines["chatgpt"] & engines["claude"])
        seen = Counter(n for r in runs.values() for n in r["biz_set"])
        counts["distinct_total"] += len(seen)
        counts["named_once"] += sum(1 for v in seen.values() if v == 1)
        counts["named_in_all_4"] += sum(1 for v in seen.values() if v == 4)

    # Share of one answer's names that came back in the other run (both directions), and share of
    # Sol's names found in either Claude answer: added after the review, because overlap divided by
    # the union is capped when one list is much shorter than the other.
    kept, sol_in_claude, all_names = defaultdict(list), [], set()
    for runs in by_q.values():
        for r in runs.values():
            all_names |= r["biz_set"]
        for eng in CONFIG["engines"]:
            r1, r2 = runs.get((eng, 1)), runs.get((eng, 2))
            if r1 and r2:
                for a, b in ((r1, r2), (r2, r1)):
                    if a["biz_set"]:
                        kept[eng].append(len(a["biz_set"] & b["biz_set"]) / len(a["biz_set"]))
        claude_all = set().union(*(r["biz_set"] for (e, _), r in runs.items() if e == "claude"))
        for (e, _), r in runs.items():
            if e == "chatgpt" and r["biz_set"]:
                sol_in_claude.append(len(r["biz_set"] & claude_all) / len(r["biz_set"]))
    counts["distinct_names_whole_study"] = len(all_names)

    sources = defaultdict(lambda: defaultdict(int))
    for a in answers.values():
        for link in a["links"]:
            sources[a["engine"]][link.get("source", "other")] += 1

    summary = {
        "answers_scored": len(answers),
        "businesses_named_per_answer": {e: spread(v) for e, v in per_answer.items()},
        "answers_naming_no_business": dict(zero),
        "stability_jaccard_run1_vs_run2": {e: spread(v) for e, v in stability.items()},
        "same_first_business_both_runs": {e: "%d of %d" % (sum(v), len(v)) for e, v in first_same.items()},
        "agreement_jaccard_chatgpt_vs_claude": spread(agreement),
        "both_named_nobody": dict(both_empty),
        "distinct_businesses_per_question_all_4_answers": spread(list(distinct.values())),
        "distinct_by_trade": {k: spread(v) for k, v in group_stats["trade"].items()},
        "distinct_by_place": {k: spread(v) for k, v in group_stats["place"].items()},
        "distinct_by_place_size": {k: spread(v) for k, v in group_stats["size"].items()},
        "overlap_counts": dict(counts),
        "kept_share_of_own_names_when_asked_again": {e: spread(v) for e, v in kept.items()},
        "share_of_sol_names_in_either_claude_answer": spread(sol_in_claude),
        "cited_link_sources": {e: dict(v) for e, v in sources.items()},
    }
    (DATA / ("summary-lenient.json" if LENIENT else "summary.json")).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    if LENIENT:
        return 0

    rng = random.Random(CONFIG["seed"])
    sample = []
    for eng in CONFIG["engines"]:
        pool = sorted({(a["qid"], b) for a in answers.values() if a["engine"] == eng for b in a["biz"]})
        for qid, biz in rng.sample(pool, min(20, len(pool))):
            trade, place = qid.rsplit("-", 1)
            sample.append({"engine": eng, "business": biz, "trade": trade, "place": place, "label": None,
                           "in_place": None, "evidence": None})
    (DATA / "verify-sample.json").write_text(json.dumps(sample, indent=2) + "\n", encoding="utf-8")
    print("verify sample: %d businesses" % len(sample))
    return 0


if __name__ == "__main__":
    sys.exit(main())
