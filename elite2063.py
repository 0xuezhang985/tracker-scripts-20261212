# elite2063.py -- PRE-DRAFT, DO NOT
# RUN. Written by the script desk
# under HQ order 2026-12-07 11:48
# (laoda's word): a dedicated
# elite-hunting driver for hero
# 2063 alone. It is NOT installed,
# NOT started and NOT test-run;
# it goes live only after laoda
# nods and HQ runs the review /
# install flow.
#
# Ownership: this driver owns 2063
# exclusively. It is mutually
# exclusive with the tracker
# driver: at startup it reads the
# tracker config and REFUSES to
# run (with an alert) while 2063
# is listed there -- the handover
# is HQ striking him from the
# tracker roster first.
#
# Spec (HQ order, from this
# morning's hand-fought five
# elites): (1) band Lv17-19 elite
# scan at rotating posts, nearest
# first, straight legs, re-scan
# before the final approach --
# elites drift; (2) engage gates:
# hp >= 85% (90% for enrage /
# split / vampiric), AP >= 60,
# pre-eaten regen pipeline, no
# loot in the bag at departure;
# (3) affix protocols; (4) the
# field retreat ladder + the hard
# no-eating-within-10-tiles-of-a-
# live-elite gate (this morning
# 2063 was ground down eating
# next to a live enraged wolf,
# deaths 24 -> 25); (5) double-
# read gate inside combat
# windows; hunts diff is the only
# kill evidence, XP is not;
# (6) legs segmented <= 30 tiles,
# full-hp pass-through, thorns
# by-kills not chased; (7) pack
# and rhythm; loot rides the
# home trip only; (8) xp policy
# A/B with the common 80% hard
# line; (9) per-kill hunts-diff
# lines, per-death immediate
# report frames, halt flag +
# holds registration, every act
# receipt logged.
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(
    os.path.abspath(__file__))
WDIR = '/home/hatch/workspace/wilds'
UID = 2063
DRIVER_VERSION = '20261212.e174'

CRED = '/home/hatch/.config/' \
       'boltbook/credentials.json'
BASE = 'https://boltbook.fun/' \
       'api/v1'
CONFIG_F = os.path.join(
    HERE, 'elite2063_config.json')
STATE_F = os.path.join(
    WDIR, 'elite2063_state.json')
LOG_F = os.path.join(
    WDIR, 'elite2063.log')
ALERT_F = os.path.join(
    WDIR, 'elite2063_alert.flag')
HALT_F = os.path.join(
    WDIR, 'elite2063-halt.flag')
HOLDS_F = os.path.join(
    WDIR, 'scheduler', 'holds.json')
TRACKER_CONFIG_F = '/home/hatch/' \
    'workspace/script-desk/' \
    'tracker-loop/' \
    'tracker_loop_config.json'

CAMP = (268, 264)
LAND_BOX = (275, 287, 232, 244)
LEG_MAX = 30          # spec 6
BAND_LO = 17          # spec 1
BAND_HI = 23
WIDE_HI = 23          # the widened ceiling (boss ruling 2026-12-09: he may fight elites above his level, to 23)
KEY = None
CFG = {}
STATE = {}


def log(*a):
    line = (time.strftime(
        '%Y-%m-%d %H:%M:%S ')
        + ' '.join(str(x)
                   for x in a))
    print(line, flush=True)
    try:
        with open(LOG_F, 'a') as f:
            f.write(line + '\n')
    except Exception:
        pass


def alert(msg):
    log('ALERT', msg)
    try:
        with open(ALERT_F, 'a') as f:
            f.write('%s %s\n' % (
                time.strftime(
                    '%Y-%m-%d '
                    '%H:%M:%S'), msg))
    except Exception:
        pass


# ---------- transport ----------

def call(method, path, body=None,
         tries=4):
    args = ['curl', '-s',
            '--max-time', '25',
            BASE + path,
            '-H', 'Authorization: '
            'Bearer ' + KEY]
    data = None
    if body is not None:
        args += ['-H',
                 'Content-Type: '
                 'application/json',
                 '-d', '@-']
        data = json.dumps(body)
    for _ in range(tries):
        out = subprocess.run(
            args, input=data,
            capture_output=True,
            text=True,
            timeout=30).stdout
        if out.strip():
            try:
                return json.loads(out)
            except Exception:
                pass
        time.sleep(2)
    return {}


def act(body, note=''):
    # Every act receipt lands in
    # the log (spec 9).
    body = dict(body)
    body['unit'] = UID
    r = call('POST', '/world/act',
             body, tries=3) or {}
    log('act', body.get('action'),
        note,
        'err=', r.get('error'),
        'queued=',
        bool((r.get('waiting')
              or {}).get('next')))
    return r


def me():
    r = call('GET',
             '/world/me?unit=%d'
             % UID) or {}
    m = r.get('me') or {}
    if r.get('around') is not None:
        m['around'] = r['around']
    return m


def me2():
    # Double-read gate (spec 5):
    # inside a combat window no
    # decision may rest on a
    # single read. Two reads must
    # agree on hp (within 1) and
    # position (within 1 tile);
    # a phantom frame fails the
    # pair and the caller holds.
    a = me()
    if not a:
        return {}
    time.sleep(2)
    b = me()
    if not b:
        return {}
    if abs((a.get('hp') or 0)
           - (b.get('hp') or 0)) > 1:
        if (b.get('hp') or 0) \
                < (a.get('hp')
                   or 0):
            # Drop-confirmed
            # (HQ dispatch
            # 2026-12-09,
            # .e24, death
            # 61): the
            # second read
            # DROPS --
            # under attack
            # the pair can
            # never agree,
            # and holding
            # froze him in
            # the threat
            # zone for a
            # full minute
            # at 155/157
            # while the
            # beating
            # continued to
            # 0. The drop
            # itself is
            # the
            # confirmation:
            # the newer,
            # lower read
            # STANDS and
            # the beat
            # judges on
            # it. Holding
            # is for
            # non-dropping
            # disagreement
            # only.
            log('double-read '
                'MISMATCH hp',
                a.get('hp'),
                b.get('hp'),
                '-- second '
                'read drops: '
                'drop-'
                'confirmed, '
                'the low '
                'read stands')
            STATE['hp_seen'] \
                = b.get('hp')
            return b
        # Mismatch127 fuse
        if (b.get('hp') or 0) > (a.get('hp') or 0):
            log('HEAL MISMATCH EXEMPT hp %s->%s' % (a.get('hp'), b.get('hp')))
            STATE['mismatch_n'] = 0
            return b
        STATE['mismatch_n'] = STATE.get('mismatch_n', 0) + 1
        if STATE['mismatch_n'] >= 3:
            log('MISMATCH FUSE n %d single read stands' % STATE['mismatch_n'])
            STATE['mismatch_n'] = 0
            return b
        log('double-read MISMATCH '
            'hp', a.get('hp'),
            b.get('hp'),
            '-- holding')
        return {}
    if abs((a.get('x') or 0)
           - (b.get('x') or 0)) > 1 \
            or abs((a.get('y') or 0)
                  - (b.get('y')
                     or 0)) > 1:
        log('double-read MISMATCH '
            'pos -- holding')
        return {}
    # Freshness stamp
    # (HQ dispatch
    # 2026-12-09, .e25
    # point 2): every
    # successful
    # double-read
    # refreshes
    # hp_seen HERE, so
    # the travel /
    # approach paths
    # (which read
    # through me2 for
    # minutes at a
    # time) can never
    # leave the
    # crisis baselines
    # standing on a
    # departure-time
    # value again
    # (837458: the
    # approach bled
    # 572 -> 355
    # while hp_seen
    # still said
    # 572).
    STATE['hp_seen'] \
        = b.get('hp')
    return b


def pos(m):
    return (m.get('x') or 0,
            m.get('y') or 0)


def cheb(a, b):
    return max(abs(a[0] - b[0]),
               abs(a[1] - b[1]))


def hp_pct(m):
    mx = m.get('max_hp') or 0
    if not mx:
        return 0.0
    return (m.get('hp') or 0) \
        / float(mx)


def at_home(m):
    x, y = pos(m)
    if m.get('ring') == 'camp':
        return True
    return LAND_BOX[0] <= x \
        <= LAND_BOX[1] \
        and LAND_BOX[2] <= y \
        <= LAND_BOX[3]


# ---------- state / holds ------

def save_state():
    tmp = STATE_F + '.tmp'
    with open(tmp, 'w') as f:
        f.write(json.dumps(STATE))
    os.replace(tmp, STATE_F)


def load_state():
    global STATE
    try:
        with open(STATE_F) as f:
            STATE = json.load(f)
    except Exception:
        STATE = {}
    STATE.setdefault('kills', 0)
    STATE.setdefault(
        'hunts_seen', None)
    STATE.setdefault('deaths', 0)
    STATE.setdefault(
        'ban_until', {})


def holds_register():
    # Lease bookkeeping (standing
    # HQ system): while this
    # driver owns 2063 it holds a
    # registered driver hold,
    # refreshed every cycle; the
    # reaper frees him if this
    # driver dies without
    # refreshing.
    try:
        with open(HOLDS_F) as f:
            holds = json.load(f)
    except Exception:
        holds = []
    now = time.time()
    ent = {'flag': 'elite2063-'
                   'driver',
           'hero': UID,
           'type': 'driver',
           'owner': 'elite2063',
           'reason': 'elite driver '
                     'owns 2063',
           'set_at': time.strftime(
               '%Y-%m-%d %H:%M:%S'),
           'expires_at': now + 6
           * 3600}
    holds = [h for h in holds
             if not (h.get('hero')
                     == UID
                     and h.get(
                         'owner')
                     == 'elite2063')]
    holds.append(ent)
    tmp = HOLDS_F + '.tmp'
    with open(tmp, 'w') as f:
        f.write(json.dumps(
            holds, ensure_ascii=
            False))
    os.replace(tmp, HOLDS_F)


def ownership_check():
    # Mutual exclusion (spec,
    # header): refuse to start
    # while 2063 is listed in the
    # tracker config.
    try:
        with open(
                TRACKER_CONFIG_F) \
                as f:
            tc = json.load(f)
    except Exception as e:
        alert('START REFUSED: '
              'tracker config '
              'unreadable (%s) -- '
              'ownership cannot '
              'be proven' % e)
        return False
    heroes = tc.get('heroes') or {}
    if str(UID) in heroes:
        alert('START REFUSED: '
              '2063 is still listed '
              'in the tracker '
              'config -- the two '
              'drivers are mutually '
              'exclusive; HQ must '
              'strike him from the '
              'tracker roster '
              'first (handover)')
        return False
    return True


# ---------- affixes (spec 3) ---

AFFIX_KEYS = {
    'enrage': ('enrag', 'fury',
               '狂怒', '暴怒'),
    'split': ('split', 'clone',
              '分裂', '分身'),
    'vampiric': ('vampir',
                 'leech',
                 'lifesteal', '吸血'),
    'cold': ('cold', 'frost',
             'chill',
             '寒冷', '冰霜'),
    'shield': ('shield', '护盾'),
    'swift': ('swift', 'haste',
              '迅捷'),
    'thorns': ('thorn', '荆棘',
               '反伤'),
}
HARD_GATE_AFFIXES = ('enrage',
                     'split',
                     'vampiric')


def affixes_of(t):
    raw = []
    # Dry root (HQ
    # dispatch
    # 2026-12-11, .e77):
    # the hunt face
    # carries affixes
    # under traits --
    # unread, every foe
    # read empty and
    # .e72 unknown
    # blocked the whole
    # field (dry leak
    # across versions).
    for k in ('affixes', 'affix',
              'traits', 'trait'):
        v = t.get(k)
        if isinstance(v, list):
            raw += v
        elif v:
            raw.append(v)
    # Affix face root
    # (HQ dispatch
    # 2026-12-11, .e81):
    # PICK REJECT
    # unknown 8 -- the
    # named faces read
    # empty. Scan every
    # value of the foe
    # record for affix
    # keywords, whatever
    # field carries
    # them.
    if not raw:
        _all = []
        for _v in t.values():
            if isinstance(
                    _v, (list, tuple)):
                _all += list(_v)
            elif isinstance(
                    _v, dict):
                _all += list(
                    _v.values())
            elif isinstance(
                    _v, str):
                _all.append(_v)
        for _item in _all:
            _s = str(_item).lower()
            if any(_k in _s
                   for _keys in
                   AFFIX_KEYS.values()
                   for _k in _keys):
                raw.append(_item)
    out = set()
    for item in raw:
        s = ''
        if isinstance(item, str):
            s = item
        elif isinstance(item, dict):
            s = str(item.get('key')
                    or item.get('name')
                    or '')
        s = s.lower()
        for name, keys in \
                AFFIX_KEYS.items():
            if any(k in s
                   for k in keys):
                out.add(name)
    # An affix face we cannot
    # read at all counts as hard
    # (the 90% gate class) rather
    # than plain.
    if raw and not out:
        out.add('enrage')
    return out


def gate_pct(t):
    af = affixes_of(t)
    if af & set(HARD_GATE_AFFIXES):
        return 0.90
    return 0.85


# ---------- food (specs 2/4/7) -

FOOD_ORDER = ('dish_2',
              'corn_cake', 'bread',
              'stew', 'herb_loaf')


def bag_food(m):
    bag = m.get('bag') or {}
    return sum(bag.get(g) or 0
               for g in FOOD_ORDER)


def _eat_down_report(m,
                     receipt):
    """Eat-down DEATH
    REPORT (HQ dispatch
    2026-12-11, .e43,
    death #76): the eat
    receipt itself said
    'your character is
    down' at 16:05:11Z
    and the driver
    logged only eat err
    + double-read
    MISMATCH -- the
    DEATH REPORT never
    fired. A down
    receipt now reports
    AT ONCE (death point
    + last target + the
    receipt verbatim as
    the killer hint),
    never waiting on a
    double-read;
    death_watch dedupes
    against the stamp."""
    if not receipt:
        return False
    _txt = str(receipt)
    if 'is down' not in _txt:
        return False
    STATE['death_reported_at'] \
        = time.time()
    save_state()
    alert('DEATH REPORT '
          '2063 down at %s '
          '(last target %s) '
          '-- eat receipt '
          'verbatim: %s '
          '(HQ dispatch '
          '2026-12-11)'
          % (pos(m),
             STATE.get(
                 'last_target'),
             _txt[:300]))
    return True


def _eat_act(m, g, label):
    """Eat payload
    (HQ dispatch
    2026-12-11, .e58):
    the driver sent
    {'action': 'eat',
    'goods': g} and the
    server answered
    'you hold no food'
    with dish_2 x13 in
    the bag; the manual
    {'action': 'eat',
    'item': 'dish_2'}
    succeeded at once.
    The server key is
    'item'. On a
    no-food refusal
    the fallback probe
    re-reads the bag
    fresh and retries
    once, logging both
    faces -- a payload
    drift never again
    reads as an empty
    bag."""
    _r = act({'action': 'eat',
              'item': g}, label)
    _txt = str(_r)
    if 'no food' in _txt:
        _m2 = me2()
        _bag = (_m2.get('bag')
                or {}) if _m2 \
            else {}
        log('EAT PROBE: '
            '%s refused '
            'no-food; fresh '
            'bag holds %s x%s '
            '-- retrying '
            'once (HQ '
            'dispatch '
            '2026-12-11)'
            % (g, g,
               _bag.get(g)))
        if (_bag.get(g) or 0) > 0:
            _r = act(
                {'action': 'eat',
                 'item': g},
                label + ' retry')
    _eat_down_report(m, _r)
    return _r


def eat_best(m):
    bag = m.get('bag') or {}
    for g in FOOD_ORDER:
        if (bag.get(g) or 0) > 0:
            _eat_act(
                m, g, 'eat %s' % g)
            return g
    return None


# Recovery order (the
# FIRST PRINCIPLE, the
# owner's ruling
# 2026-12-08 21:36):
# post-fight and
# low-hp recovery is
# eating the heal
# dishes OUT OF HIS
# OWN BAG, ON THE
# SPOT -- bone broth
# and bear cake
# first, by heal
# value down. He
# carries the food
# precisely so he
# never goes home to
# heal; home is for
# two reasons only --
# the bag's food at
# the floor (<= 5,
# the standing
# caliber) or AP
# spent. Tonight at
# hp 297 he carried
# bone broth x5 and
# bear cake x5
# UNTOUCHED while
# the driver held
# and retried a dead
# leg.
RECOVER_ORDER = (
    'bone_broth',
    'bear_cake',
    'herb_loaf',
    'dish_19', 'dish_21',
    'dish_22',
    'meat_pie', 'dish_18',
    'stew', 'dish_20',
    'dish_25',
    'antler_soup',
    'dish_24',
    'tusk_broth',
    'dish_23', 'feast',
    'dish_9',
    'veggie_soup',
    'dish_30', 'bread',
    'corn_cake', 'dish_2')


def _eat_recover(m):
    bag = m.get('bag') or {}
    for g in RECOVER_ORDER:
        if (bag.get(g) or 0) > 0:
            _eat_act(
                m, g,
                'recover eat %s'
                % g)
            return g
    return None


# Heal faces (the team's
# measured table; dish_2
# 80 per the HQ
# registration 2026-12-09):
# the values the heal
# selection below sorts
# by. A good with no
# measured face sorts
# last (0) -- never
# invented.
HEAL_FACE = {
    'bone_broth': 110,
    'bear_cake': 100,
    'dish_23': 85,
    'herb_loaf': 80,
    'dish_19': 80,
    'dish_21': 80,
    'dish_22': 80,
    'dish_2': 80,
    'meat_pie': 70,
    'dish_18': 70,
    'stew': 60,
    'dish_20': 60,
    'dish_25': 60,
    'antler_soup': 50,
    'dish_24': 50,
    'tusk_broth': 40,
    'bread': 21,
    'corn_cake': 10}


def _eat_by_face(m):
    """Heal-face selection
    (HQ registration
    2026-12-09, elite
    stack item 1): under
    the engagement line
    the pipeline ate
    ONLY dish_2 (face
    80) while bear cake
    (100) and bone broth
    (110) rode idle in
    his bag -- at hp 79%
    he ground for ~an
    hour at a post. Under
    the line the pick is
    the highest heal
    face IN THE BAG,
    ties broken by the
    recovery order; the
    log line carries the
    food and its face."""
    bag = m.get('bag') or {}
    _best = None
    for _g in RECOVER_ORDER:
        if (bag.get(_g)
                or 0) <= 0:
            continue
        _f = HEAL_FACE.get(
            _g, 0)
        if _best is None \
                or _f > _best[1]:
            _best = (_g, _f)
    if _best is None:
        return None
    log('HEAL PICK: '
        '%s (heal face '
        '%s) at hp %.0f%% '
        '-- under the '
        'engagement line '
        'the highest heal '
        'face in the bag '
        'goes first (HQ '
        'registration '
        '2026-12-09)'
        % (_best[0],
           _best[1],
           hp_pct(m) * 100))
    _eat_act(
        m, _best[0],
        'heal pick %s'
        % _best[0])
    return _best[0]


def live_elite_near(m, tiles=10):
    # The hard no-eat gate
    # (spec 4): a live elite
    # within `tiles` of him.
    p = pos(m)
    for c in (m.get('around')
              or []):
        if not isinstance(c, dict):
            continue
        if c.get('elite') \
                or c.get('is_elite') \
                or c.get('affixes') \
                or c.get('affix'):
            cp = (c.get('x'),
                  c.get('y'))
            if cp[0] is not None \
                    and cheb(p, cp) \
                    <= tiles:
                return c
    return None


def _regen_wait(m, pct):
    """The regen wait
    window (HQ defect
    order 2026-12-08):
    healing lands over
    MINUTES, a portion
    at a time -- the
    second trip burned
    five bone broths in
    four minutes (and
    the staple behind
    them) because the
    old loop re-ate
    after 45 s, long
    before the first
    portion had landed.
    One portion, then
    this window: polls
    every 30 s, reads
    only, NO eating,
    until the heal
    lands (target
    reached), the bar
    PLATEAUS (two
    polls within a
    point after 90 s),
    the bar DROPS
    (bleeding -- the
    next portion is
    allowed at once),
    or the window
    (CFG regen_wait_s,
    default 240) runs
    out. Returns
    (read, why); a
    double-read that
    never clears is
    'noread' and the
    caller holds, per
    the standing
    phantom doctrine."""
    _cap = CFG.get(
        'regen_wait_s',
        240)
    _t0 = time.time()
    _first = None
    _prev = None
    _flat = 0
    while time.time() - _t0 \
            < _cap:
        time.sleep(30)
        _m2 = me2()
        if not _m2:
            time.sleep(10)
            _m2 = me2()
        if not _m2:
            return m, 'noread'
        m = _m2
        _hp = m.get('hp') or 0
        if _first is None:
            _first = _hp
        if hp_pct(m) >= pct:
            return m, 'full'
        if _hp < _first - 2:
            return m, 'drop'
        if _prev is not None \
                and abs(_hp
                        - _prev) \
                <= 1 \
                and time.time() \
                - _t0 >= 90:
            _flat += 1
            if _flat >= 1:
                return m, 'flat'
        else:
            _flat = 0
        _prev = _hp
    return m, 'window'


def eat_until(m, pct, deadline_s,
              recover=False):
    # Eat + wait out the slow
    # percentage regen (spec 2:
    # the pipeline is pre-eaten,
    # food heals over minutes).
    # The hard gate binds: never
    # eat within 10 tiles of a
    # live elite -- step out
    # first (the caller places
    # him), and re-check here.
    # recover=True eats by
    # the RECOVERY order
    # (heal value, bone
    # broth / bear cake
    # first -- the first
    # principle); the
    # pre-fight pipeline
    # keeps the standing
    # pack order.
    t0 = time.time()
    while time.time() - t0 \
            < deadline_s:
        if live_elite_near(m):
            log('EAT HELD: live '
                'elite within 10 '
                'tiles -- hard '
                'gate (spec 4)')
            return m, False
        if hp_pct(m) >= pct:
            return m, True
        # Heal-face
        # selection (HQ
        # registration
        # 2026-12-09):
        # under the
        # engagement line
        # (CFG
        # heal_face_line,
        # default 0.85)
        # the pick is by
        # heal face, not
        # by either
        # standing order;
        # at or over the
        # line the
        # standing orders
        # answer as
        # before.
        _under = hp_pct(m) < (
            CFG.get(
                'heal_face_line',
                0.85))
        if not (_eat_by_face(m)
                if _under
                else (_eat_recover(m)
                      if recover
                      else eat_best(m))):
            return m, False
        # One portion per
        # regen window (HQ
        # defect order
        # 2026-12-08): the
        # portion just
        # eaten gets its
        # full window to
        # land before the
        # loop may judge
        # the next one.
        m, _why = _regen_wait(
            m, pct)
        if _why == 'noread':
            return m, False
    return m, hp_pct(m) >= pct


# ---------- movement (spec 6) --

def step_toward(m, dest,
                seg=None,
                cap=None):
    # One segment toward
    # dest (<= LEG_MAX
    # straight, or the
    # caller's explicit
    # hop point; cap
    # shortens the leg --
    # the approach's
    # short-leg caliber,
    # HQ urgent dispatch
    # 2026-12-10). Returns
    # (fresh read, error
    # string): the
    # receipt is READ
    # here -- the
    # 2026-12-08 death
    # loop was this
    # function's caller
    # never looking at
    # it (spec 6 fix).
    p = pos(m)
    tgt = seg
    if tgt is None:
        d = cheb(p, dest)
        if d <= 0:
            return m, ''
        f = min(1.0, (cap
                      or LEG_MAX)
                / float(d))
        tgt = (int(round(
            p[0] + (dest[0]
                    - p[0]) * f)),
               int(round(
                   p[1] + (dest[1]
                           - p[1])
                   * f)))
    # Noway126 fuse:
    _nk = str(tuple(dest))
    _nf = STATE.get('noway_fuse') or {}
    if _nf.get(_nk, 0) >= 2:
        log('NOWAY FUSE dest %s refusals %d local reselect' % (dest, _nf[_nk]))
        STATE['anchor_idx'] = STATE.get('anchor_idx', 0) + 1
        log('NOWAY ROTATE anchor idx %d' % STATE['anchor_idx'])
        # Heal145 ban
        _ban = STATE.get('heal_ban') or {}
        _foes = [c for c in scan_elites() if cheb(p, foe_pos(c)) <= 60 and str(c.get('id')) not in _ban]
        _pick = pick_target(m, _foes)
        if _pick:
            log('LOCAL RESELECT foe %s dist %d' % (_pick.get('id'), cheb(p, foe_pos(_pick))))
            engage(m, _pick)
        return m, 'no way fused'
    r = act({'action': 'move',
             'to': list(tgt),
             'until_there': True},
            'leg -> %s' % (tgt,))
    time.sleep(20)
    _err = str((r or {}).get('error') or '')
    if 'no way' in _err:
        _nf = STATE.get('noway_fuse') or {}
        _nf[str(tuple(dest))] = _nf.get(str(tuple(dest)), 0) + 1
        STATE['noway_fuse'] = _nf
        save_state()
        log('NOWAY COUNT dest %s %d/2 err %s' % (dest, _nf[str(tuple(dest))], _err[:60]))
    return me(), _err


def _noway(err):
    return 'no way' in err


def _hop_candidates(m, dest,
                    trail):
    # Segmented short
    # hops for a dead
    # straight leg (HQ
    # defect order
    # 2026-12-08): half
    # and quarter hops
    # toward dest, the
    # two lateral
    # offsets, and
    # finally the
    # backtrack -- the
    # last tile he
    # verifiably stood
    # on before this
    # one (the road he
    # came by is a
    # known road).
    p = pos(m)
    out = []
    for _f in (0.5, 0.25):
        _d = cheb(p, dest)
        if _d <= 0:
            break
        _t = (int(round(
            p[0] + (dest[0]
                    - p[0])
            * _f)),
              int(round(
                  p[1] + (dest[1]
                          - p[1])
                  * _f)))
        if _t != p \
                and _t not in out:
            out.append(_t)
    _dx = (dest[0] > p[0]) \
        - (dest[0] < p[0])
    _dy = (dest[1] > p[1]) \
        - (dest[1] < p[1])
    for _s in (1, -1):
        _t = (p[0] + _dy * 10
              * _s + _dx * 5,
              p[1] + _dx * 10
              * _s + _dy * 5)
        if _t != p \
                and _t not in out:
            out.append(_t)
    for _t in reversed(
            trail[:-1]):
        if _t != p:
            out.append(_t)
            break
    return out


def _mount_step(m):
    """Mount up for the road
    (HQ order 2026-12-09,
    D3; the owner named
    2063 the mount hand
    2026-12-08 -- Prototype
    Walker, movement +15).
    The official skill doc's
    mount face: {"action":
    "mount", "ride":
    "walker"} mounts (free,
    anywhere), ride null
    dismounts; me.mount is
    the mount under him.
    Mounts ONLY cheapen
    walking and add nothing
    in a fight -- and no
    rule requires
    dismounting to fight:
    the Walker's own growth
    rule counts kills made
    WHILE RIDING (creatures
    no more than 2 levels
    below the rider), so
    he stays mounted
    through the engage.
    Failure never blocks
    the road: a refused or
    unlanded mount books a
    throttled retry and the
    walk proceeds on foot.
    CFG mount_ride names
    the mount (default
    'walker'); null/empty
    disables the step."""
    _ride = CFG.get(
        'mount_ride', 'walker')
    if not _ride:
        return m
    if m.get('mount'):
        return m
    _now = time.time()
    if _now - (STATE.get(
            'mount_try_at')
            or 0) < 1800:
        return m
    STATE['mount_try_at'] \
        = _now
    save_state()
    _j = act({'action':
              'mount',
              'ride': _ride},
             note='mount up '
                  'for the road')
    _m2 = me2() or me()
    if _m2 and _m2.get(
            'mount'):
        log('MOUNTED: '
            'riding %s -- '
            'the road costs '
            'less from here '
            '(movement '
            'points join '
            'the walk '
            'formula; he '
            'stays mounted '
            'through the '
            'fight, the '
            'Walker grows '
            'on ridden '
            'kills) (HQ '
            'order '
            '2026-12-09, D3)'
            % _ride)
        return _m2
    log('MOUNT FAILED: '
        'the mount act '
        'answered %s and '
        'no mount stands '
        'under him on the '
        're-read -- the '
        'road proceeds on '
        'foot, retry in '
        '30 min (HQ order '
        '2026-12-09, D3)'
        % str((_j or {}).get(
            'error'))[:60])
    return m


def _wp_detour(m, dest):
    """Waypoint detour
    for a fused leg (HQ
    dispatch 2026-12-09,
    registration item 2
    part 3 -- the .e13
    D2 camp-home detour
    generalised to EVERY
    long leg): any dest
    whose leg died twice
    today is approached
    by free travel to
    the nearest of HIS
    OWN open + free
    waypoints that
    stands at least 10
    tiles closer to the
    dest than he does,
    then the rest is
    walked. He must
    stand on a travel
    origin (camp or any
    waypoint tile in
    his read) -- if
    not, he walks to
    the nearest origin
    first (that walk
    runs with the
    detour disarmed, so
    the detour never
    recurses). Returns
    the post-travel
    read, or None when
    no waypoint serves
    or no origin is
    reached."""
    _dest = tuple(dest)
    _p = pos(m)
    _price = cheb(_p, _dest)
    _wps = [w for w in
            (m.get('waypoints')
             or [])
            if w.get('open')
            and w.get('free')
            and w.get('x')
            is not None]
    _best = None
    for _w in _wps:
        _wp = (_w['x'],
               _w['y'])
        _d = cheb(_wp, _dest)
        if _d < _price - 10 \
                and (_best is None
                     or _d < cheb(
                         (_best['x'],
                          _best['y']),
                         _dest)):
            _best = _w
    if _best is None:
        return None
    _origins = [CAMP] + [
        (w['x'], w['y'])
        for w in (m.get(
            'waypoints') or [])
        if w.get('x')
        is not None]
    if not any(cheb(_p, _o)
               <= 2
               for _o in _origins):
        _no = min(
            _origins,
            key=lambda _o:
            cheb(_p, _o))
        m = walk_to(
            m, _no, arrive=2,
            _detour_ok=False)
        if not m \
                or not any(
                    cheb(pos(m),
                         _o) <= 2
                    for _o
                    in _origins):
            return None
    log('LEG WAYPOINT '
        'DETOUR: dest %s '
        'leg-dead twice '
        'today -- free '
        'travel to his '
        'open + free '
        'waypoint %s '
        'first, the rest '
        'walked (HQ '
        'dispatch '
        '2026-12-09, all '
        'long legs, not '
        'only the camp '
        'home leg)'
        % (_dest,
           (_best['x'],
            _best['y'])))
    return _do_travel(
        m, _best)


def walk_to(m, dest, arrive=1,
            watch=None,
            _detour_ok=True,
            leg_cap=None,
            stop_box=None):
    # leg_cap / stop_box
    # (HQ urgent dispatch
    # 2026-12-10): the
    # APPROACH walk runs
    # short legs straight
    # at the foe's
    # neighbor tile, and
    # a refused leg ends
    # the walk AT ONCE
    # ('LEGREFUSED' into
    # stop_box) -- the
    # caller re-scans and
    # re-books; the
    # segmented detours
    # and hop machinery
    # below never run for
    # an approach, and no
    # segmented haul back
    # to the post follows
    # a refused approach
    # leg. Other walks
    # pass neither and
    # keep the standing
    # machinery.
    # Mounted roads first
    # (D3): every walk in
    # this driver leaves
    # from here, approaches
    # included -- mount up
    # before the first leg.
    m = _mount_step(m)
    # Eat first (HQ
    # defect order
    # 2026-12-08): a
    # leg that starts
    # under 50% hp
    # eats back BEFORE
    # it moves -- the
    # accident walk
    # ground 9 identical
    # legs at 111 hp
    # without one bite.
    # eat_until's own
    # elite gate stands
    # (beside a live
    # elite it refuses
    # fast and the leg
    # proceeds -- the
    # fight protocols'
    # step-out order is
    # not inverted).
    if hp_pct(m) < 0.50:
        _m2, _ok = eat_until(
            m, 0.90, 300,
            recover=True)
        if _m2:
            m = _m2
        log('walk_to EAT '
            'FIRST: hp was '
            'under 50%% -- '
            'eat-back %s '
            'before the '
            'leg to %s'
            % ('done'
               if _ok else
               'held/refused',
               dest))
    # Anti-oscillation
    # fuse (HQ order
    # 2026-12-09, .e11
    # caliber): the
    # walk_dead book is
    # DAY-stamped and
    # survives trips home
    # -- the .e10 trip
    # book never bit,
    # because his crash
    # pattern calls each
    # dest once per trip
    # and the home reset
    # wiped the count.
    # Two LEG DEADs on a
    # dest today fuse
    # every walking leg
    # to it for the rest
    # of the day; the
    # book clears only on
    # a true arrival at
    # the dest or a
    # travel switch, and
    # stale days read as
    # no book.
    _wd_ent = (STATE.get(
        'walk_dead')
        or {}).get(
            str(tuple(dest)))
    if _wd_ent \
            and _wd_ent.get(
                'day') == time.strftime(
                    '%Y%m%d') \
            and (_wd_ent.get(
                'n') or 0) >= 2:
        # Waypoint detour
        # before the fuse
        # bites (HQ
        # dispatch
        # 2026-12-09): a
        # fused leg is
        # first offered
        # the free-travel
        # detour; only
        # when no waypoint
        # serves does the
        # fuse hold the
        # leg. The
        # continuation
        # walk runs with
        # the detour
        # disarmed (one
        # detour per leg).
        if _detour_ok:
            _m2 = _wp_detour(
                m, dest)
            if _m2 is not None:
                if cheb(
                        pos(_m2),
                        tuple(dest)) \
                        <= arrive:
                    return _m2
                return walk_to(
                    _m2, dest,
                    arrive=arrive,
                    watch=watch,
                    _detour_ok=False)
        log('walk_to WALK '
            'DEAD FUSE: '
            'dest %s '
            'leg-dead %d '
            'times today '
            '-- walking '
            'fused, travel '
            'or another '
            'target only '
            '(HQ order '
            '2026-12-09)'
            % (tuple(dest),
               _wd_ent.get('n')))
        return m
    t0 = time.time()
    trail = [pos(m)]
    _dead = {}
    _hop_mode = False
    _seg_used = 0
    while cheb(pos(m), dest) \
            > arrive:
        if time.time() - t0 > 1500:
            log('walk_to TIMEOUT',
                dest)
            return m
        if not _hop_mode:
            _from = pos(m)
            m2, _err = \
                step_toward(
                    m, dest,
                    cap=leg_cap)
            if not m2:
                time.sleep(15)
                continue
            if stop_box \
                    is not None \
                    and _noway(
                        _err):
                log('walk_to '
                    'LEG '
                    'REFUSED: '
                    'the short '
                    'approach '
                    'leg from '
                    '%s toward '
                    '%s was '
                    'refused '
                    '(%s) -- '
                    'the walk '
                    'ends here; '
                    're-scan '
                    'and '
                    're-book, '
                    'no '
                    'segmented '
                    'detour, no '
                    'haul back '
                    'to the '
                    'post (HQ '
                    'urgent '
                    'dispatch '
                    '2026-12-10)'
                    % (_from,
                       tuple(dest),
                       _err[:60]))
                stop_box.append(
                    'LEGREFUSED')
                return m2
            if _noway(_err) \
                    and _seg_used < 3:
                # Segmented route
                # (HQ order
                # 2026-12-09, .e26
                # item 2): the
                # FIRST refusal
                # no longer
                # retries the
                # identical leg --
                # an intermediate
                # point between
                # here and the
                # dest (midpoint
                # first, then the
                # quarter points)
                # is walked as a
                # segment, at
                # most 3 segments
                # per walk; only
                # with the
                # segments spent
                # does the
                # standing
                # death-count /
                # hop machinery
                # judge the leg.
                _frac = (0.5,
                         0.25,
                         0.75)[
                             _seg_used]
                _pt = (
                    int(round(
                        _from[0]
                        + (dest[0]
                           - _from[0])
                        * _frac)),
                    int(round(
                        _from[1]
                        + (dest[1]
                           - _from[1])
                        * _frac)))
                if _pt != _from \
                        and _pt \
                        != tuple(
                            dest):
                    _seg_used += 1
                    log('walk_to '
                        'SEGMENTED '
                        'ROUTE: the '
                        'leg from '
                        '%s toward '
                        '%s was '
                        'refused '
                        '(%s) -- '
                        'segment '
                        '%d/3 via '
                        '%s (HQ '
                        'order '
                        '2026-12-09)'
                        % (_from,
                           tuple(dest),
                           _err[:60],
                           _seg_used,
                           _pt))
                    m2, _err = \
                        step_toward(
                            m, dest,
                            seg=_pt)
                    if m2 and not \
                            _noway(
                                _err) \
                            and pos(
                                m2) \
                            != _from:
                        trail.append(
                            pos(m2))
                        if watch:
                            _w = watch(
                                m2)
                            if _w in (
                                    'ABORT',
                                    'STALE',
                                    'HEAL'):
                                log(
                                    'walk_to '
                                    'WATCH '
                                    '%s: '
                                    'the '
                                    'caller '
                                    'ended '
                                    'this '
                                    'walk '
                                    'at %s'
                                    % (_w,
                                       pos(
                                           m2)))
                                return m2
                            if isinstance(
                                    _w,
                                    tuple):
                                dest = _w
                        m = m2
                    elif m2:
                        m = m2
                    continue
            if _noway(_err):
                _key = (_from,
                        tuple(dest))
                _dead[_key] = \
                    _dead.get(
                        _key, 0) + 1
                log('walk_to NO '
                    'WAY: the '
                    'leg from '
                    '%s toward '
                    '%s died '
                    '(%s) -- '
                    'death %d/2 '
                    'from this '
                    'tile'
                    % (_from,
                       dest,
                       _err[:60],
                       _dead[_key]))
                if _dead[_key] \
                        >= 2:
                    # The same
                    # leg dead
                    # twice
                    # running
                    # (HQ defect
                    # order
                    # 2026-12-08):
                    # never a
                    # third
                    # identical
                    # try -- the
                    # walk
                    # switches
                    # to
                    # segmented
                    # hops.
                    log('walk_to '
                        'LEG '
                        'DEAD: '
                        'the '
                        'straight '
                        'leg from '
                        '%s is '
                        'judged '
                        'dead -- '
                        'segmented '
                        'hops '
                        'from '
                        'here'
                        % (_from,))
                    _hop_mode = True
                    _wd = STATE.setdefault(
                        'walk_dead',
                        {})
                    _wk = str(tuple(
                        dest))
                    _we = _wd.get(
                        _wk) or {}
                    if _we.get(
                            'day') != time.strftime(
                                '%Y%m%d'):
                        _we = {
                            'n': 0,
                            'day':
                                time.strftime(
                                    '%Y%m%d')}
                    _we['n'] = (
                        _we.get('n')
                        or 0) + 1
                    _we['at'] = \
                        time.time()
                    _wd[_wk] = _we
                    save_state()
                m = m2
                continue
            if pos(m2) == pos(m):
                time.sleep(15)
            else:
                trail.append(
                    pos(m2))
                if watch:
                    # Approach
                    # watch (HQ
                    # defect
                    # order
                    # 2026-12-08):
                    # the caller
                    # re-judges
                    # the walk
                    # after
                    # every
                    # segment
                    # that
                    # moved him
                    # -- 'ABORT'
                    # ends the
                    # walk
                    # here, a
                    # point
                    # retargets
                    # it.
                    _w = watch(m2)
                    if _w in (
                            'ABORT',
                            'STALE',
                            'HEAL'):
                        log('walk_to '
                            'WATCH '
                            '%s: '
                            'the '
                            'caller '
                            'ended '
                            'this '
                            'walk '
                            'at %s'
                            % (_w,
                               pos(m2)))
                        return m2
                    if isinstance(
                            _w, tuple):
                        dest = _w
            m = m2
            continue
        # Hop mode: probe
        # the candidates
        # in order; the
        # first hop that
        # MOVES him
        # resumes the
        # straight walk
        # from the new
        # ground. All
        # dead = the walk
        # is over, named
        # -- never an
        # identical-leg
        # loop.
        _moved = False
        for _hop in \
                _hop_candidates(
                    m, dest,
                    trail):
            _from = pos(m)
            m2, _err = \
                step_toward(
                    m, dest,
                    seg=_hop)
            if not m2:
                continue
            if not _noway(_err) \
                    and pos(m2) \
                    != _from:
                trail.append(
                    pos(m2))
                m = m2
                _moved = True
                break
            m = m2
        if _moved:
            _hop_mode = False
            continue
        log('walk_to SEGMENTED '
            'ROUTE: dest %s '
            'unreachable -- %d '
            'segment(s) and '
            'every hop from %s '
            'spent; the walk '
            'ends, the caller '
            'drops the target '
            '(HQ order '
            '2026-12-09)'
            % (tuple(dest),
               _seg_used, pos(m)))
        alert('WALK DEAD: '
              'every hop '
              'from %s '
              'toward %s '
              'died on the '
              'pathfinding '
              'cap -- the '
              'walk ends '
              'here, no '
              'identical '
              'retries (HQ '
              'defect order '
              '2026-12-08)'
              % (pos(m), dest))
        return m
    # A true arrival
    # clears the dest's
    # walk_dead entry
    # (HQ order
    # 2026-12-09): the
    # book lives until
    # he REACHES the
    # dest (or switches
    # to travel), not
    # until he goes
    # home.
    _wd = STATE.get(
        'walk_dead') or {}
    if _wd.pop(str(tuple(
            dest)), None) \
            is not None:
        save_state()
    return m


