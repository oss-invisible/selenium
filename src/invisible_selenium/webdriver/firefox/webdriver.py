"""`webdriver.Firefox`: the patched Firefox, launched and driven over Juggler.

⛔ THIS IS invisible_playwright's LAUNCHER, ADAPTED. `launcher.py` there
resolves the session's geography and locale, the sealed executable, the hidden
surface, the fingerprint prefs, the proxy and the process token, then hands
them to Playwright's `firefox.launch()`. Here the same steps run in the same
order - through the same `CommonLaunch` - and the result goes to the engine's
`launch()` directly, with no Playwright client and no driver process. What the
caller gets back is Selenium's WebDriver.

The constructor keeps Selenium's first three parameters (`options`, `service`,
`keep_alive`), so `webdriver.Firefox()` and `webdriver.Firefox(options=opts)`
work unchanged, and adds invisible_playwright's keyword arguments after them.
"""
from __future__ import annotations

import base64
import contextlib
import time
import warnings
from pathlib import Path
from typing import Any, Dict, Optional, Union

from invisible_core import record_session_seed, resolve_session_seed
from invisible_core import configure_proxy as _configure_proxy_shared
from invisible_core import SessionLocale, persona_cookies, prepare_session_geo
from invisible_core._fpforge import Profile, generate_profile
from invisible_core.persona_file import pin_of_profile

from ... import _bridge, _session
from ..._engine import assert_wire_version, resolve_executable
from ..._humanize import ENGINE_BINARY, resolve_cursor_engine
from invisible_core.juggler.instance import launch as launch_engine
from invisible_core.process import reap_session
from ..._reaper import SessionToken
from ..._version import TRACKING_CLIENT
from ...common import exceptions as exc
from ..remote.webdriver import WebDriver as RemoteWebDriver
from .options import Options
from .service import Service


def _motion_available() -> bool:
    """Whether the session's path generator can run in this process."""
    try:
        from invisible_core.juggler import CursorMotion  # noqa: F401
    except Exception:
        return False
    return True


#: The capabilities of `Options` that reach the browser.
_CAPABILITIES = frozenset((
    "browserName", "pageLoadStrategy", "acceptInsecureCerts", "timeouts",
    "unhandledPromptBehavior", Options.KEY))

#: The two prompt behaviours `_check_alert` carries out.
_PROMPT_BEHAVIORS = ("dismiss and notify", "ignore")


def _refuse_what_does_not_reach_the_browser(options) -> None:
    """A capability the launch would drop is refused, never ignored."""
    if options.proxy is not None:
        raise exc.InvalidArgumentException(
            "Options.proxy is not supported: pass proxy= to webdriver.Firefox")
    for name in options.to_capabilities():
        if name not in _CAPABILITIES:
            raise exc.InvalidArgumentException(
                "the capability %s is not supported" % name)
    behavior = options.unhandled_prompt_behavior
    if behavior is not None and behavior not in _PROMPT_BEHAVIORS:
        raise exc.InvalidArgumentException(
            "the capability unhandledPromptBehavior is not supported with "
            "the value %r" % (behavior,))


