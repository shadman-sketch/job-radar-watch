# One isolated daily run: both engines on the same read, then the separate lanes. Any failure makes the run red after its output is saved.
set -x
rm -f /tmp/lab_failed; S0=$(date +%s); bash lab/shadow.sh || echo "shadow.sh stopped early" >> /tmp/lab_failed; S1=$(date +%s)
D=$(ls lab_out/shadow_*Z.json 2>/dev/null | sed -E 's/.*shadow_(.*Z)\.json/\1/' | tail -1)
[ -n "$D" ] || { echo "no side-by-side output" >> /tmp/lab_failed; cat /tmp/lab_failed; exit 1; }
git show origin/claude/discovery-v2-data:opened.json > lab_out/opened.json || echo "opened.json is missing" >> /tmp/lab_failed
if [ -f lab/hop_in.json ]; then python lab/hop.py || echo "hop.py failed" >> /tmp/lab_failed; fi
S2=$(date +%s); python lab/lanes.py $D 700 || echo "lanes.py failed" >> /tmp/lab_failed; S3=$(date +%s)
echo "{\"side_by_side\": $((S1-S0)), \"hop\": $((S2-S1)), \"lanes\": $((S3-S2))}" > lab_out/time_$D.json
if [ -s /tmp/lab_failed ]; then echo "::error title=Isolated run failed::$(tr '\n' ';' < /tmp/lab_failed)"; cp /tmp/lab_failed lab_out/failed_$D.json; exit 1; fi