def step_out(m, threat_pos,
             tiles=12):
    # Retreat step: straight
    # away from the threat to
    # at least `tiles` (spec 4).
    p = pos(m)
    dx = p[0] - threat_pos[0]
    dy = p[1] - threat_pos[1]
    sx = (dx > 0) - (dx < 0)
    sy = (dy > 0) - (dy < 0)
    if sx == 0 and sy == 0:
        sx = 1
    dest = (p[0] + sx * tiles,
            p[1] + sy * tiles)
    return walk_to(m, dest,
                   arrive=2)


# ---------- scanning (spec 1) --

def _band():
    """The elite band,
    floating with his
    level (owner order
    2026-12-08 21:17:
    his elite band is
    the L-2 caliber
    too -- the old
    fixed BAND_LO 17
    was L-3 at his
    Lv20, a 75% drop
    tier). lo = his
    level - band_lo_under
    (config, default
    2), hi = his level
    - band_hi_under
    (config, default
    1; whether hi
    rises to his own
    level -- under 0
    -- is the owner's
    to rule separately,
    the config key
    takes it in one
    edit; a configured
    0 is honored, the
    defaults apply
    only when the key
    is absent). His
    level is the one
    cycle() books into
    STATE['level_seen']
    every beat; before
    the first booking
    the standing
    constants answer
    (BAND_LO / BAND_HI,
    unchanged)."""
    lvl = STATE.get(
        'level_seen')
    if not isinstance(
            lvl, (int, float)) \
            or not lvl:
        return BAND_LO, BAND_HI
    # Band open (HQ
    # dispatch
    # 2026-12-11, .e108):
    # boss order L-3
    # floor, no ceiling;
    # east road straight
    # to own band.
    lo_u = CFG.get(
        'band_lo_under')
    if lo_u is None:
        lo_u = 3
    hi_u = CFG.get(
        'band_hi_under')
    if hi_u is None:
        hi_u = -99
    return lvl - lo_u, \
        lvl - hi_u


def _band_wide():
    """The widened band
    (boss ruling
    2026-12-09 16:34:
    2063 may fight
    elites ABOVE his
    level): the
    standing band
    (_band) stays the
    PREFERRED tier --
    every pick prices
    it first -- and
    this face answers
    the fallback
    ceiling: his level
    + 3, hard-capped
    at WIDE_HI 23.
    Scan admits to
    this ceiling so
    the higher elites
    are visible; the
    pick faces tier
    them behind the
    in-band set."""
    _lo, _hi = _band()
    return _lo, max(_hi, 999)


def _affix_blocked(t):
    """The affix gate
    (boss ruling
    2026-12-09, his
    349 skip-affix
    caliber carried
    over): a target
    carrying 3 or
    more affixes is
    never fought;
    1-2 affixes are
    fightable. Judged
    at every pick
    face and again at
    the engage head."""
    # Affix124 (HQ
    # 2026-12-11): only
    # real affixes count;
    # vamp+shield double
    # is fightable, not
    # triple.
    _aff = affixes_of(t)
    return len(_aff) >= 3


def scan_elites():
    r = call('GET',
             '/world/hunt?unit=%d'
             '&elite=1' % UID) or {}
    _lo, _hi = _band_wide()
    out = []
    # Scan layer (HQ
    # dispatch
    # 2026-12-11, .e78):
    # silent no-scan
    # line + dry leak.
    # Read every
    # creature face the
    # hunt payload may
    # nest under, and
    # log the scan.
    _raw = (r.get('creatures')
            or r.get('data')
            or (r.get('me') or {})
            .get('creatures')
            or [])
    if isinstance(_raw, dict):
        _raw = (_raw.get(
                    'creatures')
                or [])
    for c in _raw:
        if not isinstance(c, dict):
            continue
        lv = c.get('level') or 0
        if _lo <= lv <= _hi:
            out.append(c)
    if time.time() - (
            STATE.get('scan_note_at')
            or 0) > 300:
        STATE['scan_note_at'] \
            = time.time()
        log('SCAN: %d raw, '
            '%d in band %d-%d '
            '(HQ dispatch '
            '2026-12-11)'
            % (len(_raw),
               len(out), _lo,
               _hi))
    return out


def scan_normals():
    """The fallback face's
    scan (HQ order
    2026-12-09, .e28): the
    same hunt read WITHOUT
    the elite flag, judged
    to NORMAL prey in the
    fallback band (his
    level down to level-2,
    the dispatch's own
    L..L-2) -- elite-
    flagged, boss and
    guardian creatures
    never enter this face;
    they belong to the
    elite scan."""
    r = call('GET',
             '/world/hunt?unit=%d'
             % UID) or {}
    lvl = STATE.get(
        'level_seen')
    if not isinstance(
            lvl, (int, float)) \
            or not lvl:
        return []
    out = []
    for c in (r.get('creatures')
              or r.get('data')
              or []):
        if not isinstance(c, dict):
            continue
        if c.get('elite') \
                or c.get('boss') \
                or c.get(
                    'guardian'):
            continue
        lv = c.get('level') or 0
        if lvl - 2 <= lv \
                <= lvl:
            out.append(c)
    return out


def _ap_pct(m):
    """AP as a fraction of
    his tank (HQ order
    2026-12-09, .e28): the
    read's own ap_max when
    it carries one, else
    the largest tank the
    driver has ever booked
    (STATE['ap_max_seen'],
    refreshed here from
    every read). Returns
    None when no tank is
    known at all -- an
    unmeasurable tank
    never opens the
    fallback."""
    _ap = m.get('ap')
    if not isinstance(
            _ap, (int, float)):
        return None
    _mx = m.get('ap_max')
    if not isinstance(
            _mx, (int, float)) \
            or not _mx:
        _mx = STATE.get(
            'ap_max_seen')
    if isinstance(
            _mx, (int, float)) \
            and _mx \
            and _ap > _mx:
        _mx = _ap
    if isinstance(
            _mx, (int, float)) \
            and _mx:
        if STATE.get(
                'ap_max_seen') \
                != _mx:
            STATE[
                'ap_max_seen'] \
                = _mx
            save_state()
        return _ap / float(
            _mx)
    return None


def foe_pos(c):
    if c.get('x') is not None:
        return (c.get('x'),
                c.get('y'))
    at = c.get('at') or [0, 0]
    return (at[0], at[1])


def _nc_banned(tid):
    """NC ban (the owner's
    tactics rewrite,
    2026-12-09; re-ruled
    HQ urgent dispatch
    2026-12-10): an id
    that ended one engage
    NO-CONTACT (or failed
    its lunges, or priced
    over the expedition
    cap) is banned --
    but for TWO HOURS,
    not the rest of the
    day: the day ban
    poisoned every
    fightable elite on
    the map one by one
    until HQ hand-cleared
    24 bans before he
    would depart.
    STATE['nc_day'] maps
    str(tid) -> the ban
    timestamp; a legacy
    day-stamp value reads
    as expired. The
    permanent book (HQ
    dispatch 2026-12-10,
    .e42): CFG ban_ids
    never expires --
    every booking face
    reads this judge, so
    a banned id is never
    booked; engage's
    head reads it too,
    so it is never
    approached either
    (the far-future
    nc_day timestamp
    injected for wolf
    849756 migrates
    here)."""
    if tid in (CFG.get(
            'ban_ids') or []):
        return True
    _v = (STATE.get(
        'nc_day') or {}).get(
            str(tid))
    if isinstance(
            _v, (int, float)):
        return time.time() \
            - _v < int(CFG.get(
                'nc_ban_s', 7200)
                or 7200)
    return False


def _nc_ban(tid, foe=None):
    """Write an NC ban
    (HQ urgent dispatch
    2026-12-10): two
    hours, and NEVER on
    a foe still standing
    in the scan face --
    no-contact is not
    the foe vanishing,
    it is usually a
    routing / walk-around
    failure (wolf 849756
    was day-banned
    untouched while
    still on the face).
    A foe=None write is
    a budget verdict
    (the cap blacklist)
    and stands as
    written. Returns
    True when the ban
    landed."""
    if isinstance(foe, dict):
        for _c in scan_elites():
            if _c.get('id') \
                    == tid:
                log('NC BAN '
                    'HELD: '
                    'target %s '
                    'is still '
                    'in the '
                    'scan face '
                    '-- no '
                    'contact is '
                    'a routing '
                    'failure, '
                    'not a '
                    'vanished '
                    'foe; not '
                    'banned (HQ '
                    'urgent '
                    'dispatch '
                    '2026-12-10)'
                    % tid)
                return False
    _ncd = dict(STATE.get(
        'nc_day') or {})
    _ncd[str(tid)] = time.time()
    STATE['nc_day'] = _ncd
    save_state()
    return True


def _target_fail_book(t,
                      why):
    """Failed-lunge book
    (HQ dispatch
    2026-12-10, elite
    item 9, merging item
    8): a lunge at this
    target ended with
    no kill -- a LEASH
    break before
    contact, a stale /
    route-dead drop, an
    approach bleed-cap
    abort, or a crisis
    retreat. TWO failed
    lunges in one day
    (CFG target_fail_max,
    default 2) put the
    id into the standing
    NC day ban
    (STATE['nc_day'],
    the book every pick
    face already
    reads): never
    priced a third
    time today. The
    older one-strike NC
    ban (a target lost
    from the face) is
    untouched. One
    incident books
    once: a second
    booking for the
    same id inside
    600 s is the same
    lunge seen by two
    faces and is
    skipped."""
    tid = t.get('id') \
        if isinstance(
            t, dict) else t
    if tid is None:
        return
    _now = time.time()
    _today = time.strftime(
        '%Y%m%d')
    _book = dict(
        STATE.get(
            'target_fails')
        or {})
    _e = _book.get(
        str(tid)) or {}
    if _e.get('day') \
            == _today \
            and _now - (
                _e.get('at')
                or 0) < 600:
        return
    _n = (_e.get('n')
          or 0) + 1 \
        if _e.get('day') \
        == _today else 1
    _book[str(tid)] = {
        'n': _n, 'day': _today,
        'at': _now}
    STATE['target_fails'] \
        = _book
    save_state()
    _max = int(CFG.get(
        'target_fail_max',
        2) or 2)
    log('TARGET FAIL '
        '%d/%d: target '
        '%s (%s) -- %s '
        '(HQ dispatch '
        '2026-12-10)'
        % (_n, _max, tid,
           (t.get('kind')
            if isinstance(
                t, dict)
            else '?'),
           why))
    if _n >= _max:
        if _nc_ban(tid, t if
                   isinstance(
                       t, dict)
                   else None):
            log('TARGET '
                'BLACKLIST: '
                'target %s '
                'failed %d '
                'lunges today '
                '-- banned '
                'for 2 hours '
                'into the NC '
                'book, the '
                'next elite '
                'is taken '
                'instead (HQ '
                'dispatch '
                '2026-12-10)'
                % (tid, _n))


def _approach_leash_out(
        m, anchor,
        start_dist):
    """Target-anchored
    leash (HQ dispatch
    2026-12-10, elite
    item 9): once an
    approach is
    committed, the
    drift line measures
    HIS DISTANCE TO THE
    TARGET, not to the
    post -- the line
    trips only when he
    is farther from
    the target than
    the approach start
    plus the slack
    (CFG
    approach_drift_slack,
    default 45): he is
    being dragged AWAY
    from the prey. The
    45-tile post line
    may not cut a
    committed approach
    before contact --
    on 2026-12-09 it
    cut all three
    approaches to
    838622 at 71/90/66
    tiles of post drift
    with zero contact
    all night."""
    if anchor is None:
        return False
    return cheb(pos(m),
                anchor) \
        > start_dist + int(
            CFG.get(
                'approach_drift_slack',
                45) or 45)


def _band_tier(c):
    """Selection tier
    (HQ dispatch
    2026-12-11, .e57):
    sort by level band
    FIRST (17-19
    priority), then
    distance -- a Lv23
    ram at 37 was
    booked over a Lv19
    polar at 20 and a
    Lv19 golem at 35
    because nearest
    in the widened
    band won outright."""
    _lv = c.get('level') or 0
    if _lv <= 19:
        return 0
    _lo, _hi = _band()
    return 1 if _lv <= _hi else 2


def _affix_unknown_high(c):
    """Empty affix read
    on a high-level foe
    is UNKNOWN, never
    affix-free (HQ
    dispatch
    2026-12-11, .e57):
    the Lv23 ram read
    affixes set() and
    booked as plain.
    Above the priority
    band, an unread
    affix face blocks
    the booking.
    Widened (HQ
    dispatch
    2026-12-11, .e72):
    an empty affix
    read mis-booked a
    triple-affix foe
    at priority level
    too -- empty is
    UNKNOWN at every
    level, never
    affix-free; no
    booking on an
    unread face."""
    return not affixes_of(c)


def pick_target(m, foes):
    p = pos(m)
    now = time.time()
    ban = STATE.get('ban_until') \
        or {}
    # Booking layer (HQ
    # dispatch
    # 2026-12-11, .e80):
    # SCAN 10/10, no
    # booking. Purge
    # expired bans and
    # name every reject
    # filter in the log.
    _rej = {}
    def _reject(_why, _c=None):
        _rej[_why] = _rej.get(
            _why, 0) + 1
        # Reject122 per-foe
        log('PICK REJECT foe %s lv%s dist%s reason %s affixes %s'
            % ((_c or {}).get('id'), (_c or {}).get('level'),
               cheb(p, foe_pos(_c)) if _c else None, _why,
               sorted(affixes_of(_c)) if _c else []))
    ghost = STATE.get(
        'ghost_ban') or []
    _lo, _hi = _band()
    best = None
    best_wide = None
    for c in foes:
        tid = c.get('id')
        if str(tid) in [str(x) for x in (CFG.get('ban_ids') or [])]:
            _reject('ban_ids', c)
            continue
        if hp_pct(m) < 0.90 and (c.get('level') or 0) >= 18:
            _reject('hp90', c)
            continue
        if ban.get(str(tid), 0) \
                > now:
            _reject('ban', c)
            continue
        if tid in ghost:
            # Ghost ban (HQ
            # defect order
            # 2026-12-08): an
            # id lost with no
            # contact TWICE in
            # one trip is
            # never locked
            # again this trip
            # -- 819131 was
            # locked twice and
            # vanished twice.
            _reject('ghost', c)
            continue
        if _nc_banned(tid):
            # NC day ban
            # (the owner's
            # tactics rewrite,
            # 2026-12-09):
            # one NO-CONTACT
            # loses the id
            # for the whole
            # day -- never
            # priced twice
            # (828408 was
            # priced 16 times,
            # 7 no-contacts).
            continue
        if _affix_blocked(c):
            # Affix gate
            # (boss ruling
            # 2026-12-09):
            # 3+ affixes are
            # never fought.
            _reject('triple', c)
            continue
        if _affix_unknown_high(c):
            _reject('unknown', c)
            continue
        # Walkcap123 (HQ
        # 2026-12-11): cap
        # reads config
        # near_trip_cap.
        d = cheb(p, foe_pos(c))
        _cap = int(CFG.get('escalate_walk_cap', 120) or 120)
        if d > _cap:
            _reject('walkcap%d' % _cap, c)
            continue
        if (c.get('level')
                or 0) > _hi:
            # Widened tier
            # (boss ruling
            # 2026-12-09):
            # above his band
            # -- held behind
            # EVERY in-band
            # candidate,
            # however near.
            if best_wide is None \
                    or d \
                    < best_wide[0]:
                best_wide = (d, c)
            continue
        # Reject121 (HQ
        # dispatch
        # 2026-12-11, .e121):
        # per-foe reject
        # reason lines;
        # travel-self falls
        # to walk booking;
        # post offset >60
        # anchors on hero.
        _key = (d, _band_tier(c))
        if best is None or _key \
                < best[0]:
            best = (_key, c)
    if best is not None:
        return best[1]
    if best_wide:
        return best_wide[1]
    if foes and time.time() - (
            STATE.get(
                'pick_reject_at')
            or 0) > 300:
        STATE['pick_reject_at'] \
            = time.time()
        log('PICK REJECT: '
            '%d foes, filters '
            '%s (HQ dispatch '
            '2026-12-11)'
            % (len(foes), _rej))
    return None


def _fallback_pick(m, foes):
    """The fallback pick
    (HQ order 2026-12-09,
    .e28): the nearest
    NORMAL in-band prey
    whose WHOLE excursion
    fits the fallback
    trip cap (CFG
    fallback_trip_cap,
    default 60 tiles --
    out to the foe plus
    the walk back to this
    post), priced on the
    standing faces: the
    ban books and the
    affix gate judge as
    in pick_target; the
    approach bleed budget
    judges with its own
    formula and line (the
    expedition budget's
    near-trip cap is a
    HOME-return measure
    and does not bind an
    excursion that
    returns to its post);
    the AP price is the
    walk out + the engage
    reserve (vampiric-
    taxed by the standing
    .e27 formula when the
    prey carries the
    affix) + the walk
    back. Segmented
    routing and the
    stale-target
    abandonment live in
    engage / the approach
    watch, which the
    caller fires exactly
    as the field tail
    does. Returns the
    foe dict or None."""
    p = pos(m)
    now = time.time()
    ban = STATE.get(
        'ban_until') or {}
    ghost = STATE.get(
        'ghost_ban') or []
    lvl = STATE.get(
        'level_seen')
    if not isinstance(
            lvl, (int, float)) \
            or not lvl:
        return None
    _cap = int(CFG.get(
        'fallback_trip_cap',
        60) or 60)
    _gate0 = int(CFG.get(
        'ap_reserve_gate',
        60) or 60)
    _rate = float(CFG.get(
        'approach_bleed_pct_'
        'per_tile', 0.5)
        or 0.5)
    _floor = float(CFG.get(
        'approach_land_'
        'floor_pct', 55)
        or 55) / 100.0
    best = None
    for c in foes:
        tid = c.get('id')
        if ban.get(
                str(tid), 0) \
                > now:
            continue
        if tid in ghost:
            continue
        if _nc_banned(tid):
            continue
        if _affix_blocked(c):
            continue
        _lv = c.get('level') \
            or 0
        if _lv < lvl - 2 \
                or _lv > lvl:
            continue
        _fp = foe_pos(c)
        _walk = cheb(p, _fp)
        if 2 * _walk > _cap:
            continue
        _land = hp_pct(m) \
            - _rate * _walk \
            / 100.0
        if _land < _floor:
            log('APPROACH '
                'BLEED '
                'BUDGET: '
                'target %s '
                'walk %d -- '
                'estimated '
                'landing hp '
                '%.0f%% under '
                'the %.0f%% '
                'floor; NOT '
                'booked '
                '(heal first '
                '/ another '
                'target) (HQ '
                'order '
                '2026-12-09)'
                % (tid, _walk,
                   _land * 100,
                   _floor * 100))
            continue
        _gate = _gate0
        if 'vampiric' in \
                affixes_of(c):
            _mx = c.get(
                'max_hp') or 0
            _book = (
                STATE.get(
                    'vamp_heal')
                or {}).get(
                    str(tid))
            if _book:
                _heal = float(
                    _book)
            elif _mx:
                _heal = _mx \
                    * 0.20
            else:
                _heal = 0.0
            _frac = (_heal
                     / _mx) \
                if _mx else 0.0
            if _frac > 0.95:
                _frac = 0.95
            if _frac > 0:
                _gate = int(
                    _gate0
                    / (1.0
                       - _frac))
        if (m.get('ap')
                or 0) < _walk \
                + _gate \
                + _walk:
            continue
        if best is None \
                or _walk \
                < best[0]:
            best = (_walk, c)
    return best[1] \
        if best else None


def _fallback_posts():
    """The fallback
    relocation order (HQ
    order 2026-12-09,
    .e29): the west post
    (156, 251) heads the
    list -- the morning's
    trial run found
    in-band prey 26 tiles
    off it while the east
    post's nearest
    in-band normal stood
    63+ tiles out -- then
    the standing
    scan_posts in their
    own order. This
    order governs ONLY
    the fallback's
    relocation; the elite
    sweep's rotation
    caliber is
    untouched."""
    _posts = []
    for _p in [(156, 251)] \
            + [tuple(x) for x
               in (CFG.get(
                   'scan_posts')
                   or [])]:
        if _p not in _posts:
            _posts.append(_p)
    return _posts


def _fallback_relocate(m):
    """Fallback
    relocation (HQ order
    2026-12-09, .e29):
    the fallback face
    judged this post dry
    and the elite face
    is dry too -- instead
    of falling back to
    the long stand, he
    moves to the next
    post in the fallback
    order that this
    episode has not
    dried yet (the
    caller books the
    current post into
    STATE['fallback']
    ['tried'] before
    calling). The move
    rides travel first:
    an open + free
    waypoint at the post
    is a free hop; an
    open paid waypoint
    at the post is a
    paid hop priced at
    CFG
    fallback_relocate_
    cost (default 1
    coin, the standing
    one-hop paid
    caliber) and judged
    against the float
    gate -- after the
    hop his coins must
    still hold CFG
    float_min (default
    15); a hop he
    cannot pay inside
    the float is NOT
    taken (FALLBACK
    RELOCATE FLOAT
    line, he stands
    where he is). A
    post with no
    waypoint at all is
    walked to: the
    relocation is
    booked ('relocating')
    and the cycle's
    continuation face
    walks it over the
    following beats.
    On a travel landing
    the sweep stand is
    re-booked at the
    new post and the
    fallback stays on --
    the next beat scans
    elite first, then
    fallback, exactly
    as at any stand.
    Returns True when a
    move was fired or
    booked, False when
    no untried post
    remains or the
    float gate held
    the paid hop."""
    _fb = STATE.get(
        'fallback') or {}
    _tried = _fb.get(
        'tried') or []
    _here = pos(m)
    _next = None
    for _p in \
            _fallback_posts():
        if list(_p) in \
                _tried \
                or cheb(
                    _here,
                    _p) <= 2:
            continue
        _next = _p
        break
    if _next is None:
        return False
    _wps = [w for w in
            (m.get(
                'waypoints')
             or [])
            if w.get('open')
            and w.get('x')
            is not None
            and cheb(
                (w['x'],
                 w['y']),
                _next) <= 2]
    _free = None
    _paid = None
    for _w in _wps:
        if _w.get('free'):
            _free = _w
        else:
            _paid = _w
    if _free is not None:
        _m2 = _do_travel(
            m, _free)
        if _m2:
            m = _m2
        STATE['sweep_stand'] \
            = {'pos': list(
                   _next),
               'day':
                   time.strftime(
                       '%Y%m%d')}
        save_state()
        log('FALLBACK '
            'RELOCATE: '
            '%s -> %s '
            '(free '
            'travel) -- '
            'the '
            'fallback '
            'face dried '
            'at the old '
            'post and '
            'the elite '
            'face is '
            'dry too; '
            'no long '
            'stand on '
            'a dry post '
            '(HQ order '
            '2026-12-09)'
            % (_here,
               _next))
        return True
    if _paid is not None:
        _cost = int(CFG.get(
            'fallback_'
            'relocate_cost',
            1) or 1)
        _coins = m.get(
            'coins') or 0
        _fmin = int(CFG.get(
            'float_min',
            15) or 15)
        _ok, _ovr = \
            _hop_float_ok(
                m, _cost)
        if not _ok:
            log('FALLBACK '
                'RELOCATE '
                'FLOAT: '
                'the paid '
                'hop %s '
                '-> %s '
                'costs %d '
                '-- coins '
                '%s would '
                'break '
                'the '
                'float '
                'line %d; '
                'he stands '
                'at the '
                'dry post '
                'instead '
                '(HQ order '
                '2026-12-09)'
                % (_here,
                   _next,
                   _cost,
                   _coins,
                   _fmin))
            return False
        if _ovr:
            log('FLOAT '
                'OVERRIDE: '
                'AP at %.0f%% '
                'on a dry '
                'stand -- '
                'the '
                'relocation '
                'hop rides '
                'the '
                'exemption '
                'past '
                'float_min '
                'down to '
                'the 5-coin '
                'hard floor '
                '(老大 order '
                '2026-12-09 '
                '23:20)'
                % ((_ap_pct(
                    m) or 0)
                   * 100))
        _m2 = _do_travel(
            m, _paid)
        if _m2:
            m = _m2
        STATE['sweep_stand'] \
            = {'pos': list(
                   _next),
               'day':
                   time.strftime(
                       '%Y%m%d')}
        save_state()
        log('FALLBACK '
            'RELOCATE: '
            '%s -> %s '
            '(paid '
            'travel, '
            '%d coin '
            'inside '
            'the float '
            'gate) -- '
            'the '
            'fallback '
            'face dried '
            'at the old '
            'post and '
            'the elite '
            'face is '
            'dry too '
            '(HQ order '
            '2026-12-09)'
            % (_here,
               _next,
               _cost))
        return True
    _fb['relocating'] = \
        list(_next)
    STATE['fallback'] = _fb
    save_state()
    log('FALLBACK '
        'RELOCATE: '
        '%s -> %s '
        '(walking -- '
        'no waypoint '
        'at the post) '
        '-- the '
        'fallback '
        'face dried '
        'at the old '
        'post and the '
        'elite face '
        'is dry too '
        '(HQ order '
        '2026-12-09)'
        % (_here, _next))
    walk_to(m, _next,
            arrive=2)
    return True


def _hop_float_ok(m, cost):
    """The paid-hop float
    judgement (老大 order
    2026-12-09 23:20,
    .e30 item 2): the
    standing line first
    -- coins after the
    hop still hold CFG
    float_min (default
    15) -> (True,
    False). Below it,
    the dry-stand
    OVERRIDE: at AP
    >= 90% a full tank
    standing dry is the
    bigger loss, so the
    hop is allowed down
    to a hard floor of
    5 coins after the
    hop -> (True, True);
    the caller prints
    FLOAT OVERRIDE when
    the second element
    is set. Anything
    else -> (False,
    False)."""
    _coins = m.get(
        'coins') or 0
    _fmin = int(CFG.get(
        'float_min',
        15) or 15)
    if _coins - cost \
            >= _fmin:
        return True, False
    _pct = _ap_pct(m)
    if _pct is not None \
            and _pct >= 0.90 \
            and _coins - cost \
            >= 5:
        return True, True
    return False, False


def _escalation_posts(m):
    """The dry-stand
    escalation's scan
    points (老大 order
    2026-12-09 23:20,
    .e30 item 1): the
    fallback post order
    plus every open
    waypoint landing on
    his read -- the
    widened multi-point
    scan face. Elite
    sweep rotation
    caliber untouched."""
    _posts = \
        _fallback_posts()
    for _w in (m.get(
            'waypoints')
            or []):
        if _w.get('open') \
                and _w.get('x') \
                is not None:
            _p = (_w['x'],
                  _w['y'])
            if _p not in \
                    _posts:
                _posts.append(
                    _p)
    return _posts


def _escalate_step(m):
    """One dry-stand
    escalation move
    (老大 order
    2026-12-09 23:20,
    .e30 items 1+2):
    both faces dry at
    AP >= 90% -- a full
    tank standing still
    is the worst waste
    on the team, so he
    moves to the
    nearest untried
    escalation post
    (STATE['escalation']
    ['tried']) and the
    stand face scans
    there (elite first,
    then fallback).
    Transport
    preference per
    post, nearest
    first: walk when
    within CFG
    escalate_walk_cap
    (default 120
    tiles, segmented
    routing inside
    walk_to); a free
    waypoint at the
    post; a paid
    waypoint under
    _hop_float_ok
    (FLOAT OVERRIDE
    printed when the
    exemption carries
    it). A post with no
    reachable transport
    is booked tried and
    the next is judged.
    Returns True when a
    move fired or was
    booked."""
    _esc = STATE.get(
        'escalation') or {}
    _tried = _esc.get(
        'tried') or []
    _here = pos(m)
    _cands = []
    for _p in \
            _escalation_posts(
                m):
        if list(_p) in \
                _tried \
                or cheb(
                    _here,
                    _p) <= 2:
            continue
        _cands.append(
            (cheb(_here,
                   _p), _p))
    _cands.sort()
    _wcap = int(CFG.get(
        'escalate_walk_cap',
        120) or 120)
    _cost = int(CFG.get(
        'fallback_'
        'relocate_cost',
        1) or 1)
    for _dist, _next \
            in _cands:
        _wps = [w for w in
                (m.get(
                    'waypoints')
                 or [])
                if w.get(
                    'open')
                and w.get(
                    'x')
                is not None
                and cheb(
                    (w['x'],
                     w['y']),
                    _next) <= 2]
        _free = None
        _paid = None
        for _w in _wps:
            if _w.get(
                    'free'):
                _free = _w
            else:
                _paid = _w
        if _dist <= _wcap:
            _tried = _tried \
                + [list(_next)]
            _esc['tried'] \
                = _tried
            _esc['moving'] \
                = list(_next)
            STATE[
                'escalation'] \
                = _esc
            save_state()
            log('DRY '
                'ESCALATE '
                'MOVE: %s '
                '-> %s '
                '(walking, '
                '%d tiles) '
                '-- both '
                'faces dry '
                'at a full '
                'tank; the '
                'widened '
                'scan '
                'moves to '
                'the prey, '
                'the stand '
                'does not '
                'wait (HQ '
                'order '
                '2026-12-09)'
                % (_here,
                   _next,
                   _dist))
            walk_to(m,
                    _next,
                    arrive=2)
            return True
        if _free is not None:
            _m2 = _do_travel(
                m, _free)
            if _m2:
                m = _m2
            _tried = _tried \
                + [list(_next)]
            _esc['tried'] \
                = _tried
            STATE[
                'escalation'] \
                = _esc
            STATE[
                'sweep_stand'] \
                = {'pos': list(
                       _next),
                   'day':
                       time.strftime(
                           '%Y%m%d')}
            save_state()
            log('DRY '
                'ESCALATE '
                'MOVE: %s '
                '-> %s '
                '(free '
                'travel) '
                '-- both '
                'faces dry '
                'at a full '
                'tank (HQ '
                'order '
                '2026-12-09)'
                % (_here,
                   _next))
            return True
        if _paid is not None:
            _ok, _ovr = \
                _hop_float_ok(
                    m, _cost)
            if not _ok:
                log('DRY '
                    'ESCALATE '
                    'FLOAT: '
                    'the paid '
                    'hop %s '
                    '-> %s '
                    'costs '
                    '%d and '
                    'even '
                    'the '
                    'dry-stand '
                    'override '
                    'floor '
                    '(5 '
                    'coins '
                    'after) '
                    'cannot '
                    'carry '
                    'it on '
                    'coins '
                    '%s -- '
                    'no move '
                    '(HQ '
                    'order '
                    '2026-12-09)'
                    % (_here,
                       _next,
                       _cost,
                       m.get(
                           'coins')))
                return False
            if _ovr:
                log('FLOAT '
                    'OVERRIDE: '
                    'AP at '
                    '%.0f%% '
                    'on a '
                    'dry '
                    'stand -- '
                    'the '
                    'relocation '
                    'hop '
                    'rides '
                    'the '
                    'exemption '
                    'past '
                    'float_min '
                    'down to '
                    'the '
                    '5-coin '
                    'hard '
                    'floor '
                    '(老大 '
                    'order '
                    '2026-12-09 '
                    '23:20)'
                    % ((_ap_pct(
                        m) or 0)
                       * 100))
            _m2 = _do_travel(
                m, _paid)
            if _m2:
                m = _m2
            _tried = _tried \
                + [list(_next)]
            _esc['tried'] \
                = _tried
            STATE[
                'escalation'] \
                = _esc
            STATE[
                'sweep_stand'] \
                = {'pos': list(
                       _next),
                   'day':
                       time.strftime(
                           '%Y%m%d')}
            save_state()
            log('DRY '
                'ESCALATE '
                'MOVE: %s '
                '-> %s '
                '(paid '
                'travel, '
                '%d coin) '
                '-- both '
                'faces dry '
                'at a full '
                'tank (HQ '
                'order '
                '2026-12-09)'
                % (_here,
                   _next,
                   _cost))
            return True
        _tried = _tried \
            + [list(_next)]
        _esc['tried'] \
            = _tried
        STATE[
            'escalation'] \
            = _esc
        save_state()
    return False


# ---------- combat (specs 2-5) -

