#!/bin/sh
# Builds dist/q2pinball.zip: .q2pinball/ with q2app, the MIPS binary q2-q2pinball, music.raw, music2.raw,
# music3.raw, music4.raw, icons, README and licences. Needs python3 (numpy, Pillow), ffmpeg, clang, ld.lld, zip, and the
# Q2's own libraries in $Q2ROOT (lib/libc.so.6, lib/libpthread.so.0, lib/ld-linux-mipsn8.so.1,
# usr/lib/libasound.so.2), unsquashed from a Q2 Pod update.tar's rootfs.squashfs.
set -e
cd "$(dirname "$0")"
R=${Q2ROOT:-/home/user/q2fw/rootfs}
python3 -I tools/gen_assets.py
LOGO_OUT="$(pwd)/build/logo.png" python3 -I tools/logo3.py 700 640
python3 -I tools/icons.py
CF="--target=mipsel-linux-gnu -march=mips32r2 -mabi=32 -mfp64 -mnan=2008 -mabs=2008 -O2 -fno-stack-protector \
    -fno-unwind-tables -fno-asynchronous-unwind-tables -fno-math-errno -Wall -Wextra -Werror -Ibuild -Isrc"
clang $CF -c src/crt.c -o build/crt.o
clang $CF -ffreestanding -DASSETS_BIN="$(pwd)/build/assets.bin" -c src/game.c -o build/game.o
clang $CF -ffreestanding -c src/q2.c -o build/q2.o
rm -rf dist && mkdir -p dist/.q2pinball
ld.lld -m elf32ltsmip -e __start --dynamic-linker /lib/ld-linux-mipsn8.so.1 --image-base=0x400000 -z noexecstack \
    --hash-style=sysv --build-id=none -s build/crt.o build/q2.o build/game.o \
    $R/lib/libc.so.6 $R/lib/libpthread.so.0 $R/usr/lib/libasound.so.2 $R/lib/ld-linux-mipsn8.so.1 \
    -o dist/.q2pinball/q2-q2pinball
tr -d '\r' < q2app > dist/.q2pinball/q2app
cp build/music.raw build/music2.raw build/music3.raw build/music4.raw build/icon.png build/icon-40.png build/pane.png dist/.q2pinball/
cp README.md dist/.q2pinball/README.txt
cp LICENSE dist/.q2pinball/LICENSE.txt
cp THIRD_PARTY.md dist/.q2pinball/THIRD_PARTY.txt
(cd dist && zip -qr q2pinball.zip .q2pinball)
echo dist/q2pinball.zip
