# Changelog

The version is `version` in `.claude-plugin/plugin.json` (and the marketplace entry). A new version is what makes
Claude Code offer the update.

## 1.0.0
- Story planning: `script.json` carries the video's question and answer, and each scene its question and point.
- Story read (`p2v story`, step 5b): a fresh reader hears the narration once and sends back scenes that jump, list
  facts, miss their point or are written for the eye.
- Script only: `/paper2video <link> script only` (or `p2v run <link> --script-only`) stops after the story read.
- Write for the ear: colons, semicolons, asides and abbreviations in the narration are a `p2v check` WARN.
- Plugin version added, so marketplace updates show up.