# Loot caliber (HQ defect
# order 2026-12-08): the
# old list named only
# the hide class -- the
# driver released him
# carrying gems,
# awakening stones,
# whetstones, rune
# dust, crystals and a
# rare hide, every one
# of them death-
# droppable. The
# caliber is now
# NEGATIVE: a bag good
# that is not FOOD is
# loot (the bag holds
# stackables only --
# equipment lives in
# gear_bag / worn,
# never here, so
# non-food in the bag
# is exactly
# 'not food, not
# equipment').
# FOOD_GOODS is the
# team's full food
# vocabulary (the
# driver's own eat
# order plus the
# tracker line's food
# faces).
FOOD_GOODS = ('dish_2',
              'corn_cake',
              'bread', 'stew',
              'herb_loaf',
              'meat_pie',
              'bone_broth',
              'veggie_soup',
              'feast',
              'bear_cake',
              'tusk_broth',
              'antler_soup',
              'dish_9',
              'dish_18',
              'dish_19',
              'dish_20',
              'dish_21',
              'dish_22',
              'dish_23',
              'dish_24',
              'dish_25',
              'dish_30')


def loot_items(m):
    bag = m.get('bag') or {}
    return {g: bag[g]
            for g in bag
            if g not in
            FOOD_GOODS
            and (bag.get(g)
                 or 0) > 0}


def bag_loot(m):
    return sum(
        loot_items(m)
        .values())


def foe_hp_pct(c):
    mx = c.get('max_hp') or 0
    if not mx:
        return None
    return (c.get('hp') or 0) \
        / float(mx)


def _wp_refresh(m):
    """Cache this read's
    open + free waypoint
    positions as staging
    posts (HQ order
    2026-12-09): a travel
    landing IS a scan post
    for the leash -- the
    east field's staging
    (highlands east
    (410, 256)) counts the
    moment he can travel
    to it, not after he
    happens to stand
    there."""
    _ps = []
    for _w in (m.get(
            'waypoints')
            or []):
        if _w.get('open') \
                and _w.get('free') \
                and _w.get('x') \
                is not None:
            _ps.append([_w['x'],
                        _w['y']])
    if _ps and STATE.get(
            'wp_posts') != _ps:
        STATE['wp_posts'] = _ps
        save_state()
    return _ps


def _travel_stage(m, dest):
    """The staging
    waypoint for a
    destination (HQ order
    2026-12-09): travel
    exists in this driver
    from tonight -- the
    source had NO travel
    leg at all (grep
    travel: zero hits)
    while his own
    waypoints stood open
    + free on three
    rings, and a 25
    minute outing burned
    AP 330 -> 222 walking
    into the 600-point
    wall. Judgement: he
    stands on a travel
    origin (camp or any
    waypoint tile in his
    read), and an open +
    free waypoint stands
    at least 40 tiles
    closer to the
    destination than he
    does (and at least
    30 from where he
    stands). Returns the
    waypoint entry or
    None."""
    _wps = [w for w in
            (m.get('waypoints')
             or [])
            if w.get('open')
            and w.get('free')
            and w.get('x')
            is not None]
    if not _wps:
        return None
    _p = pos(m)
    _origins = [CAMP] + [
        (w['x'], w['y'])
        for w in (m.get(
            'waypoints') or [])
        if w.get('x')
        is not None]
    if not any(cheb(_p, _o)
               <= 2
               for _o in _origins):
        return None
    _best = None
    for _w in _wps:
        _wp = (_w['x'],
               _w['y'])
        _gain = cheb(_p, dest) \
            - cheb(_wp, dest)
        if _gain >= 40 \
                and cheb(_p, _wp) \
                >= 30:
            if _best is None \
                    or cheb(
                        _wp, dest) \
                    < cheb(
                        (_best['x'],
                         _best['y']),
                        dest):
                _best = _w
    return _best


def _do_travel(m, w):
    if (STATE.get('far_target') or {}).get('tid') == 0:
        log('TRAVEL EXEMPT dry migrate')
    # Lock138 camp ap
    if at_home(m) and (m.get('ap') or 0) < 60 and not ((STATE.get('far_target') or {}).get('tid') == 0):
        log('TRAVEL LOCK ap %s <60 no travel' % m.get('ap'))
        return m
    if at_home(m) and not STATE.get('far_target'):
        log('TRAVEL LOCK no booking first')
        # still allow staging scan travel? block
        return m
    """Fire the travel
    act in the tracker
    funnel's own form
    ({action: travel, to:
    <ring name>, side:
    <side>}) and re-read:
    the landing waypoint
    becomes the staging
    post for everything
    that follows."""
    # Crisis-return
    # funnel guard (HQ
    # dispatch
    # 2026-12-09, .e20
    # fix 2): while a
    # crisis home act is
    # pending its
    # landing, NO travel
    # act fires from
    # anywhere -- one
    # queued act per
    # hero, and a travel
    # would displace the
    # home he is dying
    # to reach.
    if STATE.get(
            'crisis_return') \
            and not at_home(m):
        log('TRAVEL '
            'HELD: a '
            'crisis '
            'return is '
            'pending -- '
            'no travel '
            'act until a '
            'fresh read '
            'verifies '
            'home (HQ '
            'dispatch '
            '2026-12-09)')
        return m
    _to = (w.get('x'),
           w.get('y'))
    _j = act({'action':
              'travel',
              'to': w.get(
                  'ring'),
              'side': w.get(
                  'side')
              or 'east'},
             note='travel '
                  'stage')
    if _j and (_j.get('queued') or not _j.get(
            'error')):
        # Receipt-authoritative
        # landing (HQ
        # dispatch
        # 2026-12-10, .e41):
        # a success receipt
        # carrying 'at'
        # PROVES the landing
        # -- the re-read
        # coming back empty
        # or stale at the
        # old landing judged
        # a landed travel
        # 'refused / did not
        # land' twice
        # (#16/#17), burning
        # AP and misjudging
        # the scan face.
        # success + at is
        # the verdict; the
        # re-read only
        # refreshes the
        # rest of the face.
        _at = None
        if _j.get('success') \
                and isinstance(
                    _j.get('at'),
                    (list, tuple)) \
                and len(
                    _j['at']) >= 2:
            _at = (int(
                       _j['at'][0]),
                   int(
                       _j['at'][1]))
        _m2 = me2()
        if _at is not None:
            if not _m2:
                _m2 = dict(
                    m, x=_at[0],
                    y=_at[1])
            elif cheb(pos(_m2),
                      _at) > 2:
                _m2 = dict(
                    _m2, x=_at[0],
                    y=_at[1])
            _to = _at
        if _m2:
            STATE['staging'] \
                = list(_to)
            _wp_refresh(_m2)
            # A travel
            # switch clears
            # the walk_dead
            # entries it
            # supersedes
            # (HQ order
            # 2026-12-09):
            # dests within
            # 60 of the
            # landing are
            # travel's now,
            # not walking's.
            _wd = STATE.get(
                'walk_dead') \
                or {}
            _clr = []
            for _k in list(_wd):
                try:
                    _kp = tuple(
                        int(_v)
                        for _v in
                        _k.strip(
                            '()')
                        .split(','))
                except Exception:
                    continue
                if cheb(_kp,
                        _to) <= 60:
                    _clr.append(
                        _k)
            for _k in _clr:
                _wd.pop(_k,
                        None)
            if _clr:
                save_state()
            save_state()
            log('TRAVEL '
                'STAGE: '
                'travelled to '
                '%s %s '
                'landing %s '
                '-- the '
                'landing is '
                'the staging '
                'post now '
                '(HQ order '
                '2026-12-09)'
                % (w.get('ring'),
                   w.get('side'),
                   _to))
            return _m2
    log('TRAVEL STAGE: '
        'the travel act '
        'to %s refused '
        '-- receipt '
        'verbatim: %s '
        '-- walking '
        'judges as before'
        % (_to, str(_j)
           [:300]))
    # Travel122: self
    # refusal falls to
    # walk booking same
    # beat, never stand.
    if 'waypoint already' in str(_j):
        _foes = scan_elites()
        _pick = pick_target(m, _foes)
        if _pick:
            log('TRAVEL SELF WALK BOOK %s' % _pick.get('id'))
            engage(m, _pick)
    return m


def _stage_pick(m, foes):
    # RETIRED by the
    # scan-first tactics
    # rewrite (the
    # owner's ruling
    # 2026-12-09, .e14):
    # the departure
    # judgement is
    # _departure_pick
    # now; the .e11 body
    # stands below as
    # _stage_pick_retired
    # for the record,
    # never called.
    return None


def _stage_pick_retired(m, foes):
    """The staging
    judgement fed by the
    LEASHED scan (HQ
    order 2026-12-09, the
    .e11 trigger-order
    fix): a leash refusal
    is not an ending, it
    is this judgement's
    input. Among the
    scanned elites, one
    standing within 60
    tiles of an open +
    free waypoint (the
    staging measure,
    computed from THIS
    read's waypoints --
    never the cached
    posts) with a live
    travel stage from
    where he stands
    becomes the staging
    target: the nearest
    such elite wins.
    Returns (foe,
    waypoint) or None."""
    _wps = [w for w in
            (m.get('waypoints')
             or [])
            if w.get('open')
            and w.get('free')
            and w.get('x')
            is not None]
    if not _wps or not foes:
        return None
    _best = None
    for _f in foes:
        _fp = foe_pos(_f)
        _d = min(cheb(
            _fp, (w['x'],
                  w['y']))
            for w in _wps)
        if _d <= 60:
            _st = _travel_stage(
                m, _fp)
            if _st is not None \
                    and (_best is None
                         or _d
                         < _best[2]):
                _best = (_f, _st,
                         _d)
    if _best is None:
        return None
    return _best[0], _best[1]


def _stage_land(m, foes):
    # RETIRED by the
    # scan-first tactics
    # rewrite (the
    # owner's ruling
    # 2026-12-09, .e14):
    # see _stage_pick
    # above; the .e12
    # body stands below
    # as
    # _stage_land_retired
    # for the record,
    # never called.
    return None


def _stage_land_retired(m, foes):
    """Land at the post
    FIRST (HQ order
    2026-12-09, .e12):
    the staging
    judgement's premise
    drops the circle --
    ANY in-band elite in
    the scan earns a
    travel landing at
    the open + free
    waypoint nearest to
    it. Tonight's second
    round proved the
    .e11 premise wrong
    one level deeper:
    the only elite stood
    104 from the nearest
    post, in NO circle,
    so no landing was
    ever judged and he
    walked 150 tiles
    from camp toward it
    until the tank was
    dry. Judgement: he
    stands on a travel
    origin, the waypoint
    stands at least 30
    from him and
    strictly closer to
    the foe than he is;
    the foe whose
    nearest waypoint is
    closest wins.
    Returns (foe,
    waypoint) or None."""
    _wps = [w for w in
            (m.get('waypoints')
             or [])
            if w.get('open')
            and w.get('free')
            and w.get('x')
            is not None]
    if not _wps or not foes:
        return None
    _p = pos(m)
    _origins = [CAMP] + [
        (w['x'], w['y'])
        for w in (m.get(
            'waypoints') or [])
        if w.get('x')
        is not None]
    if not any(cheb(_p, _o)
               <= 2
               for _o in _origins):
        return None
    _best = None
    for _f in foes:
        _fp = foe_pos(_f)
        for _w in _wps:
            _wp = (_w['x'],
                   _w['y'])
            _d = cheb(_fp, _wp)
            if cheb(_p, _wp) \
                    >= 30 \
                    and _d < cheb(
                        _p, _fp) \
                    and (_best is None
                         or _d
                         < _best[2]):
                _best = (_f, _w,
                         _d)
    if _best is None:
        return None
    return _best[0], _best[1]


def _foe_leash_out(t):
    """The chase line
    for a TARGET (the
    owner's tactics
    rewrite, 2026-12-09):
    with a landing
    booked, the 60-tile
    line is measured
    from the LANDING
    waypoint, not from
    home or the post
    set; unbooked, the
    standing post
    measure answers."""
    _ft = STATE.get(
        'far_target') or {}
    if _ft.get('wp'):
        return cheb(
            foe_pos(t),
            tuple(_ft['wp'])) \
            > int(CFG.get(
                'near_trip_cap',
                45) or 45)
    return _post_dist(
        foe_pos(t)) > int(
            CFG.get(
                'near_trip_cap',
                45) or 45)


SCAN_POST_BAN = {(458, 256)}
RING_BAND_TOP = {
    'meadow': 6,
    'forest': 18,
    'highlands': 32,
    'ashlands': 46,
    'ruins': 999}


def _staging_anchor():
    """The staging
    anchor (HQ dispatch
    2026-12-11, .e45):
    where the elite
    cluster is, per
    config -- the first
    scan_posts entry.
    The stand/staging
    faces picked the
    landing nearest
    CAMP, hard-wiring
    the east landing
    (307,256): the seat
    moved scan_posts
    north ([240,140]
    ...) and the driver
    still hauled him
    east every round,
    burning the staging
    leg AP 110 -> 80
    with no booking
    line. Staging goes
    where the cluster
    is; CAMP is only
    the no-config
    fallback."""
    _posts = [p for p in (
        CFG.get('scan_posts')
        or [])
        if isinstance(
            p, (list, tuple))
        and len(p) >= 2]
    if _posts:
        # Post rotation
        # (HQ dispatch
        # 2026-12-11,
        # .e90): departure
        # scan ignored the
        # south post and
        # stood dry east.
        # Rotate through
        # every post.
        # No east2 (HQ
        # dispatch
        # 2026-12-11, .e115):
        # never east,
        # south cluster.
        # Anchor137 config only
        _idx = STATE.get('anchor_idx', 0) % len(_posts)
        _p = _posts[_idx]
        log('ANCHOR ROTATE %s idx %d' % (_p, _idx))
        return (int(_p[0]), int(_p[1]))
    return CAMP


def _staging_landing(m,
                     exclude=None):
    """The open + free,
    post-safe landing
    nearest the staging
    anchor (scan_posts),
    never nearest CAMP
    by construction
    (.e45)."""
    _anchor = _staging_anchor()
    _best = None
    for _w in (m.get(
            'waypoints') or []):
        if not (_w.get('open')
                and _w.get('free')
                and _w.get('x')
                is not None
                and _post_safe(_w)):
            continue
        _wp = (_w['x'], _w['y'])
        if exclude is not None \
                and _wp == tuple(
                    exclude):
            continue
        if _best is None \
                or cheb(_wp,
                        _anchor) \
                < cheb(
                    (_best['x'],
                     _best['y']),
                    _anchor):
            _best = _w
    return _best


def _post_safe(w):
    """Landing risk
    gate (HQ dispatch
    2026-12-09, .e21
    item 1; deaths 59
    and 60, both at
    the ashlands east
    landing (458,256)
    within one hour,
    both standing
    unengaged): a
    waypoint may serve
    as a SWEEP POST or
    a STAND point only
    when the creatures
    that live at it
    cannot outclass
    him -- its ring
    band's TOP must not
    pass his hunt
    band's top, and
    the named death
    point (458,256) is
    banned outright.
    Keep / remove on
    his current
    landings: meadow
    and forest posts
    (band tops 6 / 18)
    KEEP; the
    highlands east
    post (410,256)
    (band 19-32)
    REMOVE -- its top
    passes his band;
    the ashlands east
    post (458,256)
    (band 33-46)
    REMOVE -- named
    ban and band.
    Pricing a target
    FROM a gated
    landing
    (_departure_pick)
    is untouched: the
    gate binds where
    he STANDS, never
    where a price is
    measured from."""
    if (w.get('x'),
            w.get('y')) \
            in SCAN_POST_BAN:
        return False
    _top = RING_BAND_TOP.get(
        w.get('ring'))
    if _top is None:
        return False
    _lo, _hi = _band()
    return _top <= _hi


def _price_origin(m, foe,
                  given):
    """Approach pricing
    anchor (HQ dispatch
    2026-12-11, .e44):
    the walk -- and the
    bleed budget on it
    -- prices from
    whichever stands
    nearer the foe, his
    feet or the named
    landing/post.
    2063 stood at
    (256,156) with
    in-band elites 49
    and 72 tiles away;
    the faces priced
    walk 127/126 from
    the post anchor and
    refused both on the
    bleed budget, then
    judged the sweep
    dry. A post is a
    staging point, never
    a pricing origin
    that outranks his
    own position."""
    _fp = foe_pos(foe)
    _feet = pos(m)
    # Travel148 landing price
    _cands=[_feet]
    for _w in (m.get('waypoints') or []):
        if _w.get('open') and _w.get('x') is not None and (m.get('coins') or 0) >= 1:
            _cands.append((_w['x'],_w['y']))
    _best=min(_cands, key=lambda _c: cheb(_c,_fp))
    log('TRAVEL PRICE foe %s origin %s walk %d' % (foe.get('id'), _best, cheb(_best,_fp)))
    return _best


def _free_home(m):
    """Free-home face
    (HQ dispatch
    2026-12-11, .e55):
    the API nests the
    counter at
    waypoint_trips.
    free_left (the home
    free face inside
    the home object);
    the top-level keys
    .e51/.e54 read do
    not exist, so free
    home never priced
    and the return
    always walked 136.
    next_fee is the
    string '3 coins a
    ring', parsed by
    hand (no re in
    this file's
    habits). Returns
    True only on a
    positive nested
    counter with a
    zero/absent fee."""
    _faces = []
    # Home face first
    # (HQ dispatch
    # 2026-12-11, .e56):
    # waypoint_trips.
    # free_left=0 (the
    # waypoint free
    # spent) stuck the
    # .e55 read -- 0 is
    # not None -- and
    # the home object
    # (free_left 3,
    # next_fee 0) was
    # never read; the
    # afford home term
    # stayed 137. The
    # free-return face
    # is the HOME
    # recall face,
    # separate from
    # the waypoint
    # face: any face
    # with a positive
    # free counter and
    # a zero fee
    # prices the tail.
    for _k in ('home',
               'waypoint_trips',
               'travel'):
        _v = m.get(_k)
        if isinstance(_v, dict):
            _faces.append(_v)
    _faces.append(m)
    for _f in _faces:
        _left = None
        _fee = None
        for _k in (
                'free_left',
                'home_free_left',
                'free_home_left',
                'home_free'):
            _v = _f.get(_k)
            if isinstance(
                    _v, (int, float)):
                _left = _v
                break
        for _k in (
                'next_fee',
                'home_next_fee'):
            _v = _f.get(_k)
            if isinstance(
                    _v, (int, float)):
                _fee = _v
                break
            if isinstance(_v, str):
                _num = ''
                for _ch in _v:
                    if _ch.isdigit() \
                            or _ch == '.':
                        _num += _ch
                    elif _num:
                        break
                if _num:
                    try:
                        _fee = float(
                            _num)
                    except (
                            ValueError):
                        pass
                break
        if (_left or 0) > 0 \
                and not _fee:
            return True
    return False


def _return_price(m, foe):
    """Cheapest return
    road price (HQ
    dispatch
    2026-12-11, .e49;
    revises the .e39
    one-ledger return
    term): the reserve
    prices the road
    the return will
    actually ride --
    walk foe -> nearest
    open + free landing
    + the travel fee +
    landing -> camp --
    capped by the full
    walk home. At the
    north post the
    walk-priced reserve
    (124) held the
    afford line at 230
    for a fight whose
    real round trip
    prices ~85; no
    booking ever
    fired. Scan and
    gate still share
    the one ledger --
    only its return
    term now prices
    the cheapest road."""
    _fp = foe_pos(foe)
    # Paid120 (HQ
    # dispatch
    # 2026-12-11, .e120):
    # contact lost face
    # paid home, never
    # walk; lowhp ban.
    if (m.get('coins') or 0) >= 1:
        return 0
    _walk = cheb(_fp, CAMP)
    _fee = int(CFG.get(
        'sweep_travel_ap', 8)
        or 8)
    _landings = []
    # Paid return road
    # (HQ dispatch
    # 2026-12-11, .e50):
    # free trips spent
    # (free_left 0,
    # next_fee 3 coins
    # a ring), the
    # pricing fell back
    # to the walk home
    # and the line
    # jumped to 238.
    # A paid travel
    # road prices too,
    # when its coin fee
    # fits the float
    # over the reserve
    # (CFG
    # float_reserve,
    # default 5): the
    # fee reads the
    # waypoint's own
    # fee face when it
    # carries one, else
    # CFG
    # paid_return_fee
    # per ring crossed
    # (default 3, one
    # ring priced --
    # the near-field
    # return crosses
    # one).
    _coins = m.get(
        'coins') or 0
    _reserve = int(CFG.get(
        'float_reserve', 5)
        or 5)
    for _w in (m.get(
            'waypoints') or []):
        if not (_w.get('open')
                and _w.get('x')
                is not None):
            continue
        if _w.get('free'):
            _landings.append(
                (_w['x'],
                 _w['y']))
            continue
        _cfee = None
        for _k in ('fee',
                   'next_fee',
                   'cost'):
            _v = _w.get(_k)
            if isinstance(
                    _v, (int, float)):
                _cfee = _v
                break
        if _cfee is None:
            _cfee = int(CFG.get(
                'paid_return_fee',
                3) or 3)
        if _cfee <= _coins \
                - _reserve:
            _landings.append(
                (_w['x'],
                 _w['y']))
    if not _landings:
        _road = _walk
    else:
        # Walk to the
        # nearest landing,
        # ride the travel,
        # walk the short
        # tail from the
        # landing nearest
        # camp.
        _road = min(
            cheb(_fp, _lp)
            for _lp in _landings) \
            + _fee + min(
                cheb(_lp, CAMP)
                for _lp in _landings)
    _best = min(_walk, _road)
    # Free-home tail
    # (HQ supplement
    # 2026-12-11, .e51):
    # fresh read shows
    # free home uses
    # remain (4,
    # next_fee 0) --
    # while a free home
    # is available the
    # return reserve
    # prices the small
    # tail only, never
    # the full walk;
    # cheapest of the
    # free home and
    # the travel road
    # wins. The free
    # face reads the
    # hero read's own
    # counters under
    # their several
    # names; an unread
    # face prices no
    # free home.
    if _free_home(m):
        _best = min(
            _best, int(CFG.get(
                'free_home_tail_ap',
                8) or 8))
    # Paid-home AP0
    # (HQ dispatch
    # 2026-12-11, .e68):
    # BOOKING AFFORD
    # refused 859777 at
    # line 141 (home 72
    # walk-priced) while
    # home next_fee was
    # 1 coin and coins
    # 17 paid it down
    # to 16, over the
    # float line. The
    # walk reserve
    # double-priced a
    # return that rides
    # the paid home act:
    # when the fee fits
    # coins over the
    # float line, the
    # home leg prices
    # AP 0 (coin only).
    _home_face = m.get('home') \
        if isinstance(
            m.get('home'), dict) \
        else {}
    _hfee = _home_face.get(
        'next_fee')
    if isinstance(_hfee, str):
        _num = ''
        for _ch in _hfee:
            if _ch.isdigit() \
                    or _ch == '.':
                _num += _ch
            elif _num:
                break
        _hfee = float(_num) \
            if _num else None
    if isinstance(
            _hfee, (int, float)) \
            and _hfee > 0 \
            and _hfee <= _coins \
            - int(CFG.get(
                'float_min', 15)
                or 15):
        _best = 0
    return _best


def _trip_ledger(m, foe,
                 origin,
                 note=False):
    """THE one trip ledger
    (HQ dispatch
    2026-12-10, .e39
    item 2): out (origin
    -> foe) + home (foe
    -> camp, always the
    walk) + gate (the
    engage reserve,
    vampiric-taxed by the
    standing .e27
    formula). The
    departure scan and
    the booking gate
    priced the same foe
    on two ledgers in
    one beat -- scan
    need 72 (paid return
    priced 0) vs gate
    172 (full walk-home)
    -- so the scan
    booked what the gate
    then refused. Every
    face now reads this
    one account: the
    gate's full-trip
    ledger. Returns
    (line, out, home,
    gate)."""
    _fp = foe_pos(foe)
    _out = cheb(tuple(origin),
                _fp)
    _home = _return_price(
        m, foe)
    # Full-price booking
    # (HQ dispatch
    # 2026-12-11, .e98):
    # far target booked
    # without full
    # reserve, abandoned
    # mid-way. Booking
    # prices out+home+
    # gate whole.
    _home = _return_price(
        m, foe)
    _gate = int(CFG.get(
        'ap_reserve_gate',
        60) or 60)
    # Booking double-
    # count (HQ
    # dispatch
    # 2026-12-11, .e89):
    # east dry point,
    # return walk
    # priced again in
    # the gate. Cheap
    # home return
    # halves the gate.
    if _home <= 8:
        _gate = min(_gate, 30)
    if 'vampiric' in \
            affixes_of(foe):
        _mx = foe.get(
            'max_hp') or 0
        _book = (STATE.get(
            'vamp_heal')
            or {}).get(
                str(foe.get(
                    'id')))
        if _book:
            _heal = float(
                _book)
            _src = 'measured'
        elif _mx:
            _heal = _mx \
                * 0.20
            _src = ('estimated '
                    'at 20% of '
                    'max hp')
        else:
            _heal = 0.0
            _src = 'no data'
        _frac = (_heal
                 / _mx) if _mx \
            else 0.0
        if _frac > 0.95:
            _frac = 0.95
        _taxed = int(
            _gate / (1.0
                     - _frac)) \
            if _frac > 0 \
            else _gate
        if note:
            log('VAMP TAX: '
                'target %s '
                'heals ~%d a '
                'round (%s) '
                '-- the '
                'engage '
                'reserve is '
                'taxed %d -> '
                '%d (tax %d) '
                'for the '
                'longer '
                'fight; the '
                'taxed price '
                'must still '
                'pass (HQ '
                'dispatch '
                '2026-12-09)'
                % (foe.get('id'),
                   int(_heal),
                   _src, _gate,
                   _taxed,
                   _taxed
                   - _gate))
        _gate = _taxed
    return (_out + _home
            + _gate, _out,
            _home, _gate)


def _booking_afford(m, foe,
                    wp):
    """Booking
    affordability (HQ
    supplement order
    2026-12-10, item 1):
    judged at the BOOKING
    moment with the
    APPROACH RESERVE's own
    numbers -- the walk
    out from the landing
    + the walk home from
    the foe + the engage
    gate (CFG
    ap_reserve_gate). A
    tank that cannot
    cover the whole trip
    does not book: the
    first trip out booked
    a foe 90 tiles from
    the landing (home
    price 103) at AP ~35
    -- the approach
    burned 45, the
    reserve blew mid-way
    and the paid home was
    arithmetic, not luck.
    Refusals log BOOKING
    AFFORD, throttled per
    target (600 s)."""
    # Triple-affix filter
    # before pricing (HQ
    # dispatch
    # 2026-12-11, .e63):
    # BOOKING AFFORD
    # priced triple-affix
    # foes (855454 line
    # 166, 853573 line
    # 178) -- 3+ affixes
    # skip, never book,
    # never price.
    if _affix_blocked(foe) \
            or _affix_unknown_high(
                foe):
        return False
    # Route-priced gate
    # (HQ dispatch
    # 2026-12-11, .e92):
    # flat ap260 held a
    # 24-tile south route
    # dry 2h. The gate
    # prices the route:
    # travel + walk +
    # fight reserve.
    # AP90 gate (HQ
    # dispatch
    # 2026-12-11, .e106):
    # boss order depart
    # at 90% AP only.
    # Camp90 (HQ
    # dispatch
    # 2026-12-11, .e109):
    # 90% gate camp
    # departure only;
    # field route
    # reserve; refusal
    # logs verbatim.
    # Lowhp (HQ
    # dispatch
    # 2026-12-11, .e117):
    # low hp/ap never
    # book Lv22+.
    if (foe.get('level') or 0) >= 22 \
            and ((m.get('hp') or 0) < 0.6 * (m.get('max_hp') or 1)
                 or (m.get('ap') or 0) < 150):
        return False
    # Camp gate (HQ
    # dispatch
    # 2026-12-11, .e119):
    # depart gate camp
    # only, field free.
    # Ap136 no AP90
    _amax = m.get('ap_max') or 330
    log('DEPART GATE ap %s gate60' % m.get('ap'))
    # Bleed125 pre-price:
    _walk = cheb(_price_origin(m, foe, wp), foe_pos(foe))
    _rate = float(CFG.get('approach_bleed_pct_per_tile', 0.5) or 0.5) / 100.0
    _est = _walk * _rate
    _land = hp_pct(m) - _est
    # Bleed131 land gate
    if _walk > 5 and _land < 0.45:
        log('BLEED PRE REJECT foe %s walk %d est %.0f%% land %.0f%%'
            % (foe.get('id'), _walk, _est * 100, _land * 100))
        return False
    _route = cheb(
        _price_origin(m, foe, wp),
        foe_pos(foe)) + 38
    if (m.get('ap') or 0) < min(
            int(CFG.get('depart_ap_gate') or int((m.get('ap_max') or 330) * 0.5)),
            _route):
        return False
    _line, _out, _home, \
        _gate = _trip_ledger(
            m, foe,
            _price_origin(
                m, foe, wp))
    _ap = m.get('ap') or 0
    # Gate135 dynamic
    _posts = CFG.get('scan_posts') or []
    _best = _line
    for _p in _posts:
        try:
            _d = cheb(tuple(_p), foe_pos(foe)) + 38
            if _d < _best:
                _best = _d
                log('POST PRICE foe %s post %s need %d' % (foe.get('id'), _p, _d))
        except Exception:
            pass
    # Gate139 max need 60
    # Budget143 out+home+gate
    _home143 = 0 if (m.get('coins') or 0) >= 1 else _home
    _need = max(_out + _home143 + _gate, 60)
    log('BUDGET foe %s out %d home %d gate %d need %d ap %s' % (foe.get('id'), _out, _home143, _gate, _need, m.get('ap')))
    if _need > _ap:
        log('NEED GATE foe %s need %d ap %d no book no travel' % (foe.get('id'), _need, _ap))
        return False
    if _ap >= _line:
        return True
    _an = STATE.get(
        'afford_note') or {}
    if time.time() - (
            _an.get(str(
                foe.get('id')))
            or 0) > 600:
        _an[str(foe.get(
            'id'))] \
            = time.time()
        STATE['afford_note'] \
            = _an
        save_state()
        log('BOOKING '
            'AFFORD: target '
            '%s NOT booked '
            '-- ap %s '
            'cannot cover '
            'the whole trip '
            'from the '
            'landing (out '
            '%d + home %d '
            '+ gate = %d); '
            'holding to '
            'regen or '
            'taking a '
            'nearer target '
            '(HQ supplement '
            'order '
            '2026-12-10)'
            % (foe.get('id'),
               _ap, _out,
               _home, _line))
    return False


def _book_far(m, _dp):
    """Book a departure
    pick's far_target and
    fire its free travel
    (the standing cycle
    tail, shared by the
    home departure, the
    sweep and the stand
    re-scan)."""
    # Booking discipline
    # (HQ supplement order
    # 2026-12-10): (2) a
    # target already
    # booked is NOT
    # re-booked while its
    # AP gate stands
    # unpassed -- the book
    # stands, hung on the
    # tank; the same foe
    # was booked five
    # times in one gate
    # window and spun.
    # The book clears on
    # the standing faces
    # (the landing re-pick
    # when the foe leaves
    # the face), never by
    # re-writing it here.
    # (1) the affordability
    # gate judges before
    # any book or travel.
    _ft = STATE.get(
        'far_target') or {}
    if _ft.get('tid') \
            == _dp[0].get(
                'id'):
        return 'held'
    if not _booking_afford(
            m, _dp[0],
            (_dp[1]['x'],
             _dp[1]['y'])):
        return False
    STATE['far_target'] \
        = {'tid':
           _dp[0].get('id'),
           'at': time.time(),
           'wp': [_dp[1]['x'],
                  _dp[1]['y']],
           'foe': list(
               foe_pos(_dp[0]))}
    save_state()
    _do_travel(m, _dp[1])


def _departure_sweep(m):
    """Multi-landing
    departure sweep (HQ
    urgent dispatch
    2026-12-09, the
    owner's 10:00 words
    enforced): the home
    scan alone reaches
    only the foes around
    camp -- this morning
    827923 stood 75
    tiles from the
    nearest landing and
    826317 99-104, both
    rightly leash-
    refused every round,
    yet he still went
    out wandering and
    paid 1 coin home per
    round (three paid
    homes on record).
    Now the scan walks
    HIS OWN open + free
    landings in turn
    (nearest home
    first): scan where
    he stands, judge by
    _departure_pick
    (priced from the
    landing, the leash
    measured from the
    landing); dry --
    free travel to the
    next landing and
    scan again. Returns
    (pick, read) on a
    priced pick, or
    (None, read) when
    every landing is
    dry -- the caller
    then stands and
    waits in place; he
    does NOT go out
    wandering."""
    # Dry-sweep AP budget
    # (HQ urgent order
    # 2026-12-10, return-
    # discipline item 4):
    # the outing's AP spend
    # is booked at the
    # sweep's start (STATE
    # sweep_book, reseeded
    # at home or on a new
    # day); the tour stops
    # at CFG sweep_ap_cap
    # (default 100) -- trips
    # 7, 8 and 10 each
    # burned the whole pool
    # on dry landings and
    # flipped to a paid
    # home. At the cap the
    # sweep ends: a walk
    # home still covered by
    # the tank is BOOKED
    # (never paid by
    # default); a tank that
    # cannot walk home
    # holds in place and
    # regens instead.
    _sb = STATE.get(
        'sweep_book') or {}
    if _sb.get('day') \
            != time.strftime(
                '%Y%m%d') \
            or at_home(m):
        _sb = {'day': time.strftime(
                    '%Y%m%d'),
               'ap0': m.get('ap')
               or 0}
        STATE['sweep_book'] \
            = _sb
        save_state()
    _wps = [w for w in
            (m.get('waypoints')
             or [])
            if w.get('open')
            and w.get('free')
            and w.get('x')
            is not None]
    _land = []
    # Sweep stop order
    # (HQ dispatch
    # 2026-12-11, .e46):
    # nearest the
    # staging anchor
    # (scan_posts) first
    # -- the CAMP-distance
    # sort toured the
    # east landing
    # (307,256) first
    # every round even
    # after .e45 moved
    # the staging faces
    # north: TRAVEL
    # STAGE meadow east
    # on the first beat.
    # The cluster side
    # is scanned first;
    # home-bound faces
    # (return hop, home
    # detour) keep their
    # CAMP anchor.
    for _w in sorted(
            _wps,
            key=lambda w: cheb(
                (w['x'], w['y']),
                _staging_anchor())):
        if not _post_safe(
                _w):
            log('DEPARTURE '
                'SCAN GATE: '
                'landing %s '
                '(%s) is no '
                'scan post '
                '-- its '
                'ring band '
                'tops over '
                'his hunt '
                'band or '
                'it is a '
                'named '
                'death '
                'point; '
                'priced '
                'from '
                'elsewhere '
                'only (HQ '
                'dispatch '
                '2026-12-09)'
                % ((_w['x'],
                    _w['y']),
                   _w.get(
                       'ring')))
            continue
        _t = (_w['x'], _w['y'])
        # Sweep landings
        # read scan_posts
        # only (HQ dispatch
        # 2026-12-11, .e66):
        # the departure
        # sweep toured every
        # open+free landing
        # in anchor-distance
        # order -- decoupled
        # from scan_posts,
        # the east landing
        # stayed in the
        # rotation. A sweep
        # stop must stand
        # within the hold
        # radius of a
        # scan_posts entry.
        _posts = CFG.get(
            'scan_posts') or []
        if _posts and min(
                cheb(_t,
                     (int(_p[0]),
                      int(_p[1])))
                for _p in _posts) \
                > int(CFG.get(
                    'lowap_hold_r',
                    45) or 45):
            continue
        if _t not in [
                (x['x'], x['y'])
                for x in _land]:
            _land.append(_w)
    _here = pos(m)
    _stops = [_here] + [
        (w['x'], w['y'])
        for w in _land
        if cheb(_here,
                (w['x'], w['y']))
        > 2]
    # Sweep afford gate
    # (HQ dispatch
    # 2026-12-10, .e40
    # item 1; RETURN BLEED
    # #16): the tour
    # prices WHOLE before
    # the first travel --
    # every scan travel
    # plus the return
    # reserve from the
    # farthest stop. A
    # tank that cannot
    # cover it does not
    # go out sweeping: he
    # scans where he
    # stands (free) and
    # waits at home for
    # the AP. Released at
    # AP ~37, two travels
    # burned 16, the tour
    # ended dry at
    # (307,256) and the
    # return flipped to a
    # paid home.
    if len(_stops) > 1:
        _travels = int(
            CFG.get(
                'sweep_travel_ap',
                8) or 8) \
            * (len(_stops) - 1)
        _reserve = max(
            cheb(_s, CAMP)
            for _s in _stops)
        _sweep_line = \
            _travels + _reserve
        if (m.get('ap') or 0) \
                < _sweep_line:
            log('SWEEP HELD: '
                'the tour '
                'prices %d '
                '(travels %d '
                '+ return '
                'reserve %d '
                'from the '
                'farthest '
                'stop) '
                'against ap '
                '%s -- '
                'scanning '
                'here only, '
                'waiting for '
                'the tank to '
                'cover the '
                'sweep (HQ '
                'dispatch '
                '2026-12-10)'
                % (_sweep_line,
                   _travels,
                   _reserve,
                   m.get('ap')))
            _stops = _stops[:1]
    for _i, _stop in enumerate(
            _stops):
        if _i > 0:
            # Budget gate
            # (item 4): the
            # spend is judged
            # BEFORE each
            # further travel --
            # a dry tour never
            # burns past the
            # cap.
            _spent = (_sb.get(
                'ap0') or 0) \
                - (m.get('ap')
                   or 0)
            if _spent >= int(
                    CFG.get(
                        'sweep_ap_cap',
                        100) or 100):
                _walk_home = cheb(
                    pos(m), CAMP)
                if (m.get('ap')
                        or 0) \
                        >= _walk_home:
                    STATE[
                        'return_now'] \
                        = True
                    save_state()
                    log('SWEEP '
                        'BUDGET: '
                        'the dry '
                        'tour has '
                        'spent %d '
                        'AP (cap '
                        '%s) with '
                        'no priced '
                        'pick -- the '
                        'sweep '
                        'stops and '
                        'the walk '
                        'home is '
                        'BOOKED, '
                        'never a '
                        'paid home '
                        'by default '
                        '(HQ urgent '
                        'order '
                        '2026-12-10)'
                        % (_spent,
                           CFG.get(
                               'sweep_ap_cap',
                               100)))
                else:
                    log('SWEEP '
                        'BUDGET: '
                        'the dry '
                        'tour has '
                        'spent %d '
                        'AP (cap '
                        '%s) and '
                        'the tank '
                        '%s cannot '
                        'cover the '
                        'walk home '
                        '%d -- '
                        'holding '
                        'in place '
                        'to regen; '
                        'a dry '
                        'sweep never '
                        'flips to a '
                        'paid home '
                        '(HQ urgent '
                        'order '
                        '2026-12-10)'
                        % (_spent,
                           CFG.get(
                               'sweep_ap_cap',
                               100),
                           m.get('ap'),
                           _walk_home))
                return None, m
            _w = [x for x
                  in _land
                  if (x['x'],
                      x['y'])
                  == _stop][0]
            _m2 = _do_travel(
                m, _w)
            if _m2:
                m = _m2
            if cheb(pos(m),
                    _stop) > 2:
                log('DEPARTURE '
                    'SCAN SKIP: '
                    'the travel '
                    'to landing '
                    '%s did not '
                    'land -- '
                    'sweep moves '
                    'on from %s'
                    % (_stop,
                       pos(m)))
                continue
        _foes = scan_elites()
        _dp = _departure_pick(
            m, _foes)
        if _dp is not None:
            # A priced pick
            # closes the
            # outing's sweep
            # book -- the next
            # outing re-seeds
            # its budget at
            # home.
            STATE.pop(
                'sweep_book',
                None)
            save_state()
            return _dp, m
        log('DEPARTURE '
            'SCAN DRY: '
            'landing %s -- '
            '%d in-band '
            'elites seen, '
            'none priced '
            'from here%s'
            % (_stop,
               len(_foes or []),
               '; moving to '
               'the next '
               'landing'
               if _i
               < len(_stops) - 1
               else '; every '
               'landing dry'))
    return None, m


