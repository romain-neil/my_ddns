#!/usr/bin/env bash
# Install the latest published my_ddns release without changing system Python.
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: bash install.sh [--dest DIRECTORY] [--install-deps]

Downloads the latest stable GitHub release into DIRECTORY (default: ./my_ddns)
and installs its Python dependencies in a virtual environment.
An existing destination is never overwritten.
--install-deps  Install missing OS prerequisites on Debian/Ubuntu using apt.
EOF
}

dest=my_ddns
install_deps=false
while (( $# )); do
    case "$1" in
        --dest)
            [[ $# -ge 2 && -n "$2" ]] || { usage >&2; exit 2; }
            dest=$2; shift 2 ;;
        --install-deps) install_deps=true; shift ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; exit 2 ;;
    esac
done

if [[ "$(uname -s)" != Linux ]]; then
    echo "This installer is intended for Linux." >&2
    exit 1
fi

if [[ -e "$dest" || -L "$dest" ]]; then
    echo "Destination already exists: $dest" >&2
    exit 1
fi

if "$install_deps"; then
    if ! command -v apt-get >/dev/null; then
        echo "--install-deps is supported on Debian/Ubuntu; install curl and Python 3.10+ with venv support manually." >&2
        exit 1
    fi
    apt=(apt-get)
    if (( EUID != 0 )); then
        apt=(sudo apt-get)
    fi
    # System package changes are opt-in; no unattended sudo or elevation otherwise.
    "${apt[@]}" install curl python3 python3-venv ca-certificates
fi

for cmd in curl python3; do
    command -v "$cmd" >/dev/null || {
        echo "Missing $cmd. Install it with your package manager or use --install-deps on Debian/Ubuntu." >&2
        exit 1
    }
done
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || {
    echo "Python 3.10 or newer is required." >&2
    exit 1
}

tmp=$(mktemp -d)
created=false
complete=false
cleanup() {
    rm -rf -- "$tmp"
    if "$created" && ! "$complete"; then
        rm -rf -- "$dest"
    fi
}
trap cleanup EXIT

# GitHub's latest-release redirect identifies its published stable release,
# not the newest arbitrary tag. Avoid the unauthenticated JSON API's rate limit.
repo=https://github.com/romain-neil/my_ddns
latest_url=$(curl -fsSL --connect-timeout 10 --max-time 60 \
    --proto '=https' --proto-redir '=https' -o /dev/null \
    -w '%{url_effective}' "$repo/releases/latest")
tag=${latest_url#"$repo/releases/tag/"}
if [[ "$latest_url" == "$tag" || ! "$tag" =~ ^v?[0-9]+(\.[0-9]+)*$ ]]; then
    echo "Unable to identify a stable my_ddns release." >&2
    exit 1
fi
echo "Installing my_ddns $tag"
curl -fsSL --connect-timeout 10 --max-time 120 --proto '=https' \
    --proto-redir '=https' "$repo/archive/refs/tags/$tag.zip" -o "$tmp/release.zip"

# Extract the contents of GitHub's single top-level archive directory into
# staging, refusing unsafe paths and symlinks before creating the destination.
python3 - "$tmp/release.zip" "$tmp/source" <<'PY'
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1]) as archive:
    root = None
    target = Path(sys.argv[2])
    target.mkdir()
    for member in archive.infolist():
        path = PurePosixPath(member.filename)
        if (path.is_absolute() or ".." in path.parts
                or "\\" in member.filename or not path.parts
                or stat.S_ISLNK(member.external_attr >> 16)):
            sys.exit("Unsafe release archive path.")
        if root is None:
            root = path.parts[0]
        if path.parts[0] != root:
            sys.exit("Unexpected release archive layout.")
        relative = Path(*path.parts[1:])
        if len(path.parts) == 1:
            if not member.is_dir():
                sys.exit("Unexpected release archive layout.")
            continue
        output = target / relative
        if member.is_dir():
            output.mkdir(parents=True, exist_ok=True)
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, output.open("wb") as dest:
                shutil.copyfileobj(source, dest)
    for required in ("main.py", "requirements.txt"):
        if not (target / required).is_file():
            sys.exit(f"Release is missing {required}.")
PY

mkdir -- "$dest"
created=true
cp -a -- "$tmp/source/." "$dest/"
python3 -m venv "$dest/venv" || {
    echo "Could not create a virtual environment. Install your distro's Python venv package." >&2
    exit 1
}
"$dest/venv/bin/python" -m pip install -r "$dest/requirements.txt"
complete=true
printf 'Installed my_ddns %s in %s\n' "$tag" "$dest"
printf 'To run it after configuring your DNS connector:\n  cd %q\n  ./venv/bin/python main.py\n' "$dest"
