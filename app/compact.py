'''Compacts ElectrumX's history index when its flush counter is getting full.

ElectrumX numbers every history flush with a 16-bit counter. Once it has caught up it flushes on
every block, so after about 65,000 blocks (45 days on Verus) the counter overflows and ElectrumX
cannot index another block. Compaction merges the history rows and resets the counter.

Run by supervisor.py before each ElectrumX start, with ElectrumX's own environment. Does nothing
unless it is needed. Interrupting it is safe: the next run continues where it stopped.
'''
import ast
import asyncio
import logging
import os
import sys

import plyvel

COMPACT_AT = int(os.environ.get('COMPACT_AT_FLUSH_COUNT', '40000'))


def read_state(name, key):
    path = os.path.join(os.environ['DB_DIRECTORY'], name)
    if not os.path.isdir(path):
        return {}
    db = plyvel.DB(path)
    try:
        return ast.literal_eval((db.get(key) or b'{}').decode())
    finally:
        db.close()


def main():
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format='%(levelname)s:%(name)s:%(message)s')
    flush_count = read_state('hist', b'state\0\0').get('flush_count', 0)
    # ElectrumX can't compact an index that is still being built for the first time
    if flush_count < COMPACT_AT or read_state('utxo', b'state').get('first_sync', True):
        return

    logging.info('history flush count is %s of 65,535: compacting the index', format(flush_count, ','))
    sys.path.insert(0, os.environ.get('ELECTRUMX_DIR', '/opt/electrumx'))
    from compact_history import compact_history
    asyncio.get_event_loop().run_until_complete(compact_history())
    logging.info('compaction finished')


if __name__ == '__main__':
    main()
