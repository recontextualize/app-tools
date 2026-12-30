#!/bin/sh
# go-notices.sh <package> > notices: print the licences of Go and of every module in a Go program.
#
# Run it in the program's source once it is built, with the build's GOOS and GOARCH, as the modules a
# program takes can differ with them.
set -eu

tools="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
go list -mod=readonly -deps -f '{{with .Module}}{{.Path}} {{.Version}}{{"\t"}}{{.Dir}}{{end}}' "$1" > "$work/modules"
{
  for file in LICENSE PATENTS; do printf 'Go %s\t%s\n' "$(go env GOVERSION)" "$(go env GOROOT)/$file"; done
  sed '/^$/d' "$work/modules" | LC_ALL=C sort -u
} > "$work/libraries"
sh "$tools/notices.sh" < "$work/libraries"
