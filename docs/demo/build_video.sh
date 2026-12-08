#!/usr/bin/env bash
# build_video.sh — assemble docs/demo/longtail-scout-demo.mp4 from segment
# PNGs (docs/screenshots/*.png + title/end cards) and Piper narration WAVs
# (docs/demo/narration/*.wav). Each segment lasts as long as its narration
# (min 5s for title, min 8s for end card). Output: 1920x1080 30fps H.264 + AAC.
set -euo pipefail
BASE="$HOME/workspace/web3-bounties/long-tail-ai-agent"
DEMO="$BASE/docs/demo"
SHOT="$BASE/docs/screenshots"
FFMPEG=/usr/bin/ffmpeg
OUT="$DEMO/longtail-scout-demo.mp4"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

# segment list: "name|image|wav|min_seconds"
SEGMENTS=(
  "title|$SHOT/title.png|$DEMO/narration/title.wav|5"
  "terminal|$SHOT/terminal.png|$DEMO/narration/terminal.wav|20"
  "watchlist|$SHOT/watchlist.png|$DEMO/narration/watchlist.wav|25"
  "memo|$SHOT/memo.png|$DEMO/narration/memo.wav|25"
  "scoring|$SHOT/scoring.png|$DEMO/narration/scoring.wav|20"
  "end|$SHOT/end.png|$DEMO/narration/end.wav|8"
)

i=0
PARTS=()
for spec in "${SEGMENTS[@]}"; do
  IFS='|' read -r name img wav minsec <<< "$spec"
  [ -f "$img" ] || { echo "MISSING image $img"; exit 1; }
  [ -f "$wav" ] || { echo "MISSING wav $wav"; exit 1; }
  dur=$("$FFMPEG" -v error -show_entries format=duration -of csv=p=0 "$wav" 2>/dev/null \
        || ffprobe -v error -show_entries format=duration -of csv=p=0 "$wav")
  # add 0.8s breathing room; respect minimum
  seg=$(python3 -c "print(max(float('$minsec'), float('$dur') + 0.8))")
  echo "segment $name: narration ${dur}s -> video ${seg}s"
  # static full-frame segment (no Ken Burns: the slides run to the frame edge,
  # any zoom would crop the 24h column / footer)
  "$FFMPEG" -y -v error -framerate 30 -loop 1 -i "$img" -i "$wav" \
    -filter_complex "[0:v]scale=1920:1080,format=yuv420p[v]" \
    -map "[v]" -map 1:a -t "$seg" -r 30 -c:v libx264 -preset medium -crf 20 \
    -c:a aac -b:a 160k -shortest "$TMP/part$i.mp4"
  PARTS+=("file '$TMP/part$i.mp4'")
  i=$((i+1))
done

printf '%s\n' "${PARTS[@]}" > "$TMP/list.txt"
"$FFMPEG" -y -v error -f concat -safe 0 -i "$TMP/list.txt" -c copy "$OUT"
ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT"
ls -la "$OUT"
