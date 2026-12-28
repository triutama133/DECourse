#!/usr/bin/env bash
# Turn the rendered PNG files into the small web files in app/img.   bash art/blender/pack.sh <people folder> <scenes folder> <props folder>
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p app/img/people app/img/scenes app/img/props
webp() { ffmpeg -loglevel error -y -i "$1" -vf "$3" -c:v libwebp -quality "$4" -compression_level 6 "$2"; }
export -f webp
for f in "$1"/*.png; do echo "$f app/img/people/$(basename "$f" .png).webp scale=224:224:flags=lanczos 82"; done > /tmp/pack.$$
for f in "$2"/hq-*.png; do echo "$f app/img/scenes/$(basename "$f" .png).webp scale=840:-2:flags=lanczos 80"; done >> /tmp/pack.$$
for f in "$2"/room-*.png; do echo "$f app/img/scenes/$(basename "$f" .png).webp crop=1200:470:0:0 80"; done >> /tmp/pack.$$
for f in "$2"/desk-*.png; do echo "$f app/img/scenes/$(basename "$f" .png).webp null 80"; done >> /tmp/pack.$$
for f in "$3"/*.png; do echo "$f app/img/props/$(basename "$f" .png).webp scale=300:300:flags=lanczos 84"; done >> /tmp/pack.$$
xargs -P 6 -L 1 bash -c 'webp "$@"' _ < /tmp/pack.$$
rm /tmp/pack.$$
# the film: the site has a light and a dark theme, so the film brings its own calm background
BG="color=c=0xe9eef4:s=1200x400:r=24"
ffmpeg -loglevel error -y -framerate 24 -i "$2/pipeline_%03d.png" -f lavfi -i "$BG" -filter_complex "[0]crop=1200:400:0:100[p];[1][p]overlay=shortest=1:format=auto,format=yuv420p" -c:v libx264 -crf 24 -preset slow -movflags +faststart -an app/img/scenes/pipeline.mp4
ffmpeg -loglevel error -y -i "$2/pipeline_010.png" -f lavfi -i "$BG" -filter_complex "[0]crop=1200:400:0:100[p];[1][p]overlay=format=auto" -frames:v 1 -c:v libwebp -quality 82 app/img/scenes/pipeline.webp
du -sh app/img
