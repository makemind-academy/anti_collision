import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:mcp_server/mcp_server.dart';

import 'serve_bundle.dart';

/// crane_server — bay 2 of a steel yard, two cranes on one rail.
///
/// Two operators each watching their own hook do not see the other crane,
/// and a screen that shows both is looked at after the bang. So the rail
/// controller itself keeps the cranes 3.0 m apart. It stops a crane before
/// the gap would close, refuses a move towards the other at that distance,
/// and never starts a stopped crane again by itself. The screen shows the
/// controller's own answers. The controller is `../railc/railc`, a C
/// stand-in — there is no hardware.
void main(List<String> args) async {
  // Relative paths below are the server folder's, wherever the server is started from.
  Directory.current = File.fromUri(Platform.script).parent.parent;
  const config = McpServerConfig(
    name: 'Anti Collision',
    version: '1.0.0',
    capabilities: ServerCapabilities(
      tools: ToolsCapability(listChanged: true),
      resources: ResourcesCapability(listChanged: true, subscribe: true),
    ),
  );
  final server = McpServer.createServer(config);
  final cranes = CraneServer(server)..register();
  registerBundleUi(server, '../anti_collision.mbd');
  final transport = McpServer.createStdioTransport().get();
  server.connect(transport);
  await cranes.start('../railc/railc');
  // A stdio server lives as long as its client: when the client closes
  // the connection, the process ends with it.
  await transport.onClose;
  exit(0);
}

class CraneServer {
  CraneServer(this.server);

  final Server server;

  static const _uri = 'yard://bay-2/rail';

  /// The gap the controller keeps, in decimetres.
  static const _gapDm = 30;

  late Process _proc;
  var _seen = false;
  var _a = 0;
  var _b = 0;
  var _movingA = 0;
  var _movingB = 0;

  /// Reports seen with the cranes closer than the gap. The controller never makes one.
  var _tooClose = 0;
  final _log = <String>[];

  Future<void> start(String path) async {
    _proc = await Process.start(path, const []);
    _proc.stdout.transform(utf8.decoder).transform(const LineSplitter()).listen((line) {
      final m = jsonDecode(line) as Map;
      if (m.containsKey('event')) {
        _log.add('controller: ${m['event']}');
      } else {
        _seen = true;
        _a = (m['a'] as num).toInt();
        _b = (m['b'] as num).toInt();
        _movingA = (m['ma'] as num).toInt();
        _movingB = (m['mb'] as num).toInt();
        if (_b - _a < _gapDm) _tooClose++;
      }
      server.notifyResourceUpdated(_uri);
    });
  }

  String _m(int dm) => '${dm ~/ 10}.${dm % 10} m';

  String _moving(int d) => d > 0 ? 'moving right' : d < 0 ? 'moving left' : 'stopped';

  Map<String, Object> state() => {
        'gap': !_seen ? 'waiting for the controller' : '${_m(_b - _a)} apart',
        'alert': _seen && _b - _a <= _gapDm,
        'a': !_seen ? '' : 'crane A at ${_m(_a)} · ${_moving(_movingA)}',
        'b': !_seen ? '' : 'crane B at ${_m(_b)} · ${_moving(_movingB)}',
        'never': 'reports with the cranes closer than 3.0 m: $_tooClose',
        'log': [for (final l in _log.length > 7 ? _log.sublist(_log.length - 7) : _log) {'line': l}],
        'source': 'C stand-in rail controller and cranes, no hardware',
      };

  void register() {
    server.addResource(
      uri: _uri,
      name: 'Bay 2 rail',
      description: 'The two cranes, the gap and the controller log',
      mimeType: 'application/json',
      handler: (uri, params) async => ReadResourceResult(contents: [
        ResourceContentInfo(uri: _uri, mimeType: 'application/json', text: jsonEncode(state())),
      ]),
    );
    CallToolResult result() => CallToolResult(content: [TextContent(text: jsonEncode(state()))]);
    server.addTool(
      name: 'ac.state',
      description: 'The rail, as the resource shows it',
      inputSchema: const {'type': 'object', 'properties': {}},
      handler: (args) async => result(),
    );
    server.addTool(
      name: 'ac.move',
      description: 'Move crane a or b: right, left or stop',
      inputSchema: const {
        'type': 'object',
        'properties': {
          'crane': {'type': 'string'},
          'to': {'type': 'string'},
        },
      },
      handler: (args) async {
        final crane = args['crane'];
        final to = args['to'];
        if (const ['a', 'b'].contains(crane) && const ['right', 'left', 'stop'].contains(to)) {
          _proc.stdin.writeln('$crane $to');
        }
        return result();
      },
    );
  }
}
