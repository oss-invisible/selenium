"""A test that opens the browser is marked `e2e`, or no run executes it.

The e2e run selects `-m e2e`; the unit run has no browser, so there the `firefox_binary` fixture skips. An unmarked
test that asks for it is therefore skipped by one run and left out by the other, and both are green.
"""
from __future__ import annotations

import ast
from pathlib import Path


def _is_e2e(node):
    return any(isinstance(n, ast.Attribute) and n.attr == "e2e" for n in ast.walk(node))


def test_every_test_that_asks_for_the_browser_is_marked_e2e():
    unmarked = []
    for path in sorted(Path(__file__).parent.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        if any(isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "pytestmark" for t in node.targets)
               and _is_e2e(node.value) for node in tree.body):
            continue
        for node in ast.walk(tree):
            if (isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
                    and "firefox_binary" in [a.arg for a in node.args.args]
                    and not any(_is_e2e(d) for d in node.decorator_list)):
                unmarked.append("%s::%s" % (path.name, node.name))
    assert unmarked == []
