#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail
export LC_ALL=C DEB_BUILD_MAINT_OPTIONS=hardening=+all
export SOURCE_DATE_EPOCH=1770000000
root=$PWD
out=${1:-/work/build}
mkdir "$out"
cd "$out"
echo 'd88d16014349c572776d5dc0a55e4b28e61caba857b5fbee47c3a49ca1591fef  /opt/source.tgz' | sha256sum -c -
echo 'f5da9043281c04b7eed746712b8d5985f25bf5af38e182eb2f101fe219df4a79  /usr/bin/inspircd' | sha256sum -c -
tar -xzf /opt/source.tgz --strip-components=1
extras=()
for file in src/modules/extra/m_*.cpp; do
    name=$(basename "$file" .cpp)
    if test -f "/usr/lib/inspircd/$name.so"; then extras+=("${name#m_}"); fi
done
printf '%s\n' "${extras[@]}" > enabled.txt
export CXX=g++
export CXXFLAGS="$(dpkg-buildflags --get CXXFLAGS) -ffile-prefix-map=$PWD=."
export CPPFLAGS="$(dpkg-buildflags --get CPPFLAGS)"
export LDFLAGS="$(dpkg-buildflags --get LDFLAGS)"
if [[ -n ${INSTRUMENT:-} ]]; then
    export CXXFLAGS="$CXXFLAGS -O1 -g1 -fno-omit-frame-pointer -fsanitize=$INSTRUMENT -fno-sanitize-recover=all"
    export LDFLAGS="$LDFLAGS -fsanitize=$INSTRUMENT"
fi
export INSPIRCD_DISABLE_RPATH=1 INSPIRCD_VERBOSE=1
./configure --enable-extras="${extras[*]}"
./configure --development --disable-auto-extras --distribution-label deb1 --gid irc --system --uid irc
mkdir modules
if [[ -n ${SINGLE_SOURCE:-} ]]; then
    cp "$SINGLE_SOURCE" src/modules/m_stripemoji.cpp
else
    stage=src/modules/m_stripemoji
    mkdir -p "$stage" src/generated
    cp "$root"/src/engine/* "$stage/"
    cp "$root"/src/inspircd/m_stripemoji.cpp "$stage/"
    cp "$root"/generated/emoji_tables.h src/generated/
fi
make -j1 INSPIRCD_TARGET=m_stripemoji target
cp -s /usr/lib/inspircd/*.so modules/
cp build/*/modules/m_stripemoji.so modules/
if [[ -z ${INSTRUMENT:-} ]]; then
    python3 "$root/tests/irc/elf.py" modules/m_stripemoji.so
fi
sha256sum modules/m_stripemoji.so /usr/bin/inspircd
