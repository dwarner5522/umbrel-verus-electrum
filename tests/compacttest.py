'''Build-time check: ElectrumX must survive its 16-bit history flush counter filling up.

Usage: compacttest.py <electrumx dir> <compact.py>
'''
import array
import asyncio
import os
import struct
import subprocess
import sys
import tempfile

ELECTRUMX_DIR, COMPACT_SCRIPT = (os.path.abspath(path) for path in sys.argv[1:3])
sys.path.insert(0, ELECTRUMX_DIR)
from electrumx.lib.hash import HASHX_LEN
from electrumx.lib.server_base import ServerBase
from electrumx.lib.util import pack_be_uint16
from electrumx.server.db import DB
from electrumx.server.env import Env

work = tempfile.mkdtemp()
os.environ.update(COIN='Verus', NET='mainnet', DB_DIRECTORY=work, DAEMON_URL='x', ELECTRUMX_DIR=ELECTRUMX_DIR,
                  ALLOW_ROOT='1')  # image builds run as root
loop = asyncio.get_event_loop()


def open_db():
    db = DB(Env())
    loop.run_until_complete(db.open_for_serving())
    return db


def close_db(db):
    db.history.close_db()
    db.utxo_db.close()


def check(db, expected):
    for hashX, txs in expected.items():
        assert array.array('I', db.history.get_txnums(hashX, limit=None)) == txs, 'history changed'


def compact():
    subprocess.run([sys.executable, COMPACT_SCRIPT], check=True)


# One flush per block until the counter is full, as on a server that has caught up.
db = open_db()
expected = {bytes([n]) * HASHX_LEN: array.array('I') for n in range(7)}
hashXs = list(expected)
with db.history.db.write_batch() as batch:  # history.flush() would sync the disk 65,535 times
    for tx_num in range(65535):
        for hashX in {hashXs[0], hashXs[tx_num % 7]}:
            expected[hashX].append(tx_num)
            batch.put(hashX + pack_be_uint16(tx_num + 1), array.array('I', [tx_num]).tobytes())
    db.history.flush_count = 65535
    db.history.write_state(batch)
db.first_sync = False
db.set_flush_count(db.history.flush_count)
check(db, expected)

# This is the failure being prevented: the next block can't be flushed.
db.history.unflushed[hashXs[0]].append(65535)
try:
    db.history.flush()
    sys.exit('the flush counter did not overflow: is compaction still needed?')
except struct.error:
    pass
close_db(db)

compact()
db = open_db()
print('flush count after compaction:', db.history.flush_count)
assert db.history.flush_count < 100 and db.utxo_flush_count == db.history.flush_count
check(db, expected)

# New blocks can be indexed again, and come after the compacted history.
for tx_num in range(65535, 65545):
    expected[hashXs[0]].append(tx_num)
    db.history.unflushed[hashXs[0]].append(tx_num)
    db.history.flush()
db.set_flush_count(db.history.flush_count)
count = db.history.flush_count
check(db, expected)
close_db(db)

# Below the threshold nothing is touched.
compact()
db = open_db()
assert db.history.flush_count == count
check(db, expected)
close_db(db)


# A crash while serving must end the process instead of hanging.
class Crashing(ServerBase):
    async def serve(self, shutdown_event):
        raise RuntimeError('deliberate crash for this test')


loop.run_until_complete(asyncio.wait_for(Crashing(Env())._main(loop), 10))
print('history compaction and crash exit ok')
