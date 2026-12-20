import pytest

from backend import domain


def test_candidates_and_real_line_numbers():
    result = domain.tool("review_candidates", domain.CONFIG["sample"])
    assert [item["line"] for item in result["candidates"]] == [1, 3, 5]
    assert result["candidates"][0]["path"] == "cache.py"
    assert domain.tool("test_checklist", domain.CONFIG["sample"])["test_named_paths"] == []


def test_removed_lines_are_not_new_findings():
    payload = {"title": "Remove debug", "diff": '--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-print("x")\n+return 1'}
    assert domain.tool("review_candidates", payload)["candidates"] == []
    with pytest.raises(ValueError):
        domain.validate({"title": "Bad", "diff": "not a diff"})
