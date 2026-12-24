# backlog and lanes, first pass, on top of shadow run 1
set -x
git fetch origin claude/discovery-v2-data; mkdir -p lab_out
S=20261224T0135Z
for f in shadow_${S}_active.json shadow_${S}_verification_queue.json; do git show origin/claude/discovery-v2-data:$f > lab_out/$f; done
cp lab/opened_seed.json lab_out/opened.json
python lab/hop.py &
python lab/lanes.py $S 700; wait