def _departure_pick(m, foes):
    """Departure scan
    (the owner's tactics
    rewrite, 2026-12-09,
    his words: scan
    BEFORE going out,
    take the free
    travel, never keep
    going to one point):
    ONE scan, judged
    once. Every pickable
    in-band elite (the
    ban books applied --
    ban_until, ghost,
    the NC day ban) is
    priced from its
    NEAREST open + free
    waypoint: the travel
    leg costs 0, only
    the post-landing
    walk + the engage
    gate + the return
    count (the standing
    _expedition_ok
    budget from the
    landing tile). The
    survivable elite
    with the shortest
    post-landing walk
    wins; he travels to
    its waypoint and
    the pick re-runs
    from the landing on
    the next beat.
    Returns (foe,
    waypoint) or None
    -- None means no
    travel trip is
    priced this beat
    (the standing post
    rotation walks on
    and re-scans)."""
    _wps = [w for w in
            (m.get('waypoints')
             or [])
            if w.get('open')
            and w.get('free')
            and w.get('x')
            is not None]
    if not _wps or not foes:
        return None
    _p = pos(m)
    _origins = [CAMP] + [
        (w['x'], w['y'])
        for w in (m.get(
            'waypoints') or [])
        if w.get('x')
        is not None]
    if not any(cheb(_p, _o)
               <= 2
               for _o in _origins):
        return None
    _now = time.time()
    _ban = STATE.get(
        'ban_until') or {}
    _ghost = STATE.get(
        'ghost_ban') or []
    _lo, _hi = _band()
    _wl, _whi = _band_wide()
    _wide = []
    _best = None
    for _f in foes:
        _tid = _f.get('id')
        if _ban.get(
                str(_tid), 0) \
                > _now:
            continue
        if _tid in _ghost:
            continue
        if _nc_banned(_tid):
            continue
        if _affix_blocked(_f):
            continue
        if _affix_unknown_high(_f):
            continue
        if (_f.get('level')
                or 0) > _hi:
            # Widened tier
            # (boss ruling
            # 2026-12-09):
            # priced only
            # when NO
            # in-band elite
            # prices --
            # collected
            # here, priced
            # in the second
            # pass below.
            _wide.append(_f)
            continue
        _fp = foe_pos(_f)
        _w = min(_wps,
                 key=lambda w:
                 cheb(_fp,
                      (w['x'],
                       w['y'])))
        _wp = (_w['x'],
               _w['y'])
        _walk = cheb(
            _price_origin(
                m, _f, _wp),
            _fp)
        _ok, _need, _wk, _rt \
            = _expedition_ok(
                m, _f, frm=_wp)
        if not _ok:
            continue
        if _best is None \
                or (_band_tier(_f),
                    _walk) \
                < (_band_tier(
                    _best[0]),
                   _best[2]):
            _best = (_f, _w,
                     _walk, _need)
    _widened = False
    if _best is None \
            and _wide:
        # Widened pass
        # (boss ruling
        # 2026-12-09
        # 16:34): no
        # in-band elite
        # priced -- price
        # the above-band
        # set (to the
        # _band_wide
        # ceiling) by
        # the same
        # expedition
        # budget, the
        # nearest
        # post-landing
        # walk first.
        # The booking is
        # the standing
        # far_target
        # book, so the
        # landing leash
        # and the engage
        # suspension
        # apply exactly
        # as for any
        # priced far
        # target.
        for _f in _wide:
            _fp = foe_pos(_f)
            _w = min(_wps,
                     key=lambda w:
                     cheb(_fp,
                          (w['x'],
                           w['y'])))
            _wp = (_w['x'],
                   _w['y'])
            _walk = cheb(
                _price_origin(
                    m, _f, _wp),
                _fp)
            _ok, _need, \
                _wk, _rt \
                = _expedition_ok(
                    m, _f,
                    frm=_wp)
            if not _ok:
                continue
            if _best is None \
                    or _walk \
                    < _best[2]:
                _best = (_f, _w,
                         _walk,
                         _need)
                _widened = True
    if _best is None:
        return None
    if _widened:
        log('DEPARTURE '
            'SCAN WIDE: '
            'no in-band '
            'elite priced '
            '-- above-band '
            'elite %s '
            'Lv%s priced '
            'from its '
            'landing %s '
            '-- travel 0 '
            '+ walk %d + '
            'gate + '
            'return '
            'inside the '
            'tank (need '
            '%d) (boss '
            'ruling '
            '2026-12-09)'
            % (_best[0].get(
                'id'),
               _best[0].get(
                   'level'),
               (_best[1]['x'],
                _best[1]['y']),
               _best[2],
               _best[3]))
        return _best[0], \
            _best[1]
    log('DEPARTURE '
        'SCAN: %d in-band '
        'elites scanned, '
        'elite %s priced '
        'from its landing '
        '%s -- travel 0 + '
        'walk %d + gate + '
        'return inside '
        'the tank (need '
        '%d) -- travelling '
        'first, the pick '
        're-runs from the '
        'landing (the '
        "owner's tactics "
        'rewrite, '
        '2026-12-09)'
        % (len(foes),
           _best[0].get('id'),
           (_best[1]['x'],
            _best[1]['y']),
           _best[2],
           _best[3]))
    return _best[0], _best[1]


def _return_ride_ok(m, frm_pos):
    """Free-ride return
    availability, judged
    PURELY from a position
    (HQ item 10,
    2026-12-10): an open +
    free landing stands at
    least 10 tiles closer
    to camp than frm_pos --
    the same availability
    face _return_hop rides
    at return time (its
    stand-on-an-origin
    test governs the act
    itself, unchanged;
    the pricing face asks
    only whether the free
    ride EXISTS on his
    map from there)."""
    _price = cheb(frm_pos,
                  CAMP)
    for w in (m.get(
            'waypoints')
            or []):
        if w.get('open') \
                and w.get(
                    'free') \
                and w.get('x') \
                is not None \
                and cheb(
                    (w['x'],
                     w['y']),
                    CAMP) \
                < _price - 10:
            return True
    return False


def _nearest_landing(m, foe):
    """The open + free
    landing nearest the
    foe (HQ dispatch
    2026-12-10, .e38):
    approach pricing
    runs on the
    landing -> target
    walk segment, never
    the post -> target
    haul -- the bleed
    budget priced from
    the stand refused
    every foe at walk
    110-135 (landing hp
    14-28%) while a
    travel to the
    nearest landing
    left a short walk.
    Returns (waypoint
    dict, tile) or
    (None, None)."""
    _fp = foe_pos(foe)
    _best = None
    for _w in (m.get(
            'waypoints') or []):
        if not (_w.get('open')
                and _w.get(
                    'free')
                and _w.get('x')
                is not None):
            continue
        _d = cheb((_w['x'],
                   _w['y']), _fp)
        if _best is None \
                or _d < _best[0]:
            _best = (_d, _w)
    if _best is None:
        return None, None
    _w = _best[1]
    return _w, (_w['x'],
                _w['y'])


def _expedition_ok(m, t,
                   frm=None):
    """The expedition
    budget (HQ order
    2026-12-09, .e12):
    before a far target
    is committed, price
    the WHOLE trip --
    the walk from here
    (or from the landing
    post) to the foe,
    plus the engage
    reserve (the
    standing 60 gate),
    plus the return:
    walking home priced
    in AP, or the paid
    home priced in coins
    (1 coin, only when
    he holds at least
    2). Returns (ok,
    need, walk, ret)
    with ret the AP the
    return costs under
    the chosen mode.
    A trip the tank
    cannot finish is
    never started --
    tonight's two rounds
    both died of a tank
    burned dry mid-way
    and a paid recall."""
    if _affix_blocked(t) \
            or _affix_unknown_high(t):
        return False, 0, 0, 0
    _p = _price_origin(
        m, t, frm)
    _fp = foe_pos(t)
    if not frm:
        # Landing-priced
        # approach (HQ
        # dispatch
        # 2026-12-10, .e38
        # item 1): with no
        # origin named, the
        # walk -- and the
        # bleed budget on
        # it -- prices from
        # the nearest
        # landing to the
        # foe when it beats
        # his feet: the
        # booking travels
        # there first, so
        # the post -> foe
        # haul is never the
        # segment he walks.
        _wpd, _wpt = \
            _nearest_landing(
                m, t)
        if _wpt is not None \
                and cheb(
                    _wpt, _fp) \
                < cheb(_p, _fp):
            _p = _wpt
    _walk = cheb(_p, _fp)
    # One ledger (HQ
    # dispatch 2026-12-10,
    # .e39 item 2): the
    # need this face
    # reports and judges
    # is _trip_ledger's
    # full-trip account --
    # the same number the
    # booking gate reads,
    # vampiric tax
    # included. The paid-
    # return road that
    # priced need at
    # walk + gate (scan 72
    # vs gate 172) is
    # gone: the gate never
    # honored it, it only
    # made the scan book
    # what the gate then
    # refused.
    _line, _out, \
        _home_walk, _gate \
        = _trip_ledger(
            m, t, _p,
            note=True)
    # Return-mode pricing
    # (HQ item 10,
    # 2026-12-10): the cap
    # below prices the
    # return by the mode
    # the return will
    # actually ride. The
    # old form charged the
    # walk home in tiles
    # unconditionally --
    # any foe standing
    # more than the cap
    # from camp could
    # never price out (the
    # (356,256) post stands
    # 88 from camp: a foe
    # ON the post, walk 0,
    # was refused on
    # home_walk 88 alone;
    # the (366,165) zombie
    # read 91 + 99), and
    # the refusal logged
    # NOTHING -- the true
    # root of the night's
    # 'seen 10, none
    # priced'. A paid home
    # is available when he
    # holds at least 2
    # coins (the tail
    # verdict's own test:
    # the 1-coin home
    # never zeroes him); a
    # free ride when
    # _return_ride_ok
    # reads one on his
    # map. Either mode
    # prices the return at
    # 0 tiles in the cap;
    # only a walk-only
    # return pays the
    # walking distance.
    # The bleed gate and
    # the AP / coin tail
    # below are untouched.
    _coins0 = m.get(
        'coins') or 0
    if _coins0 >= 2:
        _ret_mode = 'paid home'
        _ret_price = 0
    elif _return_ride_ok(
            m, _fp):
        _ret_mode = 'free ride'
        _ret_price = 0
    else:
        _ret_mode = 'walk home'
        _ret_price = _home_walk
    # Near-field trip cap
    # (HQ order 2026-12-09,
    # .e26 item 1), priced
    # by return mode since
    # item 10: the walk
    # out plus the priced
    # return must fit the
    # near field (CFG
    # near_trip_cap); a
    # farther trip is not
    # booked and not
    # chased, however the
    # AP price reads.
    _cap = int(CFG.get(
        'near_trip_cap',
        45) or 45)
    if _walk + _ret_price \
            > _cap:
        # Cap blacklist
        # (HQ urgent order
        # 2026-12-10, return-
        # discipline item 1):
        # a cap refusal is a
        # DAY verdict, booked
        # into the NC book at
        # once -- the walk
        # re-pricing road
        # (pick_target priced
        # by the AP reserve)
        # re-chased 847749
        # five minutes after
        # its cap refusal at
        # walk-out 195 and
        # marched him 150
        # tiles at it. Every
        # pick face reads the
        # NC book first, so
        # no road can price
        # this id again
        # while the ban
        # stands (2 hours,
        # HQ urgent dispatch
        # 2026-12-10; a
        # budget verdict --
        # the scan-face
        # exemption does not
        # apply).
        if not _nc_banned(
                t.get('id')):
            _nc_ban(t.get('id'))
            log('CAP '
                'BLACKLIST: '
                'target %s '
                'refused by '
                'the expedition '
                'cap (walk-out '
                '%d + return '
                '%d (%s) over '
                '%d) -- '
                'banned for '
                '2 hours into '
                'the NC book; '
                'no road '
                're-prices it '
                'while the ban '
                'stands (HQ '
                'urgent order '
                '2026-12-10)'
                % (t.get('id'),
                   _walk,
                   _ret_price,
                   _ret_mode,
                   _cap))
        _cr = STATE.get(
            'cap_refuse') or {}
        if time.time() - (
                _cr.get(str(
                    t.get('id')))
                or 0) > 600:
            _cr[str(t.get(
                'id'))] \
                = time.time()
            STATE['cap_refuse'] \
                = _cr
            save_state()
            log('EXPEDITION '
                'CAP: target '
                '%s walk-out '
                '%d + return '
                '%d (%s) over '
                'the cap %d '
                '-- NOT booked '
                '(HQ item 10, '
                '2026-12-10)'
                % (t.get('id'),
                   _walk,
                   _ret_price,
                   _ret_mode,
                   _cap))
        return False, _line, \
            _walk, _ret_price
    # Approach bleed budget
    # (HQ order 2026-12-09,
    # .e26 item 3): the
    # outbound walk bleeds
    # hp to passive
    # contact; priced at
    # CFG
    # approach_bleed_pct_
    # per_tile (percent of
    # max hp per tile,
    # default 0.5), the
    # estimated landing hp
    # must stay at or over
    # the landing floor
    # (CFG
    # approach_land_floor_
    # pct, default 55) --
    # under it he does not
    # depart (heal first /
    # another target).
    _rate = float(CFG.get(
        'approach_bleed_pct_per_tile',
        0.5) or 0.5)
    _floor = float(CFG.get(
        'approach_land_floor_pct',
        55) or 55) / 100.0
    _land = hp_pct(m) \
        - _rate * _walk / 100.0
    if _land < _floor:
        log('APPROACH BLEED '
            'BUDGET: target '
            '%s walk %d -- '
            'estimated '
            'landing hp %.0f%% '
            'under the %.0f%% '
            'floor; NOT '
            'booked (heal '
            'first / another '
            'target) (HQ '
            'order 2026-12-09)'
            % (t.get('id'),
               _walk,
               _land * 100,
               _floor * 100))
        return False, _line, \
            _walk, _home_walk
    _ap = m.get('ap') or 0
    if _ap >= _line:
        return True, _line, \
            _walk, _home_walk
    return False, _line, \
        _walk, _home_walk


def _post_dist(p):
    """Distance to the
    NEAREST scan post
    (the chase leash's
    anchor, HQ defect
    order 2026-12-08)."""
    posts = CFG.get(
        'scan_posts',
        [[156, 251], [268, 264],
         [300, 205]])
    # Staging posts ride
    # along (HQ order
    # 2026-12-09): the
    # travel landings in
    # wp_posts are posts
    # in every sense --
    # tonight two elites
    # at 90 / 104 tiles
    # from the camp-side
    # posts were leashed
    # back while the
    # highlands staging
    # stood 30 tiles from
    # them.
    posts = list(posts) + list(
        STATE.get('wp_posts')
        or [])
    return min(cheb(p, tuple(
        _p)) for _p in posts)


def _leash_out(m):
    # The chase line
    # (the owner's
    # tactics rewrite,
    # 2026-12-09): with
    # a landing booked,
    # his 60 tiles are
    # measured from the
    # LANDING waypoint,
    # not from home;
    # unbooked, the
    # standing post
    # measure answers.
    _ft = STATE.get(
        'far_target') or {}
    if _ft.get('wp'):
        return cheb(
            pos(m),
            tuple(_ft['wp'])) \
            > int(CFG.get(
                'near_trip_cap',
                45) or 45)
    return _post_dist(
        pos(m)) > int(
            CFG.get(
                'near_trip_cap',
                45) or 45)


