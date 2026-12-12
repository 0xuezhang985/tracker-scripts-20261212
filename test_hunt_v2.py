"""Offline checks of hunt_v2 against a fake server (no network).

    python3 -m unittest test_hunt_v2 -v
"""
import copy
import unittest

import tracker_loop as T
import hunt_v2 as H

WAYPOINTS = [
    {'ring': 'highlands', 'side': 'east', 'x': 410, 'y': 256},
    {'ring': 'highlands', 'side': 'west', 'x': 102, 'y': 256},
    {'ring': 'highlands', 'side': 'north', 'x': 256, 'y': 102},
    {'ring': 'ashlands', 'side': 'east', 'x': 458, 'y': 256},
]


def hero(**kw):
    m = {'x': 268, 'y': 264, 'ring': 'camp', 'level': 31, 'xp': 10000,
         'xp_next': 35875, 'hp': 460, 'max_hp': 460, 'ap': 300,
         'ap_max': 330, 'coins': 10, 'bag': {}, 'worn': {},
         'waypoints': WAYPOINTS,
         'waypoint_trips': {'free_left': 5}, 'home': {'free_left': 5},
         'around': {'things': [], 'hunt': {'creatures': []}}}
    m.update(kw)
    return m


class Fake:
    """Stands in for the server and for the old loop's helpers."""

    def __init__(self, m, hunt=(), elites=(), state=(), store=None):
        self.m = m
        self.hunt = list(hunt)
        self.elites = list(elites)
        self.state = list(state)
        self.store = store or {}
        self.acts = []
        self.walks = []
        self.drawn = []
        self.old_p1 = []

    def call(self, method, path, body=None, tries=4):
        if path.startswith('/world/hunt'):
            src = self.elites if 'elite=1' in path else self.hunt
            q = dict(kv.split('=') for kv in path.split('?')[1].split('&'))
            lo, hi = int(q['min']), int(q['max'])
            return {'creatures': [copy.deepcopy(c) for c in src
                                  if lo <= c['level'] <= hi]}
        if path.startswith('/world/state'):
            return {'mobs': copy.deepcopy(self.state)}
        if path.startswith('/world/tribes/'):
            return {'tribe': {'store': dict(self.store)}}
        return {}

    def act(self, uid, body, tries=30):
        self.acts.append(dict(body))
        if body['action'] == 'attack':
            return {'killed': True, 'me': dict(self.m, xp=self.m['xp'] + 500)}
        if body['action'] == 'travel':
            w = [w for w in WAYPOINTS if w['ring'] == body['to']
                 and w['side'] == body.get('side', 'east')][0]
            self.m.update(x=w['x'], y=w['y'], ring=body['to'])
        if body['action'] == 'home':
            self.m.update(x=268, y=264, ring='camp')
        return {'success': True}

    def walk_to(self, uid, dest, arrive_r=1, cap_s=2400, why='', **kw):
        self.walks.append(tuple(dest))
        self.m.update(x=dest[0], y=dest[1], ring='highlands')
        return self.m


class Base(unittest.TestCase):
    def setUp(self):
        self.saved = {k: getattr(T, k) for k in (
            'call', 'act', 'me', 'walk_to', 'save_state', 'log',
            '_draw_tolerant', 'go_home_camp', 'eat_to_heal', 'mend_pass',
            '_phase_halt', 'level_guard', '_store_class', 'CFG', 'STATE')}
        self.saved_old = H.OLD_P1
        T.CFG = {'strip_at': 0.8, 'heroes': {'347': {}, '1736': {}},
                 'hunt_v2': {'heroes': [347]}}
        T.STATE = {'heroes': {'347': {'phase': 'P1'},
                              '1736': {'phase': 'P1'}}, 'day': {}}
        T.save_state = lambda: None
        T.log = lambda *a: None
        T._phase_halt = lambda uid, hs: False
        T.level_guard = lambda uid, m: True
        T._store_class = lambda uid, m, tribe=None: 'member'
        T.eat_to_heal = lambda uid, m, frac, full_table=False: m
        T.mend_pass = lambda uid, m: None
        H._POSTS.clear()

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(T, k, v)
        H.OLD_P1 = self.saved_old

    def use(self, f):
        self.f = f
        T.call = f.call
        T.act = f.act
        T.me = lambda uid: f.m
        T.walk_to = f.walk_to
        T.go_home_camp = lambda uid, **kw: f.m.update(
            x=268, y=264, ring='camp')
        T._draw_tolerant = lambda uid, items, m, store_key=False: (
            f.drawn.append(dict(items)) or (m, {}))
        return f


