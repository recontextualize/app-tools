#!/bin/sh
# notices.sh < libraries > notices: print the licence and notice files of every library an app carries.
#
# Each line it reads is a library's name, a tab, and the library's folder, or one file of its. It stops
# at a library with no such file. It is POSIX sh, so that a build can run it in the container where the
# libraries are.
set -eu

tab="$(printf '\t')"
read_any=false
while IFS="$tab" read -r name path || [ -n "$name" ]; do
  read_any=true
  [ -e "$path" ] || { echo "$name: there is nothing at $path" >&2; exit 1; }
  # A folder's node_modules holds other libraries, each with a line of its own.
  files="$(find "$path" -name node_modules -prune -o -type f \( \
    -iname 'licen[cs]e' -o -iname 'licen[cs]e[._-]*' -o -iname 'licen[cs]es[._-]*' -o -iname unlicense \
    -o -iname copying -o -iname 'copying[._-]*' -o -iname copyright -o -iname 'copyright[._-]*' \
    -o -iname notice -o -iname 'notice[._-]*' -o -iname patents -o -iname 'third*party*' \) \
    ! -name '*.go' ! -name '*.h' ! -name '*.js' ! -name '*.cjs' ! -name '*.mjs' ! -name '*.ts' ! -name '*.map' \
    ! -name '*.json' ! -name '*.py' ! -name '*.swift' ! -name '*.yml' ! -name '*.yaml' ! -name '*.prototext' \
    -print | LC_ALL=C sort)"
  [ -n "$files" ] || { echo "$name: no licence file in $path" >&2; exit 1; }
  printf '%s\n' "$files" | while IFS= read -r file; do
    case "$file" in "$path") shown="${file##*/}" ;; *) shown="${file#"$path"/}" ;; esac
    printf '================ %s: %s ================\n\n' "$name" "$shown"
    cat "$file"
    printf '\n\n'
  done
done
$read_any || { echo "notices.sh was given no libraries" >&2; exit 1; }
