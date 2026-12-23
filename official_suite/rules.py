"""Which files of the upstream suite do not apply to this package. A rule reads the source of a file; no file is named here.

A file that a rule matches runs on neither side and is in neither list. The last rule, OUTSIDE, is per test: a test whose body holds
the URL of a host outside the laboratory, under a name that can exist, would read a real site. It runs on neither side, is in neither
list, and the verdict prints it by name with the host. A reserved name (RESERVED) never reaches a real site, so such a test runs.
example.com is one of the hosts left out: the runner's hosts file sends it to the laboratory, and the browser of this package does not
read that file (F193). When it does, those tests come back. Changing a rule changes LISTS of judge.py: stock runs again.
"""
import ast
import urllib.parse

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


#: the hosts of the laboratory: the suite's own server answers on these
LAB_HOSTS = ("localhost", "127.0.0.1", "::1")
#: the top level names no public DNS holds (RFC 2606 and RFC 6761)
RESERVED = ("test", "invalid", "example", "localhost")
SCHEMES = ("http", "https", "ws", "wss", "ftp")


def hosts_outside(function) -> list:
    """The hosts outside the laboratory in the URLs the body of a test holds. The docstring is not read."""
    body = function.body[1 if ast.get_docstring(function) is not None else 0:]
    found = set()
    for node in (n for statement in body for n in ast.walk(statement)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and "://" in node.value:
            try:
                url = urllib.parse.urlsplit(node.value.strip())
                host = url.hostname
            except ValueError:
                continue
            if url.scheme in SCHEMES and host and "{" not in host and host not in LAB_HOSTS and host.rstrip(".").rsplit(".", 1)[-1] not in RESERVED:
                found.add(host)
    return sorted(found)


def outside_tests(source: str) -> dict:
    """{`test` or `Class.test`: hosts} of the tests of a file that name a host outside the laboratory."""
    found = {}

    def visit(body, prefix):
        for node in body:
            if isinstance(node, ast.ClassDef):
                visit(node.body, prefix + node.name + ".")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                if hosts := hosts_outside(node):
                    found[prefix + node.name] = hosts

    visit(ast.parse(source).body, "")
    return found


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
