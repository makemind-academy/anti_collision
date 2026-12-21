#!/usr/bin/env python3
"""anti-collision: the rail controller itself keeps two cranes on one rail 3.0 m apart: it stops a crane before the gap would close, refuses a move towards the other at that distance, and never starts a stopped crane again by itself."""
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
from appplayer import AppPlayer  # noqa: E402
from mcpclient import Server  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "crane_server")
CAP = os.path.join(HERE, "captures")
SERVER_ID = "com.makemind.sample.anti_collision"
MAIN = os.path.join(SERVER, "bin", "server.dart")
C = "controller: "
A_STOPPED = "crane A stopped by the controller at 17.0 m · 3.0 m from crane B"
A_REFUSED = "refused: crane A is 3.0 m from crane B · it cannot move towards it"
NEVER = "reports with the cranes closer than 3.0 m: 0"


def until(s, test, tries=200):
    for _ in range(tries):
        st = s.call("ac.state")
        if test(st):
            return st
        time.sleep(0.1)
    raise AssertionError(st)


def last(st):
    return st["log"][-1]["line"] if st["log"] else ""


def move(s, crane, to, answer):
    s.call("ac.move", {"crane": crane, "to": to})
    return until(s, lambda st: re.fullmatch(C + answer, last(st)))


def lines(st):
    return [entry["line"] for entry in st["log"]]


# The rule, over MCP. The server is started by its absolute path from a folder of no meaning.
with Server(["dart", "run", MAIN], cwd="/") as s:
    st = until(s, lambda st: st["gap"] == "15.0 m apart")
    assert (st["a"], st["b"]) == ("crane A at 5.0 m · stopped", "crane B at 20.0 m · stopped"), st
    move(s, "a", "right", "crane A moving right")
    st = until(s, lambda st: last(st) == C + A_STOPPED)                       # stopped by the controller, nobody asked
    assert st["gap"] == "3.0 m apart", st
    move(s, "a", "right", re.escape(A_REFUSED))
    move(s, "b", "left", "refused: crane B is 3.0 m from crane A · it cannot move towards it")
    move(s, "b", "right", "crane B moving right")
    time.sleep(1.5)
    st = move(s, "b", "stop", r"crane B stopped at \d+\.0 m")
    time.sleep(0.9)
    st = s.call("ac.state")
    assert st["a"] == "crane A at 17.0 m · stopped", st                       # room again, and crane A did not start by itself
    s.call("ac.move", {"crane": "a", "to": "right"})                          # both towards each other, asked in the same instant
    s.call("ac.move", {"crane": "b", "to": "left"})
    st = until(s, lambda st: st["a"].endswith("stopped") and st["b"].endswith("stopped")
               and C + "crane B moving left" in lines(st) and "by the controller" in last(st))
    assert st["gap"] == "3.0 m apart", st
    stops = [entry for entry in lines(st)[-2:] if "stopped by the controller" in entry]
    assert len(stops) == 2 and any("crane A" in e for e in stops) and any("crane B" in e for e in stops), st
    move(s, "b", "right", "crane B moving right")
    st = until(s, lambda st: last(st) == C + "crane B stopped at the end of the rail · 30.0 m")
    move(s, "b", "right", "refused: crane B is at the end of the rail")
    move(s, "a", "left", "crane A moving left")
    until(s, lambda st: last(st) == C + "crane A stopped at the end of the rail · 0.0 m")
    st = s.call("ac.state")
    assert st["gap"] == "30.0 m apart" and st["never"] == NEVER, st

# The same on the screen.
ap = AppPlayer()
ap.register_server(SERVER_ID, "Anti Collision", server_dir=SERVER)
ap.restart()
ap.open_server(SERVER_ID)
ap.wait_text("IRONBRIDGE STEEL YARD · BAY 2")
ap.wait_exact("15.0 m apart", timeout=20)
ap.tap("Crane A right")
ap.wait_exact(C + A_STOPPED, timeout=15)
ap.tap("Crane A right")
ap.wait_exact(C + A_REFUSED, timeout=10)
ap.expect_text("3.0 m apart")
ap.expect_text("crane A at 17.0 m · stopped")
ap.expect_text(NEVER)
ap.shot(f"{CAP}/01_crane_a_stopped_three_metres_from_crane_b.png")
ap.tap("Crane B right")
ap.wait_exact(C + "crane B moving right", timeout=10)
ap.wait_text("crane B at 2", timeout=10)
ap.tap("Stop crane B")
ap.wait_text("crane B stopped at ", timeout=10)
time.sleep(1.0)
ap.expect_text("crane A at 17.0 m · stopped")
ap.expect_text(NEVER)
ap.shot(f"{CAP}/02_crane_b_moved_away_crane_a_stays_stopped.png")
print("anti-collision: crane A was stopped by the controller 3.0 m from crane B and refused to move closer; when "
      "crane B moved away crane A stayed stopped; the cranes were never closer than 3.0 m")
