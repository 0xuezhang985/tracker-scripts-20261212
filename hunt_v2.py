"""hunt_v2 -- the trackers' hunting phase, rewritten small.

Replaces tracker_loop's P1 (the field phase) for the heroes named in
config hunt_v2.heroes; every other hero, and every other phase (P2 strip,
P3 the xp shed by dying, P4 re-gear, P5 nests of the old loop), runs the
old code unchanged. Start it with tracker_v2.py, not tracker_loop.py.

The rules, in order (the owner, 2026-12-12):
  1. Hold the level: before any fight, if the progress plus the most one
     fight could bring reaches the strip line, go to P2/P3 and shed xp
     the old way. A fight that would cross the level is never opened.
  2. Elites first: any elite in the band (default level-5 .. level), the
     nearest by the real route, walking or by a free waypoint.
  3. Nests: a nest in its band near the hero is fought (round by round).
  4. Otherwise ordinary creatures, where they stand thickest: the hero's
     own spot if it is thick enough, else the thickest spot among the
     posts (waypoints of the band's rings, his anchors). In it, the one
     with the fewest others round it, struck the moment he gets there
     (an idle hero is fallen on by every creature within 3 tiles); none
     in reach, on to the next post.
  5. Free waypoints first: the east waypoint is always free, the other
     sides while today's free trips last, home while its free trips last;
     a paid hop only with hunt_v2.paid_hops on.
  6. Food: at camp every kind of food the tribe store holds goes into the
     bag, pack_each of each kind, pack_total in all.
"""
import time

import tracker_loop as T

# Defaults; tracker_loop_config.json may override any of them in a
# "hunt_v2": {...} block (and per hero in heroes.<id>.hunt_v2).

DEFAULTS = {
    'heroes': [347, 350],
    # bands, as levels under / over the hero's own
    'elite_below': 5,      # rare hide 60% from elites down to 5 below
    'elite_above': 0,      # "take one only at or below your level"
    'nest_below': 2,
    'nest_above': 1,
    'normal_below': 2,
    'normal_above': 2,
    # reach, in tiles of the route (walk + walk from a landing)
    'elite_reach': 160,
    'nest_reach': 60,
    'normal_reach': 120,
    # thickness
    'dense_r': 14,         # radius counted round a spot
    'dense_here': 5,       # this many in band round the hero: hunt here
    'crowd_cost': 15,      # tiles a creature standing by the target costs
    'scan_ttl_s': 90,      # a post's count is trusted this long
    # fighting
    'rounds': 3,
    'elite_hp': 0.9,       # health to open an elite / a nest
    'eat_at': 0.6,
    'eat_to': 0.9,
    'retreat_hp': 0.3,
    'fight_tries': 12,     # attack acts on one target before giving up
    'skip_s': 1800,        # a target given up is skipped this long
    # level hold
    'xp_bonus': 0.35,      # xp bonus assumed until a fight is measured
    'cap_line': 0.97,      # never open a fight whose estimate passes this
    # home
    'depart_hp': 0.9,
    'depart_ap': 0.6,      # of ap_max
    'home_ap': 30,         # go home at or under this much ap
    'pack_each': 10,
    'pack_total': 40,
    # travel
    'paid_hops': False,
    'hop_saves': 25,       # a hop is taken only if it saves this many tiles
    'tribe_tag': 'ACH',
}

FOODS = ['feast', 'oath_banquet', 'rations', 'bone_broth', 'bear_cake',
         'herb_loaf', 'frost_bread', 'marrow_bread', 'meat_pie', 'stew',
         'fried_scorpion', 'bread_soup', 'antler_soup', 'veggie_soup',
         'skewer', 'hunter_sandwich', 'corn_wrap', 'pie', 'tusk_broth',
         'bread', 'roast', 'corn_cake', 'pumpkin', 'corn', 'carrot',
         'bandage', 'gel_bandage']

RINGS = [30, 72, 128, 180, 224, 252, 363]
RING_NAMES = ['camp', 'meadow', 'forest', 'highlands', 'ashlands',
              'ruins', 'thornmarch']
C = 256


