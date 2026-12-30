# app-tools

The scripts that turn a brand into the files apps use. They hold no artwork and
name no app: what they draw, and for whom, comes from the brand they are run on.

A repository pins this one as a git submodule at `app-tools/` and runs the
scripts from there. It takes a fix by moving its pin. The scripts use the
`build-tools/` of the repository that runs them, which is
[xynolog/build-tools](https://github.com/xynolog/build-tools), so that each
repository pins it once.

| Command | What it does | Who runs it |
|---|---|---|
| `bash app-tools/generate.sh artwork <brand>` | Writes every picture made from a brand checkout's `src/`, into the checkout: the app icons in `app-icon/`, the mark alone in `menu-bar/`, and each app's installer background in `installer-background/` | The brand |
| `bash app-tools/generate.sh swift-colours <project> <file>` | Writes the colours of the brand pinned at `<project>/brand` as Swift: the mark's, the motivations', the states' and the themes' | An app in Swift |

## How they run

`generate.sh` runs the Python here in the image `renderer/Dockerfile` describes,
under Apple `container`, Docker or Podman, so that every machine writes the same
bytes. That image is a Debian one pinned by digest, with packages from the Debian
snapshot it was built from. It is pulled from `ghcr.io/xynolog/ci-brand` where
that has it, and built here where it does not (`ci-images.json`).

Text is drawn in the brand's `fonts/` alone: fontconfig is shown that folder and
refuses the fonts the image's packages bring. `artwork.py` stops if it is offered
any other font, or if a text asks for a family or weight no font there has,
rather than let another font stand in.

`artwork.py` owns the folders it writes: it empties each and writes it again.

## The Swift file's digest

An app commits the Swift file, as it is code the app is built from. The file's
second line is the SHA-256 of these, one after another: the brand's
`src/mark.svg` and `src/palette.toml`, `brand_sources.py` and `swift_colours.py`
here, and all of the file after that line. An app's own tests work it out again,
and fail when the brand or app-tools it pins has moved, or the file was edited
by hand, without the file being written again.

## Tests

`python3 -m unittest discover tests`, with Python 3.11 or later. CI runs them.

## Licence

The GNU General Public License, version 3 (`LICENSE`). The pictures the scripts
make from a brand stay under that brand's own terms.
