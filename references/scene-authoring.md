# Writing scenes

What a scene that explains a mechanism has to do is decided before any code: `references/mechanism-scenes.md` (one
idea, one concrete case, a change one can see). This page is how to draw it.

`jobs/<id>/scenes.js` exports one factory per scene id in `script.json`:

```js
import { titleCard, barCompare, lineChart, bulletCards, flow, endCard, stack } from '/engine/templates.js';
import { THREE, baseScene, persp, look, makeCar, rigFrusta, txt, chip, eo, seg, C } from '/engine/core.js';

export const results = () => barCompare({ heading: '...', rows: [...] });
export const rig = () => {               // custom 3D scene
  const scene = baseScene(), camera = persp(40);
  const car = makeCar(0x76b900); car.add(rigFrusta(.6)); scene.add(car);
  return {
    scene, camera,
    update(S) { look(camera, [Math.cos(S.t * .1) * 20, 10, Math.sin(S.t * .1) * 20], [0, 1, 0]); },
    draw(ctx, S) { chip(ctx, '6 cameras', 80, 200, C.green, eo(S.P(0, .1, .3)), 28); }
  };
};
```

## Timing model
- `S.t` seconds into the scene, `S.dur` scene length.
- `S.P(k, a=0, b=1)` progress 0→1 across sentence k's window, optionally a sub-range [a, b].
  Sentence k's window runs from its start to the next sentence's start (or scene end).
- Tie every visual beat to the sentence that talks about it. When the narration changes, timing follows.
- `eo()` ease-out, `ease()` in-out, `seg(t, a, b)` clamp-normalize.
- Every frame must be a pure function of `S` (time): set all state in `update`/`draw` from `S.t`/`S.P`, never
  accumulate across frames (`x += dx`, counters, `Math.random()` per frame; seed with `rng(seed)` at build time).
  `p2v render` draws frames in parallel pages, each starting mid-video, and `preview` jumps to arbitrary times.

## Building blocks (core.js)
- 3D: `baseScene`, `persp`, `look`, `makeCar`, `rigFrusta`/`frustumAlpha` (6-camera rig), `makeFrustum`,
  `makeWorld` (procedural street: road, sidewalks, buildings, trees, poles, cars),
  `samplePoints` (surface point sampling), `makePointsObj` + `splatMaterial` (soft points / Gaussian splats;
  `uMax` caps on-screen size), `turbo` (depth colormap), `project` (3D → screen for labels).
- 2D: `txt`, `chip`, `panel`, `rrect`, `arrow`, `drawMini` (camera thumbnail tile).
- 2D shapes, so a job does not define them again (most earlier jobs wrote their own copies of exactly these):
  `fade(S, k, a = 0, b = .2)` (the alpha of something that appears with sentence k), `dot(ctx, x, y, r, color, a)`,
  `ring(ctx, x, y, r, color, a, lw, dash)`, `line(ctx, pts, color, a, lw, dash, prog)` (a polyline through `[[x, y], ...]`,
  drawn progressively with `prog`), `cross` / `check(ctx, x, y, r, a, color)` (wrong / right marks),
  `person(ctx, x, y, s, a, color)`, `carTop(ctx, x, y, s, ang, color, a)` (a car from above), `axes(ctx, x, y, w, h, a, xLabel, yLabel)`
  (for a sketch), `grid(ctx, x, y, w, h, rows, cols, a, (row, col) => colour)`. In `templates.js`: `labelBox` (a labelled box
  with an optional second line), `whereStrip` (where in the pipeline this scene is), `tag`, `wrapText`.
  Write a new helper only for something these do not draw, and list it as a template candidate in BRIEF.md.
- Templates (templates.js): `titleCard`, `bulletCards`, `barCompare`, `lineChart`, `flow`, `endCard` (long titles shrink to fit), `stack`.
- A picture built step by step brings each piece in with the sentence that names it (`S.P(k)`): a label that shows up a
  sentence early is a word the viewer reads before anyone says it. A chart or a set of panels may come in whole and be
  walked through. `p2v check` lists the early ones to rule on (rule `reveal`).