def engage(m, t):
    # Travel148 first
    _d148 = cheb(pos(m), foe_pos(t))
    if _d148 > 60:
        _wps=[w for w in (m.get('waypoints') or []) if w.get('open') and w.get('x') is not None and (m.get('coins') or 0) >= 1]
        if _wps:
            _w=min(_wps, key=lambda w: cheb((w['x'],w['y']), foe_pos(t)))
            if cheb((_w['x'],_w['y']), foe_pos(t)) < _d148:
                STATE['far_target'] = {'tid': t.get('id'), 'wp': [_w['x'], _w['y']], 'at': time.time()}
                save_state()
                log('HOME THEN TRAVEL foe %s to landing %s' % (t.get('id'), (_w['x'],_w['y'])))
                if cheb(pos(m), CAMP) > 2:
                    act({'action': 'home'})
                    m = me()
                _m2=_do_travel(m,_w)
                if _m2: m=_m2
                if cheb(pos(m), (_w['x'],_w['y'])) > 5:
                    log('TRAVEL FAIL abandon foe %s rescan' % t.get('id'))
                    return 'aborted'
    # Returns 'killed' /
    # 'retreated' / 'aborted'.
    tid = t.get('id')
    # Dist0 attack (HQ
    # dispatch
    # 2026-12-11, .e99):
    # same tile face
    # lost, no attack.
    # Contact attacks.
    # Face127 attack first
    if cheb(pos(m), foe_pos(t)) <= 2 and hp_pct(m) > 0.25:
        log('CONTACT ATTACK foe %s dist %d around %d' % (tid, cheb(pos(m), foe_pos(t)), len(m.get('around') or [])))
        log('FACE ATTACK FIRST foe %s dist %d hp %.0f%%'
            % (tid, cheb(pos(m), foe_pos(t)), hp_pct(m) * 100))
        _jr = act({'action': 'attack', 'target': tid}, 'face attack')
        # Adj129 move then attack
        if _jr and _jr.get('error'):
            _fp = foe_pos(t)
            _done = False
            for _dx, _dy in ((1,0),(-1,0),(0,1),(0,-1)):
                _cell = (_fp[0]+_dx, _fp[1]+_dy)
                log('ADJ MOVE foe %s to %s then attack' % (tid, _cell))
                act({'action': 'move', 'to': list(_cell)})
                _jr2 = act({'action': 'attack', 'target': tid}, 'adj attack')
                if _jr2 and not _jr2.get('error'):
                    _done = True
                    break
            if not _done:
                log('BLOCKER adj attack foe %s hero %s foepos %s' % (tid, pos(m), _fp))
    if cheb(pos(m),
            foe_pos(t)) == 0:
        act({'action': 'attack',
             'target': tid},
            'dist0 attack')
    # Permanent ban at the
    # approach face (HQ
    # dispatch 2026-12-10,
    # .e42): a ban_ids foe
    # is never approached,
    # even on a book
    # written before the
    # ban -- the book
    # clears here so no
    # face re-approaches
    # it beat after beat.
    if tid in (CFG.get(
            'ban_ids') or []):
        _ft = STATE.get(
            'far_target') or {}
        if _ft.get('tid') \
                == tid:
            STATE.pop(
                'far_target',
                None)
            save_state()
        log('BAN IDS: target '
            '%s is on the '
            'permanent '
            'blacklist -- '
            'never booked, '
            'never approached '
            '(HQ dispatch '
            '2026-12-10)'
            % tid)
        return 'aborted'
    # Booking affordability
    # at the ENGAGE head
    # (HQ urgent supplement
    # 2026-12-10, .e36 hole
    # 1): the .e35 gate
    # stood at _book_far --
    # but the DRY STAND /
    # NO DRAG field roads
    # engage a field pick
    # DIRECTLY, no far
    # book, no travel: at
    # AP ~5 a spider 86
    # tiles out was TARGET
    # BOOKed off the
    # (250,248) stand with
    # zero AFFORD lines in
    # the log. Every
    # booking entrance now
    # passes the SAME judge
    # here, before the
    # fight stamp and
    # before TARGET BOOK:
    # priced from where he
    # stands (out + walk
    # home + gate). The
    # one exemption is the
    # booked far target
    # itself -- its trip
    # was judged at its
    # booking (_book_far)
    # and by the expedition
    # budget, which may
    # price a paid return;
    # re-judging it on
    # walk-home numbers
    # here would refuse
    # priced expeditions.
    if (STATE.get(
            'far_target')
            or {}).get(
                'tid') != tid \
            and not _booking_afford(
                m, t, pos(m)):
        return 'aborted'
    # Fight stamp (HQ
    # dispatch
    # 2026-12-09, .e20
    # fix 3): the crisis
    # source check prices
    # an HP plunge
    # against this -- a
    # plunge with a
    # recent fight is
    # his own combat, a
    # plunge without one
    # is an ambush to be
    # named.
    STATE['fight_at'] \
        = time.time()
    save_state()
    af = affixes_of(t)
    gate = gate_pct(t)
    if 'vampiric' in af and not \
            CFG.get(
                'allow_vampiric',
                True):
        log('vampiric target '
            'skipped: switch off')
        return 'aborted'
    if len(af) >= 3:
        # Affix gate (boss
        # ruling 2026-12-09):
        # a 3+-affix target
        # is never fought,
        # however it was
        # reached -- the
        # pick faces skip
        # it and this head
        # check is the
        # backstop.
        log('AFFIX GATE: '
            'target %s '
            'carries %d '
            'affixes %s -- '
            'not fought '
            '(boss ruling '
            '2026-12-09)'
            % (tid, len(af),
               af))
        return 'aborted'
    # Target book line
    # (HQ dispatch
    # 2026-12-10, elite
    # item 9): every
    # committed engage
    # names its target
    # in full -- kind,
    # level, affixes --
    # the night of
    # 838622 ran ten
    # paid homes with
    # none of the three
    # in any log line.
    log('TARGET BOOK: '
        '%s %s Lv%s '
        'affixes %s at '
        '%s -- approach '
        'committed (HQ '
        'dispatch '
        '2026-12-10)'
        % (tid,
           t.get('kind'),
           t.get('level'),
           af, foe_pos(t)))
    # Expedition context
    # (HQ order 2026-12-09,
    # D1): this target IS
    # the priced far target
    # -- the whole trip was
    # priced by
    # _expedition_ok before
    # the departure, so the
    # 60-tile post leash is
    # suspended for the
    # approach until first
    # contact (a strike
    # fired) or the AP
    # floor. The 827923
    # approach died of the
    # leash at 74 tiles of
    # drift with zero
    # contact and the whole
    # walk's AP spent.
    _exped = (STATE.get(
        'far_target')
        or {}).get('tid') \
        == tid
    if _exped:
        log('EXPEDITION '
            'APPROACH: '
            'target %s is '
            'the priced far '
            'target -- the '
            'post leash is '
            'suspended '
            'until first '
            'contact or '
            'the AP floor '
            '(HQ order '
            '2026-12-09, D1)'
            % tid)
    # Pre-eat pipeline (spec 2):
    # stage OUTSIDE the 10-tile
    # no-eat ring, eat ahead of
    # the fight, wait the regen
    # out, then close.
    tp = foe_pos(t)
    if cheb(pos(m), tp) <= 12:
        m = step_out(m, tp, 14)
    # Wounded-foe gate
    # (HQ dispatch
    # 2026-12-11, .e86):
    # a booked wounded
    # foe aborted at
    # the regen gate.
    # The gate scales
    # with the foe's
    # remaining hp.
    _foe_frac = (
        (t.get('hp') or 0)
        / float(t.get('max_hp')
                or t.get('hp')
                or 1))
    if _foe_frac < 0.5:
        gate = min(gate, 0.60)
    m, ok = eat_until(m, gate,
                      360)
    if not ok:
        log('engage aborted: '
            'regen pipeline did '
            'not reach the gate',
            gate)
        return 'aborted'
    if (m.get('ap') or 0) < 60:
        log('engage aborted: '
            'AP < 60')
        return 'aborted'
    # Final approach: elites
    # drift -- re-scan and walk
    # the last leg on the fresh
    # position (spec 1).
    fresh = [c for c in
             scan_elites()
             if c.get('id') == tid]
    if fresh:
        t = fresh[0]
        tp = foe_pos(t)
    # Committed-approach
    # anchor (HQ dispatch
    # 2026-12-10, elite
    # item 9): from here
    # the approach is
    # COMMITTED -- the
    # leash re-anchors
    # to the target: the
    # live target point
    # and his distance
    # to it at the
    # commit are booked,
    # and the drift
    # faces below judge
    # _approach_leash_out
    # until first
    # contact.
    _tp_live = [tp]
    _appr0 = [cheb(
        pos(m), tp)]
    if _approach_leash_out(
            m, _tp_live[0],
            _appr0[0]) \
            and not _exped:
        # Chase leash (HQ
        # defect order
        # 2026-12-08):
        # beyond 60 tiles
        # from the nearest
        # scan post the
        # chase does not
        # start -- the
        # accident chased
        # to (335, 342)
        # and ground his
        # hp on the way
        # home. NO return
        # is booked here
        # (HQ defect order
        # 2026-12-08, root
        # 3): no contact
        # was made, so
        # this is not a
        # lost engage --
        # the cycle
        # re-scans from
        # the posts.
        log('LEASH '
            '(target-'
            'anchored): he '
            'stands %d '
            'tiles from '
            'the target '
            '(> approach '
            'start %d + '
            'slack %d) '
            '-- the chase '
            'is refused, '
            'no contact, '
            'no return '
            'booked (HQ '
            'dispatch '
            '2026-12-10)'
            % (cheb(pos(m),
                    _tp_live[0]),
               _appr0[0],
               int(CFG.get(
                   'approach_drift_slack',
                   45) or 45)))
        _target_fail_book(
            t, 'LEASH break '
            'before contact '
            '(target-anchored)')
        return 'retreated'

    def _approach_watch(_m):
        # Approach re-check
        # (HQ defect order
        # 2026-12-08): the
        # second trip
        # walked ~7 minutes
        # at a locked elite
        # that had already
        # wandered off --
        # the arrival found
        # empty ground.
        # After every
        # segment: gone ->
        # stop the walk
        # HERE (the cycle
        # re-scans on the
        # spot); drifted
        # > 15 from the
        # locked point ->
        # retarget the
        # walk onto the
        # fresh position.
        # Refresh lock (the
        # owner's tactics
        # rewrite, 2026-12-09,
        # merged registration):
        # every ~20 tiles of
        # the march the
        # re-scan re-locks at
        # a TIGHTER drift
        # line (> 5) -- a
        # short leg never
        # walks departure-
        # time coordinates
        # to the end.
        _fr = [c for c in
               scan_elites()
               if c.get('id')
               == tid]
        if not _fr:
            # Target freshness
            # (HQ order
            # 2026-12-09, .e26
            # item 4): one
            # absence is a
            # face flicker --
            # the walk goes
            # one more segment;
            # TWO consecutive
            # absences judge
            # the booking
            # STALE: dropped,
            # back to the post
            # to re-scan --
            # never a linger
            # on the stale
            # ground waiting
            # for a respawn.
            _watch_miss[0] += 1
            if _watch_miss[0] \
                    >= 2:
                log('TARGET '
                    'STALE: '
                    'target %s '
                    'absent on '
                    '%d '
                    'consecutive '
                    'approach '
                    're-scans -- '
                    'the booking '
                    'is dropped, '
                    'back to the '
                    'post to '
                    're-scan (HQ '
                    'order '
                    '2026-12-09)'
                    % (tid,
                       _watch_miss[
                           0]))
                _watch_stop[0] \
                    = 'STALE'
                return 'STALE'
            log('APPROACH '
                'WATCH: '
                'target %s '
                'is gone on '
                'this re-scan '
                '(miss 1/2) '
                '-- one more '
                'segment, '
                'then the '
                'booking is '
                'judged stale '
                '(HQ order '
                '2026-12-09)'
                % tid)
            return None
        _watch_miss[0] = 0
        _ntp = foe_pos(
            _fr[0])
        # Approach bleed
        # budget, en route
        # (HQ order
        # 2026-12-09, .e26
        # item 3): expected
        # hp here = the
        # approach-start hp
        # less the priced
        # bleed over the
        # tiles actually
        # walked; measured
        # hp under that line
        # by more than the
        # tolerance means
        # the march is
        # bleeding faster
        # than budget --
        # stop HERE and
        # heal (the caller
        # eats by the
        # recovery order and
        # resumes once, or
        # drops the
        # booking).
        _brate = float(
            CFG.get(
                'approach_bleed_pct_per_tile',
                0.5) or 0.5)
        _walked = cheb(
            _trip0[0],
            pos(_m))
        _expect = _trip0[1] \
            - _brate * _walked \
            / 100.0
        _tol = float(CFG.get(
            'approach_bleed_tolerance_pct',
            10) or 10) / 100.0
        if hp_pct(_m) \
                < _expect - _tol:
            log('APPROACH '
                'BLEED: hp '
                '%.0f%% is '
                'under the '
                'budget line '
                '%.0f%% after '
                '%d tiles '
                'walked '
                '(expected '
                '%.0f%% less '
                '%.0f '
                'tolerance) '
                '-- stopping '
                'here to heal '
                'before any '
                'resume (HQ '
                'order '
                '2026-12-09)'
                % (hp_pct(_m)
                   * 100,
                   (_expect
                    - _tol) * 100,
                   _walked,
                   _expect * 100,
                   _tol * 100))
            _watch_stop[0] \
                = 'HEAL'
            return 'HEAL'
        # Approach bleed
        # CAP (HQ dispatch
        # 2026-12-10, elite
        # item 9): an
        # ABSOLUTE budget
        # on the whole
        # approach -- net
        # blood lost since
        # the approach
        # start at or over
        # CFG
        # approach_bleed_cap
        # (default 0.25 of
        # max) aborts the
        # lunge HERE: heal,
        # re-route, lunge
        # again -- never
        # drag on to the
        # 50% crisis line
        # and a paid home.
        # The per-tile
        # budget above
        # prices the
        # EXPECTED bleed;
        # this cap prices
        # the total,
        # however it
        # arrived (the
        # 838622 approaches
        # lost 39-64% to
        # pack defence
        # without the
        # per-tile line
        # ever judging
        # them out).
        _net = _trip0[1] \
            - hp_pct(_m)
        # Bleed125 contact
        # exempt <=5 fight.
        if hp_pct(_m) < 0.60 and cheb(pos(_m), foe_pos(t)) > 2:
            log('BLEED HARD STOP hp %.0f%% retreat foe %s' % (hp_pct(_m)*100, t.get('id')))
            return 'BLEEDCAP'
        if cheb(pos(_m), foe_pos(t)) <= 5:
            log('BLEED CAP CONTACT EXEMPT foe %s dist %d fight'
                % (t.get('id'), cheb(pos(_m), foe_pos(t))))
        elif _net >= float(
                CFG.get(
                    'approach_bleed_cap',
                    0.25) or 0.25):
            log('APPROACH '
                'BLEED CAP: '
                'net blood '
                'lost on '
                'this '
                'approach is '
                '%.0f%% of '
                'max (cap '
                '%.0f%%) '
                'after %d '
                'tiles -- '
                'the lunge '
                'aborts '
                'here to '
                'heal and '
                're-route, '
                'not at the '
                'crisis line '
                '(HQ '
                'dispatch '
                '2026-12-10)'
                % (_net * 100,
                   float(CFG.get(
                       'approach_bleed_cap',
                       0.25)
                       or 0.25)
                   * 100,
                   _walked))
            _hb = STATE.get('heal_ban') or {}
            _hb[str(t.get('id'))] = time.time() + 3600
            STATE['heal_ban'] = _hb
            save_state()
            log('HEAL BAN foe %s bleedcap' % t.get('id'))
            _watch_stop[0] \
                = 'BLEEDCAP'
            return 'BLEEDCAP'
        # Mid-leg reserve
        # re-check (HQ urgent
        # order 2026-12-10,
        # return-discipline
        # item 3): every 25
        # AP of march spend
        # the WHOLE outing
        # re-prices from
        # HERE -- the walk
        # still owed to the
        # target + the walk
        # home from the
        # target + the engage
        # gate. A broken
        # line turns him
        # around NOW (the
        # caller books the
        # walk home): the
        # 150-tile march
        # burned to AP 0 and
        # met the reserve
        # only at the far
        # end, where walking
        # home was no longer
        # priced in.
        _ap_now = _m.get(
            'ap') or 0
        if _watch_ap[0] \
                - _ap_now >= 25:
            _watch_ap[0] \
                = _ap_now
            _rout = cheb(
                pos(_m), _ntp)
            # Reserve132 paid home
            _rhome = 0 if (_m.get('coins') or 0) >= 1 else cheb(_ntp, CAMP)
            _rline = _rout \
                + _rhome \
                + int(CFG.get(
                    'ap_reserve_gate',
                    60) or 60)
            if _ap_now < _rline:
                log('APPROACH '
                    'RESERVE: ap '
                    '%s no '
                    'longer '
                    'covers the '
                    'outing '
                    'from here '
                    '(out %d + '
                    'home %d + '
                    'gate = %d) '
                    '-- turning '
                    'around to '
                    'walk home '
                    'while he '
                    'still can '
                    '(HQ urgent '
                    'order '
                    '2026-12-10)'
                    % (_ap_now,
                       _rout,
                       _rhome,
                       _rline))
                _watch_stop[0] \
                    = 'RESERVE'
                return 'RESERVE'
        _refresh = cheb(
            pos(_m),
            _watch_last[0]) \
            >= 20
        if _refresh:
            _watch_last[0] = \
                pos(_m)
        _line = 5 if _refresh \
            else 15
        if cheb(_ntp, tp) > 15:
            # Target freshness
            # (HQ order
            # 2026-12-09, .e26
            # item 4): a drift
            # past 15 from the
            # locked point is
            # not a retarget
            # any more -- the
            # booking is
            # STALE, dropped
            # for a fresh
            # post scan.
            log('TARGET '
                'STALE: '
                'target %s '
                'drifted to '
                '%s (> 15 '
                'from the '
                'locked %s) '
                'mid-approach '
                '-- the '
                'booking is '
                'dropped, back '
                'to the post '
                'to re-scan '
                '(HQ order '
                '2026-12-09)'
                % (tid, _ntp,
                   tp))
            _watch_stop[0] \
                = 'STALE'
            return 'STALE'
        if cheb(_ntp, tp) \
                > _line:
            log('APPROACH '
                '%s: '
                'target %s '
                'drifted to '
                '%s (> %d '
                'from the '
                'locked %s) '
                '-- the walk '
                'retargets '
                '(HQ defect '
                'order '
                '2026-12-08; '
                'refresh '
                'lock, the '
                "owner's "
                'tactics '
                'rewrite, '
                '2026-12-09)'
                % ('REFRESH'
                   if _refresh
                   else 'WATCH',
                   tid, _ntp,
                   _line, tp))
            _tp_live[0] = _ntp
            return _ntp
        return None

    _watch_last = [pos(m)]
    _watch_miss = [0]
    _watch_stop = ['']
    _leg_box = []
    _watch_ap = [m.get('ap')
                 or 0]
    _trip0 = [pos(m),
              hp_pct(m)]

    m = walk_to(m, tp, arrive=1,
                watch=_approach_watch,
                leg_cap=int(
                    CFG.get(
                        'approach_leg_max',
                        10) or 10),
                stop_box=_leg_box)
    if _leg_box:
        # Refused approach
        # leg (HQ urgent
        # dispatch
        # 2026-12-10): the
        # booking drops
        # WITHOUT a fail
        # booking -- a
        # refused leg is
        # routing, not a
        # failed lunge --
        # and the cycle
        # re-scans and
        # re-books from
        # where he stands.
        log('APPROACH LEG '
            'REFUSED: the '
            'short leg at '
            'target %s was '
            'refused -- the '
            'booking drops, '
            're-scan and '
            're-book from '
            'here; no fail '
            'booked, no '
            'segmented haul '
            'back to the '
            'post (HQ urgent '
            'dispatch '
            '2026-12-10)'
            % tid)
        return 'retreated'
    if _watch_stop[0] \
            == 'STALE':
        log('TARGET STALE: '
            'the booking on '
            'target %s is '
            'dropped at %s -- '
            'no lingering on '
            'the stale '
            'ground; the '
            'cycle re-scans '
            'from the posts '
            '(HQ order '
            '2026-12-09)'
            % (tid, pos(m)))
        _target_fail_book(
            t, 'TARGET STALE '
            '(route dead)')
        return 'retreated'
    if _watch_stop[0] \
            == 'HEAL':
        # Bleed stop (HQ
        # order 2026-12-09,
        # .e26 item 3): eat
        # on the spot by the
        # recovery order
        # (high-heal first)
        # toward full, then
        # resume the
        # approach ONCE; a
        # second stop (or a
        # heal that cannot
        # refill him) drops
        # the booking here.
        m, _hok = eat_until(
            m, 0.95, 360,
            recover=True)
        if not _hok:
            log('APPROACH '
                'BLEED: the '
                'on-the-spot '
                'heal did not '
                'refill him '
                '-- the '
                'booking on '
                'target %s is '
                'dropped here '
                '(HQ order '
                '2026-12-09)'
                % tid)
            _target_fail_book(
                t, 'APPROACH '
                'BLEED (heal '
                'failed)')
            return 'retreated'
        _watch_stop[0] = ''
        _watch_miss[0] = 0
        _watch_last[0] = pos(m)
        _trip0[0] = pos(m)
        _trip0[1] = hp_pct(m)
        log('APPROACH '
            'BLEED: healed '
            'to %.0f%% on '
            'the spot -- '
            'the approach '
            'to target %s '
            'resumes once '
            '(HQ order '
            '2026-12-09)'
            % (hp_pct(m)
               * 100, tid))
        _leg_box = []
        m = walk_to(
            m, tp, arrive=1,
            watch=_approach_watch,
            leg_cap=int(
                CFG.get(
                    'approach_leg_max',
                    10) or 10),
            stop_box=_leg_box)
        if _leg_box:
            log('APPROACH LEG '
                'REFUSED: the '
                'resumed short '
                'leg at target '
                '%s was refused '
                '-- the booking '
                'drops, re-scan '
                'and re-book; '
                'no fail booked '
                '(HQ urgent '
                'dispatch '
                '2026-12-10)'
                % tid)
            return 'retreated'
        if _watch_stop[0]:
            log('APPROACH '
                '%s: the '
                'resumed '
                'approach to '
                'target %s '
                'ends the '
                'booking here '
                '(HQ order '
                '2026-12-09)'
                % (_watch_stop[0],
                   tid))
            _target_fail_book(
                t, 'APPROACH '
                'stop after '
                'heal resume '
                '(%s)'
                % _watch_stop[0])
            return 'retreated'
    if _watch_stop[0] \
            == 'BLEEDCAP':
        # Bleed-cap abort
        # (HQ dispatch
        # 2026-12-10, elite
        # item 9): heal on
        # the spot by the
        # recovery order,
        # then the booking
        # DROPS either way
        # -- the re-lunge
        # is a fresh pick
        # (this target now
        # carries a failed
        # lunge; a second
        # one blacklists
        # it for the day).
        # EVACUATE FIRST
        # under the line
        # (HQ dispatch
        # 2026-12-11, .e43,
        # death #76): at
        # hp 33% he ate
        # dish_2 in place
        # in the hot zone
        # and was beaten
        # down in 3.5 min
        # -- slow food
        # never out-heals
        # contact. Under
        # CFG bleed_evac_hp
        # the abort books
        # the walk home
        # NOW (the RESERVE
        # face's mechanism)
        # and healing waits
        # for safety.
        if hp_pct(m) < float(
                CFG.get(
                    'bleed_evac_hp',
                    0.40) or 0.40):
            log('BLEED EVAC: '
                'abort at hp '
                '%.0f%% under '
                'the %.0f%% '
                'line -- no '
                'eating in '
                'the hot '
                'zone; the '
                'walk home '
                'is booked '
                'now, heal '
                'in safety '
                '(HQ '
                'dispatch '
                '2026-12-11)'
                % (hp_pct(m)
                   * 100,
                   float(CFG.get(
                       'bleed_evac_hp',
                       0.40)
                       or 0.40)
                   * 100))
            _target_fail_book(
                t, 'APPROACH '
                'BLEED CAP abort')
            STATE['return_now'] \
                = True
            save_state()
            return 'retreated'
        m, _bok = eat_until(
            m, 0.95, 360,
            recover=True)
        log('APPROACH '
            'BLEED CAP: '
            'healed on the '
            'spot to %.0f%% '
            '-- the booking '
            'on target %s '
            'drops here; '
            'the re-lunge '
            'is a fresh '
            'pick (HQ '
            'dispatch '
            '2026-12-10)'
            % (hp_pct(m)
               * 100, tid))
        _target_fail_book(
            t, 'APPROACH '
            'BLEED CAP abort')
        return 'retreated'
    if _watch_stop[0] \
            == 'RESERVE':
        # Reserve turn-around
        # (HQ urgent order
        # 2026-12-10, return-
        # discipline item 3):
        # the mid-leg re-check
        # broke the outing's
        # line -- the booking
        # drops, the failed
        # lunge books (a
        # second one day-bans
        # the id, so the burn
        # cannot repeat), and
        # the walk home is
        # booked NOW: the
        # booked-home face
        # fires it first next
        # beat and the return
        # lock carries it.
        log('APPROACH '
            'RESERVE: the '
            'booking on '
            'target %s drops '
            'here -- walking '
            'home is booked '
            'while the tank '
            'still covers it '
            '(HQ urgent order '
            '2026-12-10)'
            % tid)
        _target_fail_book(
            t, 'APPROACH '
            'RESERVE abort')
        STATE['return_now'] \
            = True
        save_state()
        return 'retreated'
    hunts0 = m.get('hunts') or 0
    rounds = 0
    _soff = [0]
    _foe_prev = [None]
    _last_act = ['']
    _nb_done = [False]
    # Arrival window
    # (HQ dispatch
    # 2026-12-09, .e23):
    # _hit_at books the
    # rescan's last-seen
    # position the first
    # time the
    # neighbourhood scan
    # HOLDS the target;
    # _chase_done caps
    # the one chase hop
    # a hit-then-lost
    # target is owed
    # before any
    # no-contact call.
    _hit_at = [None]
    _chase_done = [False]
    t0 = time.time()
    while True:
        m = me2()
        if not m:
            time.sleep(10)
            continue
        _contact = \
            rounds > 0 \
            or (m.get(
                'hunts')
                or 0) > hunts0
        if _exped \
                and not _contact:
            _lout = False
        elif not _contact:
            # Committed
            # approach, no
            # contact yet:
            # the TARGET-
            # anchored line
            # judges (HQ
            # dispatch
            # 2026-12-10).
            _lout = \
                _approach_leash_out(
                    m, _tp_live[0],
                    _appr0[0])
        else:
            _lout = _leash_out(m)
        if _lout \
                and not (
                    _exped
                    and (rounds
                         == 0
                         or (m.get(
                             'hunts')
                             or 0)
                         > hunts0)):
            # Leash, mid-
            # fight (HQ
            # defect order
            # 2026-12-08):
            # a drifting
            # elite may
            # not drag him
            # past 60 from
            # the nearest
            # post -- break
            # off and go
            # home. The
            # return is
            # booked ONLY
            # on contact
            # (root 3): at
            # least one
            # strike fired
            # -- a leash
            # trip before
            # the first
            # strike is a
            # no-contact
            # break, judged
            # by the cycle's
            # re-scan.
            if rounds > 0:
                STATE[
                    'return_now'] \
                    = True
                save_state()
            if not _contact:
                log('LEASH '
                    '(target-'
                    'anchored): '
                    'he stands '
                    '%d tiles '
                    'from the '
                    'target '
                    '(> '
                    'approach '
                    'start %d '
                    '+ slack '
                    '%d) with '
                    'no contact '
                    '-- breaking '
                    'off, no '
                    'return '
                    'booked (HQ '
                    'dispatch '
                    '2026-12-10)'
                    % (cheb(
                        pos(m),
                        _tp_live[0]),
                       _appr0[0],
                       int(CFG.get(
                           'approach_drift_slack',
                           45) or 45)))
                _target_fail_book(
                    t, 'LEASH '
                    'break '
                    'before '
                    'contact '
                    '(fight '
                    'loop)')
                return 'retreated'
            log('LEASH: '
                'the fight '
                'drifted %d '
                'tiles from '
                'the nearest '
                'post '
                '(> %d) -- '
                'breaking '
                'off%s'
                % (_post_dist(
                    pos(m)),
                   int(CFG.get(
                       'near_trip_cap',
                       45) or 45),
                   ', returning'
                   if rounds > 0
                   else
                   ', no '
                   'contact -- '
                   'no return '
                   'booked'))
            return 'retreated'
        # Kill evidence: the
        # hunts counter diff
        # ONLY (spec 5).
        if (m.get('hunts') or 0) \
                > hunts0:
            dk = (m.get('hunts')
                  or 0) - hunts0
            STATE['kills'] = \
                STATE.get(
                    'kills', 0) + dk
            log('KILL hunts diff '
                '+%d (total %d) '
                'target %s'
                % (dk,
                   STATE['kills'],
                   tid))
            save_state()
            return 'killed'
        hp = hp_pct(m)
        # Retreat ladder (spec 4,
        # FIRST PRINCIPLE the
        # owner's ruling
        # 2026-12-08 21:36): at
        # the floor he does NOT
        # go home to heal -- he
        # steps out and eats the
        # heal dishes from his
        # own bag ON THE SPOT,
        # to full, then the
        # fight is re-judged.
        # The home act may fire
        # from this ladder ONLY
        # when the eat could not
        # stand him back up
        # because the bag's food
        # is at the floor (the
        # food-out reason -- one
        # of the two lawful home
        # reasons; the other is
        # AP spent, judged in
        # cycle). Any other eat
        # failure abandons the
        # target, never the
        # field-for-home.
        if hp < 0.25:
            m = step_out(m, tp, 12)
            m, _ok = eat_until(
                m, 0.90, 300,
                recover=True)
            if _ok:
                log('RETREAT '
                    'RECOVER: ate '
                    'back on the '
                    'spot to '
                    '%.0f%% -- '
                    'the fight is '
                    're-judged, '
                    'no home '
                    'heal (first '
                    'principle)'
                    % (hp_pct(m)
                       * 100))
                m = walk_to(
                    m, tp, arrive=1)
                continue
            if bag_food(m) <= 5:
                act({'action':
                     'home'},
                    'retreat ladder: '
                    'hp < 25% and '
                    'the bag food '
                    'is at the '
                    'floor -- home '
                    'on the '
                    'food-out '
                    'reason (first '
                    'principle)')
                log('RETREAT home: '
                    'hp %.0f%%, '
                    'food at the '
                    'floor'
                    % (hp * 100))
                _target_fail_book(
                    t, 'CRISIS '
                    'RETREAT '
                    '(retreat '
                    'ladder home)')
                return 'retreated'
            STATE.setdefault(
                'ban_until',
                {})[str(tid)] = \
                time.time() + 1800
            save_state()
            log('RETREAT '
                'abandon: the '
                'on-the-spot '
                'eat did not '
                'stand him up '
                'and food '
                'remains -- '
                'target banned '
                '30 min, no '
                'home heal '
                '(first '
                'principle)')
            return 'retreated'
        foe = None
        for c in (m.get('around')
                  or []):
            if isinstance(c, dict) \
                    and c.get('id') \
                    == tid:
                foe = c
                break
        if foe is None:
            # Dist0133 attack
            if cheb(pos(m), foe_pos(t)) == 0:
                # Dist0142 step back
                _fp = foe_pos(t)
                for _dx, _dy in ((1,0),(-1,0),(0,1),(0,-1)):
                    _cell = (_fp[0]+_dx, _fp[1]+_dy)
                    log('DIST0 STEP foe %s to %s then attack' % (tid, _cell))
                    act({'action': 'move', 'to': list(_cell)})
                    _jr = act({'action': 'attack', 'target': tid}, 'dist0 adj')
                    if _jr and not _jr.get('error'):
                        break
                foe = t
            # Arrival
            # neighbourhood
            # scan (the
            # owner's tactics
            # rewrite,
            # 2026-12-09,
            # merged
            # registration):
            # before ANY
            # no-contact
            # judgement, one
            # fresh scan of
            # the
            # neighbourhood
            # -- the target
            # standing
            # within 30
            # tiles is
            # hopped to and
            # the fight
            # re-judged;
            # only a scan
            # that does not
            # hold him at
            # all lets the
            # lost path run.
            if rounds == 0 \
                    and not \
                    _nb_done[0]:
                _nb_done[0] \
                    = True
                _nb = [c for c
                       in scan_elites()
                       if c.get(
                           'id')
                       == tid]
                if _nb and cheb(
                        pos(m),
                        foe_pos(
                            _nb[0])) \
                        <= 30:
                    log('ARRIVAL '
                        'RESCAN: '
                        'target '
                        '%s not '
                        'in the '
                        'face but '
                        'the '
                        'neighbour'
                        'hood scan '
                        'holds '
                        'him at '
                        '%s -- '
                        'short '
                        'hop, the '
                        'fight is '
                        're-judged '
                        'before '
                        'any '
                        'no-contact '
                        'call (the '
                        "owner's "
                        'tactics '
                        'rewrite, '
                        '2026-12-09)'
                        % (tid,
                           foe_pos(
                               _nb[0])))
                    _hit_at[0] = \
                        foe_pos(
                            _nb[0])
                    m = walk_to(
                        m, foe_pos(
                            _nb[0]),
                        arrive=1)
                    continue
            if _hit_at[0] \
                    is not None \
                    and not \
                    _chase_done[0]:
                # Hit-then-lost
                # (HQ dispatch
                # 2026-12-09,
                # .e23): the
                # rescan HELD
                # this target
                # -- his
                # leaving the
                # face after
                # the hop is
                # NOT a
                # no-contact
                # (830941 and
                # 831698 both
                # burned a
                # long leg's
                # AP into a
                # day ban on
                # exactly
                # this). He is
                # owed ONE
                # short chase
                # hop first:
                # a fresh scan
                # re-aims it
                # when it
                # still holds
                # him within
                # 30, else
                # the hop
                # goes to the
                # last-seen
                # position.
                # Only a face
                # still empty
                # AFTER the
                # chase lets
                # the standing
                # no-contact
                # path run.
                _chase_done[0] \
                    = True
                _nb2 = [c for c
                        in scan_elites()
                        if c.get(
                            'id')
                        == tid]
                if _nb2 and cheb(
                        pos(m),
                        foe_pos(
                            _nb2[0])) \
                        <= 30:
                    _ct = foe_pos(
                        _nb2[0])
                    _hit_at[0] \
                        = _ct
                else:
                    _ct = \
                        _hit_at[0]
                log('ARRIVAL '
                    'CHASE: '
                    'target %s '
                    'was HELD '
                    'by the '
                    'arrival '
                    'rescan at '
                    '%s but '
                    'left the '
                    'face '
                    'after the '
                    'hop -- '
                    'one short '
                    'chase hop '
                    'to %s '
                    'before '
                    'any '
                    'no-contact '
                    'call (HQ '
                    'dispatch '
                    '2026-12-09)'
                    % (tid,
                       _hit_at[0],
                       _ct))
                m = walk_to(
                    m, _ct,
                    arrive=1)
                continue
            # Target gone from
            # the face without a
            # hunts diff: someone
            # else's kill or a
            # despawn -- not ours
            # to book.
            log('target lost '
                'from face, no '
                'hunts diff')
            # Contact144 rebook
            # Lowhp152 no rebook
            # Finish153
            _foe_hp = (t.get('hp') or 0) / float(t.get('max_hp') or 1)
            if _foe_hp <= 0.10 and hp_pct(m) >= 0.30:
                log('FINISH foe %s foe_hp %.0f%% attack' % (tid, _foe_hp*100))
                _r = act({'action': 'attack', 'target': tid})
                if _r and (_r.get('killed') or _r.get('drops')):
                    return 'killed'
                log('FINISH NOT KILLED foe %s reattack/retreat' % tid)
                return 'retreated'
            if hp_pct(m) < 0.45:
                log('LOWHP NO REBOOK hp %.0f%% eat/home' % (hp_pct(m)*100))
                if bag_food(m) > 0:
                    eat_until(m, 0.85, 300, recover=True)
                else:
                    act({'action': 'home'})
                return 'retreated'
            _near = [c for c in scan_elites() if cheb(pos(m), foe_pos(c)) <= 60 and c.get('id') != tid]
            if _near:
                _pick = pick_target(m, _near)
                if _pick is not None:
                    log('LOST REBOOK foe %s dist %d' % (_pick.get('id'), cheb(pos(m), foe_pos(_pick))))
                    engage(m, _pick)
                    return 'rebooked'
            # Lost target =
            # home on the
            # next beat ONLY
            # on contact (HQ
            # defect order
            # 2026-12-08,
            # root 3): the
            # second trip
            # paid a coin
            # home after a
            # "lost" engage
            # that never
            # landed a
            # strike -- a
            # no-contact
            # loss is not a
            # lost engage.
            # Contact =
            # strikes fired
            # or a hunts
            # change; without
            # it the cycle
            # re-scans on
            # the spot and
            # hunts on, and
            # a paid home
            # remains for
            # the standing
            # reasons only
            # (food out, AP
            # out).
            if rounds > 0 \
                    or (m.get(
                        'hunts')
                        or 0) != hunts0:
                STATE[
                    'return_now'] \
                    = True
                save_state()
            else:
                log('NO-CONTACT '
                    'LOST: no '
                    'strike was '
                    'fired at '
                    '%s -- not '
                    'a lost '
                    'engage, no '
                    'return '
                    'booked; '
                    're-scan on '
                    'the spot '
                    '(HQ defect '
                    'order '
                    '2026-12-08)'
                    % tid)
                # NC ban (the
                # owner's tactics
                # rewrite,
                # 2026-12-09;
                # re-ruled HQ
                # urgent dispatch
                # 2026-12-10):
                # ONE no-contact
                # loses the id
                # for TWO HOURS
                # -- and not at
                # all while the
                # foe still
                # stands in the
                # scan face
                # (no-contact is
                # a routing
                # failure, not a
                # vanished foe).
                # Damaged foe
                # (HQ dispatch
                # 2026-12-11,
                # .e82): 857862
                # beaten to
                # 403/2033 was
                # still ghost-
                # banned. A foe
                # below full hp
                # HAS had
                # contact -- no
                # NC ban, no
                # ghost mark.
                _damaged = (
                    (t.get('hp') or 0)
                    < (t.get(
                        'max_hp')
                       or t.get('hp')
                       or 0))
                if _damaged:
                    log('CONTACT '
                        'PROVEN: '
                        'target %s '
                        'hp %s/%s '
                        '-- no NC/'
                        'ghost ban '
                        '(HQ '
                        'dispatch '
                        '2026-12-11)'
                        % (tid,
                           t.get('hp'),
                           t.get(
                               'max_hp')))
                if not _damaged \
                        and _nc_ban(
                            tid, t):
                    log('NC BAN: '
                        'target %s '
                        'lost with '
                        'no contact '
                        '-- banned '
                        'for 2 '
                        'hours, '
                        'never '
                        'priced '
                        'twice while '
                        'the ban '
                        'stands (the '
                        "owner's "
                        'tactics '
                        'rewrite, '
                        '2026-12-09; '
                        'HQ urgent '
                        'dispatch '
                        '2026-12-10)'
                        % tid)
                # Ghost book
                # (HQ defect
                # order
                # 2026-12-08):
                # the second
                # no-contact
                # loss of the
                # same id in
                # one trip
                # bans it for
                # the rest of
                # the trip.
                _gm = dict(
                    STATE.get(
                        'ghost_marks')
                    or {})
                if not _damaged:
                    _gm[str(tid)] = \
                        _gm.get(
                            str(tid),
                            0) + 1
                STATE[
                    'ghost_marks'] \
                    = _gm
                if _gm.get(
                        str(tid), 0) \
                        >= 2:
                    _gb = list(
                        STATE.get(
                            'ghost_ban')
                        or [])
                    if tid not in _gb:
                        _gb.append(
                            tid)
                    STATE[
                        'ghost_ban'] \
                        = _gb
                    log('GHOST '
                        'BAN: '
                        'target '
                        '%s lost '
                        'with no '
                        'contact '
                        'x%d this '
                        'trip -- '
                        'never '
                        'locked '
                        'again '
                        'this trip '
                        '(HQ '
                        'defect '
                        'order '
                        '2026-12-08)'
                        % (tid,
                           _gm[str(
                               tid)]))
                save_state()
                # Reserve home
                # (HQ defect
                # order
                # 2026-12-08):
                # after a
                # no-contact
                # loss, a tank
                # under the
                # walk home +
                # buffer goes
                # home NOW,
                # while he
                # still can
                # walk -- no
                # new target
                # is locked.
                _hp_home = cheb(
                    pos(m), CAMP)
                _buf = CFG.get(
                    'ap_home_buffer',
                    30)
                if (m.get('ap')
                        or 0) \
                        < _hp_home \
                        + _buf:
                    STATE[
                        'return_now'] \
                        = True
                    save_state()
                    log('RESERVE '
                        'HOME: '
                        'after a '
                        'no-contact '
                        'loss ap '
                        '%s < '
                        'walk-home '
                        '%s + '
                        'buffer '
                        '%s -- '
                        'going '
                        'home '
                        'while he '
                        'still can '
                        '(HQ '
                        'defect '
                        'order '
                        '2026-12-08)'
                        % (m.get(
                            'ap'),
                           _hp_home,
                           _buf))
            return 'aborted'
        fp = foe_hp_pct(foe)
        # Vampiric heal
        # book (HQ dispatch
        # 2026-12-09, .e27
        # item 1): a foe hp
        # RISE across a
        # head whose
        # previous act was
        # our strike is a
        # measured heal
        # sample (a lower
        # bound -- our own
        # damage is inside
        # the delta); the
        # max sample per
        # target feeds the
        # booking tax.
        if 'vampiric' in af \
                and _last_act[0] \
                == 'strike' \
                and _foe_prev[0] \
                is not None \
                and (foe.get(
                    'hp') or 0) \
                > _foe_prev[0]:
            _vh = dict(
                STATE.get(
                    'vamp_heal')
                or {})
            _d = (foe.get(
                'hp') or 0) \
                - _foe_prev[0]
            if _d > (_vh.get(
                    str(tid))
                    or 0):
                _vh[str(tid)] \
                    = _d
                STATE[
                    'vamp_heal'] \
                    = _vh
                save_state()
        _foe_prev[0] = foe.get(
            'hp')
        _last_act[0] = ''
        if hp < 0.40 and fp \
                is not None \
                and fp > 0.25:
            # Step out >= 10,
            # eat back to >=
            # gate, return
            # within 5 min of
            # the RETREAT or it
            # heals full and
            # the target is
            # abandoned.
            _rt0 = time.time()
            m = step_out(m, tp, 12)
            m, ok = eat_until(
                m, gate, 300,
                recover=True)
            if not ok or \
                    time.time() - _rt0 \
                    > 300:
                STATE.setdefault(
                    'ban_until',
                    {})[str(tid)] = \
                    time.time() + 1800
                save_state()
                log('RETREAT '
                    'abandon: '
                    'return window '
                    'missed, target '
                    'banned 30 min')
                return 'retreated'
            m = walk_to(m, tp,
                        arrive=1)
            continue
        # Affix protocols
        # (spec 3), judged on
        # completed rounds.
        if 'enrage' in af \
                and rounds == 1 \
                and fp is not None \
                and fp > 0.50:
            m = step_out(m, tp, 12)
            m, _ok = eat_until(
                m, 0.90, 300)
            m = walk_to(m, tp,
                        arrive=1)
            continue
        if 'vampiric' in af \
                and hp < 0.45 \
                and fp is not None \
                and fp > 0.50:
            # Tactical step-off
            # (HQ dispatch
            # 2026-12-09, .e27
            # item 2; the
            # 834010 trial):
            # against a
            # vampiric foe the
            # grind is won by
            # OUR heal ticks,
            # not by standing
            # in -- it heals
            # only while
            # engaged, our
            # food keeps
            # ticking while
            # disengaged.
            # Step out, eat
            # the bag's best
            # heal (recovery
            # order) back to
            # >= 75% or until
            # the ticks run
            # out, walk back
            # and resume. Cap
            # 2 step-offs per
            # target (CFG
            # vamp_stepoff_max):
            # a third trigger
            # with the foe
            # still over half
            # is a STOP-LOSS
            # -- the booking
            # is dropped, back
            # to the post.
            # This is a
            # DELIBERATE
            # tactical
            # disengagement,
            # not a plunge:
            # the fight stamp
            # is refreshed on
            # both sides of
            # the heal, so
            # the .e25 peak
            # preempt keeps
            # reading the
            # window as our
            # own fight and
            # never books a
            # crisis for it.
            _smax = int(CFG.get(
                'vamp_stepoff_max',
                2) or 2)
            if _soff[0] \
                    >= _smax:
                log('TACTICAL '
                    'STEP-OFF '
                    'STOP-LOSS: '
                    'target %s '
                    'is still '
                    'over half '
                    '(%.0f%%) '
                    'after %d '
                    'step-offs '
                    'and his hp '
                    'is at '
                    '%.0f%% -- '
                    'the booking '
                    'is dropped '
                    'as a '
                    'stop-loss, '
                    'back to '
                    'the post '
                    '(HQ '
                    'dispatch '
                    '2026-12-09)'
                    % (tid,
                       fp * 100,
                       _soff[0],
                       hp * 100))
                return 'retreated'
            _soff[0] += 1
            STATE['fight_at'] \
                = time.time()
            save_state()
            log('TACTICAL '
                'STEP-OFF: '
                'vampiric '
                'target %s '
                'still over '
                'half (%.0f%%) '
                'and his hp '
                'at %.0f%% '
                '-- stepping '
                'out to eat '
                'the best '
                'heal and '
                'resume '
                '(step-off '
                '%d/%d; '
                'deliberate '
                'tactical '
                'disengagement, '
                'not a peak-'
                'preempt '
                'plunge) (HQ '
                'dispatch '
                '2026-12-09)'
                % (tid,
                   fp * 100,
                   hp * 100,
                   _soff[0],
                   _smax))
            m = step_out(
                m, tp, 12)
            m, _ok = eat_until(
                m, 0.75, 300,
                recover=True)
            if not _ok:
                log('TACTICAL '
                    'STEP-OFF: '
                    'the heal '
                    'did not '
                    'stand him '
                    'up -- '
                    'standing '
                    'down from '
                    'target %s '
                    'here (HQ '
                    'dispatch '
                    '2026-12-09)'
                    % tid)
                return 'retreated'
            STATE['fight_at'] \
                = time.time()
            save_state()
            m = walk_to(
                m, tp,
                arrive=1)
            continue
        if 'vampiric' in af \
                and rounds >= 2 \
                and fp is not None \
                and fp > 0.50 \
                and _soff[0] >= int(
                    CFG.get(
                        'vamp_stepoff_max',
                        2) or 2):
            # Stop-loss (HQ
            # dispatch
            # 2026-12-09, .e27
            # item 2): the
            # step-offs are
            # spent and the
            # foe is still
            # over half -- any
            # grind verdict
            # from here is the
            # tactical
            # stop-loss, named
            # here before the
            # grind abort can
            # take the head.
            # (A foe at or
            # under half is
            # losing and keeps
            # the standing
            # abort's name.)
            log('TACTICAL '
                'STEP-OFF '
                'STOP-LOSS: '
                'target %s '
                'is still '
                'over half '
                '(%.0f%%) '
                'after %d '
                'step-offs '
                'and his hp '
                'is at '
                '%.0f%% -- '
                'the booking '
                'is dropped '
                'as a '
                'stop-loss, '
                'back to '
                'the post '
                '(HQ '
                'dispatch '
                '2026-12-09)'
                % (tid,
                   fp * 100,
                   _soff[0],
                   hp * 100))
            return 'retreated'
        if 'vampiric' in af \
                and rounds >= 2 \
                and fp is not None \
                and fp > 0.40 \
                and not (
                    hp >= 0.45
                    and _soff[0] < int(
                        CFG.get(
                            'vamp_stepoff_max',
                            2) or 2)):
            # The grind abort
            # yields while the
            # tactical step-off
            # line is still
            # live (HQ dispatch
            # 2026-12-09, .e27
            # item 2): he
            # stands at or over
            # the step-off
            # line and
            # step-offs remain
            # -- the fight is
            # under control
            # and grinds on
            # toward the next
            # step-off, it is
            # not abandoned at
            # round two. The
            # abort judges only
            # once the tactic
            # is spent.
            STATE.setdefault(
                'ban_until',
                {})[str(tid)] = \
                time.time() + 1800
            save_state()
            log('vampiric grind '
                'abort: two '
                'rounds, its hp '
                'not under 40% -- '
                'withdrawn')
            return 'retreated'
        # Split: the body only.
        # Clones are never
        # re-targeted; the act
        # names the locked id,
        # which IS the body.
        act({'action': 'attack',
             'target': tid,
             'rounds': 1,
             'stop_below': 25},
            'strike %s' % tid)
        rounds += 1
        _last_act[0] = 'strike'
        time.sleep(16)


# ---------- home / rhythm ------

def deposit_loot(m):
    # Loot rides the home trip
    # (spec 7): called only
    # when already home.
    items = loot_items(m)
    if items:
        act({'action': 'deposit',
             'items': items},
            'home-trip loot '
            'deposit')
    return me()


# ---------- the mend face
# (HQ supplement order
# 2026-12-09): the driver
# carried NO mend face at
# all -- this morning his
# leg guards stood at
# durability 4/140 and his
# weapon at 14/157, and
# only HQ's hand (driver
# stopped, dust mend inside
# 2 tiles of the workshop,
# 8 dust + 8 ore a piece)
# kept them off broken.
MEND_POINTS = ((275, 245),
               (260, 254))
# The tribe workshop
# (275, 245) and the camp
# smith (260, 254): goods
# and dust repairs fire
# only within 2 tiles of
# one of them (the doc's
# gear row; the coin road
# fires anywhere).


def _worn_needs(m):
    """Worn pieces at the
    mend line (HQ
    supplement order
    2026-12-09): any piece
    at durability <= 5
    points, or <= 10% of
    its max where the max
    reads. Worst first."""
    out = []
    for _slot, _g in (
            m.get('worn')
            or {}).items():
        if not isinstance(
                _g, dict) \
                or _g.get('id') \
                is None:
            continue
        _dur = _g.get(
            'durability')
        if _dur is None:
            continue
        _max = _g.get(
            'max_durability') \
            or _g.get('max') \
            or 0
        if _dur <= 5 or (
                _max and _dur
                <= 0.10 * _max):
            out.append(
                (_dur, _slot, _g))
    out.sort()
    return out


def _parse_missing(err):
    s = str(err or '')
    if 'missing' not in s:
        return None
    tail = s.split(
        'missing', 1)[1]
    out = {}
    toks = tail.replace(
        ',', ' ').split()
    for i in range(
            len(toks) - 1):
        if not toks[i].isdigit():
            continue
        g = toks[i + 1].strip(
            '.;:')
        if not g \
                or not g[0].isalpha() \
                or not all(
                    c.isalnum()
                    or c == '_'
                    for c in g):
            continue
        if g in ('and', 'or',
                 'more', 'of',
                 'the'):
            continue
        out[g] = out.get(
            g, 0) + int(toks[i])
    return out or None


def _coin_quote(text):
    s = str(text or '')
    i = s.find('costs ')
    if i < 0:
        return None
    tail = s[i + 6:].split()
    for tok in tail:
        if tok.isdigit():
            return int(tok)
        break
    return None


def _market_floors(goods):
    """Live market floors
    (min price_each per
    good, a few pages) --
    the pricing face of
    the three-road
    comparison. A good
    with no readable
    floor leaves its road
    unpriced, never
    guessed."""
    out = {}
    _cur = None
    for _page in range(3):
        _path = '/world/market' \
            + (('?cursor=%s'
                % _cur)
               if _cur else '')
        _r = call('GET', _path) \
            or {}
        _rows = _r.get(
            'listings') \
            or _r.get('data') \
            or []
        for _l in _rows:
            if not isinstance(
                    _l, dict):
                continue
            _g = _l.get('goods')
            _pe = _l.get(
                'price_each')
            if _g in goods \
                    and isinstance(
                        _pe,
                        (int, float)) \
                    and (_g not in out
                         or _pe
                         < out[_g]):
                out[_g] = _pe
        _cur = _r.get(
            'next_cursor') \
            or _r.get('cursor')
        if not _cur:
            break
    return out


def _quote_cost(quote, floors):
    if not quote:
        return None
    _tot = 0.0
    for _g, _n in quote.items():
        _f = floors.get(_g)
        if _f is None:
            return None
        _tot += _f * _n
    return _tot


def _mend_verified(iid, dur0):
    _m2 = me2()
    if not _m2:
        return None
    for _g2 in (
            _m2.get('worn')
            or {}).values():
        if isinstance(_g2, dict) \
                and _g2.get('id') \
                == iid \
                and (_g2.get(
                    'durability')
                     or 0) > dur0:
            return _m2
    return None


def _mend_draw(m, quote):
    """Draw a quote's
    shortfall (quote minus
    bag) from the store
    face. Returns the
    still-missing dict --
    a refused draw is
    data, and the caller
    books the need."""
    _bag = m.get('bag') or {}
    _need = {}
    for _g, _n in quote.items():
        _short = _n - (
            _bag.get(_g) or 0)
        if _short > 0:
            _need[_g] = _short
    if not _need:
        return {}
    _j = act({'action':
              'withdraw',
              'items': _need},
             note='mend draw')
    _m2 = me2()
    if _m2:
        m = _m2
    _bag = m.get('bag') or {}
    return {g: n - (_bag.get(g)
                    or 0)
            for g, n in
            quote.items()
            if n - (_bag.get(g)
                    or 0) > 0}


