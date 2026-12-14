#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# Build the daemon and every core module in a fresh, separate tree.
set -euo pipefail
out=${1:-/work/stock51}
mkdir "$out"
cd "$out"
echo 'd88d16014349c572776d5dc0a55e4b28e61caba857b5fbee47c3a49ca1591fef  /opt/source.tgz' | sha256sum -c -
tar -xzf /opt/source.tgz --strip-components=1
export CXX=g++ INSPIRCD_DISABLE_RPATH=1 INSPIRCD_VERBOSE=1
./configure --development --disable-auto-extras --distribution-label deb1 --gid irc --system --uid irc
export CXXFLAGS="-O0 -g0 -fno-omit-frame-pointer -fsanitize=address"
export LDFLAGS="-fsanitize=address"
make -j1 INSPIRCD_TARGET="inspircd coremods" target
