#!/usr/bin/env python3
"""Compa extras: suma datos gratis de OKX a data/compa.json SIN tocar lo que ya arma collector.py.
Corre DESPUÉS de collector.py. Cada dato va por separado: si uno falla queda en null y el resto sigue."""
import csv, json, os, statistics, time, urllib.parse, urllib.request

B = 'https://www.okx.com'
COINS = ['BTC', 'ETH', 'SOL', 'XRP', 'LINK', 'UNI']
JSON_PATH = os.environ.get('COMPA_JSON', 'data/compa.json')
CSV_PATH = os.environ.get('EXTRAS_CSV', 'data/extras.csv')


def get(path, **q):
    url = B + path + ('?' + urllib.parse.urlencode(q) if q else '')
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'compa-extras'})
        with urllib.request.urlopen(req, timeout=20) as r:
            j = json.load(r)
        return j.get('data') if j.get('code') == '0' else None
    except Exception:
        return None


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def walls(inst):
    """Muros del libro, sin depender del tamaño del contrato: cuántas veces sobre la mediana del libro."""
    d = get('/api/v5/market/books', instId=inst, sz='400')
    if not d:
        return None
    asks, bids = d[0].get('asks', []), d[0].get('bids', [])
    if not asks or not bids:
        return None
    mid = (float(asks[0][0]) + float(bids[0][0])) / 2
    out = []
    for side, rows in (('ask', asks), ('bid', bids)):
        near = [(float(r[0]), float(r[1])) for r in rows if abs(float(r[0]) / mid - 1) < .05]
        if len(near) < 20:
            continue
        med = statistics.median(s for _, s in near) or 1
        top = sorted(near, key=lambda r: -r[1])[:2]
        out += [{'p': p, 'side': side, 'x': round(s / med, 1)} for p, s in top if s / med >= 4]
    return out


def liq_recent(c):
    """Cantidad de liquidaciones reales de las últimas 24 h (largos vs cortos). Solo conteo, sin tamaño en USD."""
    for k in ('uly', 'instFamily'):
        d = get('/api/v5/public/liquidation-orders', instType='SWAP', state='filled', limit='100', **{k: c + '-USDT'})
        if d:
            break
    else:
        return None
    since = (time.time() - 86400) * 1000
    n = {'long': 0, 'short': 0}
    for blk in d:
        for x in blk.get('details', []):
            if fnum(x.get('ts')) and float(x['ts']) >= since and x.get('posSide') in n:
                n[x['posSide']] += 1
    return n


def main():
    try:
        data = json.load(open(JSON_PATH))
    except Exception:
        print('no hay compa.json: corre collector.py primero'); return
    coins = data.get('coins') or {}
    rows, now = [], int(time.time())
    for c in COINS:
        inst = c + '-USDT-SWAP'
        f = get('/api/v5/public/funding-rate', instId=inst)
        o = get('/api/v5/public/open-interest', instType='SWAP', instId=inst)
        ex = {'t': now,
              'fund': fnum(f[0].get('fundingRate')) if f else None,
              'oi_usd': fnum(o[0].get('oiUsd')) if o else None,
              'walls': walls(inst),
              'liq_n': liq_recent(c)}
        coins.setdefault(c, {})['ex'] = ex
        ln = ex['liq_n'] or {}
        rows.append([now, c, ex['fund'], ex['oi_usd'], ln.get('long'), ln.get('short')])
    data['coins'] = coins
    tmp = JSON_PATH + '.tmp'
    json.dump(data, open(tmp, 'w'), ensure_ascii=False)
    os.replace(tmp, JSON_PATH)
    new = not os.path.exists(CSV_PATH)
    with open(CSV_PATH, 'a', newline='') as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(['t', 'sym', 'funding', 'oi_usd', 'liq_largos_24h', 'liq_cortos_24h'])
        w.writerows(rows)
    print('extras listos:', sum(1 for r in rows if r[2] is not None), 'de', len(COINS), 'con funding')


if __name__ == '__main__':
    main()