def cfg(uid=None):
    out = dict(DEFAULTS)
    out.update(T.CFG.get('hunt_v2') or {})
    if uid is not None:
        out.update(((T.CFG.get('heroes') or {}).get(str(uid)) or {})
                   .get('hunt_v2') or {})
    return out


def mine(uid):
    """Whether this hero hunts the new way."""
    c = cfg()
    return c.get('on', True) and int(uid) in [int(u) for u in c['heroes']]


def log(uid, msg):
    T.log('hero%s V2 %s' % (uid, msg))


# ------------------------------------------------------------- pure helpers

def cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def ring_of(x, y):
    d = ((x - C) ** 2 + (y - C) ** 2) ** 0.5
    for i, r in enumerate(RINGS):
        if d < r:
            return i
    return len(RINGS) - 1


def band(m, below, above):
    lvl = m.get('level') or 1
    return max(1, lvl - below), lvl + above


def in_band(mob, lo, hi):
    lvl = mob.get('level', mob.get('lvl'))
    return lvl is not None and lo <= lvl <= hi


def fight_xp(m, level, elite=False, mobs=1, bonus=0.35):
    """What one fight could bring: the server's kill xp, level x 12, x3 an
    elite, times (1 + the hero's bonus), for each creature in it."""
    return level * 12 * (3 if elite else 1) * (1 + bonus) * mobs


def progress(m):
    try:
        need = float(m.get('xp_next') or 0)
        return float(m.get('xp')) / need if need > 0 else None
    except (TypeError, ValueError):
        return None


def crosses(m, est, line):
    """True when a fight worth est would take the progress to the line."""
    p = progress(m)
    if p is None:
        return True
    return p + est / float(m.get('xp_next') or 1) >= line


def free_hops(m):
    """(free waypoint trips left today, free home trips left today)."""
    wp = m.get('waypoint_trips') or {}
    home = m.get('home') or {}
    wl = wp.get('free_left') if isinstance(wp, dict) else None
    hl = home.get('free_left') if isinstance(home, dict) else None
    return (5 if wl is None else int(wl), 0 if hl is None else int(hl))


def waypoints(m):
    out = []
    for w in m.get('waypoints') or []:
        try:
            out.append({'ring': w['ring'], 'side': w['side'],
                        'x': int(w['x']), 'y': int(w['y'])})
        except (KeyError, TypeError, ValueError):
            continue
    return out


def at_origin(m, ws):
    """Where a waypoint trip may start: the camp, or 2 tiles of a waypoint."""
    if m.get('ring') == 'camp':
        return True
    p = (m.get('x'), m.get('y'))
    return any(cheb(p, (w['x'], w['y'])) <= 2 for w in ws)


def route(m, dest, c, far=None):
    """The cheapest way to dest in tiles walked: walking, or (at an origin)
    a free waypoint hop, or a free trip home and a free hop from the camp.
    Returns (tiles, plan) with plan None for walking, or
    {'home': bool, 'ring': name, 'side': side}."""
    here = (m.get('x'), m.get('y'))
    best = (cheb(here, dest), None)
    ws = waypoints(m)
    wl, hl = free_hops(m)
    reached = far if far is not None else len(RING_NAMES)
    for w in ws:
        ri = RING_NAMES.index(w['ring']) if w['ring'] in RING_NAMES else 99
        if ri > reached:
            continue
        free = w['side'] == 'east' or wl > 0
        if not free and not c['paid_hops']:
            continue
        land = cheb((w['x'], w['y']), dest)
        if at_origin(m, ws) and (here[0], here[1]) != (w['x'], w['y']):
            if land + c['hop_saves'] < best[0]:
                best = (land, {'home': False, 'ring': w['ring'],
                               'side': w['side']})
        elif hl > 0 and land + c['hop_saves'] < best[0]:
            best = (land, {'home': True, 'ring': w['ring'],
                           'side': w['side']})
    return best


