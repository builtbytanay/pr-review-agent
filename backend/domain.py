import re
from datetime import datetime, timezone

CONFIG = {"title": "PR Review Agent", "eyebrow": "ENGINEERING REVIEW",
    "headline": "Review the change, not the guess.",
    "description": "Inspect a unified diff, surface line-linked review candidates and build a focused test checklist before approving a local review artifact.",
    "input_title": "Pull request diff", "primary": "title", "run_label": "Review diff",
    "approve_label": "Approve review artifact", "actions_title": "Approved local reviews",
    "approval_note": "Approval saves a local review. No GitHub comment, code push or merge happens.",
    "limitations": "Text heuristics are not a compiler, full code review or proof of bugs. No repository code is executed. Full surrounding context may be missing.",
    "fields": [{"key": "title", "label": "Pull request title"},
               {"key": "diff", "label": "Unified diff", "multiline": True, "rows": 15}],
    "sample": {"title": "Add task cache",
               "diff": 'diff --git a/cache.py b/cache.py\n--- a/cache.py\n+++ b/cache.py\n@@ -0,0 +1,7 @@\n+def cached_tasks(items=[]):\n+    try:\n+        print("loading tasks")\n+        return items[0]\n+    except:\n+        return None\n+\n'}}
TOOLS = {"diff_inventory": "Parse unified diff additions and deletions with hunk line references.",
         "review_candidates": "Flag a small transparent set of patterns in added lines, without executing code.",
         "test_checklist": "Check test-file changes and propose review tests from the changed code."}
REVIEW = "Inspect each candidate in full repository context. No bug reproduction, test execution or GitHub posting occurred."


def parse(payload):
    if not isinstance(payload.get("title"), str) or not payload["title"].strip():
        raise ValueError("Provide a PR title.")
    diff = payload.get("diff")
    if not isinstance(diff, str) or not diff.strip() or len(diff) > 50000:
        raise ValueError("Provide a unified diff up to 50,000 characters.")
    additions, deletions, paths = [], [], set()
    path, new_line, old_line, in_hunk = "", 0, 0, False
    for index, line in enumerate(diff.splitlines(), 1):
        if line.startswith("diff --git "):
            in_hunk = False
        if line.startswith("+++ "):
            path = line[4:]
            if path.startswith("b/"):
                path = path[2:]
            if path == "/dev/null":
                path = "(deleted file)"
            paths.add(path)
            in_hunk = False
        elif line.startswith("@@ "):
            match = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
            if not match or not path:
                raise ValueError("Malformed unified diff hunk or missing +++ file header.")
            old_line, new_line = map(int, match.groups())
            in_hunk = True
        elif in_hunk:
            if line.startswith("+"):
                additions.append({"path": path, "line": new_line, "diff_line": index, "text": line[1:]})
                new_line += 1
            elif line.startswith("-"):
                deletions.append({"path": path, "line": old_line, "diff_line": index, "text": line[1:]})
                old_line += 1
            elif line.startswith(" "):
                new_line += 1
                old_line += 1
    if not paths or not additions and not deletions:
        raise ValueError("No supported text changes found. Include +++ headers and @@ hunks.")
    return {"files": sorted(paths), "additions": additions, "deletions": deletions}


def validate(payload):
    parse(payload)


def initialize(db):
    pass


RULES = [(r"def .*=[ \t]*\[", "Mutable default argument", "A mutable default can share state across calls. Verify intent and consider a None default."),
         (r"\bexcept\s*:", "Bare exception handler", "This can hide unexpected failures. Consider catching specific exceptions and preserving diagnostics."),
         (r"\bprint\s*\(|console\.log\s*\(", "Debug output", "Check whether this output belongs in production and whether it could contain private data."),
         (r"\bTODO\b|\bFIXME\b", "Unfinished follow-up", "Confirm whether this follow-up blocks the change.")]


def tool(name, payload):
    parsed = parse(payload)
    if name == "diff_inventory":
        return {"files": parsed["files"], "added_lines": len(parsed["additions"]),
                "deleted_lines": len(parsed["deletions"]), "note": "Text changes only; binary diffs unsupported."}
    if name == "review_candidates":
        candidates = []
        for line in parsed["additions"]:
            for pattern, title, guidance in RULES:
                if re.search(pattern, line["text"]):
                    candidates.append({**line, "title": title, "guidance": guidance,
                                       "confidence": "heuristic candidate, not confirmed bug"})
        return {"candidates": candidates[:50], "truncated": len(candidates) > 50,
                "rules_checked": [rule[1] for rule in RULES]}
    if name == "test_checklist":
        tests = [path for path in parsed["files"] if re.search(r"(^|/)(test[^/]*|[^/]*test[^/]*)|\.spec\.", path, re.I)]
        checks = ["Run the repository's existing checks; this tool has not run them.",
                  "Exercise changed branches and error paths, including empty input.",
                  "Check backward compatibility and verify assumptions against full source."]
        if not tests:
            checks.append("No test-named paths found in the diff. Verify test coverage or explain why no test change is needed.")
        return {"test_named_paths": tests, "checks": checks,
                "note": "Filename heuristic only; a changed test file does not prove coverage."}
    raise ValueError("Unknown tool.")


def report(payload, evidence):
    inventory = evidence["diff_inventory"]
    candidates = evidence["review_candidates"]["candidates"]
    lines = [f"REVIEW DRAFT — {payload['title']}", "",
             f"{len(inventory['files'])} files; +{inventory['added_lines']} / -{inventory['deleted_lines']} text lines.",
             "", "REVIEW CANDIDATES"]
    for item in candidates:
        lines += [f"- {item['title']} at {item['path']}:{item['line']} [diff:L{item['diff_line']}]",
                  f"  {item['guidance']}"]
    if not candidates:
        lines.append("No configured pattern matched. This does not establish correctness or safety.")
    lines += ["", "TEST CHECKLIST", *["- " + check for check in evidence["test_checklist"]["checks"]],
              "", "LIMITATIONS", "This is heuristic text analysis of the supplied diff only. No tests ran; full repository context is unavailable."]
    return "\n".join(lines)


def approve(db, run, report):
    db.execute("INSERT INTO actions VALUES (?,?,?,?)", (run["id"], "local_pr_review", report, datetime.now(timezone.utc).isoformat()))


def extra(db):
    return {}


def add_document(db, body):
    raise ValueError("Document upload is not used by this app.")
