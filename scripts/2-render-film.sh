cd ~/parkour/src; FF=/mnt/c/Users/simon/AppData/Local/Microsoft/WinGet/Links/ffmpeg.exe
[ -x "$FF" ] || { echo no ffmpeg; exit 1; }
W='C:/Users/simon/Downloads/cplusplus_3d_style_petergpt/work'
mkdir -p /mnt/c/Users/simon/Downloads/cplusplus_3d_style_petergpt/work/cpp
for cut in colour:bin/print breakdown:bin/reveal/film; do
 n=${cut%%:*}; b=${cut#*:}; s=$(date +%s.%N)
 printf '%s\n' "0 107" "107 75" "182 75" "257 78" "335 65" "400 65" "465 89" | xargs -P 4 -L 1 sh -c '
  "$0" 1920 1080 $4 $5 | "$1" -v error -y -f rawvideo -pix_fmt rgb24 -s 1920x1080 -r 30000/1001 -i pipe:0 -c:v libx264rgb -qp 0 -preset ultrafast "$2/cpp/$3-$(printf %03d $4).mkv"' $b $FF "$W" $n
 e=$(date +%s.%N); echo "$n wall $(echo "$e-$s"|bc) s"
done
