# shadow run 2: side-by-side engines, then the separate lanes (corrected readers, career sites, graduate lists) and new descriptions
set -x
S0=$(date +%s); bash lab/shadow.sh; S1=$(date +%s)
D=$(ls lab_out/shadow_*Z.json | sed -E 's/.*shadow_(.*Z)\.json/\1/')
git show origin/claude/discovery-v2-data:opened.json > lab_out/opened.json
[ -f lab/hop_in.json ] && python lab/hop.py
S2=$(date +%s); python lab/lanes.py $D 700; S3=$(date +%s)
echo "{\"side_by_side\": $((S1-S0)), \"hop\": $((S2-S1)), \"lanes\": $((S3-S2))}" > lab_out/time_$D.json
