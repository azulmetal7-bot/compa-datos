#!/usr/bin/env python3
"""Agrega 'hist' a compa.json: una fila por lectura y moneda.
Fila = [t_ms, ls, oi_chg24, liq_long_usd, liq_short_usd]  (mismo formato que usa la app)
Uso:  python add_history.py ANTERIOR.json NUEVO.json
  ANTERIOR.json = el compa.json de antes de regenerarlo (si no existe, parte de cero)
  NUEVO.json    = el recién generado; se reescribe con 'hist' incluido
"""
import json, sys, os
MAX, GAP = 300, 25 * 60 * 1000  # filas por moneda, separación mínima (ms)
prev_p, new_p = sys.argv[1], sys.argv[2]
new = json.load(open(new_p))
try: old = json.load(open(prev_p)).get("hist", {}) if os.path.exists(prev_p) else {}
except Exception: old = {}
t = int(new["t"]) if new["t"] > 1e12 else int(new["t"] * 1000)
hist = {}
for sym, c in new.get("coins", {}).items():
    rows = [r for r in old.get(sym, []) if isinstance(r, list) and len(r) == 5]
    liq = c.get("liq") or {}
    row = [t, c.get("ls"), c.get("oi_chg24"), liq.get("long_usd", 0), liq.get("short_usd", 0)]
    if all(isinstance(x, (int, float)) for x in row) and (not rows or t - rows[-1][0] >= GAP):
        rows.append(row)
    hist[sym] = rows[-MAX:]
new["hist"] = hist
json.dump(new, open(new_p, "w"), separators=(",", ":"))
print({k: len(v) for k, v in hist.items()})
