#!/bin/sh
# Build Dromograph and install it for the current user.
# Usage: ./install.sh [DIRECTORY]
set -eu
# With CDPATH set, cd can go to another directory of the same name.
unset CDPATH

stop() { echo "install.sh: $1" >&2; exit 1; }

case ${1-} in
    -h | --help)
        echo "Usage: ./install.sh [DIRECTORY]"
        echo "Builds Dromograph and copies it to DIRECTORY, or to ~/.local/bin."
        exit 0 ;;
    -*) stop "unknown option $1. Usage: ./install.sh [DIRECTORY]" ;;
esac
[ $# -le 1 ] || stop "give one directory at most"

[ "$(uname -sm)" = "Darwin arm64" ] || stop "Dromograph needs a Mac with Apple Silicon"
[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 15 ] || stop "Dromograph needs macOS 15 or later"
xcode-select -p >/dev/null 2>&1 || stop "first install the Xcode Command Line Tools: xcode-select --install"
blood=$(command -v blood || echo "$HOME/.blood/bin/blood")
[ -x "$blood" ] || stop "first install Blood 0.0.25: https://github.com/anomalyco/blood/releases/tag/v0.0.25"

# Find the full path before leaving the current directory.
target=${1:-"$HOME/.local/bin"}
mkdir -p "$target"
target=$(cd "$target" && pwd)
program=$target/dromograph
if [ -e "$program" ] || [ -L "$program" ]; then
    { [ -f "$program" ] && grep -q "dromograph: see why a workflow" "$program"; } ||
        stop "$program exists and is not Dromograph. Choose another directory"
fi

cd "$(dirname "$0")"
# Build beside the target, so that the last step replaces an old version at once.
staging=$(mktemp -d "$target/.dromograph.XXXXXX")
trap 'rm -rf "$staging"' EXIT
trap 'exit 1' HUP INT TERM
echo "Building Dromograph... The first build can take a minute."
{ "$blood" pkg fetch && "$blood" build dromograph.main -o "$staging/dromograph"; } >"$staging/log" 2>&1 || {
    cat "$staging/log" >&2
    stop "the build failed"
}
version=$("$staging/dromograph" --version) || stop "the new program does not start, so nothing was installed"
chmod 755 "$staging/dromograph"
mv -f "$staging/dromograph" "$program"
echo "Installed $version in $program"

found=$(command -v dromograph || true)
if [ "$found" = "$program" ]; then
    echo "Try it: dromograph gui example"
elif [ -n "$found" ]; then
    echo "Your shell finds another copy first: $found"
else
    echo "Your shell does not look in $target yet. Add this line to ~/.zshrc, then open a new terminal:"
    # Escape what a shell would expand between double quotes.
    printf '  export PATH="%s:$PATH"\n' "$(printf '%s' "$target" | sed 's/[\\"$`]/\\&/g')"
    echo "Then try: dromograph gui example"
fi
