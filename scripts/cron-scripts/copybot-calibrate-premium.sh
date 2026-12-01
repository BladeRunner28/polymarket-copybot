#!/bin/bash
# CopyBot: refit the Wang-Transform premium calibration table (Phase A).
# Reads resolved C-200 paper trades, fits per-band lambda via the vendored
# oracle3 WangMLE, writes data/premium-calibration.json, posts the summary
# to Discord itself. Biweekly cadence (1st & 15th, 06:00).
set -uo pipefail
cd /Users/xsnyde2/polymarket-copybot
# The Hermes host exports PYTHONPATH pointing at ITS OWN python3.14 site-packages.
# Those paths land ahead of this venv's lib/python3.9/site-packages, so `import numpy`
# resolves to the cp314 build and WangMLE.fit() dies with
#   ImportError: numpy is required for WangMLE
# (raised from wang_mle._require_numpy because numpy itself fails to load:
#  "No module named 'numpy._core._multiarray_umath'").
# Measured 2026-12-01: with PYTHONPATH inherited the fit raises; with it cleared the
# same fit runs on 3,102 live Polymarket trades. Nothing in this script needs a
# foreign site-packages, so drop it for this interpreter only.
exec env -u PYTHONPATH ./venv-calib/bin/python scripts/calibrate-premium.py
