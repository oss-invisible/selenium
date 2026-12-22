"""Which files of the upstream suite do not apply to this package. A rule reads the source of a file; no file is named here.

A file that a rule matches runs on neither side and is in neither list. Changing a rule changes LISTS of judge.py: stock runs again.
"""
import ast

#: rule -> why the tests of such a file say nothing about this package
RULES = {
    "internal-module": "the file imports a module of the stock package whose name starts with `_`: private, not its API",
    "driver-process": "the file is about the driver process (geckodriver): it imports DriverFinder or a string of its code, "
                      "not a URL, names geckodriver. This package starts no driver process",
    "remote-client": "the file drives the Remote client or the Selenium Grid server: webdriver.Remote, remote.server, "
                     "remote.remote_connection or remote.client_config. This package serves a local browser only",
}
REMOTE = ("selenium.webdriver.remote.server", "selenium.webdriver.remote.remote_connection",
          "selenium.webdriver.remote.client_config")


def imported(tree) -> list:
    """Every dotted name an import statement of the file reads."""
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names += [node.module] + [f"{node.module}.{alias.name}" for alias in node.names]
    return names


def excluded(source: str):
    """The rule that matches the source of a test file, or None."""
    tree = ast.parse(source)
    names = [name for name in imported(tree) if name.split(".")[0] == "selenium"]
    if any(part.startswith("_") and not part.startswith("__") for name in names for part in name.split(".")[:-1]):
        return "internal-module"
    nodes = list(ast.walk(tree))
    strings = [n.value for n in nodes if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    if "selenium.webdriver.common.driver_finder" in names or any(
            "geckodriver" in s and "://" not in s and "\n" not in s for s in strings):
        return "driver-process"
    remote = any(isinstance(n, ast.Attribute) and n.attr == "Remote" and isinstance(n.value, ast.Name)
                 and n.value.id == "webdriver" for n in nodes)
    if remote or any(name == module or name.startswith(module + ".") for name in names for module in REMOTE):
        return "remote-client"
    return None
