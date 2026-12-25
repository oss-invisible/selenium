"""A scroll command returns when the scroll it caused is over.

The wheel returns once the page has the event, and the page scrolls after that (APZ animates it). So the scrollers of
what is under the pointer are heard from before the first notch, in each document from the one under the pointer up to
the top. After the last notch the command waits, in each, for the `scrollend` of what started, or for `_IDLE_FRAMES`
frames of that document with no scroll when nothing started (nothing to scroll, `preventDefault`).

Gecko does not fire `scrollend` for every scroll that fired `scroll`: only `SetTransformingByAPZ`,
`CompleteAsyncScroll` and `ScrollbarReleased` post it (`ScrollContainerFrame.cpp`), so a scroller that loses its frame
mid way (`display: none`) or a smooth scroll that a new one interrupts gets none. The wait therefore also ends by a
count of frames, never by a time.

The listening lives in the utility world, passive and capturing: the page reads nothing of it, and nothing is evaluated
between two notches.
"""
from __future__ import annotations

import contextlib

from invisible_core.juggler.connection import Interrupted, TargetClosedError
from invisible_core.juggler.injected import ContextDestroyed, FrameDetached

#: A document whose frame, page or dialog ends the command: there is no scroll left to wait for.
_GONE = (ContextDestroyed, FrameDetached, TargetClosedError, Interrupted)
#: Frames with no scroll after which nothing started.
_IDLE_FRAMES = 2
#: Frames with no scroll after which a scroll that did start is over with no `scrollend`. It is read only when none
#: comes, so a wide margin costs nothing otherwise, while a narrow one would return mid scroll on a loaded machine. The
#: longest run with no scroll seen while one was going on was 2 frames, between two scrolls and between the last scroll
#: and its `scrollend`, on Linux and Windows, headless and headed (probe run 51799765885, 180 scrolls).
_STILL_FRAMES = 30
#: Frames of the top document with none counted by the one waited for, after which that one is painting no more: its
#: frame was hidden.
_UNPAINTED_FRAMES = 60
#: A page that scrolls itself on every frame is never still: after this many `scrollend` the notches are long over, and
#: after this many frames too, for the one that never lets a scroll end.
_ENDS = 3
_MOST_FRAMES = 600

#: Listens to the scrollers above the point `(x, y)` of its document, and to the document.
_LISTEN = """(x, y) => {
  // In the utility world a closed shadow root is read by name: `shadowRoot` is Mozilla's getter there too.
  let hit = document.elementFromPoint(x, y);
  while (hit && openOrClosedShadowRoot(hit)) {
    const inner = openOrClosedShadowRoot(hit).elementFromPoint(x, y);
    if (!inner || inner === hit) break;
    hit = inner;
  }
  // `assignedSlot` does not tell the slot of a closed root; the root does.
  const above = (node) => {
    const root = node.parentNode && node.parentNode.nodeType === 1 && openOrClosedShadowRoot(node.parentNode);
    const slot = root && [...root.querySelectorAll('slot')].find((s) => s.assignedNodes().includes(node));
    return slot || node.parentNode || node.host;
  };
  const scrollers = new Set([document]);
  const roots = [window];
  for (let node = hit; node; node = above(node)) {
    scrollers.add(node);
    if (node.nodeType === 11) roots.push(node);
  }
  const running = new Set();
  let scrolls = 0, ends = 0;
  let waiting = false, frames = 0, idle = 0, still = 0, seen = 0, first = 0;
  const heard = (e) => {
    if (!scrollers.has(e.target)) return;
    if (e.type === 'scroll') { scrolls++; running.add(e.target); }
    else { ends++; running.delete(e.target); }
  };
  const listen = (on) => {
    for (const root of roots) for (const type of ['scroll', 'scrollend'])
      root[on ? 'addEventListener' : 'removeEventListener'](type, heard, {capture: true, passive: true});
  };
  const tick = () => {
    if (!waiting) return;
    for (const target of running) if (target !== document && !target.isConnected) running.delete(target);
    frames++;
    idle = !running.size && scrolls === seen ? idle + 1 : 0;
    still = scrolls === seen ? still + 1 : 0;
    seen = scrolls;
    requestAnimationFrame(tick);
  };
  listen(true);
  return {
    frame: () => hit && /^(i?frame|object|embed)$/.test(hit.localName) ? hit : null,
    start: () => { waiting = true; first = ends; seen = scrolls; requestAnimationFrame(tick); },
    look: (idleFrames, stillFrames, maxEnds, mostFrames) => ({
      frames,
      over: document.visibilityState === 'hidden' || idle >= idleFrames || still >= stillFrames
        || ends - first >= maxEnds || frames >= mostFrames,
    }),
    stop: () => { waiting = false; listen(false); },
  };
}"""


