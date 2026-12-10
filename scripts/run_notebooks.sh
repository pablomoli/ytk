#!/bin/zsh
# Run every experiment notebook end to end as a script; prints PASS/FAIL per notebook.
# Run after a marimo upgrade or a change to plot_assets.py / scripts/replicate/.
cd "${0:A:h}/.."
i=0; n=$(ls docs/assets/*/notebook.py | wc -l | tr -d ' ')
log=$(mktemp)
for f in docs/assets/*/notebook.py; do
  i=$((i+1)); t0=$SECONDS
  if timeout 600 uv run --group figures python $f > $log 2>&1; then r=PASS; else r="FAIL rc=$?"; fi
  echo "[$i/$n] $r $((SECONDS-t0))s $f"
  [[ $r == PASS ]] || grep -E "Error|Traceback" $log | tail -3
done
rm -f $log
echo DONE
