#!/usr/bin/env bash
# Reproduce every audit and evaluation. Usage: eval/run_all.sh CORPUS_DIR [PYTHON]
# Set UDA_HOME to a scratch directory to keep this apart from your own evidence.
set -euo pipefail
corpus=$(realpath "$1"); py=${2:-python}; here=$(cd "$(dirname "$0")" && pwd); cd "$here/.."
export PYTHONPATH="$PWD/src" UDA_HOME="${UDA_HOME:-$PWD/.uda-eval}"
mkdir -p docs/audits
audit(){ p=$1; shift; $py -m uda audit "$corpus/$p" "$@" | head -3; $py -m uda -p "$p" report --out "docs/audits/$p.md"; $py -m uda -p "$p" report --out "docs/audits/$p.html"; }
audit rank_bm25 --pack eval/packs/rank_bm25.toml
audit micrograd --with-tests eval/supplied_tests/micrograd_gradients.py --pack eval/packs/micrograd.toml
audit itsdangerous --pack eval/packs/itsdangerous.toml
audit tenacity
audit cachetools
$py eval/evaluate_extraction.py "$corpus"
$py eval/check_gaps.py
$py eval/evaluate_callgraph.py "$corpus" rank_bm25 itsdangerous tenacity cachetools
$py eval/evaluate_grading.py
$py eval/figure.py docs/img      # writes SVG; the PNGs are browser screenshots of these
$py site/build.py
