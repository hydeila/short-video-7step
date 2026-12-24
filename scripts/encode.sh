#!/usr/bin/env bash
# Encode a JPEG frame sequence + mixed audio into the final short-video MP4.
# usage: bash encode.sh [framesDir=frames/seq] [audioWav=assets/audio/mix.wav] [out.mp4=final/film_1080x1920.mp4]
# Run from the project root (script cd's to its parent dir if placed in <proj>/scripts/).
set -e
cd "$(dirname "$0")/.."
IN_DIR="${1:-frames/seq}"
AUDIO="${2:-assets/audio/mix.wav}"
OUT="${3:-final/film_1080x1920.mp4}"
mkdir -p "$(dirname "$OUT")"
ffmpeg -y -hide_banner -loglevel error \
  -framerate 30 -start_number 0 -i "$IN_DIR/f_%05d.jpg" \
  -i "$AUDIO" \
  -map 0:v:0 -map 1:a:0 \
  -c:v libx264 -preset slow -crf 15 -pix_fmt yuv420p -profile:v high -level 4.2 \
  -x264-params "keyint=60:min-keyint=30:ref=4:aq-mode=3" \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -r 30 -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -movflags +faststart -shortest "$OUT"
echo "encoded -> $OUT"
ffprobe -v error -show_entries format=duration,size,bit_rate -show_entries stream=codec_name,width,height,r_frame_rate,pix_fmt,sample_rate,channels -of default=nw=1 "$OUT"
