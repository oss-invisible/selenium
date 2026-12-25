"""`-p plugin_ours`: the suite imports invisible_selenium where it imports selenium. No file of the suite is changed."""
import importlib
import importlib.abc
import os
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


def at_scale_one():
    """The stock side runs its browser at scale 1; a seed of ours may declare 1.25 or 1.5, drawn at each launch of the
    suite. Both sides run at scale 1, or a verdict depends on the seed: at a scale that is not whole a window loses one
    CSS pixel of the width asked (api_example_tests::test_change_window_size, F356). A pin of the caller stays.

    The stock side is an American English Firefox; ours declares that language, or it takes the language and the keyboard
    of the country of the runner's address. A language of the caller stays."""
    driver = importlib.import_module(OURS + ".webdriver.firefox.webdriver").WebDriver
    launch = driver.__init__

    def pinned(self, *args, **kwargs):
        kwargs["pin"] = {"screen.dpr": 1.0, **(kwargs.get("pin") or {})}
        kwargs.setdefault("locale", "en-US")
        # The engine under test, when the job names one: an engine line runs on an archive no release serves yet.
        options = kwargs.get("options") or (args[0] if args else None)
        if os.environ.get("INVPW_BINARY_PATH") and not getattr(options, "binary_location", None):
            kwargs.setdefault("binary_path", os.environ["INVPW_BINARY_PATH"])
        launch(self, *args, **kwargs)

    driver.__init__ = pinned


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
    at_scale_one()


install()
