# Runs on a Colab GPU machine. Makes the scene data from the public source, so the 13 GB of data need no upload.
# Start: tar xzf kit.tgz -C /content && bash /content/p/scripts/colab-setup.sh
set -e
P=/content/p; S=$P/work/scene; cd $P
which ffmpeg >/dev/null || apt-get -qq install -y ffmpeg >/dev/null
(apt-get -qq update; apt-get -qq install -y clang-18 || apt-get -qq install -y clang; apt-get -qq install -y libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6 libgl1 libegl1) >/content/apt.log 2>&1
mkdir -p ~/parkour; ln -sf $(which clang++-18 || which clang++) ~/parkour/clang++; export PATH=$HOME/parkour:$PATH; clang++ --version | head -1
[ -d cpp-3d-styles ] || git clone -q https://github.com/petergpt/cpp-3d-styles
git -C cpp-3d-styles checkout -q 839fc738a85513fc7bd14fb36076029e3d6ac89f
sed -i 's#^P=/mnt/c.*#P=/content/p#' scripts/export/prepare-tree.sh
bash scripts/export/prepare-tree.sh; bash scripts/export/build-exporters.sh | tail -9
rm -rf ~/parkour/src; cp -r cpp-3d-styles/films/parkour ~/parkour/src
for u in atrium stage; do (cd ~/parkour/src/units/$u && sh build.sh); done
mkdir -p $S/sets $S/actor $S/plates; cd ~/parkour/export
for s in descent crossing return; do ./bin/set_$s $S/sets; done
for f in $S/sets/*.ppm; do ffmpeg -v error -y -i $f ${f%.ppm}.png; done
plate() { (cd ~/parkour/src/units/$1 && ./render 1920 1080 $2 $3) | ffmpeg -v error -f rawvideo -pix_fmt rgb24 -s 1920x1080 -i - -start_number $2 -y $S/plates/%03d.png; }
plate atrium 19 57; plate stage 465 89
(seq 19 75; seq 139 241; seq 267 331; seq 391 553) | xargs -P $(nproc) -I{} ./bin/actor $S/actor {} 1 > /content/actor-new.log || true
[ -d /content/blender-5.3.0-linux-x64 ] || (cd /content; wget -q https://download.blender.org/release/Blender5.3/blender-5.3.0-linux-x64.tar.xz; tar xf blender-5.3.0-linux-x64.tar.xz)
echo actors $(ls $S/actor | wc -l) plates $(ls $S/plates | wc -l) sets $(ls $S/sets | wc -l)
cd $S; md5sum -c --quiet /content/p/check.md5 && echo SAME DATA || echo DATA DIFFERS
