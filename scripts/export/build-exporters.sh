# Run after prepare-tree.sh. Builds the exporters in ~/parkour/export/bin.
cd ~/parkour/export; export PATH=$HOME/parkour:$PATH; mkdir -p bin out/sets
F="-std=c++20 -Wno-c++11-narrowing -fno-strict-aliasing -O3 -ffast-math"
for s in actor:actor.cpp head:reveal/head.cpp hands:reveal/hands.cpp; do clang++ $F -DPK_MODEL_PASS -c ${s#*:} -o bin/${s%%:*}.o || echo FAIL $s & done
for s in descent crossing return; do clang++ $F set_$s.cpp -o bin/set_$s || echo FAIL $s & done
wait; clang++ bin/actor.o bin/head.o bin/hands.o -o bin/actor && ls -la bin
