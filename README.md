# anti-collision

Two operators each watching their own hook do not see the other crane, and a screen that shows both is looked at after the bang. So the rail controller itself keeps two cranes on one rail 3.0 m apart. It stops a crane before the step that would close the gap, and refuses a move towards the other at that distance. A crane it has stopped stays stopped: when the other moves away, nothing starts by itself. The screen subscribes to `yard://bay-2/rail` and shows the controller's own answers, with a count of reports with the cranes closer than 3.0 m, which stays at 0.

Crane A starts at 5.0 m and crane B at 20.0 m on a 30 m rail.

| What happens | The controller |
|---|---|
| Crane A right | crane A moving right, then: crane A stopped by the controller at 17.0 m · 3.0 m from crane B |
| Crane A right again | refused: crane A is 3.0 m from crane B · it cannot move towards it |
| Crane B right, then stopped | crane B stopped at 21.0 m — and crane A stays stopped at 17.0 m |
| Both towards each other at once | both stopped by the controller, 3.0 m apart |
| Crane B right to the end | crane B stopped at the end of the rail · 30.0 m |

## What is here

- `railc/railc.c` — a C stand-in for the rail controller and the two cranes. There is no hardware.
- `crane_server/` — Dart MCP server (`mcp_server` from pub.dev) that runs the controller, keeps its reports and log as the resource `yard://bay-2/rail`, and serves the app's page as a `ui://` resource.
- `anti_collision.mbd/` — the app as a folder of JSON. No build step.
- `captures/` — screenshots taken from AppPlayer by `verify.py`.
- `verify.py`, `verify.sh` — the check.

## Open it in AppPlayer

Build the stand-in once with `cc -O2 -o railc railc.c` in `railc/`. Add a server app with command `dart`, arguments `run <absolute path>/crane_server/bin/server.dart`. The server finds its own files from where it is, so no working folder is needed.

## Verify

```bash
bash verify.sh
```

Over MCP first, every row of the table, both cranes sent towards each other in the same instant, and both ends of the rail, then on the screen.
