#!/usr/bin/env bash
# dmg.sh <app> <background> <dmg> unsigned|signed|notarized: make the disk image an app is installed from.
#
# The image is named after the app. It opens on a window that shows the app and Applications, side by side
# over <background>, a TIFF of 760 by 560 points. signed opens on this Mac; notarized, checked by Apple and
# stapled with its ticket, opens on any Mac.
set -euo pipefail

TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[[ $# == 4 && ( "$4" == unsigned || "$4" == signed || "$4" == notarized ) ]] || {
  echo "Usage: dmg.sh <app> <background> <dmg> unsigned|signed|notarized" >&2
  exit 2
}
APP="$1"
BACKGROUND="$2"
DMG="$(cd "$(dirname "$3")" && pwd)/$(basename "$3")"
MODE="$4"
[[ -d "$APP" ]] || { echo "There is no app at $APP; build it first." >&2; exit 1; }
NAME="$(basename "$APP" .app)"
VOLUME="$NAME Installer"
MOUNT="/Volumes/$VOLUME"
# The keychain profile notarytool signs in to Apple's notary service with: an App Store Connect API key,
# saved once by 'xcrun notarytool store-credentials xynolog-notary'.
NOTARY_PROFILE=xynolog-notary
if [[ "$MODE" != unsigned ]]; then SIGNING_IDENTITY="$("$TOOLS/developer-id.sh")"; fi

# The disk image mounted at $1, if any.
mounted_image() {
  hdiutil info | awk -F'\t' -v mount="$1" '
    /^image-path/ { image = $0; sub(/^image-path[ \t]*:[ \t]*/, "", image) }
    $NF == mount { print image }'
}

if [[ -e "$MOUNT" ]]; then
  # The installer this script built last, opened to look at it, is its own to eject.
  MOUNTED="$(mounted_image "$MOUNT")"
  [[ "$MOUNTED" == "$DMG" ]] || { echo "Eject '$MOUNT' before building the DMG; it is not $DMG." >&2; exit 1; }
  hdiutil detach "$MOUNT" -quiet
fi

WORK="$(mktemp -d -t app-dmg)"
ATTACHED=""
cleanup() {
  # Left mounted, the disk would stop the next build.
  if [[ -n "$ATTACHED" ]]; then hdiutil detach "$ATTACHED" -quiet || true; fi
  rm -rf "$WORK"
}
trap cleanup EXIT

STAGING="$WORK/staging"
RW_DMG="$WORK/installer-rw.dmg"
mkdir -p "$STAGING/.background"
ditto "$APP" "$STAGING/$NAME.app"
ln -s /Applications "$STAGING/Applications"
cp "$BACKGROUND" "$STAGING/.background/background.tiff"
rm -f "$DMG"
hdiutil create -quiet -volname "$VOLUME" -srcfolder "$STAGING" -fs HFS+ -ov -format UDRW "$RW_DMG"
hdiutil attach "$RW_DMG" -mountpoint "$MOUNT" -readwrite -noverify -quiet
ATTACHED="$MOUNT"
osascript - "$MOUNT" "$VOLUME" "$NAME.app" <<'APPLESCRIPT'
on run argv
  set {mountPath, volumeName, appFile} to argv
  set backgroundFile to POSIX file (mountPath & "/.background/background.tiff") as alias
  tell application "Finder"
    -- Finder can notice the disk a moment after hdiutil has mounted it.
    repeat 300 times
      if exists disk volumeName then exit repeat
      delay 0.1
    end repeat
    tell disk volumeName
      open
      delay 1
      set current view of container window to icon view
      set toolbar visible of container window to false
      set statusbar visible of container window to false
      set bounds of container window to {120, 100, 880, 682}
      set viewOptions to icon view options of container window
      set arrangement of viewOptions to not arranged
      set icon size of viewOptions to 96
      set text size of viewOptions to 13
      set background picture of viewOptions to backgroundFile
      set position of item appFile of container window to {190, 300}
      set position of item "Applications" of container window to {570, 300}
      close container window
      open
      update without registering applications
      delay 3
      close container window
    end tell
  end tell
end run
APPLESCRIPT
hdiutil detach "$MOUNT" -quiet
ATTACHED=""
# Finder writes the layout into .DS_Store as the volume unmounts: Iloc records hold the icon positions, pBBk the background.
CHECK="$WORK/check"
mkdir "$CHECK"
hdiutil attach "$RW_DMG" -mountpoint "$CHECK" -readonly -nobrowse -noverify -quiet
ATTACHED="$CHECK"
LAYOUT_SAVED=false
if grep -q Iloc "$CHECK/.DS_Store" && grep -q pBBk "$CHECK/.DS_Store"; then LAYOUT_SAVED=true; fi
hdiutil detach "$CHECK" -quiet
ATTACHED=""
$LAYOUT_SAVED || { echo "Finder did not save the installer window's layout in the image's .DS_Store." >&2; exit 1; }
hdiutil convert -quiet "$RW_DMG" -format UDZO -imagekey zlib-level=9 -ov -o "$DMG"
if [[ "$MODE" != unsigned ]]; then
  codesign --force --timestamp --sign "$SIGNING_IDENTITY" "$DMG"
fi
if [[ "$MODE" == notarized ]]; then
  # Apple's answer is read from what notarytool prints: any but Accepted stops here, with Apple's log of why.
  echo "Sending $DMG to Apple's notary service and waiting for its answer, which usually takes a few minutes; nothing shows until it comes."
  SUBMISSION="$(xcrun notarytool submit "$DMG" --keychain-profile "$NOTARY_PROFILE" --wait --output-format json)"
  ANSWER="$(python3 -c 'import json, sys; submission = json.loads(sys.argv[1]); print(submission["id"], submission["status"])' "$SUBMISSION")"
  SUBMISSION_ID="${ANSWER%% *}"
  SUBMISSION_STATUS="${ANSWER#* }"
  [[ "$SUBMISSION_STATUS" == Accepted ]] || {
    xcrun notarytool log "$SUBMISSION_ID" --keychain-profile "$NOTARY_PROFILE" >&2
    echo "Apple's notary service answered $SUBMISSION_STATUS for $DMG; its log is above." >&2
    exit 1
  }
  xcrun stapler staple "$DMG"
  spctl --assess --type open --context context:primary-signature "$DMG"
fi
echo "Packaged $DMG ($MODE)"
