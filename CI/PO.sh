#!/bin/sh
echo ""

# cd instead of pushd: /bin/sh is dash on Ubuntu, which has no pushd
root=$(pwd)
cd "$(dirname "$0")"/../usr/lib/enigma2/python/Plugins/Extensions/*/locale || exit 1
./updatepot.sh
cd "$root" || exit 1

git add -u
git add -- ./*
git commit -m "PO/POT update"

echo "PO Update Done!"
echo ""
