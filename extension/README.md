# ytk capture (Zen extension)

Collects video links into named baskets; each basket ends as Copy all (links
for a Claude session) or Ingest (sent to the hub on :6969, tagged with the
basket name). Design: `docs/superpowers/specs/2026-12-03-zen-capture-extension-design.md`.

While Instagram is paused, Ingest keeps Instagram links in the basket
(`INSTAGRAM_PAUSED` in `src/baskets.js`); Copy all still includes them.

## Install (permanent, unsigned)

Zen 1.24.3b is built with `MOZ_REQUIRE_SIGNING: false` (checked in its
`omni.ja`, `modules/AppConstants.sys.mjs`), so it honors the signing pref:

1. `about:config` -> `xpinstall.signatures.required` = `false`
2. `just build-extension` -> `~/.ytk/extension/ytk-capture-<version>.xpi`
3. `about:addons` -> gear -> Install Add-on From File -> pick that file

After a code change: bump `version` in `manifest.json`, rebuild, install again.

## Develop

- `just test-extension` runs the unit tests (`node --test`).
- `npx web-ext lint --source-dir extension` checks the manifest and sources.
- Temporary load without the pref: `about:debugging#/runtime/this-firefox` ->
  Load Temporary Add-on -> `extension/manifest.json` (gone on restart).