- The title card carries the paper's key visual: `titleCard({ title, subtitle, tag, art: (ctx, box, t, a) => ... })` puts the
  text on the left and draws `art` inside `box` (`{ x, y, w, h }`, the right half) with fade `a`, tagged "illustration". It is
  one picture of the core idea that a viewer takes in within two seconds, drawn for this paper, not a paper figure pasted in:
  StreamingLLM shows its KV cache streaming (first tokens kept, the middle evicted), VideoDex a human hand and then a robot
  hand, a diagonal state-space paper its diagonal matrix. Reuse the drawing function of the method scene when there is one,
  so the picture comes back when the idea is explained. No numbers, no chart, at most three short words of text: the title
  scene says what the paper is, and the explanation starts in the next scene.
  `endCard({ title, lines })` draws the credits itself from `paper/meta.json` and the job's voice: authors (never "et al." for
  two), arXiv id, paper license, "Not affiliated with the authors", narration voice. Pass only what is extra in `lines`.
  `glossary(ctx, [[term, gloss], ...], x, y, a)` is a legend that says once what the names in a scene are, at 24 px: a
  gloss is there to be read, and `p2v check` refuses one drawn smaller. Give it room of its own (beside or under a chart,
  shown while the names are on screen) rather than squeezing it under a row label. Glosses of two or three words only:
  a gloss that needs a sentence is said, not drawn (see **Text on screen**).
  Any other line of text (4 characters or more) is 16 px or more at the size it settles at: `p2v check` warns below that.
  A `maxWidth` that squeezes a long line counts (the record is the drawn size), so give a long label two lines or fewer words.
  A chart of results says which way is better: `better: 'higher' | 'lower'` in `barCompare` and `lineChart` (any other text is drawn
  as given, for a scale where neither is better), `lowerBetter: true` in `groupBars` and `hBars` (their default note is "higher is better").
- A term's gloss or a number's condition may be drawn instead of spoken (a `chip` or `tag` in the same scene): `p2v check` reads every
  string the scene draws.
- Labels and series framing: `tag(ctx, s, x, y, a, 'right')` (opaque yellow label for illustration / opinion / series framing),
  `seriesStrip(ctx, items, { current, linked, litPrev, reveal, note })` (where this video sits in a lecture series; wraps into rows).
- Robot learning (2D): `binStrip` (an action value cut into bins, the chosen bin in yellow), `chunkBars` (an action chunk as bars,
  dimmed beyond `prog`, yellow from `hiFrom`).
- Robot learning (3D): `makeArm` + `arm.reach(p, grip)` (tabletop arm with analytic IK, gripper down, optional wrist camera),
  `makeTabletop`, `pickPlace(t, { from, to, home, T })` (looping pick-and-place keyframes that never pop the object),
  `makeQuadruped` + `setQuadruped` + `trotPose` (four-legged robot, in-place trot with feet on the ground).
  Worked examples: the Robotics Roadmap jobs (2304.13705 ACT rig, 2506.01844 desk arm, 2109.11978 quadruped crowd).
- PDEs / potential fields / random walks (2D): `laplaceField({ nx, ny, solid })` (toy Laplace solve, Dirichlet 0 left / 1 right,
  zero-flux obstacles from `solid(fx, fy)`; `.at`, `.grad`, `.isSolid`), `drawField(ctx, F, box, { noise, seed })` (heat-colored
  image, optional fixed noise as a stand-in for a Monte Carlo estimate), `traceStreamline(F, fx, fy)` + `drawPath(ctx, pts, box, { prog })`
  (streamlines / any unit-box polyline drawn progressively), `wosPath(x, y, dist, rnd)` (Walk on Spheres steps), `heatColor` / `heatCss`.
  Tag toy solves on screen as illustrations. Worked example: `jobs/acm-3811340/scenes.js` (warehouse heat flow, WoS, tiles, Markov chain).
- Agent / benchmark papers (2D): `toolCall` (one tool call as a chip on an agent task lane), `countFunnel({ stages })`
  (dataset/benchmark construction funnel, log-scale widths, labelled). Worked example: `jobs/2611.09218/scenes.js` (BOXBOX pit stop, kernel band, review session).
- Worked example with every pattern: `jobs/2610.30340/scenes_a.js`, `scenes_b.js` (rig, ego/rig pose,
  depth → point cloud fly-out, query-based detection, BEV → voxels, Gaussian splats + sky, pose graph,
  tracking, LiDAR accumulation, results, limits).

## Theme: light or dark
A full video is drawn light by default: white paper, every box, panel and bar with the same thick black outline, all
text bold black (white only on a black pill), colour only in fills (a tinted tab, a coloured bar, an arrow). Write scenes with the usual palette (`C.white` text, `panel()`, faint white borders, `C.bg`) as before: in the
light theme the canvas translates each colour as it is set (a dark neutral becomes paper, a light one becomes ink, a
faint white border becomes a solid ink line, lines get thicker, light accent text a little deeper). So the same
`scenes.js` draws either look, and older videos turn light too when re-rendered.
- Type is one step bolder and larger in the light theme: sizes up to 34 px are drawn 35% larger, 35-59 px 15% larger
  (at most 60), titles unchanged. Leave room for that: a label next to a bar end or a box edge needs about a third more
  space than its dark-theme width; text given `maxW` is made smaller to fit, never squeezed.