class WebDriver(_session.CommonLaunch, RemoteWebDriver):
    """Launches the patched Firefox with a deterministic profile.

    Usage::

        from invisible_selenium import webdriver
        from invisible_selenium.webdriver.common.by import By

        driver = webdriver.Firefox(seed=42)
        driver.get("https://example.com")
        driver.find_element(By.CSS_SELECTOR, "a").click()
        driver.quit()

    Args:
        options: Selenium's `FirefoxOptions`. `-headless` among its arguments
            means ``headless=True``, its preferences are layered on the
            profile's prefs, `binary_location` is ``binary_path``, and every
            other argument reaches the browser's command line.
        service: accepted for signature parity and not used: there is no
            geckodriver.
        keep_alive: accepted for signature parity; there is no HTTP connection
            to keep alive.
        seed, pin, headless, proxy, extra_args, humanize, locale, timezone,
        extra_prefs, binary_path, profile_dir, prep_recaptcha, show_cursor:
            the same arguments, with the same meaning, as invisible_playwright's
            ``InvisiblePlaywright``.
    """

    def __init__(
        self,
        options: Optional[Options] = None,
        service: Optional[Service] = None,
        keep_alive: bool = True,
        *,
        seed: Optional[int] = None,
        pin: Optional[Dict[str, Any]] = None,
        headless: bool = False,
        proxy: Optional[Dict[str, str]] = None,
        extra_args: Optional[list[str]] = None,
        humanize: Union[bool, float] = True,
        locale: str = "auto",
        timezone: str = "",
        extra_prefs: Optional[Dict[str, Any]] = None,
        binary_path: Optional[str] = None,
        profile_dir: Optional[Union[str, Path]] = None,
        prep_recaptcha: bool = False,
        show_cursor: Optional[bool] = None,
    ) -> None:
        if service is not None and getattr(service, "path", None):
            warnings.warn(
                "invisible_selenium drives Firefox over its own pipe and starts "
                "no geckodriver: the Service's executable is not used",
                RuntimeWarning, stacklevel=2)
        extra_args = list(extra_args or [])
        extra_prefs = dict(extra_prefs or {})
        if options is not None:
            _refuse_what_does_not_reach_the_browser(options)
            self._page_load_strategy = options.page_load_strategy
            if options.unhandled_prompt_behavior is not None:
                self._prompt_behavior = options.unhandled_prompt_behavior
            # geckodriver refuses anything but a boolean; a truthy string
            # silently read as False or True is what this must not do.
            if not isinstance(options.accept_insecure_certs, bool):
                raise exc.InvalidArgumentException(
                    "acceptInsecureCerts must be a boolean, not %r"
                    % (options.accept_insecure_certs,))
            self._accept_insecure_certs = options.accept_insecure_certs
            for arg in options.arguments:
                if arg in ("-headless", "--headless"):
                    headless = True
                else:
                    extra_args.append(arg)
            prefs_from_options = dict(options.preferences)
            prefs_from_options.update(extra_prefs)
            extra_prefs = prefs_from_options
            if options.binary_location and not binary_path:
                binary_path = options.binary_location

        # Everything below mirrors invisible_playwright's `launcher.py`
        # `__init__`, whose comments say why each field exists.
        # `zoom.stealth.fpp.hw_seed` is int32_t, so the seed stays in int31.
        # One place decides the seed, and a profile directory remembers it
        # (invisible_core.resolve_session_seed, B314).
        self.seed: int = resolve_session_seed(seed, profile_dir)
        # The machine's values a profile's persona file holds (the core writes
        # it at every launch) are the pin of this start, under the caller's.
        self._pin = pin_of_profile(profile_dir, pin, seed=self.seed)
        self._headless = headless
        self._proxy = proxy
        self._extra_args = extra_args
        self._humanize = humanize
        self._cursor_engine = resolve_cursor_engine(humanize, _motion_available)
        self._show_cursor = (None if show_cursor is None
                             else bool(show_cursor))
        # What the caller ASKED for: "auto" or a tag. The decision is the
        # core's, made at launch from the egress (prepare_session_geo), and
        # there is none before it.
        self._locale_requested = locale
        self._locale: Optional[SessionLocale] = None
        self._timezone = timezone
        self._extra_prefs = extra_prefs or None
        self._binary_path = binary_path
        self._profile_dir: Optional[Path] = Path(profile_dir) if profile_dir else None
        self._prep_recaptcha = bool(prep_recaptcha) and self._profile_dir is None
        self._profile: Profile = generate_profile(self.seed, pin=self._pin)
        self._virtual_display: Any = None
        self._session_token = SessionToken()
        #: The exit the launch measured (the core's `Exit`) and the position
        #: declared from it.
        self._exit: Any = None
        self._geolocation: Optional[Dict[str, float]] = None
        self._ultimo_controllo_uscita: float = 0.0
        self._uscite_non_misurabili: int = 0
        self._engine_browser = None

        try:
            self._launch()
        except BaseException:
            self._teardown()
            raise

        # The session timeouts of the options, in milliseconds as W3C has them.
        for name, value in ((options.timeouts if options is not None else None)
                            or {}).items():
            {"implicit": self.implicitly_wait, "script": self.set_script_timeout,
             "pageLoad": self.set_page_load_timeout}[name](value / 1000)

    # ── the launch ──────────────────────────────────────────────────────────
    def _launch(self) -> None:
        """invisible_playwright's `__enter__`, with the engine at the end.

        ⛔ THE ORDER IS THE ORIGINAL'S AND IT IS NOT COSMETIC. The geography
        comes first because the timezone and the network declaration feed the
        prefs; the hidden surface is created before the prefs because B172's
        sandbox workarounds depend on whether it really exists; the token is
        minted before the environment because the environment carries it.
        """
        # The language is decided in the same call, from the same egress:
        # the core resolves "auto" and applies Firefox's language table, and
        # the session keeps the DECISION (a SessionLocale), never a tag.
        geo = prepare_session_geo(self._timezone, self._proxy,
                                  self._locale_requested, seed=self.seed)
        self._timezone = geo.timezone
        self._locale = geo.locale
        self._exit = geo.exit
        self._geolocation = geo.geolocation_override()
        executable = resolve_executable(self._binary_path)
        true_headless = self._resolve_headless()
        prefs = self._build_prefs()
        engine_proxy = _configure_proxy_shared(self._proxy, prefs)
        self._session_token = SessionToken.mint()
        env = self._build_env(prefs)

        if self._profile_dir is not None:
            self._profile_dir.mkdir(parents=True, exist_ok=True)
            # The profile is this machine from now on (B314).
            record_session_seed(self._profile_dir, self.seed)
        browser = launch_engine(
            str(executable), prefs=prefs,
            profile_dir=str(self._profile_dir) if self._profile_dir else None,
            env=env, args=self._extra_args, headless=true_headless,
            proxy=engine_proxy, exit=self._exit, seed=self.seed,
            client=TRACKING_CLIENT)
        self._engine_browser = browser
        # Free post-launch wire check: the version comes from the engine
        # itself, so a hand-edited application.ini cannot pass it.
        assert_wire_version(browser)

        context_options = self._default_context_options()
        if self._profile_dir is not None:
            # The profile's own context: its cookies and storage persist.
            context = browser.default_context(context_options)
        else:
            context = browser.new_context(context_options)
        if self._prep_recaptcha:
            # The cookie list is the core's (persona_cookies, pure data);
            # handing it to the engine context is the only part kept here.
            # A failure to seed never fails the launch, as before.
            try:
                context.set_cookies(persona_cookies(self._profile, self._locale))
            except Exception:
                pass
        self._attach(browser, context)

        # A persistent profile opens with a window of its own; reuse it rather
        # than leaving a blank tab beside the one the caller drives.
        existing = context.live_targets()
        if existing:
            page = context.adopt(existing[0])
        else:
            self._before_new_page()
            page = context.new_page()
        self._select_page(page)

    def _prepare_page(self, page) -> None:
        """⛔ WITH `INVPW_CURSOR_ENGINE=binary` THE BROWSER DRAWS THE PATH, so
        the engine must not draw one too: every waypoint it sent would be
        expanded again into a path of its own. The approach then goes out as
        one event, which the browser's own motion turns into a movement."""
        if self._cursor_engine == ENGINE_BINARY:
            page.actions.motion = None

    def _before_new_page(self) -> None:
        self._assert_uscita_invariata()

    # ── Firefox's own attributes of Selenium's driver ───────────────────────
    CONTEXT_CHROME = "chrome"
    CONTEXT_CONTENT = "content"

    def set_context(self, context) -> None:
        """Only the content context: the browser runs no script of the client
        with the privileges of its own interface."""
        if context != self.CONTEXT_CONTENT:
            raise exc.UnknownMethodException("the chrome context is not supported")

    @contextlib.contextmanager
    def context(self, context):
        self.set_context(context)
        yield

    def install_addon(self, path, temporary=False) -> str:
        raise exc.UnknownMethodException(
            "install_addon is not supported: the browser takes no add-on from the client")

    def uninstall_addon(self, identifier) -> None:
        raise exc.UnknownMethodException(
            "uninstall_addon is not supported: the browser takes no add-on from the client")

    @_bridge.translating()
    def get_full_page_screenshot_as_base64(self) -> str:
        """A screenshot of the whole top-level document, as a base64 PNG.

        The rectangle is Marionette's for a full screenshot; the engine draws it
        as it is: the window is not resized and nothing scrolls."""
        self._check_alert()
        page = self._current_page()
        box = page.injected.evaluate(
            page.main_frame_id,
            "({x: 0, y: 0, width: document.documentElement.scrollWidth,"
            " height: document.documentElement.scrollHeight})")
        return self._screenshot_clip(page, box)

    def get_full_page_screenshot_as_png(self) -> bytes:
        return base64.b64decode(self.get_full_page_screenshot_as_base64().encode("ascii"))

    def get_full_page_screenshot_as_file(self, filename) -> bool:
        if not str(filename).lower().endswith(".png"):
            warnings.warn("name used for saved screenshot does not match file "
                          "type. It should end with a `.png` extension",
                          UserWarning, stacklevel=2)
        png = self.get_full_page_screenshot_as_png()
        try:
            with open(filename, "wb") as f:
                f.write(png)
        except OSError:
            return False
        return True

    def save_full_page_screenshot(self, filename) -> bool:
        return self.get_full_page_screenshot_as_file(filename)

    # ── the egress guard, from invisible_playwright's launcher ──────────────
    #: At most how often the egress is rechecked: the check costs one request
    #: THROUGH the proxy, i.e. the user's bandwidth.
    _INTERVALLO_CONTROLLO_USCITA_S = 120.0

    #: How many silent probes in a row before the session is refused.
    _MAX_USCITE_NON_MISURABILI = 3

    def _assert_uscita_invariata(self) -> None:
        """Refuses if the egress IP has changed since launch.

        The network, the zone and the position declared to the engine were
        measured at launch; if the egress moves, the page exits from one
        address and WebRTC and the zone tell of another - the disagreement
        detectors look for. The full reasoning is on the original in
        invisible_playwright's `launcher.py`.
        """
        if not self._proxy or self._exit is None or not self._exit.seen:
            return
        now = time.monotonic()
        if now - self._ultimo_controllo_uscita < self._INTERVALLO_CONTROLLO_USCITA_S:
            return
        self._ultimo_controllo_uscita = now
        outcome, current = _session.egress_ancora_valido(
            self._proxy, self._exit)
        if outcome == _session.USCITA_DERIVATA:
            raise _session.ProxyEgressDrifted(
                "the proxy's egress changed during the session: %s. What the "
                "browser declares still tells of the launch's exit, so from "
                "this moment the page and the declaration disagree. Use a proxy "
                "that holds the session sticky, or shorten the session."
                % "; ".join(_session.exit_changes(self._exit, current)))
        if outcome == _session.USCITA_NON_MISURABILE:
            self._uscite_non_misurabili += 1
            if self._uscite_non_misurabili >= self._MAX_USCITE_NON_MISURABILI:
                raise _session.ProxyEgressNonVerificabile(
                    "the egress IP was not verifiable for %d checks in a row: "
                    "the engine would keep declaring an address nobody "
                    "confirms. Check that the proxy is reachable, then "
                    "relaunch the session." % self._uscite_non_misurabili)
            return
        self._uscite_non_misurabili = 0

    # ── the end ─────────────────────────────────────────────────────────────
    def _teardown(self) -> None:
        """Close the browser, the hidden surface, and anything left of the
        process tree - in that order, each step on its own.

        ⛔ LAST, AND UNCONDITIONALLY: nothing carrying this session's token may
        outlive it. Each step is wrapped, so a browser that refused to close
        would otherwise be swallowed and leak in silence; only processes
        positively identified as ours are touched."""
        if self._engine_browser is not None:
            try:
                self._engine_browser.close()
            except Exception:
                pass
            self._engine_browser = None
        if self._virtual_display is not None:
            try:
                self._virtual_display.stop()
            except Exception:
                pass
            self._virtual_display = None
        if self._session_token:
            try:
                reap_session(self._session_token)
            except Exception:
                pass
            self._session_token = SessionToken()


__all__ = ["WebDriver"]
