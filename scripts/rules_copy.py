"""Write data/rules.md, the published copy of plan.md (the rules written before the run, with every
later change logged as a dated line).

The copy is plan.md word for word, except that the note header at the top of plan.md is left out,
paths to private files outside this study's folder are shown as a placeholder, and links between
private notes are shown as plain names. plan.md itself is not published, so this script will not
run on the published repository.

If data/rules.md already starts with a note header of its own (the author's private notes need
one), that header is kept as it is; the publish step strips it.

Usage: python scripts/rules_copy.py
"""
import re
import sys
from datetime import datetime
from pathlib import Path

STUDY = Path(__file__).resolve().parent.parent
PLAN = STUDY / "plan.md"
OUT = STUDY / "data" / "rules.md"
PRIVATE_PATH = re.compile(r"`Business/[^`]+`")  # a file elsewhere in the author's private notes
NOTE_LINK = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")  # [[note]] or [[note|shown text]]
PLACEHOLDER = "<private settings file>"
HEADER = """<!-- Written by scripts/rules_copy.py from the study's plan.md: do not edit by hand. -->

This is the study's plan, written on 22 November 2026 before the main run, with every later change
added as a dated line in the Log. It is copied word for word, except that private file paths are
shown as {placeholder} and links between private notes as plain names. "Joe" is the
author, Joseph Riggs. The questions it refers to are listed in Appendix A of the paper and in
`scripts/study_config.py`.

""".format(placeholder=PLACEHOLDER)


def log(message):
    print(datetime.now().astimezone().isoformat(timespec="seconds") + " " + message, flush=True)


def note_header(text):
    """The note header (between two --- lines) at the top of a file, or an empty string."""
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end > 0:
            return text[:end + 5] + "\n"
    return ""


def main():
    text = PLAN.read_text(encoding="utf-8")
    header = note_header(text)
    if not header:
        raise ValueError("plan.md has no note header to remove; check the copy by hand")
    body = text[len(header):].lstrip("\n")
    body, paths = PRIVATE_PATH.subn(PLACEHOLDER, body)
    body, links = NOTE_LINK.subn(lambda m: m.group(2) or m.group(1).split("/")[-1], body)
    if re.search(r"\[\[|Clients[/\\]|C:[/\\]", body):
        raise ValueError("plan.md still holds a private link or path after cleaning")
    keep = note_header(OUT.read_text(encoding="utf-8")) if OUT.exists() else ""
    OUT.write_text(keep + HEADER + body, encoding="utf-8", newline="\n")
    log("wrote %s (%d private path(s), %d note link(s) replaced; note header %s)"
        % (OUT.name, paths, links, "kept" if keep else "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
