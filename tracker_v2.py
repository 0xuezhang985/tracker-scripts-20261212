"""Start the tracker loop with the new hunting phase (hunt_v2.py).

    python3 tracker_v2.py

Everything else is tracker_loop.py as it was: the same config file, state
file, credentials, flags and stop switches. To go back, start
tracker_loop.py again, or set "hunt_v2": {"on": false} in
tracker_loop_config.json.
"""

import tracker_loop as T
import hunt_v2

if __name__ == '__main__':
    hunt_v2.install()
    T.log('tracker_v2: the hunting phase is hunt_v2.py')
    try:
        T.main()
        T._mark_exit('clean', 'main returned')
    except SystemExit as e:
        T._mark_exit('clean' if e.code in (0, None) else 'exit-code',
                     'SystemExit code=%r' % (e.code,))
        raise
