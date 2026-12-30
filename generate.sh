#!/usr/bin/env bash
# generate.sh artwork <brand>: write every picture made from a brand checkout's src/, into the checkout (artwork.py).
# generate.sh swift-colours <project> <file>: write the colours of the brand at <project>/brand as Swift
#   (swift_colours.py).
#
# Both run in the pinned renderer, so every machine writes the same bytes. The renderer
# (renderer/Dockerfile) is named by what it is made from: pulled from ghcr.io/xynolog/ci-brand where
# that has it, and built here where it does not. The brand or project brings Xynolog's build-tools, at
# build-tools/, which pick the container engine and the image.
set -euo pipefail

TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
usage() { echo "Usage: generate.sh artwork <brand> | swift-colours <project> <file>" >&2; exit 2; }
[[ $# -ge 2 ]] || usage
ROOT="$(cd "$2" && pwd -P)"
case "$1" in
  artwork)
    [[ $# == 2 ]] || usage
    # Text is drawn in the brand's fonts/ alone: fontconfig is shown /brand/fonts and refuses the
    # fonts the packages bring.
    mounts=(--volume "$ROOT:/brand")
    command=(python3 -B /app-tools/artwork.py /brand) ;;
  swift-colours)
    [[ $# == 3 ]] || usage
    folder="$(cd "$(dirname "$3")" && pwd -P)"
    mounts=(--volume "$ROOT/brand:/brand:ro" --volume "$folder:/output")
    command=(python3 -B /app-tools/swift_colours.py /brand "/output/$(basename "$3")") ;;
  *) usage ;;
esac

source "$ROOT/build-tools/container-runtime.sh"
RUNTIME="$(detect_container_runtime)"
# -B: bytecode in build-tools would show as a change to it.
RENDERER="$(python3 -B "$ROOT/build-tools/ci-images.py" --root "$TOOLS" built renderer)"
"$RUNTIME" run --rm --platform linux/amd64 --volume "$TOOLS:/app-tools:ro" "${mounts[@]}" "$RENDERER" "${command[@]}"