class PureTest(unittest.TestCase):
    def test_pack_takes_every_food_in_the_store(self):
        store = {'bread': 50, 'stew': 3, 'bear_cake': 20, 'ore': 99,
                 'corn_cake': 40}
        plan = H.pack_plan({'bread': 4}, store, each=10, total=40)
        self.assertEqual(plan, {'bear_cake': 10, 'stew': 3, 'bread': 6,
                                'corn_cake': 10})
        self.assertNotIn('ore', plan)

    def test_pack_stops_at_the_total(self):
        store = {f: 99 for f in H.FOODS}
        plan = H.pack_plan({}, store, each=10, total=25)
        self.assertEqual(sum(plan.values()), 25)

    def test_route_prefers_the_free_east_waypoint(self):
        m = hero()
        tiles, plan = H.route(m, (415, 250), H.DEFAULTS)
        self.assertEqual(plan, {'home': False, 'ring': 'highlands',
                                'side': 'east'})
        self.assertEqual(tiles, 6)

    def test_route_side_waypoint_only_while_free(self):
        m = hero()
        _, plan = H.route(m, (100, 250), H.DEFAULTS)
        self.assertEqual(plan['side'], 'west')
        m = hero(waypoint_trips={'free_left': 0})
        _, plan = H.route(m, (100, 250), H.DEFAULTS)
        self.assertIsNone(plan)          # walks: no paid hop

    def test_route_goes_home_free_first_when_far_from_an_origin(self):
        m = hero(x=140, y=300, ring='highlands')
        _, plan = H.route(m, (415, 250), H.DEFAULTS)
        self.assertEqual(plan, {'home': True, 'ring': 'highlands',
                                'side': 'east'})
        m = hero(x=140, y=300, ring='highlands', home={'free_left': 0})
        _, plan = H.route(m, (415, 250), H.DEFAULTS)
        self.assertIsNone(plan)

    def test_thickest_spot(self):
        mobs = [{'id': i, 'level': 30, 'x': 400 + i, 'y': 200} for i in range(6)]
        mobs += [{'id': 90, 'level': 30, 'x': 150, 'y': 150},
                 {'id': 91, 'level': 10, 'x': 151, 'y': 150}]
        n, at = H.thickest(mobs, 29, 33, 14)
        self.assertEqual(n, 6)
        self.assertEqual(at, (402, 200))

    def test_xp_gate(self):
        m = hero(xp=27500)                       # 76.7%
        self.assertTrue(H.crosses(m, H.fight_xp(m, 31, True), 0.8))
        self.assertFalse(H.crosses(m, H.fight_xp(m, 31, False), 0.8))


class PickTest(Base):
    def test_elite_first(self):
        f = self.use(Fake(hero(x=410, y=256, ring='highlands'),
                          hunt=[{'id': 1, 'kind': 'goat', 'level': 31,
                                 'x': 412, 'y': 256}],
                          elites=[{'id': 9, 'kind': 'ram', 'level': 28,
                                   'x': 420, 'y': 270, 'elite': ['swift']}]))
        hs = T.STATE['heroes']['347']
        self.assertEqual(H.pick(347, hs, f.m, H.cfg(347)), 'elite')
        self.assertEqual(hs['v2_fight']['id'], 9)

    def test_elite_over_level_or_far_below_is_left(self):
        f = self.use(Fake(hero(x=410, y=256, ring='highlands'),
                          hunt=[{'id': 1, 'kind': 'goat', 'level': 31,
                                 'x': 412, 'y': 256}],
                          elites=[{'id': 9, 'kind': 'ram', 'level': 33,
                                   'x': 420, 'y': 270, 'elite': ['swift']},
                                  {'id': 8, 'kind': 'ram', 'level': 25,
                                   'x': 415, 'y': 270, 'elite': ['swift']}]))
        hs = T.STATE['heroes']['347']
        self.assertEqual(H.pick(347, hs, f.m, H.cfg(347)), 'normal')
        self.assertEqual(hs['v2_fight']['id'], 1)

    def test_tracked_elite_far_away_reached_by_free_hop(self):
        m = hero()
        m['around']['hunt']['tracked'] = {'elites': [
            {'id': 7, 'kind': 'bear', 'level': 30, 'x': 100, 'y': 262,
             'elite': ['enraged']}]}
        f = self.use(Fake(m))
        hs = T.STATE['heroes']['347']
        self.assertEqual(H.pick(347, hs, f.m, H.cfg(347)), 'elite')
        self.assertIn({'action': 'travel', 'to': 'highlands',
                       'side': 'west'}, f.acts)
        self.assertEqual(f.walks[-1], (100, 262))

    def test_nest_before_ordinary(self):
        m = hero(x=405, y=256, ring='highlands')
        m['around']['things'] = [{'type': 'nest', 'id': 44, 'kind': 'ram',
                                  'level': 31, 'x': 420, 'y': 250,
                                  'dist': 15, 'standing': 4,
                                  'creatures': [{'id': 441}, {'id': 442},
                                                {'id': 443}, {'id': 444}]}]
        f = self.use(Fake(m, hunt=[{'id': 1, 'kind': 'goat', 'level': 31,
                                    'x': 406, 'y': 256}]))
        hs = T.STATE['heroes']['347']
        self.assertEqual(H.pick(347, hs, f.m, H.cfg(347)), 'nest')
        self.assertEqual(hs['v2_fight']['nest'], 44)

    def test_sparse_here_walks_to_the_thickest_post(self):
        thick = [{'id': 100 + i, 'lvl': 31, 'x': 300 + i, 'y': 140}
                 for i in range(8)]
        f = self.use(Fake(hero(x=410, y=256, ring='highlands'),
                          hunt=[{'id': 1, 'kind': 'goat', 'level': 31,
                                 'x': 430, 'y': 280}],
                          state=thick))
        hs = T.STATE['heroes']['347']
        self.assertEqual(H.pick(347, hs, f.m, H.cfg(347)), 'normal')
        # the clump's end, not its middle, and he walks to its side
        self.assertEqual(hs['v2_fight']['id'], 100)
        self.assertEqual(f.walks[-1], (300, 140))

    def test_the_lone_one_before_the_clump(self):
        clump = [{'id': 100 + i, 'lvl': 31, 'x': 420 + i, 'y': 256}
                 for i in range(6)]
        lone = [{'id': 7, 'lvl': 31, 'x': 410, 'y': 270}]
        f = self.use(Fake(hero(x=410, y=256, ring='highlands'),
                          hunt=[{'id': 100 + i, 'kind': 'goat', 'level': 31,
                                 'x': 420 + i, 'y': 256} for i in range(6)]
                          + [{'id': 7, 'kind': 'goat', 'level': 31,
                              'x': 410, 'y': 270}],
                          state=clump + lone))
        hs = T.STATE['heroes']['347']
        self.assertEqual(H.pick(347, hs, f.m, H.cfg(347)), 'normal')
        self.assertEqual(hs['v2_fight']['id'], 7)

    def test_struck_the_moment_he_arrives(self):
        f = self.use(Fake(hero(x=410, y=256, ring='highlands'),
                          hunt=[{'id': 1, 'kind': 'goat', 'level': 31,
                                 'x': 430, 'y': 256}]))
        H.phase_p1(347)
        kinds = [a['action'] for a in f.acts]
        self.assertEqual(kinds[-1], 'attack')
        self.assertEqual(f.walks[-1], (430, 256))

    def test_dry_moves_on_to_another_post(self):
        T.CFG['heroes']['347'] = {'farm_anchor': [380, 200]}
        f = self.use(Fake(hero(x=410, y=256, ring='highlands')))
        hs = T.STATE['heroes']['347']
        self.assertEqual(H.pick(347, hs, f.m, H.cfg(347)), 'move')
        self.assertEqual(f.walks[-1], (380, 200))


