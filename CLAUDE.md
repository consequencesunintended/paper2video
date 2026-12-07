# Working on paper2video

- **Bump the plugin version with every change that is pushed.** The version is in two places that must match:
  `.claude-plugin/plugin.json` and the `paper2video` entry of `.claude-plugin/marketplace.json`. Claude Code only
  offers a plugin update when this version changes. Patch (1.0.0 → 1.0.1) for fixes and wording, minor
  (1.0.x → 1.1.0) for a new check, step or option. Add a line to `CHANGELOG.md` for the new version.
  `tests/test_python.py` fails when the two versions differ.
