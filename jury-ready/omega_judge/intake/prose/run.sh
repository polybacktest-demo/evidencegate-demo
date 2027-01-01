set -eu
for f in clear mistake limits traps; do
 python3 -IB ../report_input.py "$f.txt" "old-$f" --mode public || test $? = 2
 python3 -IB prose.py "$f.txt" "new-$f" --mode public || test $? = 2
done
python3 -IB prose.py clear.txt new-outage --mode outage || test $? = 2
