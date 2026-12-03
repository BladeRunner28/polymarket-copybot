# Kelly long-shot per-copy read — is the <0.20 edge still there at cap $100?

READ-ONLY. basis: population = settled main-lane C-200 copies (journal v>=49, not
'Short-TTR lane', entryPrice < 0.20); level = one copy; clock = open time, split at
2026-10-08T23:59Z (official Kelly window close); PnL = BOOKED realizedPnl.

copies loaded: window 107, post 199 (settled, all bands)
<0.20 band: window n=50, post n=61 (bar for any verdict: 40 post copies)

| era | n | booked PnL | per copy | median |
| --- | --- | --- | --- | --- |
| WINDOW (<0.20) | 50 | +$3781.77 | +$75.64 | -$16.81 |
| POST (<0.20) | 61 | -$1346.55 | -$22.07 | -$17.99 |

ALL BANDS, same basis (context — only <0.20 is the card's watch item):
  <0.20: window n=50 +$75.64/copy +$3781.77 | post n=61 -$22.07/copy -$1346.55
  0.20-0.40: window n=57 -$0.67/copy -$38.41 | post n=99 +$0.29/copy +$28.37
  0.60-0.80: window n=0 +$0.00/copy +$0.00 | post n=23 +$0.58/copy +$13.32
  >=0.80: window n=0 +$0.00/copy +$0.00 | post n=16 +$7.27/copy +$116.33

CONCENTRATION (a big number is a reason to check, not to report):
  WINDOW: trimmed mean -$5.27 (n=40) | ex-top-10 -$39.90 (n=40) | positive 34.0% | top-10 |pnl| share 76.6% | biggest +$1513.33 | top market 21.1% (will-alibaba-have-the-best-chinese-ai-model-at-the-end-of-september-2026-20260717140852825) | top wallet 21.4%
  POST: trimmed mean -$41.51 (n=49) | ex-top-10 -$51.64 (n=51) | positive 4.9% | top-10 |pnl| share 50.7% | biggest +$552.23 | top market 14.1% (atp-shevche-ruud-2026-11-11) | top wallet 18.2%

FILL-STATUS DECOMPOSITION of the same <0.20 copies (booked PnL by resolver stamp):
  WINDOW: (null) n=44 +$2684.88 (+$61.02/copy) | unfilled n=5 +$1196.89 (+$239.38/copy) | filled n=1 -$100.00 (-$100.00/copy)
  POST:   unfilled n=34 -$457.66 (-$13.46/copy) | filled n=27 -$888.89 (-$32.92/copy)

λ̂ REFIT SERIES (data/premium-calibration.json as committed; sign convention: a NEGATIVE λ̂
RAISES the fair probability, so |λ̂| shrinking = a SMALLER long-shot edge and size factor):
  2026-09-01T11:00:10.501327+00:00 (cc568c05) <0.20 λ̂ -0.9099 n=57 | first stored table
  2026-09-15T11:00:34.352098+00:00 (b0a060f3) <0.20 λ̂ -0.7890 n=117 | delta +0.1209 toward zero
  2026-10-01T11:00:21.885063+00:00 (dfea9169) <0.20 λ̂ -0.7787 n=201 | delta +0.0103 toward zero
  2026-10-15T11:00:29.238495+00:00 (fa1b4592) <0.20 λ̂ -0.7431 n=240 | delta +0.0356 toward zero
  2026-11-01T12:00:38.700763+00:00 (93a8b231) <0.20 λ̂ -0.6800 n=271 | delta +0.0631 toward zero
  2026-11-15T12:00:46.472795+00:00 (83d45629) <0.20 λ̂ -0.5308 n=336 | delta +0.1492 toward zero

VERDICT (pre-registered, non-blind on sign — see src/lib/kelly-longshot-percopy.ts): DECAYED
  half-bar $37.82/copy. per-copy $-22.07 and ex-top-10 per-copy $-51.64 against half-bar $37.82 (window $75.64 on n=50)

WHAT THIS DOES NOT SAY: the booked read credits copies the resolver stamped 'unfilled', in
both eras. Card fill-verdict-from-tape measured that stamp at 29.3% false-negative, so
neither basis is authoritative and neither figure may be quoted as a fill-aware edge.