- Text inside a box keeps at least 12 px from the box's top and bottom outline; text that would come closer is drawn
  up to 15% smaller. For the full light-theme size, give a one-line box about 60 px of height (two lines: about 95).
- `"style": { "theme": "dark" }` in script.json keeps the dark look. Shorts (portrait) are always dark.
- Subtitles, captions and the label chip are handled by the engine; the subtitle box stays black with white text.
- `themed(color, use)` gives the colour as the current theme draws it (for a `THREE.Color` or a value computed by
  hand); `withoutTheme(() => ...)` draws exact colours, e.g. pixel data such as a real image's colours or a heatmap
  that must not be translated. `drawImage` is never translated. `LIGHT` tells a scene which theme is on.
- 3D scenes get a light background and fog; their materials are not translated (they are mostly coloured already).

## Text on screen

The viewer is already reading the subtitle. Every other line of text competes with it and with the picture, so the
narration explains and the screen shows: drawings, charts, formulas, images, and labels of a few words that name what
is drawn ("frame t", "1 token", "codec memory"). Not on screen: sentences that explain, takeaway boxes that repeat the
narration, bullet lists of what is being said, glosses of a whole clause, captions under a diagram.

- **Labels:** 1 to 4 words, on or next to the thing they name.
- **At most one longer line per scene**, a heading or a chart title ("Success rate on LIBERO").
- **About 25 words per scene in all**, labels included. Numbers, formulas and symbols are not counted, nor the
  subtitle, the scene label, "higher is better" and the `on_screen_label` of a claim.
- **Instead of text:** a condition goes in the sentence or the chart heading; a term's meaning is said (the sentence
  where it first appears, or the next); a step is an arrow, a highlight or a change in the drawing, not a caption.

`p2v check` WARNs (after `p2v preview`) on a scene that draws more than one line of 5+ words or more than 25 words.
A scene that has to show text, a quoted prompt or a paper's own example sentence: script.json
`"allow_screen_text": {"<scene id>": "why"}`, which the verifier sees.

## Lessons from the first videos
- Camera inside geometry: drop buildings/trees on the camera side, or raise the camera.
- Point sizes are in world units: `gl_PointSize = uSize * psize * 12 / depth`. Cap with `uMax` for splats near the camera.
- Transparent sky spheres need `renderOrder = -10` or they cover everything.
- Lines drawn under opaque tiles disappear: draw connections after tiles.
- Long English labels overflow cards: keep chip text under ~45 characters, use `maxW`.
- Viewers need a location cue before a mechanism (where on the car / which part of the pipeline).
- Keep the subtitle band (bottom ~170 px) clear of content.
- Nothing pops in mid-scene. Nodes that appear when their line arrives (`if (g >= 1) ring(...)`) and branches that switch colour
  with a threshold (`pick > .5 ? green : purple`) read as glitches; give each its own short fade (`seg(g, .8, 1)` as alpha,
  `lerp` between the colours). `p2v preview` records every frame where something appears out of empty background
  (onscreen.json `pops`) and `p2v check` lists them. A highlight that switches on something already drawn is not listed.
- An example object moves like itself or stays still. A brick game whose ball rode on the paddle, swaying with it
  (`sin(t)` for both) and never touching a brick, and a maze dot that slid through walls and jumped back, were called
  "weird" by the viewer. One real step of the thing (ball up, brick gone; dot along a corridor) or a still icon.
- Unexplained marks read as stray lines: a viewer asked what the diagonal strokes on a "huge" bar were (a broken-axis mark).
  Label every arrow, slash or icon, or leave it out; in an illustration, scale the bars so they fit instead of breaking one.

## Portrait scenes (shorts)
A short (`jobs/<id>/shorts/<slug>/`) has `"format": { "w": 1080, "h": 1920, "fps": 30 }` in its script.json, and `W`, `H`
and `FPS` from `core.js` follow it. Its scenes use `engine/templates_vertical.js` (`figureCompare`, `figurePanel`, `payoffCard`,
`twoMeasures`, `rowBars`, `curveChart`, `keyFigure`, `tallCards`, `shortEndCard`, `reuse3D` for a 3D scene of the full video, and helpers such as `ambient`, `loadFigures`, `place`, `columns`, `pill`).
A short has a plain black background; a picture may run to the edges of the frame, and text, numbers and captions stay
inside `SAFE` (840x1212 at 120, 288, centred on the frame), the part of the frame platform UI never covers. `core.js` also exports `PORTRAIT`,
`SAFE`, `FEED` (the 4:5 feed crop) and `CAPTION_BAND`. The templates in `templates.js` are laid out in 1920x1080 pixels
and do not work in a portrait job yet. Layout, sizes, paper figures and rules: `references/shorts.md`.