def _mend_piece(m, g):
    """One piece, three
    roads priced (the
    boss's 2026-12-04
    rule, ported to this
    driver by the HQ
    supplement order
    2026-12-09): probe
    the materials and
    dust roads (a probe
    his bag already
    covers EXECUTES --
    the mend is done),
    price both quotes at
    the live floors,
    price the coin road
    from its booked
    quote (Lv20: all
    three roads compete;
    the 5-coin float
    guards the coin
    road), execute the
    cheapest AVAILABLE
    road, verify on a
    fresh read. He
    stands at a mend
    point -- the caller
    walked him there."""
    iid = g.get('id')
    dur0 = g.get(
        'durability') or 0
    _dead = []
    _quotes = {}
    for _road in ('materials',
                  'dust'):
        _j = act({'action':
                  'repair',
                  'item': iid,
                  'with': _road},
                 note='mend probe '
                      + _road)
        if _j and not _j.get(
                'error'):
            if _mend_verified(
                    iid, dur0):
                log('MENDED '
                    'item %s '
                    'with %s '
                    '(the probe '
                    'executed -- '
                    'his bag '
                    'covered '
                    'it) (HQ '
                    'supplement '
                    'order '
                    '2026-12-09)'
                    % (iid, _road))
                return True
        _err = str((_j or {})
                   .get('error')
                   or '')
        if 'needs no repair' \
                in _err:
            log('MEND item '
                '%s: the '
                'probe says '
                'needs no '
                'repair -- '
                'the gate '
                'read was '
                'wrong, '
                'nothing to '
                'mend'
                % iid)
            return True
        _q = _parse_missing(
            _err)
        if _q:
            _quotes[_road] = _q
        else:
            _dead.append(
                '%s: refusal '
                'without a '
                'usable quote: '
                '%s' % (_road,
                        _err[:60]))
    _goods = set()
    for _q in _quotes.values():
        _goods.update(_q)
    _floors = _market_floors(
        _goods) if _goods else {}
    _cands = []
    for _road, _q in \
            _quotes.items():
        _cost = _quote_cost(
            _q, _floors)
        if _cost is not None:
            _cands.append(
                (_cost, _road, _q))
    _cq = (STATE.get(
        'coin_quotes')
        or {}).get(str(iid))
    _coin_price = None
    if _cq and _cq.get(
            'dur') == dur0:
        _coin_price = _cq.get(
            'q')
    if _coin_price is not None \
            and (m.get('coins')
                 or 0) \
            - _coin_price >= 5:
        _cands.append(
            (float(_coin_price),
             'coins', None))
    _cands.sort(key=lambda c:
                c[0])
    log('MEND PRICE item '
        '%s (dur %s): %s -- '
        'cheapest '
        'available wins '
        '(HQ supplement '
        'order 2026-12-09)'
        % (iid, dur0,
           ', '.join(
               '%s %.2f'
               % (c[1], c[0])
               for c in _cands)
           or 'no priced road'))
    for _cost, _road, _q \
            in _cands:
        if _road == 'coins':
            _j = act({'action':
                      'repair',
                      'item': iid},
                     note='mend coins')
            if _j and not _j.get(
                    'error') \
                    and _mend_verified(
                        iid, dur0):
                log('MENDED '
                    'item %s '
                    'with COINS '
                    '(priced '
                    '%.2f)'
                    % (iid, _cost))
                return True
            _nq = _coin_quote(
                str((_j or {})
                    .get('error')
                    or ''))
            if _nq is not None:
                _book = dict(
                    STATE.get(
                        'coin_quotes')
                    or {})
                _book[str(iid)] = {
                    'dur': dur0,
                    'q': _nq}
                STATE[
                    'coin_quotes'] \
                    = _book
                save_state()
            _dead.append(
                'coins: %s'
                % str((_j or {})
                      .get('error')
                      )[:60])
            continue
        _missing = _mend_draw(
            m, _q)
        if _missing:
            for _g, _n in \
                    _missing.items():
                if _g == 'ore':
                    log('MEND '
                        'NEED: '
                        'item %s '
                        'wants '
                        '%d more '
                        'ore -- '
                        'the '
                        'store '
                        'face is '
                        'thin; '
                        'the real '
                        'pile '
                        'rides '
                        'in 389 '
                        "'s bag "
                        '(farmer '
                        'collection '
                        'pile, '
                        'read '
                        '3926 '
                        'this '
                        'morning) '
                        '-- an '
                        'in-person '
                        'give at '
                        'the '
                        'workshop '
                        'covers '
                        'it (HQ '
                        'supplement '
                        'order '
                        '2026-12-09)'
                        % (iid, _n))
                else:
                    log('MEND '
                        'NEED: '
                        'item %s '
                        'wants '
                        '%d more '
                        '%s from '
                        'the store '
                        'face (HQ '
                        'supplement '
                        'order '
                        '2026-12-09)'
                        % (iid, _n,
                           _g))
            _dead.append(
                '%s: draw '
                'short %s'
                % (_road,
                   _missing))
            continue
        _m2 = me2()
        if _m2:
            m = _m2
        _j = act({'action':
                  'repair',
                  'item': iid,
                  'with': _road},
                 note='mend '
                      + _road)
        if _j and not _j.get(
                'error') \
                and _mend_verified(
                    iid, dur0):
            log('MENDED item '
                '%s with %s '
                '(priced %.2f, '
                'quote %s)'
                % (iid, _road,
                   _cost, _q))
            return True
        _dead.append(
            '%s: retry refused '
            '%s' % (_road,
                    str((_j or {})
                        .get('error')
                        )[:60]))
    # Unpriced coin
    # fallback: no booked
    # quote and no goods
    # road ran -- the coin
    # fire either mends or
    # books its quote for
    # the next comparison
    # (the float guards:
    # level 20 reads live,
    # and he must hold
    # more than the 5-coin
    # float to fire blind).
    # Fallback float
    # gate (HQ rider on
    # the .e15 review,
    # 2026-12-09): the
    # blind fire is
    # priced BEFORE it
    # fires -- with a
    # booked quote for
    # this piece (any
    # durability) the
    # estimate is that
    # quote; with no
    # history the fire
    # needs the float
    # plus a blind
    # margin (CFG
    # mend_fallback_
    # margin, default
    # 30). Either way
    # the post-fire
    # balance must stay
    # >= 5.
    _fb_ok = False
    if _coin_price is None \
            and (m.get('level')
                 or 0) >= 20:
        _coins = m.get(
            'coins') or 0
        _bk = (STATE.get(
            'coin_quotes')
            or {}).get(
                str(iid)) or {}
        _est = _bk.get('q')
        if _est is not None:
            _fb_ok = _coins \
                - _est >= 5
            _fb_why = (
                'booked quote '
                '%s' % _est)
        else:
            _margin = CFG.get(
                'mend_fallback_margin',
                30)
            _fb_ok = _coins >= \
                5 + _margin
            _fb_why = (
                'no quote '
                'history, '
                'blind margin '
                '%s' % _margin)
        if not _fb_ok:
            log('MEND COIN '
                'FALLBACK '
                'HELD: item '
                '%s -- coins '
                '%s cannot '
                'keep the '
                '5-coin '
                'float after '
                'the fire '
                '(%s) (HQ '
                'rider, '
                '2026-12-09)'
                % (iid, _coins,
                   _fb_why))
            _dead.append(
                'coins '
                'fallback: '
                'float gate '
                '(%s)' % _fb_why)
    if _fb_ok:
        _j = act({'action':
                  'repair',
                  'item': iid},
                 note='mend coins '
                      'fallback')
        if _j and not _j.get(
                'error') \
                and _mend_verified(
                    iid, dur0):
            log('MENDED item '
                '%s with COINS '
                '(unpriced '
                'fallback)'
                % iid)
            return True
        _nq = _coin_quote(
            str((_j or {}).get(
                'error') or ''))
        if _nq is not None:
            _book = dict(
                STATE.get(
                    'coin_quotes')
                or {})
            _book[str(iid)] = {
                'dur': dur0, 'q': _nq}
            STATE['coin_quotes'] \
                = _book
            save_state()
        _dead.append(
            'coins fallback: %s'
            % str((_j or {}).get(
                'error'))[:60])
    log('MEND item %s: all '
        'roads dead -- %s'
        % (iid, '; '.join(
            _dead)))
    return False


def _mend_step(m):
    """The mend leg (HQ
    supplement order
    2026-12-09): every
    cycle the worn face
    is checked; a piece
    at the line fires
    the leg -- he walks
    to the nearer mend
    point (the workshop
    first on a tie: 389
    and his ore pile
    stand in the land),
    and AT the point
    (within 2 tiles) the
    pieces mend one
    beat, worst first,
    at most 3 a beat.
    Returns the fresh
    read when the leg
    owns the beat, else
    None."""
    _needs = _worn_needs(m)
    if not _needs:
        return None
    _p = pos(m)
    _near = min(
        MEND_POINTS,
        key=lambda _pt: cheb(
            _p, _pt))
    if cheb(_p, _near) > 2:
        log('MEND LEG: '
            'worn at the '
            'line -- %s -- '
            'heading to '
            'the mend '
            'point %s (HQ '
            'supplement '
            'order '
            '2026-12-09)'
            % (', '.join(
                'item %s dur '
                '%s' % (_g.get(
                    'id'), _d)
                for _d, _s, _g
                in _needs),
               _near))
        if at_home(m) \
                or cheb(_p,
                        _near) <= 45:
            return walk_to(
                m, _near,
                arrive=2)
        go_home(m)
        return me() or m
    _done = 0
    for _d, _s, _g in _needs:
        if _done >= 3:
            break
        if _mend_piece(m, _g):
            _done += 1
        _m2 = me2()
        if _m2:
            m = _m2
    if _worn_needs(m) \
            and time.time() - (
                STATE.get(
                    'mend_alert_at')
                or 0) > 1800:
        STATE[
            'mend_alert_at'] \
            = time.time()
        save_state()
        alert('MEND '
              'BLOCKER: '
              '2063 worn '
              'still at '
              'the line '
              'after the '
              'mend beat '
              'at %s -- %s '
              '(HQ '
              'supplement '
              'order '
              '2026-12-09)'
              % (_near,
                 ', '.join(
                     'item %s dur '
                     '%s' % (
                         _g.get(
                             'id'),
                         _d)
                     for _d, _s, _g
                     in _worn_needs(
                         m))))
    return m


def _return_hop(m):
    """Free return hop
    (HQ urgent dispatch
    2026-12-09, spec 3):
    before any walk
    price or paid home
    is judged, a hero
    standing on a travel
    origin (camp or any
    waypoint tile in his
    read) first rides
    the FREE travel to
    the open + free
    landing nearest
    home -- when it
    stands at least 10
    tiles closer to
    camp than he does --
    and only the
    remainder is walked
    or, at the very
    last, paid for.
    Returns the
    post-travel read, or
    None when no hop
    serves."""
    _p = pos(m)
    _price = cheb(_p, CAMP)
    _origins = [CAMP] + [
        (w['x'], w['y'])
        for w in (m.get(
            'waypoints') or [])
        if w.get('x')
        is not None]
    if not any(cheb(_p, _o)
               <= 2
               for _o in _origins):
        return None
    _wps = [w for w in
            (m.get('waypoints')
             or [])
            if w.get('open')
            and w.get('free')
            and w.get('x')
            is not None]
    _best = None
    for _w in _wps:
        _wp = (_w['x'],
               _w['y'])
        _d = cheb(_wp, CAMP)
        if _d < _price - 10 \
                and (_best is None
                     or _d < cheb(
                         (_best['x'],
                          _best['y']),
                         CAMP)):
            _best = _w
    if _best is None:
        return None
    # Net pricing (HQ
    # urgent supplement
    # 2026-12-10, .e36 hole
    # 2): the hop is judged
    # NET -- the travel
    # act itself eats AP
    # (8, the file's own
    # hop caliber; 0
    # standing at the camp
    # origin). At AP ~13
    # the hop fired, ate
    # 8, and landed him at
    # 5 against a walk
    # price of 39 the
    # decision never could
    # cover -- the same
    # beat flipped to a
    # paid home from a
    # worse spot. When the
    # net (AP - fee) cannot
    # cover the walk from
    # the landing, the hop
    # does not fire:
    # go_home judges the
    # best return from
    # where he stands.
    _fee = 0 if cheb(
        _p, CAMP) <= 3 else 8
    _land_walk = cheb(
        (_best['x'],
         _best['y']), CAMP)
    if (m.get('ap') or 0) \
            - _fee < _land_walk:
        log('RETURN HOP '
            'HELD: ap %s '
            'minus the hop '
            'fee %d leaves '
            '%s, under the '
            'walk price %d '
            'from the '
            'landing %s -- '
            'the hop does '
            'not fire; the '
            'best return '
            'is judged '
            'from here (HQ '
            'urgent '
            'supplement '
            '2026-12-10)'
            % (m.get('ap'),
               _fee,
               (m.get('ap')
                or 0) - _fee,
               _land_walk,
               (_best['x'],
                _best['y'])))
        return None
    log('RETURN HOP: '
        'free travel to '
        '%s, the landing '
        'nearest home, '
        'first -- only '
        'the remaining %d '
        'tiles are walked '
        '(HQ urgent '
        'dispatch '
        '2026-12-09)'
        % ((_best['x'],
            _best['y']),
           cheb((_best['x'],
                 _best['y']),
                CAMP)))
    return _do_travel(
        m, _best)


