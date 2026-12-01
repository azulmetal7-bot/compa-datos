#!/usr/bin/env python3
"""Recolector de datos de Compa Brújula (gratis, sin llaves). Usa OKX (funciona desde GitHub)."""
import json, time, os, math, csv, sys, urllib.request, urllib.parse
COINS = ['BTC', 'ETH', 'SOL', 'XRP', 'LINK', 'UNI']
OKX = 'https://www.okx.com'

def get(url, t=20):
    req = urllib.request.Request(url, headers={'User-Agent': 'compa-collector/1.0'})
    with urllib.request.urlopen(req, timeout=t) as r:
        return json.load(r)

def okx(path, **q):
    d = get(OKX + path + '?' + urllib.parse.urlencode(q))
    if str(d.get('code')) != '0':
        raise RuntimeError(d.get('msg') or 'okx')
    return d['data']

def f(x):
    try:
        return float(x)
    except Exception:
        return None

def coin(c, now):
    o, st = {}, {}
    try:
        o['funding'] = f(okx('/api/v5/public/funding-rate', instId=f'{c}-USDT-SWAP')[0]['fundingRate']); st['funding'] = 'ok'
    except Exception as e:
        st['funding'] = str(e)[:60]
    try:
        r = okx('/api/v5/rubik/stat/contracts/open-interest-volume', ccy=c, period='1H')
        a, b = f(r[0][1]), f(r[min(24, len(r) - 1)][1])
        o['oi_usd'] = a
        o['oi_chg24'] = round((a / b - 1) * 100, 2) if a and b else None; st['oi'] = 'ok'
    except Exception as e:
        st['oi'] = str(e)[:60]
    try:
        o['ls'] = f(okx('/api/v5/rubik/stat/contracts/long-short-account-ratio', ccy=c, period='1H')[0][1]); st['ls'] = 'ok'
    except Exception as e:
        st['ls'] = str(e)[:60]
    try:
        r = okx('/api/v5/rubik/stat/taker-volume', ccy=c, instType='CONTRACTS', period='1H')[0]
        s, b = f(r[1]), f(r[2])
        o['taker_buy'] = round(b / (b + s), 4) if b is not None and s is not None and b + s > 0 else None; st['taker'] = 'ok'
    except Exception as e:
        st['taker'] = str(e)[:60]
    try:
        ct = f(okx('/api/v5/public/instruments', instType='SWAP', uly=f'{c}-USDT')[0]['ctVal'])
        rows = okx('/api/v5/public/liquidation-orders', instType='SWAP', uly=f'{c}-USDT', state='filled', limit='100')
        lo = sh = 0.0; n = 0; cl = {}
        for blk in rows:
            for d in blk.get('details', []):
                ts = f(d.get('ts')); px = f(d.get('bkPx')); sz = f(d.get('sz'))
                if not (ts and px and sz) or now - ts > 864e5:
                    continue
                usd = sz * ct * px; n += 1
                long_ = d.get('posSide') == 'long' or (d.get('posSide') == 'net' and d.get('side') == 'sell')
                if long_: lo += usd
                else: sh += usd
                k = round(math.log(px) / 0.005)
                e = cl.setdefault(k, {'usd': 0.0, 'l': 0.0})
                e['usd'] += usd; e['l'] += usd if long_ else 0
        top = sorted(cl.items(), key=lambda kv: -kv[1]['usd'])[:3]
        o['liq'] = {'long_usd': round(lo), 'short_usd': round(sh), 'n': n,
                    'clusters': [{'p': round(math.exp(k * 0.005), 6), 'usd': round(v['usd']), 'side': 'long' if v['l'] > v['usd'] / 2 else 'short'} for k, v in top]}
        st['liq'] = 'ok'
    except Exception as e:
        st['liq'] = str(e)[:60]
    return o, st

def stable():
    try:
        d = get('https://stablecoins.llama.fi/stablecoincharts/all')
        v = [(x.get('totalCirculatingUSD') or x.get('totalCirculating') or {}).get('peggedUSD') for x in d]
        v = [x for x in v if x]
        return {'d7': round((v[-1] / v[-8] - 1) * 100, 2), 'd30': round((v[-1] / v[-31] - 1) * 100, 2)}
    except Exception:
        return None

def main():
    now = int(time.time() * 1000)
    coins, status = {}, {}
    for c in COINS:
        coins[c], status[c] = coin(c, now)
    ok = any(v for c in coins.values() for k, v in c.items() if v is not None)
    if not ok:
        print('Ninguna fuente respondió:', json.dumps(status)); sys.exit(1)
    os.makedirs('data', exist_ok=True)
    out = {'t': now, 'iso': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'src': 'okx+defillama', 'stable': stable(), 'status': status, 'coins': coins}
    json.dump(out, open('data/compa.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    hp = 'data/history.csv'; new = not os.path.exists(hp)
    with open(hp, 'a', newline='') as fh:
        w = csv.writer(fh)
        if new: w.writerow(['t', 'coin', 'funding', 'oi_usd', 'ls', 'taker_buy', 'liq_long', 'liq_short'])
        for c, o in coins.items():
            L = o.get('liq') or {}
            w.writerow([now, c, o.get('funding'), o.get('oi_usd'), o.get('ls'), o.get('taker_buy'), L.get('long_usd'), L.get('short_usd')])
    lines = open(hp).read().splitlines()
    if len(lines) > 20000:
        open(hp, 'w').write('\n'.join([lines[0]] + lines[-19000:]) + '\n')
    print('listo', out['iso'], json.dumps(status))

if __name__ == '__main__':
    main()
