#!/bin/sh
# Freerouting gives a different result on each run: one passes check.py, the next leaves a gap. Route up to N times and stop at the first board that passes.
# Overwrites hardware/v1.2.kicad_pcb. Usage: sh scripts/route_until_ok.sh [N]
set -u
cd "$(dirname "$0")" || exit 1
n=${1:-5}
python3 gen_sch.py || exit 1
i=1
while [ "$i" -le "$n" ]; do
    echo "== attempt $i"
    python3 gen_pcb.py && python3 route.py 30 && python3 finish.py || exit 1
    if python3 check.py > check.log 2>&1; then
        grep -c "^ok" check.log | sed 's/^/checks ok: /'
        exit 0
    fi
    grep "^FAIL" check.log
    i=$((i + 1))
done
echo "no passing board after $n attempts"
exit 1
