"""`-p plugin_ours`: the suite imports invisible_selenium where it imports selenium. No file of the suite is changed."""
import importlib
import importlib.abc
import pkgutil
import sys

UPSTREAM, OURS = "selenium", "invisible_selenium"
#: Helpers of the test bench, not the client under test: taken from the stock package.
HARNESS = ("selenium.webdriver.common.utils", "selenium.webdriver.remote.server")


class _Refuse(importlib.abc.MetaPathFinder):
    """A module this package does not have is missing, never taken from the stock package."""

    def find_spec(self, name, path=None, target=None):
        if name.startswith(UPSTREAM + "."):
            raise ModuleNotFoundError(f"{OURS} has no module {name}", name=name)
        return None


def install():
    harness = {name: importlib.import_module(name) for name in HARNESS}
    for name in [n for n in sys.modules if n == UPSTREAM or n.startswith(UPSTREAM + ".")]:
        del sys.modules[name]
    package = importlib.import_module(OURS)
    modules = {UPSTREAM: package}
    for info in pkgutil.walk_packages(package.__path__, OURS + "."):
        if not info.name.endswith("__main__"):
            modules[UPSTREAM + info.name[len(OURS):]] = importlib.import_module(info.name)
    sys.modules.update(modules)
    for name, module in harness.items():
        sys.modules[name] = module
        parent, _, leaf = name.rpartition(".")
        setattr(sys.modules[parent], leaf, module)
    sys.meta_path.insert(0, _Refuse())


install()