#: One frame of a document, or none if it is not shown: a minimized or covered window paints no frame.
_FRAME = """() => new Promise((done) => {
  if (document.visibilityState === 'hidden') return done();
  const end = () => { document.removeEventListener('visibilitychange', end); done(); };
  document.addEventListener('visibilitychange', end);
  requestAnimationFrame(end);
})"""


@contextlib.contextmanager
def until_over(page, dx: float, dy: float):
    """Around the notches of one scroll of `(dx, dy)`: returns when what they scrolled has stopped."""
    if not (dx or dy):
        yield
        return
    heard: list = []
    try:
        _listen(page, heard)
        yield
        _wait(page, heard)
    finally:
        _stop(page, heard)


def _listen(page, heard: list) -> None:
    """Fills `heard` with `(context, listener)`, the top document first, down to the one under the pointer."""
    frame, point = page.lifecycle.main_frame, page.actions.position
    with contextlib.suppress(*_GONE):
        while frame:
            context = page.injected.context_id(frame)
            x, y = page.actions._hit_point(frame, point)
            listener = page.injected.evaluate_raw(context, "(%s)(%r, %r)" % (_LISTEN, x, y))["objectId"]
            heard.append((context, listener))
            inner = page.injected.call_raw(context, "s => s.frame()", [{"objectId": listener}]).get("objectId")
            if not inner:
                return
            described = page.send("Page.describeNode", {"frameId": frame, "objectId": inner}) or {}
            frame = described.get("contentFrameId")


def _wait(page, heard: list) -> None:
    # The deepest first: a scroll that reaches the end of a frame goes on in the one above it.
    for context, listener in reversed(heard):
        with contextlib.suppress(*_GONE):
            _wait_in(page, context, listener, heard[0][0])


def _wait_in(page, context: str, listener: str, top: str) -> None:
    """Returns when the scrolls of one document are over. The frames of the top one pace the looks."""
    me = [{"objectId": listener}]
    page.injected.call_raw(context, "s => s.start()", me, by_value=True, timeout=None)
    limits = [{"value": n} for n in (_IDLE_FRAMES, _STILL_FRAMES, _ENDS, _MOST_FRAMES)]
    last, unpainted = None, 0
    while unpainted < _UNPAINTED_FRAMES:
        seen = page.injected.call_raw(context, "(s, a, b, c, d) => s.look(a, b, c, d)", me + limits,
                                      by_value=True, timeout=None)["value"]
        if seen["over"]:
            return
        # A document whose frame was hidden paints no more and counts no frame: those of the top one are counted.
        unpainted = unpainted + 1 if seen["frames"] == last else 0
        last = seen["frames"]
        page.injected.call_raw(top, _FRAME, [], by_value=True, timeout=None)


def _stop(page, heard: list) -> None:
    """Takes the listeners off, without waiting: a dialog may be holding the page, and a document that went took them."""
    for context, listener in heard:
        with contextlib.suppress(TargetClosedError):
            page.injected.c.send_async("Runtime.callFunction", {
                "executionContextId": context, "functionDeclaration": "s => s.stop()",
                "args": [{"objectId": listener}], "returnByValue": True}, session=page.injected.session)
            page.injected.c.send_async("Runtime.disposeObject", {
                "executionContextId": context, "objectId": listener}, session=page.injected.session)
