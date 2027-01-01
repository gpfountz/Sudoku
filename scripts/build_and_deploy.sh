#!/bin/bash
# SPDX-FileCopyrightText: 2026 Greg Pfountz
# SPDX-License-Identifier: GPL-3.0-only
# See LICENSE for license terms and the warranty disclaimer.

# Update dependencies, build, verify, and install Sudoku using this checkout's environment.
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "$0")/.." && pwd -P)"

# Build from an up-to-date main, or from the current branch if the user declines to switch.
# Refuse to continue with uncommitted changes, then restart from the updated copy so
# Bash never keeps reading a script that the pull replaced.
if [[ "${SUDOKU_DEPLOY_SYNCED:-}" != 1 ]]; then
    cd "$project_dir"
    if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
        printf 'Commit or stash your changes before deploying.\n' >&2
        exit 1
    fi
    branch="$(git branch --show-current)"
    switch_to_main=y
    if [[ "$branch" != main ]]; then
        switch_to_main=""
        while [[ "$switch_to_main" != [yn] ]]; do
            printf 'You are on %s, not main. Switch to main? (y = deploy main, n = deploy %s) ' \
                "${branch:-a detached commit}" "${branch:-this commit}"
            if ! read -r switch_to_main; then
                printf '\nNo answer; nothing was deployed.\n' >&2
                exit 1
            fi
            case "$switch_to_main" in
                [Yy] | [Yy][Ee][Ss]) switch_to_main=y ;;
                [Nn] | [Nn][Oo]) switch_to_main=n ;;
            esac
        done
    fi
    if [[ "$switch_to_main" == y ]]; then
        git switch main
        git pull --ff-only
    else
        if git config --get "branch.$branch.remote" > /dev/null; then
            git pull --ff-only
        else
            printf 'No remote branch is tracked; building the local commits.\n'
        fi
        printf 'Deploying %s, version %s.\n' "${branch:-a detached commit}" \
            "$(sed -n 's/^APP_VERSION.*"\(.*\)"$/\1/p' sudoku/version.py)"
    fi
    SUDOKU_DEPLOY_SYNCED=1 exec "$project_dir/scripts/build_and_deploy.sh" "$@"
fi

release_dir="${SUDOKU_RELEASE_DIR:-}"
applications_dir="${SUDOKU_APPLICATIONS_DIR:-$HOME/Applications}"
installed_bundle="$applications_dir/Sudoku.app"
extraction_dir=""
installation_dir=""
replacement_started=0

cleanup() {
    # Restore the prior bundle on failure and discard temporary staging directories.
    local cleanup_status=$?
    trap - EXIT
    if [[ "$cleanup_status" -ne 0 ]]; then
        if [[ -n "$installation_dir" && -e "$installation_dir/previous.app" ]]; then
            if ! rm -rf "$installed_bundle" ||
                ! mv "$installation_dir/previous.app" "$installed_bundle"; then
                printf 'Could not restore Sudoku. Previous app retained at: %s\n' \
                    "$installation_dir/previous.app" >&2
                exit 1
            fi
        elif [[ "$replacement_started" -eq 1 ]]; then
            rm -rf "$installed_bundle"
        fi
    fi
    if [[ -n "$installation_dir" ]]; then
        rm -rf "$installation_dir"
    fi
    if [[ -n "$extraction_dir" ]]; then
        rm -rf "$extraction_dir"
    fi
    exit "$cleanup_status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

cd "$project_dir"
if [[ ! -x .venv/bin/python ]]; then
    printf 'Create the project .venv with the packaging Python before building.\n' >&2
    exit 1
fi

applications_dir="$(.venv/bin/python -m sudoku.build_paths "$applications_dir")"
installed_bundle="$applications_dir/Sudoku.app"

# The shell retains the locked directory descriptor until its EXIT cleanup finishes.
exec 9< "$applications_dir"
.venv/bin/python - "$applications_dir" <<'PYTHON'
import fcntl
import sys

try:
    fcntl.flock(9, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    sys.exit(f"Another Sudoku deployment is using {sys.argv[1]}. Retry when it finishes.")
except OSError as error:
    sys.exit(f"Could not lock the Sudoku installation directory ({error}).")
PYTHON

if [[ -z "$release_dir" ]]; then
    release_dir="$(mktemp -d /private/tmp/sudoku-release.XXXXXX)"
fi
release_dir="$(.venv/bin/python -m sudoku.build_paths "$release_dir")"

printf 'Installing reviewed dependencies from requirements-dev.txt...\n'
.venv/bin/python -m pip install -r requirements-dev.txt
printf 'Checking dependency versions and license notices...\n'
.venv/bin/python -m sudoku.license_checks

.venv/bin/python scripts/build_app.py --output-dir "$release_dir"
extraction_dir="$(mktemp -d /private/tmp/sudoku-extracted.XXXXXX)"
ditto -x -k "$release_dir/Sudoku.zip" "$extraction_dir"
codesign --verify --deep --strict "$extraction_dir/Sudoku.app"

# Stage on the destination filesystem so installation uses a directory rename.
installation_dir="$(mktemp -d "$applications_dir/.sudoku-install.XXXXXX")"
ditto --norsrc "$extraction_dir/Sudoku.app" "$installation_dir/Sudoku.app"
codesign --verify --deep --strict "$installation_dir/Sudoku.app"

if [[ -e "$installed_bundle" ]]; then
    # Resolve the installed path at runtime and let the app flush its progress.
    # Stop if quitting is cancelled or stalls; first installs need no quit request.
    osascript - "$installed_bundle" <<'APPLESCRIPT'
on run arguments
    set sudoku_app_path to item 1 of arguments
    if application sudoku_app_path is running then
        tell application sudoku_app_path to quit
        repeat 100 times
            if not (application sudoku_app_path is running) then exit repeat
            delay 0.1
        end repeat
        if application sudoku_app_path is running then
            error "Sudoku is still running. Quit it before deploying."
        end if
    end if
end run
APPLESCRIPT
    mv "$installed_bundle" "$installation_dir/previous.app"
fi
replacement_started=1
mv "$installation_dir/Sudoku.app" "$installed_bundle"
codesign --verify --deep --strict "$installed_bundle"

printf 'Installed: %s\nBuild archive: %s\n' "$installed_bundle" "$release_dir/Sudoku.zip"
