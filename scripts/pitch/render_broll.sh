#!/usr/bin/env bash
# Render the five generative B-roll shots for docs/pitch/VIDEO_45S.md.
#
# Prerequisite (one time, interactive):  belt login
# Costs credits per clip; check the account balance first.
#
# Usage:  bash scripts/pitch/render_broll.sh [outdir]
set -euo pipefail

OUT="${1:-build/pitch/broll}"
mkdir -p "$OUT"
export PATH="$HOME/.local/bin:$PATH"

if ! belt auth status >/dev/null 2>&1; then
  echo "belt is not authenticated. Run: belt login" >&2
  exit 2
fi

run() { # run <id> <app> <json>
  local id="$1" app="$2" payload="$3"
  echo "== $id  ($app)"
  belt app run "$app" --input "$payload" > "$OUT/$id.json"
  echo "   receipt: $OUT/$id.json"
}

run b1-paper-macro google/veo-3-1 '{"prompt":"Extreme macro, a single line of printed monospace text on warm off-white cotton paper, shallow depth of field, slow lateral dolly, soft window light from the left, dust motes, no camera shake, muted warm grade, 4k, cinematic","duration":6,"resolution":"1080p"}'
run b2-printout-desk klingai/video-v4 '{"prompt":"Overhead shot of an accountant desk, stacks of fanfold green-bar printout and a mechanical calculator, hands out of frame, slow push-in, warm tungsten, film grain, muted oxblood and amber palette, no people, 1080p","duration":5}'
run b3-ink-water google/veo-3-1 '{"prompt":"Abstract slow motion of fine ink diffusing in clear water against a warm paper-coloured background, macro, backlit, extremely slow, elegant, no bubbles, muted, 4k","duration":5,"resolution":"1080p"}'
run b4-sealed-rack klingai/video-v4 '{"prompt":"A sealed brushed-steel equipment rack in a dark data centre, single warm status LED, very slow orbital camera move, volumetric haze, deep shadows, no logos, no text, cinematic, 1080p","duration":5}'
run b5-pen-strikeout google/veo-3-1 '{"prompt":"Macro of a fountain pen crossing out a figure on ledger paper, ink absorbing into the fibres, single continuous slow move, warm light, shallow focus, muted palette, 4k","duration":5,"resolution":"1080p"}'

echo
echo "Done. Inspect receipts for output URLs, then download into $OUT/video/."
echo "Foley: belt app run infsh/mmaudio --input '{\"video_input\":\"<url>\",\"prompt\":\"<cue>\"}'"
