#!/bin/zsh
# pack/lite/build.sh [folder from pack/slim.mjs, with assets and node_modules] [output folder]   makes one wheel with the code, the page and the assets. It uploads nothing.
# Play it: uvx --from <the .whl file> grand-theft-graph
set -e
here=${0:A:h}; top=${here:h:h}; files=${1:-$top}; out=${2:-$here/dist}; files=${files:A}; assets=$files/assets; out=${out:A}
[[ -d $assets ]] || { print "No assets folder: $assets"; exit 1 }
cd $top
[[ -f play/build.py ]] && python3 play/build.py      # the public copy has a ready page
tmp=$(mktemp -d); trap 'rm -rf $tmp' EXIT
g=$tmp/grand_theft_graph/game
mkdir -p $g/play $g/chase $g/route $g/node_modules/three/examples
cp pack/lite/pyproject.toml $tmp/
cp pack/lite/grand_theft_graph/*.py $tmp/grand_theft_graph/
cp CREDITS.md $g/
cp node_modules/three/LICENSE node_modules/three/package.json $g/node_modules/three/
cp -RL $files/node_modules/three/build $g/node_modules/three/build
cp -RL $files/node_modules/three/examples/jsm $g/node_modules/three/examples/jsm
cp -RL $assets $g/assets
cp -R ui $g/ui
cp -R route/img $g/route/img
cp chase/*.py $g/chase/
cp -R play/miami play/sf $g/play/
cp play/game.py play/story.py play/server.py play/sf_city.py play/index.html $g/play/
find $tmp \( -name .DS_Store -o -name __pycache__ -o -name notes.md \) -prune -exec rm -rf {} +      # notes stay out
mkdir -p $out
uv build -q --wheel --out-dir $out $tmp
rm -f $out/.gitignore
ls -l $out/*.whl
