set -e
mkdir -p ~/parkour/debs ~/parkour/llvm && cd ~/parkour/debs
apt-get download clang-18 libclang-cpp18 libllvm18 libclang-common-18-dev libclang1-18 llvm-18-linker-tools libffi8 libedit2 libbsd0 2>&1 | tail -4
for d in *.deb; do dpkg -x $d ../llvm; done
cd ..
cat > clang++ <<'S'
#!/bin/sh
R=$HOME/parkour/llvm
LD_LIBRARY_PATH=$R/usr/lib/x86_64-linux-gnu:$R/usr/lib/llvm-18/lib exec $R/usr/lib/llvm-18/bin/clang --driver-mode=g++ "$@"
S
chmod +x clang++; ./clang++ --version
rm -rf src; cp -r /mnt/c/Users/simon/Downloads/cplusplus_3d_style_petergpt/cpp-3d-styles/films/parkour src
cd src; export PATH=$HOME/parkour:$PATH
time sh build.sh 2>&1 | tail -30

# Breakdown version and the rig tests
sh reveal/build.sh
sh test.sh