class PhaseTest(Base):
    def test_hold_goes_to_p2_before_a_fight_could_level(self):
        f = self.use(Fake(hero(xp=27000, x=410, y=256, ring='highlands')))
        H.phase_p1(347)
        self.assertEqual(T.STATE['heroes']['347']['phase'], 'P2')
        self.assertFalse([a for a in f.acts if a['action'] == 'attack'])

    def test_field_tick_fights_the_elite(self):
        f = self.use(Fake(hero(x=410, y=256, ring='highlands'),
                          elites=[{'id': 9, 'kind': 'ram', 'level': 30,
                                   'x': 411, 'y': 257, 'elite': ['swift']}]))
        H.phase_p1(347)
        self.assertIn({'action': 'attack', 'target': 9, 'rounds': 3}, f.acts)
        self.assertIsNone(T.STATE['heroes']['347']['v2_fight'])

    def test_nest_broken_off_when_the_rest_could_level(self):
        m = hero(xp=33000, x=420, y=250, ring='highlands')   # 92%
        m['around']['things'] = [{'type': 'nest', 'id': 44, 'kind': 'ram',
                                  'level': 32, 'x': 420, 'y': 250,
                                  'dist': 0, 'standing': 4,
                                  'creatures': [{'id': 441, 'level': 32},
                                                {'id': 442}, {'id': 443},
                                                {'id': 444}]}]
        f = self.use(Fake(m))
        hs = T.STATE['heroes']['347']
        hs['v2_fight'] = {'what': 'nest', 'id': 441, 'x': 420, 'y': 250,
                          'level': 32, 'nest': 44, 'tries': 0}
        self.assertFalse(H.fight(347, hs, f.m, H.cfg(347)))
        self.assertIsNone(hs['v2_fight'])
        self.assertFalse(f.acts)

    def test_camp_packs_food_and_departs(self):
        f = self.use(Fake(hero(), store={'bread': 30, 'stew': 5,
                                         'dish_21': 4}))
        H.phase_p1(347)
        self.assertEqual(f.drawn[0], {'stew': 5, 'bread': 10, 'dish_21': 4})

    def test_other_heroes_keep_the_old_phase(self):
        self.use(Fake(hero()))
        seen = []
        H.OLD_P1 = seen.append
        H.phase_p1(1736)
        self.assertEqual(seen, [1736])

    def test_install_swaps_the_phase_and_the_kit(self):
        old = (T.PHASES['P1'], T.phase_p1, T.kit_draw)
        try:
            H.install()
            self.assertIs(T.PHASES['P1'], H.phase_p1)
            self.assertIs(T.kit_draw, H.kit_draw)
        finally:
            T.PHASES['P1'], T.phase_p1, T.kit_draw = old


if __name__ == '__main__':
    unittest.main()