def thickest(mobs, lo, hi, r, skip=()):
    """The spot with the most creatures in band within r of it (8-tile
    cells, each counted with its neighbours). Returns (count, (x, y))."""
    cells = {}
    for mb in mobs:
        if not in_band(mb, lo, hi) or str(mb.get('id')) in skip:
            continue
        k = (mb['x'] // 8, mb['y'] // 8)
        cells.setdefault(k, []).append((mb['x'], mb['y']))
    best = (0, None)
    span = max(1, r // 8)
    for (cx, cy) in cells:
        pts = []
        for dx in range(-span, span + 1):
            for dy in range(-span, span + 1):
                pts += cells.get((cx + dx, cy + dy), [])
        if len(pts) > best[0]:
            sx = sum(p[0] for p in pts) // len(pts)
            sy = sum(p[1] for p in pts) // len(pts)
            best = (len(pts), (sx, sy))
    return best


def pack_plan(bag, store, each, total, foods=FOODS):
    """Every kind of food the store holds, up to each of each kind (what
    the bag holds counts), total in all, the strongest first."""
    have = sum(bag.get(f) or 0 for f in foods)
    plan = {}
    for f in foods:
        if have >= total:
            break
        take = min(each - (bag.get(f) or 0), store.get(f) or 0,
                   total - have)
        if take > 0:
            plan[f] = take
            have += take
    return plan


def plain(mb):
    """An ordinary wild creature: no nest, no boss, no guardian."""
    return not (mb.get('nest') is not None or mb.get('boss')
                or mb.get('guardian') or mb.get('world_boss'))


# ------------------------------------------------------------- reads

def elites_seen(uid, m, lo, hi):
    """Elites in band: the tracker's own three (anywhere), the hunt's
    elite list (in band), the around list."""
    out = {}
    hunt = (m.get('around') or {}).get('hunt') or {}
    for e in ((hunt.get('tracked') or {}).get('elites') or []):
        out[str(e.get('id'))] = e
    if hunt.get('elite'):
        out[str(hunt['elite'].get('id'))] = hunt['elite']
    r = T.call('GET', '/world/hunt?unit=%s&elite=1&min=%d&max=%d&limit=20'
               % (uid, lo, hi), tries=1) or {}
    for e in r.get('creatures') or []:
        out[str(e.get('id'))] = e
    return [e for e in out.values()
            if e.get('elite') and plain(e) and in_band(e, lo, hi)
            and e.get('x') is not None and not e.get('corrupted')]


def nests_seen(m, lo, hi):
    out = []
    for t in (m.get('around') or {}).get('things') or []:
        if t.get('type') == 'nest' and in_band(t, lo, hi) \
                and (t.get('standing') or 0) > 0:
            out.append(t)
    return out


_POSTS = {}


def post_mobs(at):
    """The creatures round a post (the watchers' square, 112 tiles), kept
    scan_ttl_s; in the mist rings only those near a player show."""
    k = (at[0] // 16, at[1] // 16)
    hit = _POSTS.get(k)
    if hit and time.time() - hit[0] < cfg()['scan_ttl_s']:
        return hit[1]
    r = T.call('GET', '/world/state?at=%d,%d' % at, tries=1) or {}
    mobs = [{'id': mb.get('id'), 'kind': mb.get('kind'),
             'level': mb.get('lvl'), 'x': mb.get('x'),
             'y': mb.get('y'), 'nest': mb.get('nest'),
             'boss': mb.get('boss'), 'elite': mb.get('elite')}
            for mb in r.get('mobs') or [] if mb.get('x') is not None]
    _POSTS[k] = (time.time(), mobs)
    return mobs


def posts(uid, m, lo, hi):
    """Where to look for a thick spot: the waypoints of the rings the band
    lives in, the hero's anchors, the hero himself."""
    hcfg = (T.CFG.get('heroes') or {}).get(str(uid)) or {}
    out = [(m.get('x'), m.get('y'))]
    for k in ('farm_anchor', 'death_anchor'):
        if hcfg.get(k):
            out.append(tuple(hcfg[k]))
    out += [tuple(a) for a in hcfg.get('alt_anchors') or []]
    out += [tuple(a['at']) for a in hcfg.get('verified_anchors') or []
            if a.get('at')]
    rings = band_rings(lo, hi)
    out += [(w['x'], w['y']) for w in waypoints(m) if w['ring'] in rings]
    seen, uniq = set(), []
    for p in out:
        k = (p[0] // 16, p[1] // 16)
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    return uniq


# the rings' creature levels (three layers a ring; LAYERS in the server)
RING_LEVELS = {'meadow': (1, 6), 'forest': (7, 18), 'highlands': (19, 32),
               'ashlands': (33, 46), 'ruins': (47, 60),
               'thornmarch': (60, 70)}


def band_rings(lo, hi):
    return [r for r, (a, b) in RING_LEVELS.items() if a <= hi and lo <= b]


# ------------------------------------------------------------- acts

def go(uid, m, dest, c, why):
    """Get to dest the cheapest way (free hops first), then walk."""
    tiles, plan = route(m, dest, c)
    if plan:
        if plan['home'] and m.get('ring') != 'camp':
            j = T.act(uid, {'action': 'home'})
            if j.get('error'):
                log(uid, 'home refused (%s) -- walking' % j.get('error'))
                return T.walk_to(uid, dest, arrive_r=1, why=why)
            m = T.me(uid) or m
        body = {'action': 'travel', 'to': plan['ring']}
        if plan['side'] != 'east':
            body['side'] = plan['side']
        j = T.act(uid, body)
        if j.get('error'):
            log(uid, 'travel %s %s refused (%s) -- walking'
                % (plan['ring'], plan['side'], j.get('error')))
        else:
            log(uid, 'travel %s %s (free) for %s'
                % (plan['ring'], plan['side'], why))
    return T.walk_to(uid, dest, arrive_r=1, why='v2 ' + why)


def skip(hs, tid, c):
    sk = {k: v for k, v in (hs.get('v2_skip') or {}).items()
          if time.time() - v < c['skip_s']}
    if tid is not None:
        sk[str(tid)] = time.time()
    hs['v2_skip'] = sk
    return sk


def skipped(uid, hs, c):
    sk = skip(hs, None, c)
    return set(sk) | T._banned(uid)


def heal(uid, m, c, line):
    if T.hpf(m) < line:
        m = T.eat_to_heal(uid, m, c['eat_to']) or m
    return m


def pack(uid, m):
    """kit_draw's replacement: every food the store holds (see pack_plan)."""
    if not T.at_home(m):
        return
    c = cfg(uid)
    try:
        if T._store_class(uid, m) != 'member':
            return
    except Exception:
        pass
    tribe = (T.call('GET', '/world/tribes/%s' % c['tribe_tag'])
             or {}).get('tribe') or {}
    store = tribe.get('store') or {}
    store = {k: (v if isinstance(v, int) else (v or {}).get('n', 0))
             for k, v in store.items()}
    foods = FOODS + sorted(k for k in store if k.startswith('dish_'))
    plan = pack_plan(m.get('bag') or {}, store, c['pack_each'],
                     c['pack_total'], foods)
    if plan:
        T._draw_tolerant(uid, plan, m)
        log(uid, 'packed %s' % plan)


# ------------------------------------------------------------- the phase

def fight(uid, hs, m, c):
    """One attack act on the booked target; True while the fight goes on."""
    f = hs.get('v2_fight')
    if not f:
        return False
    if f['tries'] >= c['fight_tries']:
        log(uid, 'gave up on %s %s after %d acts'
            % (f['what'], f['id'], f['tries']))
        skip(hs, f['id'], c)
        hs['v2_fight'] = None
        return False
    if T.hpf(m) < c['eat_at']:
        m = heal(uid, m, c, c['eat_at'])
        if T.hpf(m) < c['retreat_hp']:
            log(uid, 'health %.0f%% and nothing to eat -- home'
                % (T.hpf(m) * 100))
            hs['v2_fight'] = None
            T.go_home_camp(uid)
            return True
    if f['what'] == 'nest':
        n = nest_now(m, f['nest'])
        if not n:
            log(uid, 'nest %s gone or cleared' % f['nest'])
            hs['v2_fight'] = None
            return False
        f['id'] = n['creatures'][0]['id']
    if cheb((m['x'], m['y']), (f['x'], f['y'])) > 1:
        m = T.walk_to(uid, (f['x'], f['y']), arrive_r=1,
                      why='v2 to %s %s' % (f['what'], f['id'])) or m
    left = len(n['creatures']) if f['what'] == 'nest' else 1
    if crosses(m, fight_xp(m, f.get('level') or m.get('level') or 1,
                           f['what'] == 'elite', left, c['xp_bonus']),
               c['cap_line']):
        log(uid, 'the rest of %s %s could level him -- broken off'
            % (f['what'], f['id']))
        hs['v2_fight'] = None
        return False
    body = {'action': 'attack', 'target': f['id'], 'rounds': c['rounds']}
    if f['what'] == 'nest':
        body['nest'] = True
    xp0 = m.get('xp')
    j = T.act(uid, body) or {}
    f['tries'] += 1
    if j.get('error'):
        log(uid, 'attack %s %s refused: %s'
            % (f['what'], f['id'], j.get('error')))
        f['misses'] = f.get('misses', 0) + 1
        at = where(uid, m, f)
        if at and at != (f['x'], f['y']):
            f['x'], f['y'] = at
            return True
        if f['misses'] >= 2:
            skip(hs, f['id'], c)
            hs['v2_fight'] = None
            return False
        return True
    m2 = j.get('me') or {}
    if m2.get('xp') is not None and xp0 is not None \
            and m2.get('level') == m.get('level'):
        got = m2['xp'] - xp0
        if got > 0:
            hs['v2_xp_seen'] = max(hs.get('v2_xp_seen') or 0, got)
    if j.get('killed') or j.get('cleared') or j.get('won'):
        T.day_add('v2_' + f['what'], 1)
        log(uid, '%s %s down (%d acts)' % (f['what'], f['id'], f['tries']))
        hs['v2_fight'] = None
        hs['last_kill_at'] = time.time()
        return False
    return True


def nest_now(m, nid):
    """The nest as the around list shows it, with its creatures still
    standing, or None."""
    for t in (m.get('around') or {}).get('things') or []:
        if t.get('type') == 'nest' and str(t.get('id')) == str(nid):
            foes = [f for f in t.get('creatures') or [] if f.get('id')]
            if foes and (t.get('standing') or len(foes)) > 0:
                return dict(t, creatures=foes)
    return None


def where(uid, m, f):
    """Where a booked creature stands now (they roam), or None."""
    lvl = f.get('level') or m.get('level') or 1
    q = '/world/hunt?unit=%s&min=%d&max=%d&limit=20%s' % (
        uid, lvl, lvl, '&elite=1' if f['what'] == 'elite' else '')
    seen = list((T.call('GET', q, tries=1) or {}).get('creatures') or [])
    hunt = (m.get('around') or {}).get('hunt') or {}
    seen += (hunt.get('tracked') or {}).get('elites') or []
    for x in seen:
        if str(x.get('id')) == str(f['id']) and x.get('x') is not None:
            return (x['x'], x['y'])
    return None


def book(hs, what, mob, nest=None):
    hs['v2_fight'] = {'what': what, 'id': mob['id'], 'x': mob['x'],
                      'y': mob['y'], 'level': mob.get('level'),
                      'nest': nest, 'tries': 0, 'at': time.time()}


def pick(uid, hs, m, c):
    """Elite, then nest, then the thickest ordinary creatures. Books a
    fight or walks toward the thick spot; returns what it did."""
    sk = skipped(uid, hs, c)
    me_at = (m['x'], m['y'])
    line = c['cap_line']
    bonus = c['xp_bonus']
    # 1. elites
    lo, hi = band(m, c['elite_below'], c['elite_above'])
    best = None
    m = heal(uid, m, c, c['elite_hp'])
    whole = T.hpf(m) >= c['elite_hp']     # elites and nests at full health
    for e in (elites_seen(uid, m, lo, hi) if whole else []):
        if str(e['id']) in sk or T._in_ban_zone(uid, (e['x'], e['y'])):
            continue
        if crosses(m, fight_xp(m, e['level'], True, 1, bonus), line):
            continue
        tiles, _ = route(m, (e['x'], e['y']), c)
        if tiles <= c['elite_reach'] and (not best or tiles < best[0]):
            best = (tiles, e)
    if best:
        e = best[1]
        log(uid, 'elite %s %s Lv%s at %s,%s (%d tiles)'
            % (e.get('kind'), e['id'], e['level'], e['x'], e['y'], best[0]))
        book(hs, 'elite', e)
        if best[0] > 2:
            go(uid, m, (e['x'], e['y']), c, 'elite %s' % e['id'])
        return 'elite'
    # 2. nests
    lo, hi = band(m, c['nest_below'], c['nest_above'])
    for n in sorted(nests_seen(m, lo, hi) if whole else [],
                    key=lambda t: t.get('dist', 99)):
        if (n.get('dist') or 0) > c['nest_reach']:
            break
        foes = [f for f in n.get('creatures') or [] if f.get('id')]
        if not foes or str(n.get('id')) in sk:
            continue
        if crosses(m, fight_xp(m, n['level'], False, len(foes), bonus), line):
            continue
        f = dict(foes[0])
        f.setdefault('x', n['x'])
        f.setdefault('y', n['y'])
        log(uid, 'nest %s %s Lv%s at %s,%s, %d standing'
            % (n.get('kind'), n.get('id'), n['level'], n['x'], n['y'],
               len(foes)))
        book(hs, 'nest', f, nest=n.get('id'))
        return 'nest'
    # 3. ordinary creatures, where they stand thickest; the one to strike
    # is the one with the fewest others round it, and it is struck the
    # moment the hero gets there: an idle hero is fallen on by every
    # creature within 3 tiles (AGGRO), so it never stands in a clump
    lo, hi = band(m, c['normal_below'], c['normal_above'])
    if crosses(m, fight_xp(m, hi, False, 1, bonus), line):
        return None
    ok = lambda x: (plain(x) and not x.get('elite') and in_band(x, lo, hi)
                    and str(x.get('id')) not in sk
                    and not T._in_ban_zone(uid, (x['x'], x['y'])))
    r = T.call('GET', '/world/hunt?unit=%s&min=%d&max=%d&limit=20'
               % (uid, lo, hi), tries=1) or {}
    near = [x for x in r.get('creatures') or [] if ok(x)]
    crowd_src = list(post_mobs(me_at))
    cands = [x for x in near if cheb(me_at, (x['x'], x['y'])) <= c['dense_r']]
    if len(cands) < c['dense_here']:
        spot = None
        for p in posts(uid, m, lo, hi):
            mobs = [x for x in post_mobs(p) if ok(x)]
            n, at = thickest(mobs, lo, hi, c['dense_r'], sk)
            if not at:
                continue
            tiles, _ = route(m, at, c)
            if tiles > c['normal_reach']:
                continue
            score = n / (1.0 + tiles / 60.0)
            if not spot or score > spot[0]:
                spot = (score, n, at, tiles, p)
        if spot and spot[1] > len(cands):
            log(uid, 'thickest spot %s,%s: %d in Lv%d-%d (%d tiles)'
                % (spot[2][0], spot[2][1], spot[1], lo, hi, spot[3]))
            crowd_src += post_mobs(spot[4])
            cands = [x for x in post_mobs(spot[4]) if ok(x)
                     and cheb(spot[2], (x['x'], x['y'])) <= c['dense_r']]
    if not cands:
        cands = near
    if cands:
        target = calmest(m, cands, crowd_src, c)
        log(uid, 'strike %s Lv%s at %s,%s (%d others within 4)'
            % (target['id'], target['level'], target['x'], target['y'],
               crowd(target, crowd_src, m)))
        book(hs, 'normal', target)
        if cheb(me_at, (target['x'], target['y'])) > 1:
            go(uid, m, (target['x'], target['y']), c, 'to %s' % target['id'])
        return 'normal'
    # nothing in reach: on to the next post, never standing about
    ps = [p for p in posts(uid, m, lo, hi)[1:]
          if route(m, p, c)[0] <= c['normal_reach']
          and cheb(me_at, p) > c['dense_r']]
    if ps:
        i = (hs.get('v2_post') or 0) % len(ps)
        hs['v2_post'] = i + 1
        log(uid, 'nothing in Lv%d-%d near -- on to post %s,%s'
            % (lo, hi, ps[i][0], ps[i][1]))
        go(uid, m, ps[i], c, 'next post')
        return 'move'
    return None


def crowd(x, mobs, m):
    """The creatures round x (4 tiles) that could fall on the hero beside
    it: not x, not a nest's, not 5 or more levels under him."""
    floor = (m.get('level') or 1) - 5
    seen = set()
    n = 0
    for y in mobs:
        k = str(y.get('id'))
        if k == str(x.get('id')) or k in seen or y.get('nest') is not None:
            continue
        seen.add(k)
        if (y.get('level') or 0) > floor \
                and cheb((x['x'], x['y']), (y['x'], y['y'])) <= 4:
            n += 1
    return n


def calmest(m, cands, mobs, c):
    """The target cheapest by the route plus crowd_cost a neighbour."""
    return min(cands, key=lambda x: route(m, (x['x'], x['y']), c)[0]
               + c['crowd_cost'] * crowd(x, mobs, m))


def phase_p1(uid):
    if not mine(uid):
        return OLD_P1(uid)
    hs = T.STATE['heroes'][str(uid)]
    c = cfg(uid)
    if T._phase_halt(uid, hs):
        return
    m = T.me(uid)
    if not m or not T.pos_ok(m):
        return
    if not T.level_guard(uid, m):
        return
    if (m.get('hp') or 0) <= 0 or m.get('dead_until'):
        return
    # 1. hold the level
    p = progress(m)
    if p is None:
        T._xp_read_fault(uid, hs, m, 'V2 P1')
        return
    big = max(fight_xp(m, (m.get('level') or 1) + c['elite_above'], True,
                       1, c['xp_bonus']),
              fight_xp(m, (m.get('level') or 1) + c['nest_above'], False,
                       4, c['xp_bonus']),
              hs.get('v2_xp_seen') or 0)
    strip = T.CFG.get('strip_at', 0.80)
    if not hs.get('v2_fight') and crosses(m, big, strip):
        hs['p2_why'] = 'xp'
        hs['phase'] = 'P2'
        T.save_state()
        log(uid, 'xp %.1f%% + one fight %.1f%% reaches %.0f%% -- to P2/P3'
            % (p * 100, big / float(m['xp_next']) * 100, strip * 100))
        return
    if T.scatter_stacks(m, uid) >= (T.CFG.get('bag_scatter_max') or 18):
        hs['p2_why'] = 'bag'
        hs['phase'] = 'P2'
        T.save_state()
        log(uid, 'bag full -- to P2')
        return
    # 2. at home: mend, eat, pack, wait for points
    if T.at_home(m):
        hs['v2_fight'] = None
        worn = [g for g in (m.get('worn') or {}).values() if g]
        if any(g.get('broken') or (g.get('durability') is not None
               and g.get('durability_max')
               and g['durability'] / float(g['durability_max'])
               < (T.CFG.get('durability_floor') or 0.5)) for g in worn):
            T.mend_pass(uid, m)
            m = T.me(uid) or m
        m = heal(uid, m, c, c['depart_hp'])
        pack(uid, m)
        ap_max = m.get('ap_max') or 0
        if T.hpf(m) < c['depart_hp'] or (ap_max and (m.get('ap') or 0)
                                          < c['depart_ap'] * ap_max):
            return
        log(uid, 'departs: hp %.0f%%, ap %s/%s'
            % (T.hpf(m) * 100, m.get('ap'), ap_max))
    elif (m.get('ap') or 0) <= c['home_ap'] and not hs.get('v2_fight'):
        log(uid, 'ap %s -- home' % m.get('ap'))
        T.go_home_camp(uid)
        return
    # 3. a fight going on
    if fight(uid, hs, m, c):
        T.save_state()
        return
    # 4. the next target
    m = T.me(uid) or m
    for _ in range(2):          # a post reached is looked round at once
        did = pick(uid, hs, m, c)
        T.save_state()
        m = T.me(uid) or m
        if did != 'move':
            break
    if did in ('elite', 'nest', 'normal'):
        fight(uid, hs, m, c)
        T.save_state()
    elif did is None:
        log(uid, 'nothing in band within reach -- waiting')


OLD_P1 = T.phase_p1
OLD_KIT = T.kit_draw


def kit_draw(uid, m):
    if mine(uid):
        return pack(uid, m)
    return OLD_KIT(uid, m)


def install():
    """Swap the field phase and the departure kit in the old loop."""
    T.PHASES['P1'] = phase_p1
    T.phase_p1 = phase_p1
    T.kit_draw = kit_draw
