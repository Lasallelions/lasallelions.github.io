#!/usr/bin/env python3
"""Fantasy points for Lions players, using Yahoo's default Head-to-Head Points league values.

Yahoo defaults (help.yahoo.com/kb/SLN6815.html):
  skaters: goal 6, assist 4, plus/minus 2, power-play point 2, shot on goal 0.9, block 1
  goalies: win 5, goal against -3, save 0.6, shutout 5
The league's score sheets record goals, assists, penalty times and goalie decisions only, so plus/minus,
shots, blocks and saves can't be scored and are left out. Power-play points (scorer and assists on a
power-play goal) are estimated from the penalty times, like the PPG column on the Stats tab.

Reads data/player_games.csv (corrected per-game goals and assists), data/games.json (raw sheets) and
data/league_players.csv (player ids); writes data/fantasy_games.csv and data/fantasy_totals.csv.
Called from tools/build.py.
"""
import csv, json, os, sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from update import strength_analysis  # noqa: E402

LIONS = 'LIONS LASALLE'
PTS = {'g': 6, 'a': 4, 'ppp': 2, 'w': 5, 'ga': -3, 'so': 5}


def rd(name):
    return list(csv.DictReader(open(os.path.join(D, name), encoding='utf-8')))


def wr(name, rows, fields):
    with open(os.path.join(D, name), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)


def num(v):
    return int(v) if v not in (None, '') else 0


def r1(x):
    return round(x + 1e-9, 1)


def compute():
    raw = json.load(open(os.path.join(D, 'games.json'), encoding='utf-8'))
    pid_name = {r['player_id']: r['name'] for r in rd('league_players.csv') if r['team'] == LIONS}
    log = {r['game_no']: r for r in rd('game_log.csv')}
    ppp = {}  # game_no -> Counter(name)
    for no in log:
        c = Counter()
        if no in raw:
            for pid in strength_analysis(raw[no], LIONS)['ppp']:
                if pid in pid_name: c[pid_name[pid]] += 1
        ppp[no] = c
    games = []
    for r in rd('player_games.csv'):
        if r['dressed'] != '1' or r['game_no'] not in log: continue
        goalie = r['pos'] == 'G'
        if goalie and not r['goalie_result']: continue   # dressed as the backup, no decision: no stats to score
        res = log[r['game_no']]['result']
        g, a, p = num(r['g']), num(r['a']), ppp[r['game_no']][r['name']]
        w = 1 if goalie and r['goalie_result'] == 'W' else 0
        ga = num(r['goalie_ga']) if goalie else 0
        so = 1 if goalie and ga == 0 and r['goalie_result'] != 'L' else 0
        fp = PTS['g'] * g + PTS['a'] * a + PTS['ppp'] * p + PTS['w'] * w + PTS['ga'] * ga + PTS['so'] * so
        games.append({'name': r['name'], 'num': r['num'], 'pos': r['pos'], 'game_no': r['game_no'], 'date': r['date'], 'ha': r['ha'],
                      'opponent': r['opponent'], 'result': res, 'score': '%s-%s' % (log[r['game_no']]['lions'], log[r['game_no']]['opp']),
                      'g': g, 'a': a, 'ppp': p, 'pim': num(r['pim']),
                      'w': w if goalie else '', 'ga': ga if goalie else '', 'so': so if goalie else '', 'fp': r1(fp)})
    games.sort(key=lambda x: (x['date'], x['name']))
    wr('fantasy_games.csv', games, ['name', 'num', 'pos', 'game_no', 'date', 'ha', 'opponent', 'result', 'score', 'g', 'a', 'ppp', 'pim', 'w', 'ga', 'so', 'fp'])
    tot = []
    for name in sorted({x['name'] for x in games}):
        gs = [x for x in games if x['name'] == name]
        goalie = gs[0]['pos'] == 'G'
        fp = sum(x['fp'] for x in gs); last3 = gs[-3:]
        best = max(gs, key=lambda x: (x['fp'], x['date']))
        tot.append({'name': name, 'num': gs[-1]['num'], 'pos': gs[-1]['pos'], 'gp': len(gs),
                    'g': sum(x['g'] for x in gs), 'a': sum(x['a'] for x in gs), 'ppp': sum(x['ppp'] for x in gs),
                    'w': sum(x['w'] for x in gs) if goalie else '', 'ga': sum(x['ga'] for x in gs) if goalie else '',
                    'so': sum(x['so'] for x in gs) if goalie else '',
                    'fp': r1(fp), 'fp_gp': r1(fp / len(gs)), 'last3_gp': r1(sum(x['fp'] for x in last3) / len(last3)),
                    'best': best['fp'], 'best_game': best['game_no']})
    tot.sort(key=lambda t: (t['pos'] == 'G', -t['fp'], -t['fp_gp'], t['name']))
    sk = [t for t in tot if t['pos'] != 'G']   # skaters ranked; goalies can't be compared (no saves on the sheets)
    for t in tot: t['rank'] = 1 + sum(1 for u in sk if u['fp'] > t['fp']) if t['pos'] != 'G' else ''
    wr('fantasy_totals.csv', tot, ['rank', 'name', 'num', 'pos', 'gp', 'g', 'a', 'ppp', 'w', 'ga', 'so', 'fp', 'fp_gp', 'last3_gp', 'best', 'best_game'])
    return tot


if __name__ == '__main__':
    for t in compute(): print(t['rank'], t['name'], t['pos'], t['gp'], t['fp'], t['fp_gp'])
