'''Build-time check: ElectrumX must not start before the Verus node is synced.

Usage: supervisortest.py <app dir>
'''
import base64
import json
import os
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import plyvel

reply = {}


class Node(BaseHTTPRequestHandler):
    def do_POST(self):
        assert self.headers['Authorization'] == 'Basic ' + base64.b64encode(b'user:p@ss').decode()
        assert json.loads(self.rfile.read(int(self.headers['Content-Length'])).decode())['method'] == 'getinfo'
        # verusd answers with HTTP 500 while it is starting
        body = json.dumps({'result': reply or None, 'error': None if reply else {'code': -28}}).encode()
        self.send_response(200 if reply else 500)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


node = HTTPServer(('127.0.0.1', 0), Node)
threading.Thread(target=node.serve_forever, daemon=True).start()
work = tempfile.mkdtemp()
os.environ.update(DB_DIRECTORY=work, DAEMON_HOST='127.0.0.1', DAEMON_RPC_PORT=str(node.server_port),
                  DAEMON_RPC_USER='user', DAEMON_RPC_PASS='p@ss')
sys.path.insert(0, os.path.abspath(sys.argv[1]))
import supervisor

now = time.time()
old = now - 90 * 86400
assert not supervisor.node_ready({'blocks': 0, 'tiptime': now}, -1), 'empty node'
assert not supervisor.node_ready({'blocks': 500000, 'tiptime': old}, -1), 'syncing node, no index'
assert not supervisor.node_ready({'blocks': 500000, 'tiptime': old}, 0), 'syncing node, empty index'
assert not supervisor.node_ready({'blocks': 500000, 'tiptime': old}, 4000000), 'resyncing node, old index'
assert supervisor.node_ready({'blocks': 4377000, 'tiptime': now - 60}, -1), 'synced node'
assert supervisor.node_ready({'blocks': 4377000, 'tiptime': old}, 4376990), 'offline node, finished index'

assert supervisor.index_height() == -1
db = plyvel.DB(os.path.join(work, 'utxo'), create_if_missing=True)
db.put(b'state', repr({'height': 1234, 'first_sync': False}).encode())
db.close()
assert supervisor.index_height() == 1234

# Starting node, then an empty one, then a syncing one, then a synced one
supervisor.NODE_POLL_INTERVAL = 0.05
waiter = threading.Thread(target=supervisor.wait_for_node, daemon=True)
waiter.start()
for info, message in (({}, 'Waiting for the Verus node…'),
                      ({'blocks': 0, 'tiptime': 0}, 'Waiting for the Verus node to finish syncing…'),
                      ({'blocks': 500000, 'tiptime': old}, 'Waiting for the Verus node to finish syncing…')):
    reply = info
    time.sleep(0.5)
    assert waiter.is_alive(), 'did not wait for {}'.format(info)
    assert supervisor.state['message'] == message, supervisor.state['message']
reply = {'blocks': 4377000, 'tiptime': now}
waiter.join(5)
assert not waiter.is_alive(), 'still waiting for a synced node'


def poll_once():
    '''One round of the status poll with the Electrum port open.'''
    class Once:
        def __init__(self):
            self.stop = False

        def wait(self, _):
            stop, self.stop = self.stop, True
            return stop

    supervisor.shutting_down = Once()
    supervisor.poll()
    return supervisor.state['phase'], supervisor.state['progress']


supervisor.child = object()
supervisor.electrum_port_open = lambda: True
for heights, phase in (((0, 0), 'syncing'), ((0, 4377000), 'syncing'), ((4098881, 4377000), 'syncing'),
                       ((4376999, 4377000), 'ready'), ((4377000, 4377000), 'ready')):
    supervisor.admin_rpc = lambda _, h=heights: {'db_height': h[0], 'daemon_height': h[1], 'sessions': 1}
    result = poll_once()
    assert result[0] == phase and (result[1] == 1) == (phase == 'ready'), (heights, result)

print('supervisor waits for a synced node')
