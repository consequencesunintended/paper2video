# Changelog

The version is `version` in `.claude-plugin/plugin.json` (and the marketplace entry). A new version is what makes
Claude Code offer the update.

## 1.7.0
- Your own voice: Pocket TTS (Kyutai) as an optional third engine. `p2v setup pocket` installs it with the CPU-only
  PyTorch build; `p2v voice add <sample.wav> <name>` keeps a 15-30 s sample in `<work>/voices/`; then
  `"tts": {"engine": "pocket", "voice": "<name>"}` (or `/paper2video <paper> voice <name>`). The encoded voice is cached,
  `speed` time-stretches it (pitch kept), and `p2v doctor` shows whether it is installed. Cloning needs the model's
  terms accepted on Hugging Face and a login once.

## 1.6.6
- SKILL.md: the dark-look option has its own section.

## 1.6.5
- The dark look on request: `/paper2video <paper> dark` sets `"style": {"theme": "dark"}` in script.json (README,
  SKILL.md). The light theme stays the default for full videos.

## 1.6.4
- Light theme: more room around text in boxes. Text keeps at least 12 px from the top and bottom outline of the box
  it sits in (drawn up to 15% smaller where the box is tight); label pills and the "where" tabs are taller.

## 1.6.3
- Light theme: larger type, closer to the mockup. Text up to 34 px is drawn 35% larger and 35-59 px 15% larger;
  titles keep their size. Text with a fixed width is made smaller to fit instead of being squeezed.

## 1.6.2
- Light theme again, now as in the mockup: every box, panel, tab and bar gets the same thick black outline, all text
  is bold black (white only on black pills), colour stays only in fills (tinted tab, coloured bars, arrows), inner
  boxes are white, the subtitle a solid black box with bold white text. Default for full videos; `"style":
  {"theme": "dark"}` keeps the dark look pixel for pixel; shorts stay dark.

## 1.6.1
- Back to the dark look: the 1.6.0 light theme is removed (engine, Nunito font and docs as in 1.5.0).

## 1.5.0
- Questions sound like questions: `p2v tts` voices each sentence of a narration line on its own and joins them with a
  short pause (0.35 s after "?" or "!", 0.2 s after a full stop), so "Why is it like that? The robot learns from
  visuals." gets its rise and a beat before the answer. Subtitles, the script and the timing format are unchanged;
  `"tts": {"split": false}` in script.json turns it off. Re-run `p2v tts` (and preview, render) on a job to hear it.

## 1.4.0
- The screen is for pictures: `p2v check` WARNs (after `p2v preview`) on a scene that draws more than one line of 5+
  words, or more than 25 words in all, next to the subtitle. Subtitles, scene labels, "higher is better", claim labels,
  numbers and formulas are not counted. A scene that has to show text: script.json `"allow_screen_text"`.
- The guides say glosses and conditions instead of drawing them (labels of a few words at most), and a new
  "Text on screen" section in references/scene-authoring.md. Full videos only; shorts keep their cards.

## 1.3.0
- Audio mode: a recording about the paper (a podcast) is the narration, and the video is made around it.
  `/paper2video <link> audio <file or URL>` or `p2v run <link> --audio <file or URL>`.
  - `p2v audio <job> <file or URL>` transcribes it with word times (faster-whisper, installed on first use; or
    `--words` from any tool) into sentences `s0`, `s1`, ... in `audio/transcript.md`.
  - Scenes name the sentences they cover (`"span"`); `p2v align <job>` fills them in and writes `narration.wav` and
    `timing.json` from the word times. `p2v tts` refuses to run on such a job.
  - What the voice gets wrong is an erratum (`"audio.errata"`): the subtitle and the screen show the paper's value.
    Wording, length and story-read checks are off; claims, conditions and glosses are checked as usual.

## 1.2.0
- Teach it, don't report it: each scene (but the title and end card) names what in it is hard for the viewer
  (`"hard"`) and how it will click (`"teach"`: an analogy, a toy case, the naive way first). `p2v check` WARNs when
  either is missing; BRIEF.md section 3a lists the hard parts before the outline.
- The story reader has a `teach` column (`taught` / `reported`) and sends back scenes that only say what the paper says.
- The verifier checks analogies against the paper's mechanism.

## 1.1.0
- Say what it means: the story reader has a `sense` column (`clear` / `shorthand`) and sends back sentences a viewer
  could not make sense of on first hearing ("The usual agent rebuilds one prompt every turn, with the task and every
  step so far."), with the plain version as the fix.
- New hint: a second idea tacked onto the end of a sentence with ", with ...".

## 1.0.0
- Story planning: `script.json` carries the video's question and answer, and each scene its question and point.
- Story read (`p2v story`, step 5b): a fresh reader hears the narration once and sends back scenes that jump, list
  facts, miss their point or are written for the eye.
- Script only: `/paper2video <link> script only` (or `p2v run <link> --script-only`) stops after the story read.
- Write for the ear: colons, semicolons, asides and abbreviations in the narration are a `p2v check` WARN.
- Plugin version added, so marketplace updates show up.
