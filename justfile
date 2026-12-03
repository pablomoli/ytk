set shell := ["zsh", "-cu"]

repo := justfile_directory()

# List available recipes.
default:
    @just --list

# Install Python development dependencies and frontend packages.
setup:
    cd "{{ repo }}" && uv sync --extra dev
    cd "{{ repo }}/web" && vp install

# Run every supported quality gate.
check:
    "{{ repo }}/scripts/check-quality"

# Run complete Python and frontend lint checks.
lint:
    cd "{{ repo }}" && uv run --extra dev ruff check ytk scripts tests experiments labs
    cd "{{ repo }}/web" && vp lint

# Format supported Python and frontend source.
format:
    cd "{{ repo }}" && uv run --extra dev ruff format ytk scripts tests experiments labs
    cd "{{ repo }}/web" && vp fmt

# Run backend and frontend type checks.
typecheck:
    cd "{{ repo }}" && uv run --extra dev pyright
    cd "{{ repo }}/web" && vp exec tsc -b

# Run the fast Python and Chromium frontend suites.
test: test-python test-web test-extension

# Run the fast Python suite.
test-python:
    cd "{{ repo }}" && uv run --extra dev pytest

# Run the Chromium frontend suite.
test-web:
    cd "{{ repo }}/web" && vp exec vitest run

# Build the local frontend bundle (the wheel builds its own via hatch_build.py).
build-web:
    cd "{{ repo }}/web" && vp build

# Run the live retrieval evaluation.
eval:
    cd "{{ repo }}" && uv run ytk eval

# Run the hub in the foreground. Optional port frees :6969 for the live hub
# when testing a branch checkout: `just ui 8877`.
ui port="":
    cd "{{ repo }}" && uv run ytk ui {{ if port == "" { "" } else { "--port " + port } }}

# Restart the installed hub service.
ui-restart:
    ytk ui restart

# Show Chroma service and collection status.
chroma-status:
    ytk chroma status

# Reinstall the ytk tool from this checkout.
install-tool:
    cd "{{ repo }}" && uv tool install --reinstall .

# Copy a silent render to a <name>-audio.mp4 beside it. Manim emits no audio
# stream at all, which social uploaders reject; -c:v copy keeps the video bits.
audio-track file:
    ffmpeg -y -v error -i "{{ file }}" \
        -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100 \
        -c:v copy -c:a aac -shortest \
        "{{ without_extension(file) }}-audio.mp4"

# Run the Zen capture extension's unit tests.
test-extension:
    cd "{{ repo }}/extension" && node --test

# Package the Zen capture extension as an unsigned .xpi under ~/.ytk/extension.
build-extension:
    cd "{{ repo }}/extension" && npx --yes web-ext build --overwrite-dest --ignore-files tests package.json README.md --filename "ytk-capture-{version}.xpi" --artifacts-dir "$HOME/.ytk/extension"
