# Writes the shared scene to work/scene. Needs build-exporters.sh first, and the film build in ~/parkour/src.
O=/mnt/c/Users/simon/Downloads/cplusplus_3d_style_petergpt/work/scene
FF=/mnt/c/Users/simon/AppData/Local/Microsoft/WinGet/Links/ffmpeg.exe
mkdir -p $O/sets $O/actor $O/plates; cd ~/parkour/export
for s in descent crossing return; do ./bin/set_$s $O/sets; done
cd ~/parkour/src/units
(cd atrium && ./render 1920 1080 0 107) | $FF -v error -f rawvideo -pix_fmt rgb24 -s 1920x1080 -i - -start_number 0 -y 'C:/Users/simon/Downloads/cplusplus_3d_style_petergpt/work/scene/plates/%03d.png'
(cd stage && ./render 1920 1080 465 89) | $FF -v error -f rawvideo -pix_fmt rgb24 -s 1920x1080 -i - -start_number 465 -y 'C:/Users/simon/Downloads/cplusplus_3d_style_petergpt/work/scene/plates/%03d.png'
ls $O/plates | wc -l; cd ~/parkour/export
seq 0 553 | xargs -P 8 -I{} ./bin/actor $O/actor {} 1 > $O/actor.log
ls $O/actor | wc -l; du -sh $O
# the texture atlases as PNG, and the C++ masks of what stands in front of the performer (calibrate.py reads them)
cd $O/sets; for s in descent crossing return; do $FF -v error -y -i $s.ppm $s.png </dev/null; done
for s in "descent 107 150" "crossing 257 78" "return 335 130"; do set -- $s; (cd ~/parkour/src/units/$1 && ./render 400 225 $2 $3 cover) > $O/cover-$1.raw; done