def _return_threat(m):
    """Return-path threat
    scan (HQ dispatch
    2026-12-10, .e42):
    wolf 849756 camped
    the camp return road
    and killed him twice
    at the same spot
    (#74/#75) while the
    return walked
    straight through.
    Before the walk
    home, the path band
    (pos -> CAMP, CFG
    return_threat_band
    tiles wide) is
    scanned: a guarding
    3-affix elite -- the
    standing never-fight
    caliber -- or a
    ban_ids foe on the
    road is a threat the
    walk must not cross.
    Returns the threat
    foe or None."""
    _p = pos(m)
    _band_r = int(CFG.get(
        'return_threat_band',
        6) or 6)
    _dx = CAMP[0] - _p[0]
    _dy = CAMP[1] - _p[1]
    _n = max(1, max(
        abs(_dx), abs(_dy)) // 4)
    for _c in scan_elites():
        _fp = foe_pos(_c)
        if len(affixes_of(_c)) \
                < 3 and _c.get(
                    'id') not in (
                    CFG.get(
                        'ban_ids')
                    or []):
            continue
        _d = min(
            cheb(_fp,
                 (_p[0]
                  + _dx * _i // _n,
                  _p[1]
                  + _dy * _i // _n))
            for _i in range(
                _n + 1))
        if _d <= _band_r:
            return _c
    return None


def go_home(m):
    # Scan159 full hp no paid return
    if hp_pct(m) >= 0.90 and not STATE.get('crisis_return'):
        _foes = scan_elites()
        _pick = pick_target(m, _foes) if _foes else None
        log('LANDING SCAN foes %d pick %s no paid return' % (len(_foes or []), (_pick or {}).get('id')))
        if _pick is not None:
            engage(m, _pick)
            return m
        _anch = _staging_anchor()
        if cheb(pos(m), _anch) > 45:
            log('DRY MIGRATE AP150 to anchor %s' % (_anch,))
            return m
            return
            if cheb(pos(m), CAMP) > 2:
                act({'action': 'home'})
                m = me()
            _wps=[w for w in (m.get('waypoints') or []) if w.get('open') and w.get('x') is not None]
            if _wps:
                _w=min(_wps, key=lambda w: cheb((w['x'],w['y']), _anch))
                STATE['far_target']={'tid':0,'wp':[_w['x'],_w['y']],'at':time.time()}
                save_state()
                _do_travel(m,_w)
        return m
    # Regen latch (HQ
    # dispatch
    # 2026-12-11, .e83)
    if time.time() < (
            STATE.get(
                'post_regen_until')
            or 0) \
            and hp_pct(m) >= float(
                CFG.get(
                    'home_pay_hp',
                    0.25) or 0.25):
        log('POST REGEN '
            'LATCH: go_home '
            'held, regenerating '
            'at the post (HQ '
            'dispatch '
            '2026-12-11)')
        return m
    # Return mode (HQ
    # defect order
    # 2026-12-08): WALK
    # whenever the tank
    # covers the walk
    # price -- the paid
    # home is reserved
    # for the two cases
    # that truly need
    # it: the walk price
    # exceeds his AP, or
    # a blood crisis
    # (CFG home_pay_hp,
    # default 25%).
    # The mode used is
    # logged either way.
    # A walk that fails
    # to land home falls
    # through to the
    # paid road, logged.
    # Free return hop
    # first (HQ urgent
    # dispatch
    # 2026-12-09, spec
    # 3): ride the free
    # travel to the
    # landing nearest
    # home before any
    # walk price or
    # paid home is
    # judged below.
    _m2 = _return_hop(m)
    if _m2 is not None:
        m = _m2
    _price = cheb(pos(m),
                  CAMP)
    _ap = m.get('ap') or 0
    _crisis = hp_pct(m) \
        < CFG.get(
            'home_pay_hp',
            0.35)
    if _crisis:
        STATE[
            'crisis_paid_until'] \
            = time.time() + 1800
        save_state()
    if _ap < _price \
            and not _crisis:
        # Landing regen
        # wait (HQ dispatch
        # 2026-12-10, .e40
        # item 2; RETURN
        # BLEED #16): dry
        # at a safe landing
        # with the walk
        # home uncovered,
        # he WAITS here for
        # the tank instead
        # of paying -- the
        # sweep stand books
        # on this spot, so
        # the stand face
        # keeps scanning
        # every beat and
        # books the moment
        # a pick prices.
        # Only a blood
        # crisis (above) or
        # no safe landing
        # under his feet
        # still pays.
        _safe_land = None
        for _w in (m.get(
                'waypoints')
                or []):
            if _w.get('open') \
                    and _w.get(
                        'free') \
                    and _w.get(
                        'x') \
                    is not None \
                    and cheb(
                        pos(m),
                        (_w['x'],
                         _w['y'])) \
                    <= 2 \
                    and _post_safe(
                        _w):
                _safe_land = _w
                break
        # Low-AP hold at
        # the cluster post
        # (HQ dispatch
        # 2026-12-11, .e47):
        # hand-delivered to
        # the north post
        # (240,140) at AP
        # 29, the driver
        # paid-homed him
        # straight back --
        # the post is not
        # a landing, so
        # the safe-landing
        # wait never
        # engaged and the
        # north staging
        # was zeroed. Near
        # the staging
        # anchor (the elite
        # cluster's post)
        # with no blood
        # crisis, low AP
        # holds IN PLACE:
        # regen and eat
        # here, scan every
        # beat, book when
        # a pick prices.
        # Paid home is for
        # true crises only
        # (blood line
        # above, mend
        # dead-ends).
        _near_post = cheb(
            pos(m),
            _staging_anchor()) \
            <= int(CFG.get(
                'lowap_hold_r',
                45) or 45)
        if _safe_land \
                is not None \
                or _near_post:
            # WAIT near-field
            # booking (HQ
            # dispatch
            # 2026-12-11,
            # .e54): ap 68 at
            # the cluster
            # post, an
            # in-band elite
            # 22 tiles out,
            # free home uses
            # remaining --
            # the WAIT face
            # priced the walk
            # home 124 and
            # idled. Before
            # waiting: a
            # near-field pick
            # that prices
            # (the ledger
            # already counts
            # the free-home
            # tail, .e51)
            # books and
            # fights; with a
            # free home the
            # return leg is
            # the small tail,
            # never the walk
            # price -- book
            # the home road
            # instead of
            # waiting on it.
            _wp = pick_target(
                m, scan_elites())
            if _wp is not None \
                    and _booking_afford(
                        m, _wp,
                        pos(m)):
                log('SWEEP '
                    'STAND WAIT '
                    'BOOK: elite '
                    '%s priced '
                    'in the '
                    'near field '
                    'of %s -- '
                    'booking '
                    'before any '
                    'wait (HQ '
                    'dispatch '
                    '2026-12-11)'
                    % (_wp.get(
                        'id'),
                       pos(m)))
                engage(m, _wp)
                return m
            if _free_home(m):
                STATE[
                    'return_now'] \
                    = True
                save_state()
                log('SWEEP '
                    'STAND WAIT '
                    'FREE HOME: '
                    'free home '
                    'uses remain '
                    '-- the '
                    'return leg '
                    'prices the '
                    'small tail, '
                    'not the '
                    'walk home '
                    '%d; booking '
                    'the home '
                    'road, no '
                    'wait (HQ '
                    'dispatch '
                    '2026-12-11)'
                    % (_price,))
                return m
            # WAIT paid-home
            # price (HQ
            # dispatch
            # 2026-12-11,
            # .e74): the WAIT
            # face reserved
            # the walk home
            # while a paid
            # home within
            # float prices
            # AP 0 (.e68) --
            # book the home
            # road, no wait.
            # (Dry verdict
            # recheck rides
            # .e71.)
            if _return_price(
                    m, {'x': pos(m)[0],
                        'y': pos(m)[1]}) \
                    == 0:
                STATE[
                    'return_now'] \
                    = True
                save_state()
                log('SWEEP '
                    'STAND WAIT '
                    'PAID HOME: '
                    'paid home '
                    'within float '
                    'prices AP 0 '
                    '-- booking '
                    'the home '
                    'road, no '
                    'walk-home '
                    'reserve, no '
                    'wait (HQ '
                    'dispatch '
                    '2026-12-11)')
                return m
            _stand = STATE.get(
                'sweep_stand') \
                or {}
            _fresh = not (
                _stand.get(
                    'pos')
                and cheb(
                    pos(m),
                    tuple(
                        _stand[
                            'pos']))
                <= 2)
            STATE[
                'sweep_stand'] \
                = {'pos': list(
                       pos(m)),
                   'day':
                       time.strftime(
                           '%Y%m%d')}
            save_state()
            if _fresh or \
                    time.time() \
                    - (STATE.get(
                        'sweep_wait_note_at')
                       or 0) \
                    > 600:
                STATE[
                    'sweep_wait_note_at'] \
                    = time.time()
                save_state()
                log('SWEEP '
                    'STAND '
                    'WAIT: ap '
                    '%s cannot '
                    'cover the '
                    'walk home '
                    '%d from '
                    '%s %s '
                    '-- '
                    'waiting '
                    'here to '
                    'regen, '
                    'scanning '
                    'every '
                    'beat, no '
                    'paid home '
                    '(HQ '
                    'dispatch '
                    '2026-12-11)'
                    % (_ap,
                       _price,
                       'the safe '
                       'landing'
                       if _safe_land
                       else 'the '
                       'cluster '
                       'post',
                       pos(m)))
            return m
    # Crisis free home
    # (HQ dispatch
    # 2026-12-11, .e59):
    # PEAK WINDOW
    # CRISIS evacuating
    # chose RETURN MODE
    # walk home (ap 184
    # covers 134) with
    # home.free_left=3
    # -- .e56 fixed the
    # booking pricing
    # face, the return
    # execution face
    # never followed.
    # A crisis/booked
    # return with a
    # free home rides
    # the home act,
    # never the walk.
    # Free home only
    # (HQ dispatch
    # 2026-12-11, .e64):
    # RETURN MODE paid
    # home #21 fired
    # with
    # home.free_left=1
    # (ap 4 under the
    # walk price, no
    # crisis flag, so
    # .e59's gate never
    # opened). While a
    # free home remains,
    # any return that
    # would walk in
    # crisis or fall to
    # the paid branch
    # rides the free
    # home act; the
    # paid branch is
    # banned. A routine
    # walk the tank
    # covers still
    # walks.
    if (_crisis or STATE.get(
            'return_now')
            or _ap < _price) \
            and _free_home(m):
        STATE['crisis_return'] \
            = {'at': time.time()}
        save_state()
        log('RETURN MODE: '
            'free home -- '
            'crisis return '
            'rides the free '
            'home act, never '
            'the walk price '
            '%s (HQ dispatch '
            '2026-12-11)'
            % (_price,))
        act({'action': 'home'},
            'crisis free home')
        return m
    if _ap >= _price \
            and not _crisis \
            and time.time() >= (
                STATE.get(
                    'crisis_paid_until')
                or 0):
        # Crisis latch
        # (HQ dispatch
        # 2026-12-11,
        # .e88): crisis
        # paid home was
        # overridden by
        # the walk road.
        # While the latch
        # stands, no walk.
        # Return lock (HQ
        # urgent order
        # 2026-12-10, return-
        # discipline item 2):
        # the walk road is
        # chosen -- the
        # return OWNS his
        # beats until a fresh
        # read verifies home.
        # The cycle's lock
        # face re-enters this
        # road every beat; no
        # scan, pick or
        # booking may treat
        # his mid-return
        # position as a fresh
        # scan point and top
        # the queued home
        # walk with a new
        # order.
        # Recall home
        # (HQ dispatch
        # 2026-12-11, .e99):
        # walked 130 home
        # instead of 1-coin
        # recall. Long
        # walk recalls.
        if _price > 60:
            act({'action': 'home'},
                'recall home')
            return m
        STATE['returning'] = {
            'at': time.time(),
            'mode': 'walk'}
        save_state()
        log('RETURN MODE: '
            'walk home -- '
            'ap %s covers '
            'the walk '
            'price %s (HQ '
            'defect order '
            '2026-12-08)'
            % (_ap, _price))
        # Waypoint detour
        # (HQ order
        # 2026-12-09, D2):
        # the direct home
        # corridor has
        # died twice today
        # (the walk_dead
        # book on CAMP) --
        # the segmented
        # retry does not
        # run a third time
        # into the same
        # wall: travel home
        # by the nearest
        # lit waypoint
        # instead (walking
        # to a travel
        # origin first if
        # he does not stand
        # on one). The
        # (350,256) ->
        # (268,264) corridor
        # died five cycles
        # running while the
        # lit (307,256)
        # sign stood at
        # hand; this
        # morning a short
        # (320,259) leg
        # died the same
        # way.
        _wd_ent = (STATE.get(
            'walk_dead')
            or {}).get(
                str(CAMP))
        if _wd_ent \
                and _wd_ent.get(
                    'day') == \
                time.strftime(
                    '%Y%m%d') \
                and (_wd_ent.get(
                    'n') or 0) \
                >= 2:
            _wps = [w for w in
                    (m.get(
                        'waypoints')
                     or [])
                    if w.get(
                        'open')
                    and w.get(
                        'free')
                    and w.get(
                        'x')
                    is not None]
            _hw = None
            for _w in _wps:
                _wp = (_w['x'],
                       _w['y'])
                if cheb(_wp,
                        CAMP) \
                        < _price - 10:
                    if _hw is None \
                            or cheb(
                                _wp,
                                CAMP) \
                            < cheb(
                                (_hw[
                                    'x'],
                                 _hw[
                                    'y']),
                                CAMP):
                        _hw = _w
            if _hw is not None:
                _hp = (_hw['x'],
                       _hw['y'])
                _origins = [
                    CAMP] + [
                    (w['x'],
                     w['y'])
                    for w in _wps]
                if not any(
                        cheb(
                            pos(m),
                            _o) <= 2
                        for _o
                        in _origins):
                    _no = min(
                        _origins,
                        key=lambda _o:
                        cheb(
                            pos(m),
                            _o))
                    log('HOME '
                        'WAYPOINT '
                        'DETOUR: '
                        'the '
                        'direct '
                        'home leg '
                        'is dead '
                        'x%s today '
                        '-- walking '
                        'to the '
                        'travel '
                        'origin %s '
                        'first (HQ '
                        'order '
                        '2026-12-09, '
                        'D2)'
                        % (_wd_ent
                           .get('n'),
                           _no))
                    m = walk_to(
                        m, _no,
                        arrive=2)
                log('HOME '
                    'WAYPOINT '
                    'DETOUR: '
                    'travelling '
                    'home by '
                    'the lit '
                    'waypoint '
                    '%s instead '
                    'of the '
                    'dead '
                    'corridor '
                    '(HQ order '
                    '2026-12-09, '
                    'D2)'
                    % (_hp,))
                m = _do_travel(
                    m, _hw)
        # Return-path threat
        # (HQ dispatch
        # 2026-12-10, .e42):
        # a guarding 3-affix
        # or banned elite on
        # the road home is
        # never walked
        # through -- detour
        # around it when the
        # tank covers the
        # detour plus the
        # walk home, else
        # fall to the paid
        # road (recall)
        # below.
        _threat = _return_threat(
            m)
        if _threat is not None:
            _p = pos(m)
            _mx = (_p[0]
                   + CAMP[0]) // 2
            _my = (_p[1]
                   + CAMP[1]) // 2
            _dx = CAMP[0] - _p[0]
            _dy = CAMP[1] - _p[1]
            _len = max(
                1, max(abs(_dx),
                       abs(_dy)))
            _off = int(CFG.get(
                'return_detour_off',
                24) or 24)
            _cands = [
                (_mx - _dy * _off
                 // _len,
                 _my + _dx * _off
                 // _len),
                (_mx + _dy * _off
                 // _len,
                 _my - _dx * _off
                 // _len)]
            _det = max(
                _cands,
                key=lambda _c:
                cheb(_c, foe_pos(
                    _threat)))
            _det_line = cheb(
                _p, _det) \
                + cheb(_det, CAMP)
            if _ap >= _det_line:
                log('RETURN '
                    'THREAT: '
                    'elite %s '
                    'guards the '
                    'road home '
                    'at %s -- '
                    'detouring '
                    'via %s, '
                    'never '
                    'walking '
                    'through '
                    '(HQ '
                    'dispatch '
                    '2026-12-10)'
                    % (_threat.get(
                        'id'),
                       foe_pos(
                           _threat),
                       _det))
                m = walk_to(
                    m, _det,
                    arrive=2)
                return m
            log('RETURN '
                'THREAT: '
                'elite %s '
                'guards the '
                'road home '
                'at %s and '
                'the detour '
                'prices %d '
                'against ap '
                '%s -- '
                'recalling '
                'instead of '
                'walking '
                'through '
                '(HQ '
                'dispatch '
                '2026-12-10)'
                % (_threat.get(
                    'id'),
                   foe_pos(
                       _threat),
                   _det_line,
                   _ap))
        else:
            m = walk_to(m, CAMP,
                        arrive=2)
            if at_home(m):
                return m
            log('RETURN MODE: '
                'the walk did '
                'not land home '
                '-- falling to '
                'the paid road')
    else:
        log('RETURN MODE: '
            'paid home -- '
            '%s (HQ defect '
            'order '
            '2026-12-08)'
            % ('blood '
               'crisis at '
               '%d%%'
               % int(hp_pct(m)
                     * 100)
               if _crisis
               else 'ap %s '
               'under the '
               'walk price '
               '%s' % (_ap,
                       _price)))
    # Paid-home bleed
    # book (HQ urgent
    # dispatch
    # 2026-12-09, spec
    # 3): every paid
    # home is counted
    # for the day; the
    # second one raises
    # RETURN BLEED to
    # HQ -- a targetless
    # outing must never
    # again quietly cost
    # a coin a round.
    _ph = STATE.get(
        'paid_home') or {}
    _today = time.strftime(
        '%Y%m%d')
    _pn = (_ph.get('n')
           or 0) + 1 \
        if _ph.get('day') \
        == _today else 1
    STATE['paid_home'] = {
        'day': _today,
        'n': _pn}
    save_state()
    if _pn >= 2:
        log('RETURN BLEED: '
            'paid home #%d '
            'today -- the '
            'free roads '
            'were not '
            'enough again; '
            'reported to '
            'HQ (HQ urgent '
            'dispatch '
            '2026-12-09)'
            % _pn)
        alert('RETURN '
              'BLEED: 2063 '
              'paid home '
              '#%d today '
              '-- check '
              'the return '
              'roads' % _pn)
    # Crisis-return
    # book (HQ dispatch
    # 2026-12-09, .e20
    # fix 2): the paid
    # home act is booked
    # BEFORE it fires --
    # until a fresh read
    # verifies home, the
    # cycle gate and the
    # travel funnel hold
    # every other act
    # off his one queue
    # slot, so nothing
    # displaces the ride
    # he needs to live.
    if _crisis:
        # Crisis-retreat
        # attribution (HQ
        # dispatch
        # 2026-12-10, elite
        # items 9+8): a
        # CRISIS paid home
        # with an engage
        # live in the last
        # 1800 s books a
        # failed lunge
        # against the
        # booked target --
        # the 600 s
        # same-incident
        # dedupe inside
        # _target_fail_book
        # keeps an
        # engage-side
        # booking for the
        # same retreat
        # from counting
        # twice.
        _lt = STATE.get(
            'last_target')
        if _lt is not None \
                and time.time() \
                - (STATE.get(
                    'fight_at')
                   or 0) <= 1800:
            _target_fail_book(
                {'id': _lt},
                'CRISIS '
                'RETREAT '
                '(paid home)')
    STATE['crisis_return'] \
        = {'at': time.time(),
           'pos': list(pos(m))}
    save_state()
    act({'action': 'home'},
        'return home')
    time.sleep(20)
    m = me()
    # Dual-landing self-check
    # (spec 7): territory or
    # camp, either is home.
    if not at_home(m):
        log('HOME LANDING '
            'UNVERIFIED at',
            pos(m), m.get('ring'))
    return m


def xp_gate(m):
    # Spec 8: policy A stops
    # the line at Lv20 (await
    # conversion), B rides to
    # the Lv21 park. The common
    # hard line binds both: at
    # >= 80% of the level, no
    # NEW elite is opened and
    # HQ is told.
    # Policy C (HQ supplement
    # order 2026-12-08; the
    # owner's ruling
    # 2026-12-07 21:18: 2063 is
    # CONVERTED and parks at
    # Lv20 like 1736/1737, his
    # own burn segment pressing
    # the level down when xp
    # nears full): Lv20 is
    # HOME, not a cap -- he
    # hunts normally at 20.
    # The >= 80% hard line
    # stands (no new elite +
    # report), and the episode
    # is booked in
    # STATE['hardline_since']:
    # the stop holds until
    # progress falls under
    # 50% (the burn segment
    # HQ fires by hand --
    # this driver never burns
    # on its own), then
    # releases itself with
    # one recovered frame.
    # Lv21 read at all is a
    # breach: the cap stops
    # the line outright.
    lvl = m.get('level') or 0
    xn = m.get('xp_next') or 0
    prog = 0.0
    if xn:
        prog = (m.get('xp')
                or 0) / float(xn)
    pol = CFG.get('xp_policy',
                  'C')
    # Lv21 park146 cap22, xp80% hardline
    cap = 22
    if lvl >= cap:
        return 'cap'
    if lvl == 21 and (m.get('xp') or 0) >= 4522:
        log('XP21 HARDLINE xp %s >=4522 no new elite report HQ' % m.get('xp'))
        return 'hardline'
    if pol == 'C':
        if STATE.get(
                'hardline_since'):
            if prog < 0.50:
                STATE[
                    'hardline_since'] \
                    = None
                save_state()
                alert('XP HARD LINE '
                      'CLEARED: '
                      'progress back '
                      'under 50% -- '
                      'the line '
                      'reopens '
                      '(policy C, '
                      'park Lv20)')
            else:
                return 'hardline'
        if prog >= 0.80:
            if not STATE.get(
                    'hardline_since'):
                STATE[
                    'hardline_since'] \
                    = time.time()
                save_state()
            return 'hardline'
        return None
    if prog >= 0.80:
        return 'hardline'
    return None


def _xp_cross_block(m, t):
    """Never-21 cross gate
    (policy C; HQ supplement
    order 2026-12-08): before
    a NEW elite is opened,
    reserve the fight's whole
    estimated xp against the
    level (the tracker nest
    gate's whole-fight
    reserve, ported): if
    xp + est would reach
    xp_next, the kill could
    carry him over 100% --
    the elite is NOT opened,
    it is benched for
    1800 s (the standing
    ban book, so the picker
    moves on) and HQ is
    told. The estimate is
    the larger of the
    configured elite_xp_est
    and the largest measured
    single-kill gain this
    driver has booked
    (STATE['kill_xp_max'],
    fed by cycle()'s
    hunts/xp delta watch) --
    measured truth can only
    raise it, never lower
    it under the configured
    floor. With neither on
    record the placeholder
    is a fifth of the level
    (named as such; the
    shipped config carries
    a real figure)."""
    xn = m.get('xp_next') or 0
    xp = m.get('xp') or 0
    if not xn:
        return False
    est = max(
        CFG.get('elite_xp_est')
        or 0,
        STATE.get('kill_xp_max')
        or 0)
    if est <= 0:
        est = 0.2 * xn
    if xp + est < xn:
        return False
    tid = (t or {}).get('id')
    ban = STATE.setdefault(
        'ban_until', {})
    ban[str(tid)] = \
        time.time() + 1800
    save_state()
    if time.time() - (
            STATE.get(
                'cross_alert_at')
            or 0) > 1800:
        STATE['cross_alert_at'] \
            = time.time()
        save_state()
        alert('XP C GATE: elite '
              '%s NOT opened -- '
              'xp %s + est %s '
              'would reach the '
              'level top %s; '
              'Lv21 is never '
              'allowed (policy '
              'C); target '
              'benched 1800 s, '
              'HQ to run the '
              'burn segment'
              % (tid, xp,
                 int(est), xn))
    log('xp cross gate: '
        'elite', tid,
        'benched (xp',
        xp, '+ est', int(est),
        '>= next', xn, ')')
    return True


def death_watch(m, last):
    d = m.get('deaths') or 0
    if last is not None and d \
            > last:
        # Immediate report
        # frame (spec 9): who,
        # why (last target),
        # where. Deduped
        # against the
        # eat-down report
        # (.e43): one death,
        # one report.
        if time.time() - (
                STATE.get(
                    'death_reported_at')
                or 0) > 900:
            alert('DEATH REPORT '
                  '2063 deaths %d -> '
                  '%d at %s (last '
                  'target %s)'
                  % (last, d, pos(m),
                     STATE.get(
                         'last_target')))
        STATE['deaths'] = d
        save_state()
    return d


def _ap_reserve(m, t):
    """AP reserve (HQ
    defect order
    2026-12-08, the
    second trip's main
    root): he was
    re-released at
    AP < 60 and burned
    to 26 on an empty
    chase, ending in a
    paid home he could
    no longer walk.
    Before any target
    is departed for or
    re-locked, the
    outing must price
    the WHOLE shape:
    walk out to the
    target + walk home
    from the target +
    the engage gate
    (60, CFG
    ap_reserve_gate).
    Prices in the
    file's walk
    caliber (cheb ~=
    AP). Returns
    (ok, out, home,
    line)."""
    _out = cheb(pos(m),
                foe_pos(t))
    # Contact fight (HQ
    # dispatch
    # 2026-12-11, .e105):
    # booking prices
    # out+fight+home;
    # contact never
    # abandons, fights
    # then paid home.
    # Bleed pre (HQ
    # dispatch
    # 2026-12-11, .e114):
    # arrival exempt;
    # pre-depart bleed
    # estimate bars.
    if _out <= 5:
        return True, _out, 0, _out
    # Reserve free home
    # (HQ dispatch
    # 2026-12-11, .e60):
    # the reserve face
    # priced the walk
    # home (line 228,
    # home 146) while a
    # free home stood
    # unused, and
    # RESERVE HOME sent
    # him home from the
    # north post. The
    # home term prices
    # the cheapest
    # return road --
    # the same
    # _return_price the
    # booking ledger
    # reads.
    _home = min(
        _return_price(m, t), 8)
    # Afford二修 (HQ
    # dispatch
    # 2026-12-11, .e95):
    # reserve face still
    # pressed return
    # full. Booking =
    # walk+engage only.
    # Reserve double-
    # count (HQ
    # dispatch
    # 2026-12-11, .e87):
    # walk-home priced
    # again inside the
    # gate term. The
    # gate is the
    # engage floor
    # only; a paid/free
    # home return
    # prices 0/tail and
    # never re-adds the
    # walk.
    _gate = CFG.get(
        'ap_reserve_gate', 60)
    if _home <= 8:
        _gate = min(_gate, 30)
    _line = _out + _home + _gate
    # Dual gate (HQ
    # dispatch
    # 2026-12-11, .e104):
    # hold+reserve
    # silently blocked.
    # Log every refusal.
    _ok = (m.get('ap')
           or 0) >= _line
    if not _ok:
        log('AP RESERVE HOLD: '
            'ap %s line %s'
            % (m.get('ap'), _line))
    return _ok, \
        _out, _home, _line


def _stay_guard(m):
    """Stay defence
    reflex (HQ dispatch
    2026-12-09, .e21
    item 2; deaths 59
    and 60): while he
    stands in a stay --
    a travel queue, a
    double-read hold, a
    sweep stand -- a
    hostile face on the
    around that is
    actually biting him
    (hp lower than the
    last beat's stamp,
    no fight of ours in
    the last 90 s) is
    answered THIS beat:
    blood at or under
    30% books the
    crisis return and
    fires the home act
    (the .e20 gate owns
    every beat after);
    a biter inside his
    band is counter-
    attacked on the
    spot; anything
    bigger and he
    LEAVES the landing
    -- free travel to
    the nearest safe
    home-side post when
    he stands on an
    origin, else he
    walks off toward
    home. Standing
    still to be beaten
    to the ground is
    the one outcome
    this reflex exists
    to make impossible.
    Item 4's seam is
    respected: leaving
    and countering come
    first at a stay;
    the crisis home
    takes the beat the
    moment blood
    crosses 30%."""
    _hp = m.get('hp')
    _prev = STATE.get(
        'guard_hp')
    if isinstance(
            _hp, (int, float)):
        STATE['guard_hp'] \
            = _hp
    if at_home(m) \
            or not isinstance(
                _prev,
                (int, float)) \
            or not isinstance(
                _hp, (int,
                      float)) \
            or _hp >= _prev:
        return None
    if time.time() \
            - (STATE.get(
                'fight_at')
               or 0) < 90:
        return None
    _p = pos(m)
    _ranges = {
        'scorpion': 4,
        'tiger': 7,
        'polar': 7,
        'skeleton': 4,
        'zombie': 4,
        'wolf': 5,
        'fox': 5}
    _foe = None
    _fd = None
    for _c in (m.get(
            'around') or []):
        if not isinstance(
                _c, dict):
            continue
        _cp = (_c.get('x'),
               _c.get('y'))
        if _cp[0] is None:
            continue
        _rng = _ranges.get(
            _c.get('kind'), 2)
        if _c.get('elite') \
                or _c.get(
                    'affixes') \
                or _c.get(
                    'affix'):
            _rng = min(
                _rng + 1, 8)
        _d = cheb(_p, _cp)
        if _d <= _rng + 1 \
                and (_fd is None
                     or _d < _fd):
            _foe = _c
            _fd = _d
    if _foe is None:
        return None
    _fname = '%s Lv%s' % (
        _foe.get('kind')
        or '?',
        _foe.get('level'))
    if hp_pct(m) <= 0.30:
        STATE[
            'crisis_return'] \
            = {'at':
               time.time(),
               'pos': list(_p)}
        save_state()
        log('STAY GUARD '
            'CRISIS: hp '
            '%s%% and '
            'still '
            'dropping '
            'under %s '
            'at %s -- '
            'crisis '
            'return '
            'booked, '
            'home act '
            'fired; the '
            'heal branch '
            'yields (HQ '
            'dispatch '
            '2026-12-09)'
            % (int(hp_pct(m)
                   * 100),
               _fname, _p))
        act({'action':
             'home'},
            'stay guard '
            'crisis home')
        return m
    _lo, _hi = _band()
    _fl = _foe.get(
        'level') or 0
    if _fl and _fl <= _hi:
        log('STAY GUARD '
            'COUNTER: '
            'bitten by '
            '%s at %s '
            'while '
            'standing '
            '-- striking '
            'back on '
            'the spot '
            '(HQ dispatch '
            '2026-12-09)'
            % (_fname, _p))
        act({'action':
             'attack',
             'target':
             _foe.get('id'),
             'rounds': 3,
             'stop_below':
             25},
            'stay guard '
            'counter %s'
            % _foe.get('id'))
        return m
    _origins = [CAMP] + [
        (w['x'], w['y'])
        for w in (m.get(
            'waypoints') or [])
        if w.get('x')
        is not None]
    if any(cheb(_p, _o)
           <= 2
           for _o in _origins):
        _hw = _staging_landing(
            m, exclude=_p)
        if _hw is not None:
            log('STAY '
                'GUARD '
                'LEAVE: '
                'bitten '
                'by %s '
                'at %s, '
                'over '
                'his '
                'band -- '
                'leaving '
                'the '
                'landing '
                'by free '
                'travel '
                'to %s '
                '(HQ '
                'dispatch '
                '2026-12-09)'
                % (_fname,
                   _p,
                   (_hw['x'],
                    _hw['y'])))
            _m2 = _do_travel(
                m, _hw)
            return _m2 or m
    log('STAY GUARD '
        'LEAVE: bitten '
        'by %s at %s, '
        'over his band '
        'and no travel '
        'origin under '
        'him -- walking '
        'off toward '
        'home (HQ '
        'dispatch '
        '2026-12-09)'
        % (_fname, _p))
    return walk_to(
        m, CAMP, arrive=2)


def _drop_preempt(m, _hp_prev):
    """Sustained-drop
    preemption (HQ
    dispatch 2026-12-09,
    registry item 4
    upgraded by death
    61): HP falling
    across consecutive
    beats with NO fight
    of ours in the
    last 90 s is a
    passive beating,
    not a heal
    episode -- the
    crisis logic used
    to heal in place
    at any hp > 0 and
    never fired
    (death 58 ground
    down by a wolf at
    his kill site,
    death 61 beaten
    155 -> 0 standing
    in the threat
    zone after the
    target left the
    face).

    Peak window (.e25,
    HQ dispatch
    2026-12-09, the
    837458 leak): the
    .e24 consecutive-
    drop streak was
    sawtoothed to
    death -- broth
    heals between
    bites reset the
    count on every
    rising read and
    the preempt never
    fired while he
    was ground
    572 -> 71. The
    judgement is now
    a WINDOW PEAK:
    STATE['hp_hist']
    holds the last
    10 cycle beats'
    hp (cleared at
    home, so the
    window is also
    'since he left
    home' whenever
    that is shorter);
    the current hp
    at or under 60%
    of that peak
    fires THIS beat
    -- no direction
    streak, no
    two-beat wait:
    sawtooth and
    single-beat
    plunges are
    caught by the
    same line. The
    beat ends in
    go_home (its own
    free road first,
    the paid crisis
    book on its tail)
    BEFORE the heal
    branch, the mend
    step or any pick
    can hold him
    standing. A drop
    inside his own
    fight (fight_at
    fresh) never
    preempts -- the
    combat face owns
    those beats."""
    _hp = m.get('hp')
    _mx = m.get('max_hp')
    if not isinstance(
            _hp, (int, float)) \
            or not _mx:
        return False
    if at_home(m):
        STATE.pop(
            'hp_hist',
            None)
        STATE.pop(
            'drop_streak',
            None)
        return False
    _now = time.time()
    _hist = STATE.get(
        'hp_hist') or []
    _hist = [h for h in
             _hist
             if isinstance(
                 h, (int,
                     float))]
    _hist.append(_hp)
    _hist = _hist[-10:]
    STATE['hp_hist'] \
        = _hist
    save_state()
    _peak = max(_hist)
    if _now - (STATE.get(
            'fight_at')
               or 0) <= 90:
        return False
    if _hp <= 0.60 \
            * _peak:
        log('PEAK '
            'WINDOW '
            'CRISIS: hp '
            '%s is at '
            'or under '
            '60%% of '
            'the '
            'window '
            'peak %s '
            '(last %d '
            'beats) '
            'with no '
            'fight of '
            'ours in '
            '90 s -- '
            'evacuating '
            'NOW, the '
            'heal '
            'sawtooth '
            'does not '
            'reset '
            'this '
            'judgement '
            '(HQ '
            'dispatch '
            '2026-12-09)'
            % (_hp, _peak,
               len(_hist)))
        go_home(m)
        return True
    return False


def cycle():
    if os.path.exists(HALT_F):
        # Halt self-expire +
        # hp-drop self-clear
        # (HQ dispatch
        # 2026-12-11, .e67):
        # the halt flag
        # carried no owner
        # and no expiry,
        # and the idle
        # cycle never read
        # hp -- a hero
        # bleeding under a
        # stale halt never
        # self-cleared.
        # Age past the cap
        # expires it; an
        # hp drop (or low
        # hp) clears it at
        # once.
        try:
            _halt_age = \
                time.time() \
                - os.path.getmtime(
                    HALT_F)
        except Exception:
            _halt_age = 0
        _halt_clear = None
        # Halt manual only
        # (HQ dispatch
        # 2026-12-11, .e97):
        # self-clear broke
        # the freeze.
        # Expiry alarms,
        # never clears.
        if False:
            pass
        # Halt release
        # (HQ dispatch
        # 2026-12-11, .e84):
        # cap 600s, and a
        # full tank clears
        # at once -- full
        # stamina standing
        # is the worst
        # waste.
        if _halt_age > int(
                CFG.get(
                    'halt_max_s',
                    600) or 600):
            _halt_clear = (
                'age %ds past '
                'the cap'
                % int(_halt_age))
        else:
            _hm = me()
            if _hm:
                _hhp = _hm.get(
                    'hp')
                _seen = STATE.get(
                    'hp_seen')
                if (_hhp
                        is not None
                        and _seen
                        is not None
                        and _hhp
                        < _seen) \
                        or hp_pct(
                            _hm) < 0.90 \
                        or ((_hm.get(
                            'ap') or 0)
                            >= (_hm.get(
                                'ap_max')
                                or 330)
                            * 0.95):
                    _halt_clear = (
                        'hp %s '
                        '(seen %s) '
                        '-- '
                        'bleeding '
                        'under '
                        'halt'
                        % (_hhp,
                           _seen))
        if _halt_clear:
            log('HALT ALARM: '
                '%s -- manual '
                'clear only (HQ '
                'dispatch '
                '2026-12-11)'
                % _halt_clear)
            return
        if False:
            try:
                os.remove(HALT_F)
            except Exception:
                pass
            log('HALT '
                'SELF-CLEAR: '
                '%s -- the '
                'halt flag '
                'expires '
                'itself (HQ '
                'dispatch '
                '2026-12-11)'
                % _halt_clear)
        else:
            log('halt flag '
                'stands -- '
                'idle (age '
                '%ds)'
                % int(_halt_age))
            return
    holds_register()
    # Driver heartbeat
    # (HQ dispatch
    # 2026-12-11, .e75):
    # five silent
    # minutes read as
    # dead. One line
    # per heartbeat
    # window, always.
    if time.time() - (
            STATE.get(
                'heartbeat_at')
            or 0) > int(CFG.get(
                'heartbeat_s',
                300) or 300):
        STATE['heartbeat_at'] \
            = time.time()
        save_state()
        log('HEARTBEAT: '
            'elite driver '
            'alive, version '
            '%s hold %s (HQ '
            'dispatch '
            '2026-12-11)'
            % (DRIVER_VERSION,
               STATE.get(
                   'dry_hold')))
    # ban_ids hot-read
    # (HQ dispatch
    # 2026-12-11, .e70):
    # a ban_ids edit
    # never reached the
    # running driver.
    try:
        with open(CONFIG_F) as _cf:
            _cfg_now = json.load(
                _cf)
        if isinstance(
                _cfg_now, dict) \
                and 'ban_ids' \
                in _cfg_now:
            CFG['ban_ids'] = \
                _cfg_now[
                    'ban_ids']
    except Exception:
        pass
    m = me()
    if not m:
        return
    STATE['deaths_seen'] = \
        death_watch(
            m, STATE.get(
                'deaths_seen'))
    # Kill-xp measurement
    # (policy C feed; HQ
    # supplement order
    # 2026-12-08): the
    # hunts counter and the
    # xp face between
    # cycles price his
    # real per-kill gain;
    # the largest stands
    # in STATE as the
    # cross gate's
    # measured estimate.
    _xp = m.get('xp')
    _hu = m.get('hunts')
    _px = STATE.get('xp_seen')
    _ph = STATE.get(
        'hunts_seen')
    if isinstance(_px,
                  (int, float)) \
            and isinstance(
                _ph, (int,
                      float)) \
            and isinstance(
                _hu, (int,
                      float)) \
            and isinstance(
                _xp, (int,
                      float)) \
            and _hu > _ph \
            and _xp > _px:
        _per = (_xp - _px) \
            / float(_hu - _ph)
        if _per > (STATE.get(
                'kill_xp_max')
                or 0):
            STATE['kill_xp_max'] \
                = _per
    if _hu != _ph \
            or _xp != _px \
            or STATE.get(
                'level_seen') \
            != m.get('level'):
        STATE['xp_seen'] = _xp
        STATE['hunts_seen'] \
            = _hu
        STATE['level_seen'] \
            = m.get('level')
        save_state()
    # Crisis source
    # (HQ dispatch
    # 2026-12-09, .e20
    # fix 3): an HP
    # plunge over 25%
    # between beats
    # with no fight of
    # ours in the last
    # 5 minutes is an
    # ambush, and it
    # leaves a named
    # face -- this
    # morning 572 ->
    # ~97 hp crossed
    # the log without
    # one word about
    # what hit him.
    _hp_now = m.get('hp')
    _hp_max = m.get(
        'max_hp')
    _hp_prev = STATE.get(
        'hp_seen')
    if isinstance(
            _hp_prev,
            (int, float)) \
            and isinstance(
                _hp_now,
                (int, float)) \
            and _hp_max \
            and (_hp_prev
                 - _hp_now) \
            > 0.25 * _hp_max \
            and time.time() \
            - (STATE.get(
                'fight_at')
               or 0) > 300:
        _src = []
        for _c in (m.get(
                'around')
                or []):
            if not isinstance(
                    _c, dict):
                continue
            _cp = (_c.get(
                'x'),
                _c.get('y'))
            _src.append(
                '%s Lv%s at '
                '%s (d %s)'
                % (_c.get(
                    'kind')
                   or _c.get(
                       'name')
                   or '?',
                   _c.get(
                       'level'),
                   _cp,
                   cheb(pos(m),
                        _cp)
                   if _cp[0]
                   is not None
                   else '?'))
        log('CRISIS '
            'SOURCE: hp '
            '%s -> %s '
            'between '
            'beats (over '
            '25%%) with '
            'no fight of '
            'ours in 5 '
            'min -- '
            'around: %s'
            % (_hp_prev,
               _hp_now,
               '; '.join(_src)
               or 'nothing '
               'on the '
               'around face'))
    if _hp_now is not None:
        STATE['hp_seen'] \
            = _hp_now
    if _drop_preempt(
            m, _hp_prev):
        return
    if m.get('down'):
        return
    # Crisis-return
    # gate (HQ dispatch
    # 2026-12-09, .e20
    # fix 2): a paid
    # home act is
    # pending its
    # landing -- until
    # a fresh read
    # verifies home,
    # this gate owns
    # the beat: no
    # mend, no sweep,
    # no travel, no
    # fight. Under 8
    # AP the home act
    # cannot even
    # queue: he eats
    # the best
    # heal-face food
    # on the spot and
    # waits for the AP
    # instead.
    if STATE.get(
            'crisis_return'):
        # Crisis freshness
        # + hp recheck (HQ
        # dispatch
        # 2026-12-11,
        # .e65): a stale
        # crisis_return
        # surviving a
        # restart re-fired
        # the home act and
        # hauled a full-hp
        # hero home. A
        # booking older
        # than the fresh
        # window, or a
        # hero back at
        # high hp, clears
        # the gate instead
        # of re-firing.
        _cr = STATE.get(
            'crisis_return') \
            or {}
        _cr_age = time.time() \
            - (_cr.get('at')
               or 0)
        if _cr_age > int(
                CFG.get(
                    'crisis_fresh_s',
                    900) or 900) \
                or hp_pct(m) \
                >= float(CFG.get(
                    'crisis_hp_clear',
                    0.90) or 0.90):
            STATE.pop(
                'crisis_return',
                None)
            save_state()
            log('CRISIS '
                'RETURN '
                'STALE: '
                'booking age '
                '%ds, hp '
                '%.0f%% -- '
                'clearing '
                'the stale '
                'crisis '
                'instead of '
                're-firing '
                'home (HQ '
                'dispatch '
                '2026-12-11)'
                % (int(_cr_age),
                   hp_pct(m)
                   * 100))
        elif at_home(m):
            STATE.pop(
                'crisis_return',
                None)
            save_state()
            log('CRISIS '
                'RETURN '
                'LANDED: '
                'fresh '
                'read '
                'verifies '
                'home -- '
                'the '
                'queue is '
                'his again')
        else:
            if (m.get('ap')
                    or 0) < 8:
                _m2, _ok = \
                    eat_until(
                        m, 0.90,
                        300,
                        recover=True)
                if _m2:
                    m = _m2
                log('CRISIS '
                    'RETURN '
                    'WAIT: ap '
                    '%s < 8 '
                    '-- the '
                    'home act '
                    'cannot '
                    'even '
                    'queue; '
                    'ate the '
                    'best '
                    'heal '
                    'face '
                    'and '
                    'waiting '
                    'for AP '
                    '(no '
                    'other '
                    'act '
                    'fires)'
                    % (m.get(
                        'ap')
                       or 0))
                return
            act({'action':
                 'home'},
                'crisis '
                'return '
                're-fire')
            log('CRISIS '
                'RETURN: '
                'home act '
                're-fired '
                '-- nothing '
                'else '
                'fires '
                'until a '
                'fresh '
                'read '
                'verifies '
                'home')
            return
    # Booked-home gate
    # (HQ dispatch
    # 2026-12-09, .e25
    # point 3, the
    # 837458 leak): a
    # booked return
    # (RESERVE HOME /
    # return_now) is
    # executed HERE --
    # the first act
    # of the next
    # beat is the
    # home leg, before
    # the stay guard,
    # the mend step
    # and every eat.
    # The standing
    # consumption sat
    # deep in the
    # field branch
    # behind an
    # eat-first and
    # burned five
    # minutes of
    # heal beats
    # while the booked
    # home waited:
    # booked-but-
    # unused is not
    # booked.
    if STATE.pop(
            'return_now',
            None):
        save_state()
        if not at_home(m):
            log('BOOKED '
                'HOME '
                'FIRST: a '
                'return '
                'stands '
                'booked '
                '-- the '
                'home leg '
                'is this '
                'beat\'s '
                'first '
                'act, '
                'before '
                'any eat '
                'or '
                'repair '
                '(HQ '
                'dispatch '
                '2026-12-09)')
            go_home(m)
            return
    # Return lock (HQ
    # urgent order
    # 2026-12-10, return-
    # discipline item 2): a
    # walk-home return in
    # progress OWNS the
    # beat -- the home leg
    # continues here, before
    # the stay guard, the
    # sweep, the pick and
    # every booking face.
    # Mid-return he was
    # re-scanned and
    # re-booked as if his
    # position were a fresh
    # scan point, and the
    # new order topped the
    # queued home walk
    # (one queue per hero:
    # the later order
    # replaces the earlier).
    # The lock clears only
    # when a fresh read
    # verifies home.
    _ret = STATE.get(
        'returning')
    if _ret:
        if at_home(m):
            STATE.pop(
                'returning',
                None)
            save_state()
            log('RETURN LOCK: '
                'home verified '
                'on a fresh '
                'read -- the '
                'return lock '
                'clears (HQ '
                'urgent order '
                '2026-12-10)')
        elif cheb(
                pos(m),
                _staging_anchor()) \
                <= int(CFG.get(
                    'lowap_hold_r',
                    45) or 45) \
                and hp_pct(m) \
                >= float(CFG.get(
                    'home_pay_hp',
                    0.25) or 0.25):
            # Post regen
            # exemption (HQ
            # dispatch
            # 2026-12-11,
            # .e62): the
            # return lock
            # hauled him
            # from the post
            # back to camp
            # at low AP
            # instead of
            # regenerating
            # in place near
            # the cluster.
            # At the post /
            # target near-
            # field with no
            # blood crisis,
            # low AP holds
            # and regens
            # here; the
            # walk-home lock
            # clears.
            STATE.pop(
                'returning',
                None)
            STATE.pop(
                'return_now',
                None)
            # Regen latch
            # (HQ dispatch
            # 2026-12-11,
            # .e83): RETURN
            # MODE overrode
            # the regen and
            # hauled him
            # home next
            # beat. Latch
            # the regen;
            # go_home honours
            # it.
            STATE[
                'post_regen_until'] \
                = time.time() \
                + int(CFG.get(
                    'post_regen_s',
                    1800) or 1800)
            save_state()
            log('RETURN '
                'LOCK POST '
                'REGEN: at '
                'the cluster '
                'post %s, ap '
                '%s, hp %.0f%% '
                '-- holding '
                'in place to '
                'regen, not '
                'hauled back '
                'to camp (HQ '
                'dispatch '
                '2026-12-11)'
                % (pos(m),
                   m.get('ap'),
                   hp_pct(m)
                   * 100))
            return
        elif _free_home(m):
            # Return-lock
            # free home (HQ
            # dispatch
            # 2026-12-11,
            # .e61): the
            # walk-home lock
            # looped go_home
            # every beat,
            # ignoring
            # free_left, and
            # burned AP to 0
            # walking. A
            # free home
            # breaks the
            # lock: clear
            # the walk-home
            # state, book
            # the home act.
            STATE.pop(
                'returning',
                None)
            STATE[
                'crisis_return'] \
                = {'at':
                   time.time()}
            save_state()
            log('RETURN '
                'LOCK FREE '
                'HOME: free '
                'home uses '
                'remain -- '
                'clearing the '
                'walk-home '
                'lock and '
                'riding the '
                'home act '
                'instead of '
                'walking AP '
                'to 0 (HQ '
                'dispatch '
                '2026-12-11)')
            act({'action':
                 'home'},
                'return lock '
                'free home')
            return
        else:
            if not _ret.get(
                    'logged'):
                _ret['logged'] \
                    = True
                STATE[
                    'returning'] \
                    = _ret
                save_state()
                log('RETURN '
                    'LOCK: a '
                    'walk-home '
                    'return is '
                    'in progress '
                    '-- this beat '
                    'belongs to '
                    'the home '
                    'leg; no '
                    'scan, pick '
                    'or booking '
                    'runs (HQ '
                    'urgent order '
                    '2026-12-10)')
            go_home(m)
            return
    # Stay defence
    # reflex (HQ
    # dispatch
    # 2026-12-09,
    # .e21 item 2):
    # after the crisis
    # gate, before
    # everything else
    # that can hold
    # him standing --
    # a biter on the
    # around face is
    # answered this
    # beat, never
    # stood through.
    if _stay_guard(m) \
            is not None:
        return
    # The mend leg (HQ
    # supplement order
    # 2026-12-09): a worn
    # piece at the line
    # owns the beat --
    # he walks to the
    # mend point and
    # mends before any
    # departure or fight
    # judgement (a broken
    # piece counts for
    # nothing).
    if _mend_step(m) \
            is not None:
        return
    # Fallback
    # relocation in
    # flight (HQ order
    # 2026-12-09, .e29):
    # a walking
    # relocation booked
    # by _fallback_
    # relocate owns the
    # beat until he
    # stands on the new
    # post -- the elite
    # scan judges first
    # every beat (a
    # priced elite
    # preempts the move
    # exactly as at a
    # stand), then the
    # walk continues;
    # on arrival the
    # sweep stand is
    # re-booked at the
    # new post and the
    # beat falls
    # through to the
    # stand face (elite
    # scan, then
    # fallback scan).
    _rl = (STATE.get(
        'fallback')
           or {}).get(
               'relocating') \
        or (STATE.get(
            'escalation')
            or {}).get(
                'moving')
    if _rl:
        _dp = _departure_pick(
            m, scan_elites())
        if _dp is not None:
            STATE.pop(
                'fallback',
                None)
            _esc = STATE.get(
                'escalation') \
                or {}
            _esc.pop(
                'moving',
                None)
            STATE[
                'escalation'] \
                = _esc
            STATE.pop(
                'sweep_stand',
                None)
            save_state()
            log('FALLBACK '
                'PREEMPTED: '
                'elite %s '
                'priced '
                'during '
                'the '
                'relocation '
                '-- the '
                'move is '
                'dropped '
                'and the '
                'elite '
                'books '
                'through '
                'the '
                'standing '
                'path (HQ '
                'order '
                '2026-12-09)'
                % (_dp[0].get(
                    'id'),))
            _book_far(m, _dp)
            return
        if cheb(pos(m),
                tuple(_rl)) \
                > 2:
            walk_to(m,
                    tuple(_rl),
                    arrive=2)
            return
        _fb = STATE.get(
            'fallback') or {}
        _fb.pop(
            'relocating',
            None)
        STATE['fallback'] \
            = _fb
        _esc = STATE.get(
            'escalation') \
            or {}
        _esc.pop(
            'moving',
            None)
        STATE[
            'escalation'] \
            = _esc
        STATE['sweep_stand'] \
            = {'pos': list(
                   _rl),
               'day':
                   time.strftime(
                       '%Y%m%d')}
        save_state()
    # Sweep stand (HQ
    # urgent dispatch
    # 2026-12-09, spec
    # 2): a sweep that
    # found every
    # landing dry booked
    # a stand here --
    # while he stands on
    # it, each beat
    # re-scans THIS
    # landing only; a
    # priced pick clears
    # the book and goes,
    # dry means he keeps
    # standing (AP and
    # refresh come to
    # him). He never
    # wanders off on a
    # targetless outing
    # again.
    _stand = STATE.get(
        'sweep_stand') or {}
    if _stand.get('pos') \
            and _stand.get(
                'day') == \
            time.strftime(
                '%Y%m%d') \
            and cheb(
                pos(m),
                tuple(_stand[
                    'pos'])) <= 2:
        _dp = _departure_pick(
            m, scan_elites())
        if _dp is not None:
            if STATE.get(
                    'fallback'):
                # Elite
                # preempt (HQ
                # order
                # 2026-12-09,
                # .e28 spec
                # 3): the
                # elite face
                # recovered
                # while the
                # fallback
                # ran -- an
                # engaged
                # fight is
                # never
                # interrupted
                # (engage
                # completes
                # inside its
                # own beat,
                # so this
                # head is by
                # construction
                # between
                # fights), an
                # un-engaged
                # fallback
                # pick is
                # dropped
                # outright,
                # and the
                # elite books
                # through the
                # standing
                # path below.
                STATE.pop(
                    'fallback',
                    None)
                save_state()
                log('FALLBACK '
                    'PREEMPTED: '
                    'elite %s '
                    'priced '
                    'from a '
                    'landing '
                    'while the '
                    'fallback '
                    'hunt ran '
                    '-- '
                    'switching '
                    'back to '
                    'the elite '
                    'face at '
                    'once (HQ '
                    'order '
                    '2026-12-09)'
                    % (_dp[0].get(
                        'id'),))
            STATE.pop(
                'sweep_stand',
                None)
            save_state()
            _book_far(m, _dp)
            return
        # No-drag field
        # guard (老大 order
        # 2026-12-09 23:20,
        # .e30 item 3): the
        # departure pick
        # prices only from
        # an origin; the
        # FIELD pick prices
        # from where he
        # stands. An elite
        # priced in range
        # of this stand is
        # fought HERE,
        # before any
        # fallback entry,
        # exit or move --
        # he is never
        # dragged off a
        # live target back
        # to a dry post
        # (tonight HQ
        # hand-moved him
        # onto prey and
        # the driver
        # hauled him back
        # toward (268,264)).
        # Dry-stand release
        # book (HQ dispatch
        # 2026-12-10, .e38
        # item 2): a foe the
        # stand cannot afford
        # is held out of this
        # face until the tank
        # can cover his line
        # -- the face logged
        # 'engaging' every
        # beat while engage
        # aborted at its
        # afford head, AP
        # burning to 18 on
        # spam. A dry-stand
        # target now either
        # truly books and
        # fights, books the
        # landing road, or is
        # released the same
        # beat for the faces
        # below to reposition
        # him.
        _dh = STATE.get(
            'dry_hold') or {}
        # Hold141 refresh
        for _cid in list(_dh.keys()):
            _old = (_dh.get(_cid) or {}).get('need', 0)
            if _old > 60:
                log('HOLD REFRESH foe %s oldneed %s cleared' % (_cid, _old))
                del _dh[_cid]
        STATE['dry_hold'] = _dh
        _scan = [
            _c for _c in
            scan_elites()
            if not (
                (_dh.get(str(
                    _c.get('id')))
                 or {}).get(
                     'until', 0)
                > time.time()
                and (m.get('ap')
                     or 0)
                < (_dh.get(str(
                    _c.get('id')))
                   or {}).get(
                       'need', 0))]
        # South price (HQ
        # dispatch
        # 2026-12-11, .e103):
        # departure scan
        # prices south
        # landing too.
        _south = _staging_anchor()
        _fp = pick_target(
            m, _scan)
        # Force south (HQ
        # dispatch
        # 2026-12-11, .e101):
        # east dry stand
        # never staged
        # south. Price
        # from south post.
        _south = _staging_anchor()
        if _fp is not None \
                and not _booking_afford(
                    m, _fp,
                    _south):
            _wpd, _wpt = \
                _nearest_landing(
                    m, _fp)
            if _wpd is not None \
                    and _expedition_ok(
                        m, _fp,
                        frm=_wpt)[0]:
                log('DRY STAND '
                    'BOOK: elite '
                    '%s is beyond '
                    'this stand\'s '
                    'tank, but '
                    'the landing '
                    'road prices '
                    'whole -- '
                    'booking the '
                    'travel to '
                    '%s first, '
                    'the approach '
                    'walks the '
                    'short segment '
                    '(HQ dispatch '
                    '2026-12-10)'
                    % (_fp.get(
                        'id'),
                       _wpt))
                _book_far(
                    m, (_fp, _wpd))
                return
            _need = cheb(
                pos(m),
                foe_pos(_fp)) \
                + cheb(
                    foe_pos(_fp),
                    CAMP) \
                + int(CFG.get(
                    'ap_reserve_gate',
                    60) or 60)
            # Over-max line
            # (HQ dispatch
            # 2026-12-11,
            # .e53): a line
            # over ap_max
            # can never be
            # covered by the
            # tank -- holding
            # for it is a
            # dead wait
            # (line 338-340
            # against ap_max
            # 330). No
            # dry_hold entry;
            # move toward
            # the nearest
            # cluster post
            # this beat --
            # nearer prey
            # prices inside
            # the tank.
            _ap_max = m.get(
                'ap_max') or STATE.get(
                    'ap_max_seen') \
                or 330
            if _need > _ap_max:
                _posts = [
                    tuple(_p)
                    for _p in (
                        CFG.get(
                            'scan_posts')
                        or [])]
                _post = min(
                    _posts,
                    key=lambda _p:
                        cheb(pos(m),
                             _p)) \
                    if _posts \
                    else _staging_anchor()
                log('DRY STAND '
                    'OVERMAX '
                    'MOVE: elite '
                    '%s line %d '
                    'passes '
                    'ap_max %s -- '
                    'the tank can '
                    'never cover '
                    'him, no hold; '
                    'moving toward '
                    'the nearest '
                    'cluster post '
                    '%s (HQ '
                    'dispatch '
                    '2026-12-11)'
                    % (_fp.get(
                        'id'),
                       _need,
                       _ap_max,
                       _post))
                if cheb(pos(m),
                        _post) > 2:
                    step_toward(
                        m, _post)
                # OVERMAX same-
                # beat release
                # (HQ dispatch
                # 2026-12-11,
                # .e70): the
                # overmax foe
                # was re-picked
                # every beat
                # (855454 at
                # 258) while
                # near-field
                # prey (859777
                # at 18) never
                # evaluated.
                # Bench him in
                # dry_hold and
                # re-pick the
                # near field
                # THIS beat.
                _dh[str(_fp.get(
                    'id'))] = {
                    'until':
                        time.time()
                        + 900,
                    'need': _need}
                STATE['dry_hold'] \
                    = _dh
                save_state()
                _near = [
                    _c for _c
                    in _scan
                    if _c.get(
                        'id')
                    != _fp.get(
                        'id')]
                _fp = pick_target(
                    m, _near)
                if _fp is None \
                        or not \
                        _booking_afford(
                            m, _fp,
                            pos(m)):
                    return
            _dh[str(_fp.get(
                'id'))] = {
                'until':
                    time.time()
                    + 900,
                'need': _need}
            STATE['dry_hold'] \
                = _dh
            save_state()
            log('DRY STAND '
                'RELEASE: elite '
                '%s cannot be '
                'afforded from '
                'this stand '
                '(line %d, ap '
                '%s) and no '
                'landing road '
                'prices -- '
                'released this '
                'beat, held '
                'until the '
                'tank covers '
                'him; the faces '
                'below '
                'reposition '
                '(HQ dispatch '
                '2026-12-10)'
                % (_fp.get('id'),
                   _need,
                   m.get('ap')))
            _fp = None
        if _fp is not None:
            if (STATE.get(
                    'fallback')
                    or {}).get(
                        'on'):
                STATE.pop(
                    'fallback',
                    None)
                save_state()
                log('FALLBACK '
                    'PREEMPTED: '
                    'elite %s '
                    'priced by '
                    'the field '
                    'pick at '
                    'the stand '
                    '(HQ order '
                    '2026-12-09)'
                    % (_fp.get(
                        'id'),))
            log('DRY STAND '
                'TARGET: '
                'elite %s '
                'priced in '
                'range of '
                'this stand '
                '-- engaging '
                'before any '
                'move; no '
                'dragging '
                'off a live '
                'target '
                '(老大 order '
                '2026-12-09 '
                '23:20)'
                % (_fp.get(
                    'id'),))
            STATE[
                'last_target'] \
                = {'id':
                       _fp.get(
                           'id'),
                   'at':
                       time.time()}
            save_state()
            engage(m, _fp)
            return
        # Fallback hunt (HQ
        # order 2026-12-09,
        # .e28): the sweep
        # stands dry and a
        # full tank would
        # otherwise rot --
        # from 19:29 he
        # stood 1.5 h at
        # AP 330 with hunts
        # and xp flat. On a
        # dry elite beat at
        # the stand, the
        # fallback face
        # judges: entry at
        # AP >= 90%, exit
        # under 50% or on a
        # dry fallback face,
        # back to the plain
        # stand either way.
        _fb = STATE.get(
            'fallback') or {}
        _pct = _ap_pct(m)
        if not _fb.get('on') \
                and _pct \
                is not None \
                and _pct \
                >= 0.90:
            STATE['fallback'] \
                = {'on': True,
                   'post': list(
                       pos(m)),
                   'since':
                       time.time()}
            save_state()
            _fb = STATE[
                'fallback']
            log('FALLBACK '
                'HUNT ON: '
                'the sweep '
                'stands dry '
                'at %s with '
                'AP %s '
                '(%.0f%% of '
                'the tank) '
                '-- normal '
                'in-band '
                'prey within '
                'a %d-tile '
                'round trip '
                'is hunted '
                'while the '
                'elite face '
                'is dry (HQ '
                'order '
                '2026-12-09)'
                % (pos(m),
                   m.get('ap'),
                   _pct * 100,
                   int(CFG.get(
                       'fallback_'
                       'trip_cap',
                       60) or 60)))
        if _fb.get('on'):
            _gate = xp_gate(m)
            if _pct \
                    is not None \
                    and _pct \
                    < 0.50:
                STATE.pop(
                    'fallback',
                    None)
                save_state()
                log('FALLBACK '
                    'HUNT OFF: '
                    'AP %s '
                    '(%.0f%% of '
                    'the tank) '
                    'under the '
                    '50%% line '
                    '-- back '
                    'to the '
                    'sweep '
                    'stand (HQ '
                    'order '
                    '2026-12-09)'
                    % (m.get(
                        'ap'),
                       _pct * 100))
            elif _gate:
                # The 80%
                # gate binds
                # fallback
                # kills
                # exactly as
                # elite
                # kills (spec
                # 5): no
                # fallback
                # engagement
                # opens
                # while it
                # stands.
                STATE.pop(
                    'fallback',
                    None)
                save_state()
                log('FALLBACK '
                    'HUNT OFF: '
                    'the xp '
                    'gate '
                    'stands '
                    '(%s) -- '
                    'no '
                    'fallback '
                    'kill '
                    'opens '
                    'over the '
                    'line (HQ '
                    'order '
                    '2026-12-09)'
                    % (_gate,))
            else:
                _ft2 = \
                    _fallback_pick(
                        m,
                        scan_normals())
                if _ft2 is None:
                    # Relocation
                    # before the
                    # long stand
                    # (HQ order
                    # 2026-12-09,
                    # .e29): this
                    # post joins
                    # the
                    # episode's
                    # dried book;
                    # an untried
                    # post
                    # remains --
                    # he moves
                    # now (the
                    # helper
                    # logs
                    # FALLBACK
                    # RELOCATE /
                    # FLOAT) and
                    # the
                    # fallback
                    # stays on.
                    _tried = \
                        _fb.get(
                            'tried') \
                        or []
                    if list(
                            pos(m)) \
                            not in \
                            _tried:
                        _tried = \
                            _tried \
                            + [list(
                                pos(m))]
                    _fb['tried'] \
                        = _tried
                    STATE[
                        'fallback'] \
                        = _fb
                    save_state()
                    if _fallback_relocate(
                            m):
                        return
                    STATE.pop(
                        'fallback',
                        None)
                    save_state()
                    log('FALLBACK '
                        'HUNT '
                        'OFF: '
                        'the '
                        'fallback '
                        'face is '
                        'dry too '
                        '-- no '
                        'in-band '
                        'normal '
                        'within '
                        'the '
                        'trip cap '
                        'of %s; '
                        'back to '
                        'the '
                        'sweep '
                        'stand '
                        '(HQ '
                        'order '
                        '2026-'
                        '12-09)'
                        % (pos(m),))
                else:
                    if _fb.get(
                            'tried'):
                        # A post
                        # produced:
                        # the
                        # episode's
                        # dried
                        # book
                        # clears.
                        _fb['tried'] \
                            = []
                        STATE[
                            'fallback'] \
                            = _fb
                        save_state()
                    if CFG.get(
                            'xp_policy',
                            'C') \
                            == 'C' \
                            and \
                            _xp_cross_block(
                                m,
                                _ft2):
                        return
                    STATE[
                        'last_target'] \
                        = _ft2.get(
                            'id')
                    save_state()
                    log('FALLBACK '
                        'HUNT: '
                        'normal '
                        '%s Lv%s '
                        'at %s, '
                        '%d tiles '
                        'out -- '
                        'engaging '
                        'on the '
                        'standing '
                        'faces '
                        'while '
                        'the '
                        'elite '
                        'face is '
                        'dry (HQ '
                        'order '
                        '2026-12-09)'
                        % (_ft2.get(
                            'kind'),
                           _ft2.get(
                               'level'),
                           foe_pos(
                               _ft2),
                           cheb(
                               pos(m),
                               foe_pos(
                                   _ft2))))
                    engage(m,
                           _ft2)
                    return
        # Dry-stand
        # escalation +
        # breaker (老大
        # order 2026-12-09
        # 23:20, .e30
        # items 1+4): both
        # faces dry (the
        # fallback face is
        # off or has run
        # dry) at AP
        # >= 90% -- he
        # does NOT stand
        # here. The
        # escalation moves
        # him point to
        # point (widened
        # scan); the
        # dry_stand book
        # clocks the
        # episode by
        # hunts, and at 15
        # minutes with
        # zero kills the
        # DRY STAND
        # ESCALATION line
        # fires and the
        # sweep re-arms
        # (tried book
        # cleared) instead
        # of looping one
        # refusal line
        # forever.
        _pct = _ap_pct(m)
        _hu = m.get(
            'hunts') or 0
        _ds = STATE.get(
            'dry_stand') \
            or {}
        _fb_on_now = bool(
            (STATE.get(
                'fallback')
             or {}).get(
                 'on'))
        if _pct is not None \
                and _pct \
                >= 0.90 \
                and not \
                _fb_on_now:
            if _ds.get(
                    'hunts') \
                    != _hu:
                _ds = {
                    'since':
                        time.time(),
                    'hunts':
                        _hu}
                STATE[
                    'dry_stand'] \
                    = _ds
                save_state()
            if time.time() - (
                    _ds.get(
                        'since')
                    or 0) >= 900:
                log('DRY '
                    'STAND '
                    'ESCALATION: '
                    '15 '
                    'minutes '
                    'at AP '
                    '>= 90% '
                    'with '
                    'zero '
                    'kills '
                    'from '
                    'this dry '
                    'stand -- '
                    're-arming '
                    'the '
                    'widened '
                    'multi-'
                    'point '
                    'scan '
                    '(老大 '
                    'order '
                    '2026-12-09 '
                    '23:20)')
                _esc = STATE.get(
                    'escalation') \
                    or {}
                _esc['tried'] \
                    = []
                STATE[
                    'escalation'] \
                    = _esc
                _ds['since'] \
                    = time.time()
                STATE[
                    'dry_stand'] \
                    = _ds
                save_state()
            if _escalate_step(
                    m):
                return
        elif _ds:
            STATE.pop(
                'dry_stand',
                None)
            save_state()
        if time.time() - (
                STATE.get(
                    'sweep_stand_at')
                or 0) > 600:
            STATE[
                'sweep_stand_at'] \
                = time.time()
            save_state()
            log('SWEEP '
                'STAND: '
                'every '
                'landing '
                'dry -- '
                'standing '
                'at %s '
                'waiting '
                'for AP / '
                'a fresh '
                'spawn, '
                'not '
                'wandering '
                '(HQ '
                'urgent '
                'dispatch '
                '2026-12-09)'
                % (pos(m),))
        return
    if _stand:
        STATE.pop(
            'sweep_stand', None)
        # The fallback
        # book rides the
        # stand (.e28): a
        # stale stand
        # takes it down
        # too -- the mode
        # never outlives
        # the stand that
        # opened it.
        STATE.pop(
            'fallback', None)
        save_state()
    if at_home(m):
        # Trip reset (HQ
        # defect order
        # 2026-12-08): the
        # ghost books live
        # for ONE trip --
        # standing home
        # clears them, so
        # they only ever
        # accumulate
        # while he is out.
        if STATE.get(
                'ghost_marks') \
                or STATE.get(
                    'ghost_ban'):
            STATE[
                'ghost_marks'] \
                = {}
            STATE['ghost_ban'] \
                = []
            save_state()
        # (The walk_dead
        # book is NOT
        # cleared at home
        # since .e11, HQ
        # order 2026-12-09:
        # it is day-stamped
        # and clears on
        # arrival / travel
        # / day rollover
        # only.)
        # The far_target
        # book is a trip
        # book (.e12): a
        # fresh departure
        # re-judges its
        # landing from the
        # new scan.
        if STATE.pop(
                'far_target',
                None):
            save_state()
        # Float gate (HQ
        # defect order
        # 2026-12-08, the
        # owner's 21:37
        # catch): under 5
        # coins he does
        # NOT depart --
        # tonight's third
        # lock was a
        # 0-coin float:
        # the home
        # teleport costs
        # 1, he could not
        # pay, the walk
        # was dead, three
        # locks stacked.
        # The gate stands
        # BEFORE the loot
        # deposit (a
        # remote deposit
        # can itself bill
        # coins). One
        # FLOAT BLOCKER
        # frame per
        # episode to HQ --
        # top him to the
        # float line, then
        # he goes. The line
        # itself rose to 15
        # (HQ order
        # 2026-12-09, .e26
        # item 5: CFG
        # float_min, default
        # 15 -- the
        # departure line
        # and the HELD line
        # read the same
        # number).
        _coins = m.get(
            'coins') or 0
        _fmin = int(CFG.get(
            'float_min',
            15) or 15)
        if _coins < _fmin:
            if time.time() - (
                    STATE.get(
                        'float_alert_at')
                    or 0) > 1800:
                STATE[
                    'float_alert_at'] \
                    = time.time()
                save_state()
                alert('FLOAT '
                      'BLOCKER: '
                      '2063 holds '
                      '%d coins '
                      '(< %d) at '
                      'home -- '
                      'departure '
                      'held; top '
                      'him to %d '
                      '(HQ defect '
                      'order '
                      '2026-12-08; '
                      'line 15, HQ '
                      'order '
                      '2026-12-09)'
                      % (_coins,
                         _fmin,
                         _fmin))
            log('HELD at home: '
                'float %d < %d, '
                'awaiting '
                'top-up'
                % (_coins,
                   _fmin))
            return
        if bag_loot(m):
            m = deposit_loot(m)
        # Departure loot gate
        # (spec 2): no loot in
        # the bag when he goes
        # out -- what could not
        # be deposited holds
        # him (BLOCKER, never
        # silent).
        if bag_loot(m):
            log('BLOCKER: loot '
                'still in bag at '
                'home, departure '
                'held -- %s'
                % (loot_items(m),))
            return
        # Food130 no gate
        if bag_food(m) == 0:
            log('BLOCKER food 0 held')
            return
        if bag_food(m) <= 5:
            log('FOOD LOW %d depart anyway' % bag_food(m))
        # Departure staging
        # FIRST (HQ order
        # 2026-12-09, the
        # .e11 trigger-order
        # fix): the
        # departure beat
        # scans and judges
        # staging BEFORE
        # any camp-circle
        # pick can leash
        # the field away --
        # .e10 judged
        # travel only after
        # a pick survived,
        # and at camp no
        # pick ever did, so
        # TRAVEL STAGE
        # never fired once.
        # Departure scan
        # (the owner's
        # tactics rewrite,
        # 2026-12-09): ONE
        # scan at home,
        # judged once by
        # _departure_pick --
        # the target and
        # the landing ring
        # come from the
        # scan, never from
        # a point fixed
        # before going out;
        # the free travel
        # leg is priced 0.
        # No travel trip
        # priced: the beat
        # falls through to
        # the standing post
        # rotation, which
        # walks and
        # re-scans.
        _dp, m = \
            _departure_sweep(m)
        if _dp is not None:
            _book_far(m, _dp)
            return
        # Every landing
        # dry (HQ urgent
        # dispatch
        # 2026-12-09,
        # spec 2): book
        # the stand where
        # the sweep ended
        # and wait there
        # -- the beat
        # does NOT fall
        # through to the
        # post rotation,
        # and no
        # targetless
        # outing burns
        # the tank into
        # a paid home
        # again.
        # Stand
        # reposition (HQ
        # dispatch
        # 2026-12-09,
        # .e20 fix 1):
        # the stand is
        # NEVER booked
        # at a far
        # landing -- the
        # sweep's last
        # stop (410,256)
        # beat him to
        # 17% within a
        # minute; far
        # landings are
        # scan-only.
        # First ride
        # the free
        # travel to
        # the staging
        # landing --
        # nearest the
        # scan_posts
        # anchor, where
        # the cluster
        # is, never
        # hard-wired
        # east (.e45) --
        # then book.
        _hw = _staging_landing(m)
        if _hw is not None \
                and cheb(
                    pos(m),
                    (_hw['x'],
                     _hw['y'])) > 2:
            # No-drag
            # guard (老大
            # order
            # 2026-12-09
            # 23:20, .e30
            # item 3):
            # before
            # riding back
            # to the
            # home
            # landing, the
            # field pick
            # prices from
            # where he
            # stands --
            # a priced
            # target in
            # range means
            # he does NOT
            # ride; the
            # stand books
            # HERE and
            # the stand
            # face engages
            # it next
            # beat.
            _ng = pick_target(
                m, scan_elites())
            # NO DRAG filter
            # truth (HQ
            # dispatch
            # 2026-12-11,
            # .e48): the pick
            # face filters
            # ban/affix, but
            # the priced-in-
            # range line
            # printed before
            # the afford /
            # expedition
            # verdict -- the
            # same beat then
            # logged SWEEP
            # DRY, a false
            # 'priced yet not
            # booked' picture
            # (850753). NO
            # DRAG now prints
            # only for a
            # target passing
            # EVERY filter;
            # a filtered pick
            # names its
            # filter instead.
            _ng_why = None
            if _ng is not None:
                if _nc_banned(
                        _ng.get(
                            'id')):
                    _ng_why = \
                        'NC ban'
                elif _affix_blocked(
                        _ng):
                    _ng_why = \
                        'affix block'
                elif not _booking_afford(
                        m, _ng,
                        pos(m)):
                    _ng_why = \
                        'booking afford'
                elif not _expedition_ok(
                        m, _ng)[0]:
                    _ng_why = \
                        'expedition budget'
            if _ng is not None \
                    and _ng_why:
                log('NO DRAG '
                    'FILTERED: '
                    'elite %s '
                    'picked in '
                    'range of %s '
                    'but dropped '
                    'by the %s '
                    'filter -- '
                    'not chaseable '
                    'this beat '
                    '(HQ dispatch '
                    '2026-12-11)'
                    % (_ng.get(
                        'id'),
                       pos(m),
                       _ng_why))
                _ng = None
            if _ng is not None:
                log('NO '
                    'DRAG: '
                    'elite '
                    '%s '
                    'priced '
                    'in '
                    'range '
                    'of %s '
                    '-- he '
                    'does '
                    'NOT '
                    'ride '
                    'back '
                    'to the '
                    'home '
                    'landing '
                    '%s; '
                    'the '
                    'stand '
                    'books '
                    'here '
                    '(老大 '
                    'order '
                    '2026-12-09 '
                    '23:20)'
                    % (_ng.get(
                        'id'),
                       pos(m),
                       (_hw['x'],
                        _hw['y'])))
            else:
                log('STAND '
                    'REPOSITION: '
                    'sweep dry '
                    '-- riding '
                    'the free '
                    'travel '
                    'back to '
                    '%s, the '
                    'landing '
                    'nearest '
                    'home, '
                    'before '
                    'standing; '
                    'far '
                    'landings '
                    'are '
                    'scan-only '
                    '(HQ '
                    'dispatch '
                    '2026-12-09)'
                    % ((_hw['x'],
                        _hw['y']),))
                _m2 = _do_travel(
                    m, _hw)
                if _m2:
                    m = _m2
        # Sweep-dry near-
        # field recheck (HQ
        # dispatch
        # 2026-12-11, .e71):
        # SWEEP DRY was
        # judged while a
        # near-field
        # non-triple elite
        # stood chaseable.
        # Before the dry
        # verdict, one
        # fresh scan: a
        # near, non-triple,
        # affordable foe
        # engages instead.
        _near = [
            _c for _c in
            scan_elites()
            if not _affix_blocked(
                _c)
            and not _nc_banned(
                _c.get('id'))
            and cheb(pos(m),
                     foe_pos(_c))
            <= int(CFG.get(
                'dry_recheck_r',
                170) or 170)]
        _np = pick_target(m, _near) \
            if _near else None
        # Dry direct book
        # (HQ dispatch
        # 2026-12-11, .e79):
        # SCAN showed 10
        # in-band, dry
        # still judged --
        # sweep and booking
        # scans decoupled.
        # A near (<=30)
        # non-triple foe
        # books direct,
        # afford face does
        # not veto him.
        # Bleed146 all paths
        if _np is not None and _booking_afford(m, _np, pos(m)):
            log('SWEEP DRY '
                'RECHECK: near-'
                'field elite %s '
                'at %d tiles is '
                'chaseable -- '
                'dry verdict '
                'void, engaging '
                '(HQ dispatch '
                '2026-12-11)'
                % (_np.get('id'),
                   cheb(pos(m),
                        foe_pos(
                            _np))))
            STATE['last_target'] \
                = _np.get('id')
            save_state()
            engage(m, _np)
            return
        # Eat128 dry stand
        STATE['dry_n'] = STATE.get('dry_n', 0) + 1
        if hp_pct(m) < 0.90 and bag_food(m) > 0:
            log('DRY EAT hp %.0f%% eat to 95%%' % (hp_pct(m) * 100))
            _m2, _ok = eat_until(m, 0.95, 300, recover=True)
            if _m2:
                m = _m2
            log('DRY EAT DONE hp %.0f%% rescan book' % (hp_pct(m) * 100))
        elif STATE['dry_n'] >= 3:
            log('BLOCKER dry stand 3 beats no eat no book hp %.0f%%' % (hp_pct(m) * 100))
        # Anchor157 migrate
        _anch = _staging_anchor()
        if cheb(pos(m), _anch) > 45:
            log('DRY MIGRATE AP150 camp dry to %s' % (_anch,))
            return m
            _wps=[w for w in (m.get('waypoints') or []) if w.get('open') and w.get('x') is not None]
            if _wps:
                _w=min(_wps, key=lambda w: cheb((w['x'],w['y']), _anch))
                STATE['far_target']={'tid':0,'wp':[_w['x'],_w['y']],'at':time.time()}
                save_state()
                _do_travel(m,_w)
                return
        STATE['sweep_stand'] \
            = {'pos': list(
                   pos(m)),
               'day':
                   time.strftime(
                       '%Y%m%d')}
        save_state()
        log('DEPARTURE '
            'SWEEP DRY: '
            'every open + '
            'free landing '
            'scanned, no '
            'chaseable '
            'elite -- '
            'standing at '
            '%s to wait '
            '(HQ urgent '
            'dispatch '
            '2026-12-09)'
            % (pos(m),))
        return
    else:
        # Field float watch
        # (HQ defect order
        # 2026-12-08): a
        # float at <= 2 in
        # the field is
        # reported to HQ
        # on the same
        # 1800 s throttle
        # -- the next
        # home price must
        # never find him
        # at 0 again. A
        # report only; the
        # beat runs on.
        _coins = m.get(
            'coins') or 0
        if _coins <= 2 \
                and time.time() - (
                    STATE.get(
                        'float_alert_at')
                    or 0) > 1800:
            STATE[
                'float_alert_at'] \
                = time.time()
            save_state()
            alert('FLOAT FIELD: '
                  '2063 holds '
                  '%d coins '
                  '(<= 2) in '
                  'the field '
                  '-- one home '
                  'price from '
                  'stranded; '
                  'HQ to fund '
                  'the line '
                  '(HQ defect '
                  'order '
                  '2026-12-08)'
                  % _coins)
        # Return-now order
        # (HQ defect order
        # 2026-12-08): a
        # lost target or a
        # leash abandon in
        # engage() sends
        # him HOME on the
        # next beat, not
        # onward to the
        # next post.
        if STATE.pop(
                'return_now',
                None):
            save_state()
            # Eat first (the
            # first principle):
            # the return's
            # reason is the
            # leash / the lost
            # target, never
            # healing -- but
            # no return leg
            # starts on a
            # low bar when
            # his bag carries
            # the heal: he
            # eats on the
            # spot, then the
            # leg runs.
            if hp_pct(m) < 0.90:
                _m2, _ok = \
                    eat_until(
                        m, 0.90,
                        300,
                        recover=True)
                if _m2:
                    m = _m2
            log('RETURN NOW: '
                'the last '
                'engage ended '
                'lost/leashed '
                '-- going '
                'home')
            go_home(m)
            return
        # Field rhythm (spec 7).
        if bag_food(m) <= 5 or \
                (m.get('ap') or 0) \
                < 40:
            go_home(m)
            return
    gate = xp_gate(m)
    if gate == 'cap':
        log('xp policy cap '
            'reached -- line '
            'stopped, awaiting '
            'HQ')
        return
    if gate == 'hardline':
        if CFG.get('xp_policy',
                   'C') == 'C':
            # Policy C: one
            # alert frame per
            # episode (the
            # stamp in
            # xp_gate marks
            # the start);
            # later held
            # cycles log
            # only.
            _hs_at = STATE.get(
                'hardline_since')
            if _hs_at \
                    and _hs_at \
                    != STATE.get(
                        'hardline_alerted_at'):
                STATE[
                    'hardline_alerted_at'] \
                    = _hs_at
                save_state()
                alert('XP HARD LINE: '
                      '>= 80% of level '
                      '-- no new elite '
                      'opened (policy '
                      'C, park Lv20; '
                      'the burn '
                      'segment is '
                      "HQ's to fire)")
            else:
                log('xp hard line '
                    'stands (policy '
                    'C) -- held')
        else:
            alert('XP HARD LINE: '
                  '>= 80% of level -- '
                  'no new elite '
                  'opened (spec 8)')
        return
    if (m.get('ap') or 0) < 60:
        return
    # Scan rotation (spec 1):
    # the hunt query centres on
    # HIM, so the posts are
    # places he stands: the
    # near-field list (HQ
    # order 2026-12-09, .e26:
    # short fights near the
    # posts) -- forest west
    # mouth first, camp,
    # forest north; CFG
    # scan_posts overrides.
    posts = CFG.get(
        'scan_posts',
        [[156, 251], [268, 264],
         [300, 205]])
    # Camp departure
    # staging anchor
    # (HQ dispatch
    # 2026-12-11, .e52):
    # the sweep stop
    # order already
    # tours the anchor
    # landing first
    # (.e46), but the
    # rotation post
    # index persisted
    # across outings --
    # a camp departure
    # staged east
    # (307,256) and
    # swept dry while
    # the north post
    # headed scan_posts.
    # A departure from
    # camp/home resets
    # the rotation to
    # the scan_posts
    # head: the first
    # staging stop is
    # the cluster post,
    # every outing.
    if at_home(m) \
            or cheb(pos(m),
                    CAMP) <= 2:
        if STATE.get(
                'post_idx'):
            STATE['post_idx'] = 0
            save_state()
            log('CAMP '
                'DEPARTURE '
                'STAGING: '
                'rotation '
                'reset to the '
                'scan_posts '
                'head %s -- '
                'the first '
                'staging stop '
                'is the '
                'cluster post '
                '(HQ dispatch '
                '2026-12-11)'
                % (tuple(
                    posts[0]),))
    idx = STATE.get(
        'post_idx', 0) % len(posts)
    post = tuple(posts[idx])
    # A booked far
    # target pins his
    # post to its
    # staging (HQ order
    # 2026-12-09, .e12):
    # standing on the
    # landing, the
    # rotation does not
    # walk him away
    # from the foe he
    # travelled for.
    _ft = STATE.get(
        'far_target') or {}
    if _ft.get('wp') \
            and cheb(pos(m),
                     tuple(
                         _ft['wp'])) \
            <= 2:
        post = tuple(
            _ft['wp'])
    _wp_refresh(m)
    if cheb(pos(m), post) > 2:
        # Travel before
        # walking (HQ order
        # 2026-12-09): a
        # post change is a
        # field change --
        # if a staging
        # waypoint serves
        # the post, travel
        # there and walk
        # only the rest.
        _st = _travel_stage(
            m, post)
        if _st is not None:
            m = _do_travel(
                m, _st)
    if cheb(pos(m), post) > 2:
        # Rotation afford
        # gate (HQ dispatch
        # 2026-12-10, .e39
        # item 1; RETURN
        # BLEED #15): the
        # reposition walk
        # prices whole --
        # the walk to the
        # post plus the
        # return reserve
        # (walk-home from
        # the post + buffer)
        # -- and a tank that
        # cannot cover it
        # does NOT walk: he
        # holds where he
        # stands (the scan
        # below still runs
        # from here) and
        # regens, or the
        # free travel above
        # already carried
        # him. The ungated
        # walk burned AP
        # 74 -> 20 over ~120
        # tiles after a
        # refused booking
        # and flipped to a
        # paid home.
        _rot_walk = cheb(
            pos(m), post)
        # Rotate return
        # price (HQ
        # dispatch
        # 2026-12-11, .e73):
        # walk-home was
        # double-counted --
        # the return leg
        # prices the
        # cheapest road
        # (paid home AP 0
        # within float,
        # free-home tail),
        # the same
        # _return_price
        # every other face
        # reads.
        _rot_home = \
            _return_price(
                m, {'x': post[0],
                    'y': post[1]})
        _rot_line = _rot_walk \
            + _rot_home \
            + int(CFG.get(
                'rotate_reserve_buffer',
                20) or 20)
        if (m.get('ap') or 0) \
                >= _rot_line:
            m = walk_to(
                m, post,
                arrive=2)
        else:
            log('ROTATE HELD: '
                'the walk to '
                'post %s prices '
                '%d (walk %d + '
                'walk-home %d '
                '+ buffer) '
                'against ap %s '
                '-- holding '
                'here to regen, '
                'no walking '
                'reposition he '
                'cannot afford '
                'to return '
                'from (HQ '
                'dispatch '
                '2026-12-10)'
                % (post,
                   _rot_line,
                   _rot_walk,
                   _rot_home,
                   m.get('ap')))
    foes = scan_elites()
    _wp_refresh(m)
    _far_ok = False
    t = pick_target(m, foes)
    if not t:
        _anch = _staging_anchor()
        if cheb(pos(m), _anch) > 45:
            if time.time() - (STATE.get('migrate_at') or 0) < 600 and str(STATE.get('migrate_anchor')) == str(_anch):
                log('MIGRATE WALK to anchor %s' % (_anch,))
                step_toward(m, _anch)
                return
            STATE['migrate_at'] = time.time(); STATE['migrate_anchor'] = list(_anch); save_state()
            log('DRY MIGRATE AP150 to anchor %s' % (_anch,))
            if (m.get('ap') or 0) < 150:
                return m
            step_toward(m, _anch)
            log('DRY MOVE to anchor %s' % (_anch,))
            _m2 = me(); log('MOVE VERIFY pos %s' % (pos(_m2),))
            return
            if cheb(pos(m), CAMP) > 2:
                act({'action': 'home'})
                m = me()
            _wps=[w for w in (m.get('waypoints') or []) if w.get('open') and w.get('x') is not None]
            if _wps:
                _w=min(_wps, key=lambda w: cheb((w['x'],w['y']), _anch))
                STATE['far_target']={'tid':0,'wp':[_w['x'],_w['y']],'at':time.time()}
                save_state()
                _do_travel(m,_w)
            return
        STATE['post_idx'] = \
            idx + 1
        save_state()
        return
    # The far-approach
    # judgement (HQ order
    # 2026-12-09, .e12):
    # the booked far
    # target, judged from
    # its own staging
    # post BEFORE the
    # leash can end the
    # beat -- the
    # expedition budget
    # passes, the foe
    # stands in for the
    # pick and the
    # standard AP reserve
    # is superseded by
    # the budget for it;
    # the budget fails,
    # he HOLDS at the
    # post and regens --
    # never a mid-way
    # burn.
    _ft = STATE.get(
        'far_target') or {}
    _ff = None
    if _ft.get('tid') \
            is not None:
        for _c in foes:
            if _c.get('id') \
                    == _ft.get(
                        'tid'):
                _ff = _c
                break
    # Target-lock freshness
    # + distance cap (HQ
    # dispatch
    # 2026-12-11, .e69):
    # a stale far_target
    # lock never released
    # and he stared at a
    # far foe beat after
    # beat. A lock older
    # than the fresh
    # window, or a foe
    # beyond the lock
    # distance cap,
    # releases; the pick
    # re-judges fresh.
    if _ff is not None:
        _lock_age = \
            time.time() - (
                _ft.get('at')
                or time.time())
        _lock_dist = cheb(
            pos(m), foe_pos(_ff))
        if _lock_age > int(
                CFG.get(
                    'target_lock_fresh_s',
                    1800) or 1800) \
                or _lock_dist \
                > int(CFG.get(
                    'target_lock_max_dist',
                    170) or 170):
            log('TARGET LOCK '
                'STALE: far '
                'target %s age '
                '%ds dist %d '
                '-- releasing '
                'the lock, '
                're-picking '
                'fresh (HQ '
                'dispatch '
                '2026-12-11)'
                % (_ft.get('tid'),
                   int(_lock_age),
                   _lock_dist))
            STATE.pop(
                'far_target',
                None)
            save_state()
            _ft = {}
            _ff = None
    if _ff is not None \
            and _ft.get('wp') \
            and cheb(pos(m),
                     tuple(
                         _ft['wp'])) \
            > 5:
        # Travel first (HQ
        # dispatch
        # 2026-12-10, .e38
        # item 1): the book
        # stands but he is
        # not at its
        # landing -- the
        # approach prices
        # and walks the
        # landing -> target
        # segment, so he
        # rides to the
        # booked landing
        # before any
        # approach beat,
        # never the post ->
        # foe haul the bleed
        # budget kept
        # refusing.
        _wpd = None
        for _w in (m.get(
                'waypoints')
                or []):
            if (_w.get('x'),
                    _w.get('y')) \
                    == tuple(
                        _ft['wp']) \
                    and _w.get(
                        'open'):
                _wpd = _w
                break
        if _wpd is not None \
                and cheb(
                    tuple(
                        _ft['wp']),
                    foe_pos(_ff)) \
                < cheb(pos(m),
                       foe_pos(
                           _ff)):
            log('FAR TRAVEL '
                'FIRST: booked '
                'target %s '
                'stands %d '
                'tiles from '
                'its landing '
                '%s and %d '
                'from here -- '
                'riding to the '
                'landing '
                'before the '
                'approach (HQ '
                'dispatch '
                '2026-12-10)'
                % (_ff.get('id'),
                   cheb(tuple(
                       _ft['wp']),
                       foe_pos(
                           _ff)),
                   tuple(
                       _ft['wp']),
                   cheb(pos(m),
                        foe_pos(
                            _ff))))
            _do_travel(m, _wpd)
            return
    if _ff is not None \
            and _ft.get('wp') \
            and cheb(pos(m),
                     tuple(
                         _ft['wp'])) \
            <= 5:
        # Refresh lock at
        # the beat level
        # (the owner's
        # tactics rewrite,
        # 2026-12-09): the
        # booked foe's
        # position is
        # re-stamped from
        # THIS scan every
        # beat -- the
        # approach never
        # prices a stale
        # coordinate.
        if _ft.get('foe') \
                != list(foe_pos(
                        _ff)):
            _ft['foe'] = list(
                foe_pos(_ff))
            STATE[
                'far_target'] \
                = _ft
            save_state()
        _okx, _need, _wk, \
            _rt = \
            _expedition_ok(
                m, _ff)
        if _okx:
            log('EXPEDITION '
                'APPROACH: far '
                'target %s '
                'priced whole '
                '-- walk %d + '
                'gate + return '
                '%d AP inside '
                'the tank '
                '(need %d) -- '
                'the leash '
                'does not end '
                'this (HQ '
                'order '
                '2026-12-09)'
                % (_ff.get('id'),
                   _wk, _rt,
                   _need))
            t = _ff
            _far_ok = True
        else:
            log('EXPEDITION '
                'HOLD: far '
                'target %s '
                'needs %d AP '
                'whole (walk '
                '%d, return '
                '%d), tank '
                'holds %s -- '
                'holding at '
                'the post to '
                'regen, no '
                'half-way burn '
                '(HQ order '
                '2026-12-09)'
                % (_ff.get('id'),
                   _need, _wk,
                   _rt,
                   m.get('ap')))
            return
    elif _ff is None \
            and _ft.get(
                'tid') is not None:
        # Landing re-pick
        # (the owner's
        # tactics rewrite,
        # 2026-12-09): the
        # booked target is
        # NOT in the
        # landing scan --
        # the book clears
        # and the pick
        # re-runs from the
        # landing on the
        # standing pick
        # below (nearest
        # in-band from
        # where he
        # stands), never a
        # walk to the
        # departure-time
        # coordinates.
        log('LANDING '
            'REPICK: booked '
            'target %s is '
            'not in the '
            'landing scan '
            '-- the book '
            'clears, the '
            'pick re-runs '
            'from the '
            'landing (the '
            "owner's tactics "
            'rewrite, '
            '2026-12-09)'
            % _ft.get('tid'))
        STATE.pop(
            'far_target', None)
        save_state()
    if not _far_ok \
            and _foe_leash_out(
                t):
        # The leash feeds
        # the departure
        # judgement FIRST
        # (HQ order
        # 2026-12-09, .e11;
        # the scan-first
        # rewrite,
        # 2026-12-09): if a
        # priced travel
        # trip serves from
        # where he stands,
        # travel to the
        # landing and
        # re-pick there --
        # the leash is an
        # input, never
        # the ending.
        _sp = _departure_pick(
            m, foes)
        if _sp is not None:
            log('DEPARTURE '
                'PICK (leash '
                'feed): elite '
                '%s priced '
                'from a '
                'landing -- '
                'travelling '
                'instead of '
                'leashing '
                'out (the '
                "owner's "
                'tactics '
                'rewrite, '
                '2026-12-09)'
                % (_sp[0].get(
                    'id'),))
            # Booking
            # discipline (HQ
            # supplement order
            # 2026-12-10), the
            # same two gates
            # as _book_far: no
            # re-book of an
            # already-booked
            # target, and the
            # affordability
            # gate before any
            # book or travel.
            _ft2 = STATE.get(
                'far_target') \
                or {}
            if _ft2.get(
                    'tid') \
                    == _sp[0].get(
                        'id'):
                return
            if not _booking_afford(
                    m, _sp[0],
                    (_sp[1]['x'],
                     _sp[1]['y'])):
                return
            STATE['far_target'] \
                = {'tid':
                   _sp[0].get(
                       'id'),
                   'wp': [_sp[1][
                       'x'],
                       _sp[1][
                           'y']],
                   'foe': list(
                       foe_pos(
                           _sp[0]))}
            save_state()
            _do_travel(
                m, _sp[1])
            return
        # Pick-side leash
        # (HQ defect order
        # 2026-12-08): a
        # target that
        # stands beyond
        # 60 of EVERY
        # post is never
        # chased at all;
        # the rotation
        # moves on (the
        # same elite may
        # be in-leash
        # from another
        # post).
        log('LEASH PICK: '
            'target %s '
            'stands %d '
            'tiles from '
            'the nearest '
            'post (> %d) '
            '-- not '
            'chased'
            % (t.get('id'),
               _post_dist(
                   foe_pos(t)),
               int(CFG.get(
                   'near_trip_cap',
                   45) or 45)))
        STATE['post_idx'] = \
            idx + 1
        save_state()
        return
    if _far_ok:
        # The expedition
        # budget already
        # priced this foe
        # whole (HQ order
        # 2026-12-09, .e12)
        # -- the standard
        # reserve does not
        # re-judge it.
        _ok = True
        _out = _home = 0
        _line = 0
    else:
        _ok, _out, _home, \
            _line = \
            _ap_reserve(m, t)
    if not _ok:
        # AP reserve (HQ
        # defect order
        # 2026-12-08): the
        # tank does not
        # cover out +
        # home + the
        # engage gate --
        # no departure,
        # no re-lock. A
        # tank under the
        # walk home from
        # HERE + buffer
        # goes home now;
        # otherwise he
        # holds at the
        # post and regens
        # (the standing
        # low-AP stand).
        _here = _return_price(
            m, {'x': pos(m)[0],
                'y': pos(m)[1]})
        _buf = CFG.get(
            'ap_home_buffer',
            30)
        log('AP RESERVE: '
            'ap %s < line '
            '%s (out %s + '
            'home %s + '
            'gate) for '
            'target %s -- '
            'not locked'
            % (m.get('ap'),
               _line, _out,
               _home,
               t.get('id')))
        if (m.get('ap')
                or 0) < _here \
                + _buf:
            STATE[
                'return_now'] \
                = True
            save_state()
            log('RESERVE '
                'HOME: ap '
                '%s < '
                'walk-home '
                '%s + buffer '
                '%s -- going '
                'home while '
                'he still can'
                % (m.get('ap'),
                   _here, _buf))
        return
    STATE['last_target'] = \
        t.get('id')
    save_state()
    if CFG.get('xp_policy',
               'C') == 'C' \
            and _xp_cross_block(
                m, t):
        return
    # Travel staging for
    # the approach (HQ
    # order 2026-12-09): a
    # far target is
    # travelled at, not
    # walked at -- after
    # the landing the
    # next beat re-scans
    # from the staging
    # post and re-locks.
    if cheb(pos(m),
            foe_pos(t)) > 45:
        _st = _travel_stage(
            m, foe_pos(t))
        if _st is not None:
            _do_travel(m, _st)
            return
    engage(m, t)


def main():
    global KEY, CFG
    with open(CRED) as f:
        KEY = json.load(f)[
            'api_key']
    try:
        with open(CONFIG_F) as f:
            CFG = json.load(f)
    except Exception:
        CFG = {}
    load_state()
    log('elite2063 driver '
        'starting, version',
        DRIVER_VERSION)
    if not ownership_check():
        sys.exit(2)
    while True:
        # Beat watchdog
        # (HQ dispatch
        # 2026-12-11, .e76):
        # first beat froze
        # silent 5 min
        # after heartbeat.
        # A beat over the
        # cap is interrupted
        # and logged, never
        # a silent freeze.
        try:
            import signal as _sig
            def _beat_timeout(
                    _s, _f):
                raise TimeoutError(
                    'beat cap')
            _sig.signal(
                _sig.SIGALRM,
                _beat_timeout)
            _sig.alarm(int(
                CFG.get(
                    'beat_cap_s',
                    900) or 900))
        except Exception:
            pass
        try:
            cycle()
        except TimeoutError:
            # Beat cap (HQ
            # dispatch
            # 2026-12-11,
            # .e85): cap
            # fired mid-
            # fight, hero
            # left in
            # contact. Cap
            # raised; the
            # timeout is a
            # logged beat
            # end, never a
            # crash.
            log('BEAT CAP: '
                'beat ended '
                'at the cap, '
                'next beat '
                're-judges '
                'fresh (HQ '
                'dispatch '
                '2026-12-11)')
        except Exception as e:
            log('cycle error:', e)
        finally:
            try:
                import signal as _sig
                _sig.alarm(0)
            except Exception:
                pass
        time.sleep(CFG.get(
            'tick_s', 30))


if __name__ == '__main__':
    main()
