# After colab-setup.sh. Two Blender processes share the GPU. Finished frames are skipped, so it can start again.
B=/content/blender-5.3.0-linux-x64/blender; P=/content/p; O=/content/out; mkdir -p $O
run() { $B -b --factory-startup -P $P/scripts/render_blender.py -- $1 $O/$1 $2 64 > $O/$1-$3.log 2>&1; }
run colour 439-553 a &
run breakdown 19-75,139-241,267-331,391-450 a &
wait; ls $O/colour/*.png | wc -l; ls $O/breakdown/*.png | wc -l; echo RENDER ENDED
