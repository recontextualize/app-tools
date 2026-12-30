# app-tools

The scripts that turn a brand into the files apps use, and a Mac app into its
installer. They hold no artwork and name no app: what they draw, and for whom,
comes from the brand and the app they are run on.

A repository pins this one as a git submodule at `app-tools/` and runs the
scripts from there. It takes a fix by moving its pin. The scripts use the
`build-tools/` of the repository that runs them, which is
[xynolog/build-tools](https://github.com/xynolog/build-tools), so that each
repository pins it once.

| Command | What it does | Who runs it |
|---|---|---|
| `bash app-tools/generate.sh artwork <brand>` | Writes every picture made from a brand checkout's `src/`, into the checkout: the app icons in `app-icon/`, the avatar in `avatar/`, the mark alone in `menu-bar/`, and each app's installer background in `installer-background/` | The brand |
| `bash app-tools/generate.sh swift-colours <project> <file>` | Writes the colours of the brand pinned at `<project>/brand` as Swift: the mark's, the wordmark's, the apps' own, the motivations', the states' and the themes' | An app in Swift |
| `bash app-tools/developer-id.sh` | Prints the SHA-1 of the keychain's one Developer ID Application identity, and stops where there is none or more than one | An app that signs itself |
| `bash app-tools/dmg.sh <app> <background> <dmg> unsigned\|signed\|notarized` | Makes the disk image a Mac app is installed from, named after the app, its window laid out over the background; and signs it, or has Apple notarize it and staples the ticket | A Mac app |
| `sh app-tools/notices.sh < <libraries>` | Prints the licence and notice files of every library it is given, each a line of its name, a tab and its folder, and stops at one that has none | An app, for what it carries |
| `sh app-tools/go-notices.sh <package>` | Prints those of Go and of every module in a Go program, run in its source with the build's `GOOS` and `GOARCH` | An app that carries a Go program |

## How generate.sh runs

It runs the Python here in the image `renderer/Dockerfile` describes,
under Apple `container`, Docker or Podman, so that every machine writes the same
bytes. That image is a Debian one pinned by digest, with packages from the Debian
snapshot it was built from. It is pulled from `ghcr.io/xynolog/ci-brand` where
that has it, and built here where it does not (`ci-images.json`).

Text is drawn in the brand's `fonts/` alone: fontconfig is shown that folder and
refuses the fonts the image's packages bring. `artwork.py` stops if it is offered
any other font, or if a text asks for a family or weight no font there has,
rather than let another font stand in.

`artwork.py` owns the folders it writes: it empties each and writes it again.

## The installer

`dmg.sh` has Finder lay the window out, so it needs a Mac someone is signed in to,
and a Finder window shows for a few seconds. It then mounts the image again and
stops unless Finder saved the layout in it. Notarizing needs an App Store Connect
API key, saved once with `xcrun notarytool store-credentials xynolog-notary`.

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
