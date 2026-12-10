# The story of a video

Every check before this one judges a sentence against the paper. A script can pass all of them and still sound like
bullet points read aloud. The questions between scenes can chain perfectly ("why is memory a problem?", "why not just
drop old frames?", "how does it decide which boxes to keep?") and each one still be answered by three or four sentences
that each stand alone: true, sourced, maybe joined by a "so", and still a list. Viewers called such videos "disjointed"
and "fact, fact, fact": they came away with items, not an understanding. This page is how to tell the paper instead,
and what the story reader (`p2v story`) looks for.

## The plan comes before the script

A video answers **one question**, the one a viewer would ask about the paper ("How can a video model remember a whole
minute of video without paying for every frame?"), and its **answer** is one sentence the viewer can repeat after
watching. Both go in `script.json`:

```json
"story": { "question": "How can a video model remember a whole minute of video without paying for every frame?",
           "answer": "Like a video codec, it predicts each new frame from motion and stores real pixels only where that prediction fails." }
```

Every scene but the end card has two more fields:

- `"q"`: **the question the viewer has as the scene starts**, the one the scene before left open.
- `"point"`: **the one message the scene builds to**, its answer to `q`, in one sentence. Decide it before the
  sentences: every sentence of the scene is a step toward it, and a sentence that is not is a detail for the screen.

and, except on the title card, two for teaching it (next section):

- `"hard"`: **what in the scene is new, hard or counterintuitive** for this viewer, or what they would get wrong.
- `"teach"`: **how the scene makes that click**: an analogy, a toy case, the naive way first, expectation against outcome.

```json
{ "id": "select", "q": "How does it decide which boxes to keep, and how big they are?",
  "hard": "Size does not change the cost: a big box costs as much as a small one, which a viewer would not guess.",
  "teach": "A parcel with flat-rate shipping: ship the big boring stuff in big boxes, save small ones for detail.",
  "point": "Because every box costs one token whatever its size, the codec can spend big boxes on plain background and small ones on detail, and simply keep whichever removes the most error.",
  "s": [ ... ] }
```

And, when the paper allows one, a **running example**: one concrete case set up early (a camera panning across a field
while a ball bounces; a cyclist who disappears behind a truck) that the mechanism scenes keep coming back to. A
mechanism is easiest to follow as something that happens to a thing the viewer already pictures.

`BRIEF.md` section 3 is where the chain is written first, before a single sentence. If what a scene leaves open does
not lead to the `q` of the next one, the order is wrong or a scene is missing, and that is far cheaper to fix in the
table than in a recorded video.

`p2v check` WARNs when the plan is missing, still the template's placeholder, when a `q` is not a question or a
`point` is one, or when two scenes answer the same question (that is one scene, or one of them has no job).

## Teach the hard part, don't report the paper

A script that picks sentences out of the paper and says them in order, however clearly, leaves the viewer with what the
paper says. A video that teaches leaves them knowing why it works. The difference is a decision made before the script:
**which part of each scene is hard for this viewer, and how it will click.**

Find the hard parts first (`BRIEF.md` section 3a, then each scene's `"hard"` and `"teach"` in `script.json`):

- **What is new.** The idea the paper contributes is, by definition, something the viewer has not met.
- **What is counterintuitive.** Where the viewer's guess is wrong ("surely bigger boxes cost more?").
- **What is easy to get wrong.** The distinction a newcomer would blur (training time against test time, a cost per
  step against a cost per run).
- **Where the paper is shortest.** Papers are written for reviewers who already know the field: the step they explain
  in one line, because it is obvious to an expert, is often the step a newcomer is lost at.

Then pick how it clicks:

- **An everyday analogy** that matches the mechanism on the point you use it for. Say it is one ("Think of it as ...",
  "It's like ..."), use it, and come back to it; an analogy said once and dropped is decoration. If it breaks somewhere
  a viewer might carry it, say where ("Unlike a real parcel, ...").
- **A toy case worked through**: three tokens instead of a thousand, a 4x4 grid, one robot and one bowl, small
  numbers the viewer can follow in their head (tagged as an illustration on screen when they are not the paper's).
- **The naive way first, and why it fails.** The method is the answer to a difficulty; let the viewer feel the
  difficulty before they hear the answer.
- **Expectation against outcome.** Ask what they would guess, then show what happens.

The easy parts get a sentence. The hard part gets the scene.

Before (reported: true, in order, every step at the same depth):

> The codec predicts each frame from motion and stores boxes only where the prediction fails.
> Each box costs one token whatever its size, from 32 to 256 pixels.
> Big boxes cover background cheaply, and small boxes keep fine detail.

After (hard: why size does not change the cost, and why that is the trick; teach: a flat-rate parcel):

> Here's the part that makes it cheap. Think of every box as a parcel with flat-rate shipping.
> Whatever you put in it, it costs the same, one token.
> So you'd ship the big, boring stuff in the biggest box you have, like the whole strip of field the camera just
> revealed.
> And you'd save the small boxes for the few places where detail matters, like the ball.
> That's the whole trick. The model pays for how many boxes it keeps, never for how much they cover.

The facts are the same (one token per box, whatever its size). What changed is that the scene knows which of them is
surprising, and spends its time there.

An analogy is checked like any sentence: the verifier reads it against the paper's mechanism (`references/error-types.md`,
type 4), and one that gets the mechanism wrong on the point it is used for is an error, not a simplification.

`p2v check` WARNs when a scene (other than the title card and the end card) has no `"hard"` or no `"teach"`. The story
reader judges whether the transcript actually teaches it (`teach: taught | reported`).

## Write each scene as a paragraph, then split it

Write the narration of a scene as **one paragraph** first, the way you would explain it to a colleague, and only then
split it into subtitle sentences. The limits of a sentence (at most 2 numbers, 28 words, the condition of every result)
apply to the split, not to the draft. A scene written sentence by sentence against those limits comes out as items.

A paragraph that teaches has a shape. Its first sentence picks up the question (often with the stakes: why it matters,
what goes wrong without it). Each next sentence **needs the one before** and takes it one step further: the move, what
it buys, the price. The last sentence lands the point. The test: read the sentences as a bulleted list. If nothing is
lost, they were facts; if the list stops making sense, they were a paragraph.

Before (each sentence stands alone; the ball and the field of the scene before are gone):

> Boxes range from 32 to 256 pixels, each shrunk to the same thumbnail, so every box costs one token.
> So a big box cheaply covers revealed background; a small box keeps fine detail.
> The codec greedily adds the box that removes the most error, skipping regions already predicted well.
> The next window is predicted from this rebuilt frame, so later windows fix earlier misses.

After (the same facts, as one paragraph toward the point):

> Every box the codec keeps is something the model will have to read later, so the trick is to make each one count.
> Whatever its size, a box is shrunk to the same thumbnail, so it costs exactly one token.
> That's what makes size useful. One big box, up to 256 pixels, covers the whole strip of field the pan revealed, while
> a small one, down to 32, spends its token on the ball, where the detail is.
> So choosing is simple. Keep adding whichever box removes the most error, and skip what was already predicted well.
> And it doesn't need to be perfect, because the next window is predicted from this patched frame, so anything missed now gets
> another chance.

Before (a result scene as four findings):

> But cheap is no use if the video falls apart. Three versions of a 14-billion-parameter model, trained on 15-second
> clips, differ only in history.
> With codec memory, subjects stay more consistent over time than with dense attention, which is what memory is for.
> It also beats its no-codec twin on temporal and visual quality in every 5-second segment, though it follows the text
> prompt least well of the three.
> And the memory survives speed-ups: distilled to a 4-step generator, it has the best VBench total among compared
> distilled models.

After (stakes, the test, what it showed, the price, the bonus):

> Cheap memory is worthless if the video drifts. The person you saw at the start should still be the same person later.
> To test only the memory, the authors trained three copies of one 14-billion-parameter generator on 15-second clips,
> identical except for how they keep the past.
> The copy with codec memory kept its subjects the most consistent, more than even the one that keeps everything, and
> that's exactly what a memory is for.
> It also beats its twin without the codec on smoothness and visual quality in every 5-second segment.
> The price shows up elsewhere. It follows the text prompt least well of the three.
> And the memory survives being sped up. Distilled to a 4-step generator, it scores the best VBench total among the
> distilled models compared.

What changed, in both: no fact was added and none dropped (the framing words, "the person you saw at the start", are
checked against the paper like every other sentence). The first sentence says why the scene matters; every later one
opens on what was just said ("That's what makes size useful", "So choosing is simple", "The price shows up elsewhere")
or carries it on; the running example comes back; numbers arrive as the payoff of a step, not as the content.

## Write for the ear

The narration is heard once, not read. A sentence that is fine on a page can fail aloud: the punctuation that holds it
together is silent, so a voice turns it into fragments with pauses between them. Write the narration the way you would
say it to someone sitting next to you, then read it aloud (in your head, at speaking pace) before you move on.

Before (fine to read, clipped to hear):

> Is anything all three? Video codecs, the compression inside video files: real-time, adaptive, and complete.

After (the same facts, as they would be said):

> So, is there anything that does all three? Yes, video codecs. These are the systems that compress video files.
> They work in real time, they adapt to what is on screen, and they keep everything.

Before (a colon, a relative aside and a clipped ending):

> So the crutch for weaker models becomes a cage for frontier ones: the Bitter Lesson, where built-in knowledge helps
> at first, then is outgrown.

After:

> So, what starts as a crutch for weaker models becomes a cage for frontier ones. That's the Bitter Lesson. Built-in
> knowledge helps at first, but eventually the models outgrow it.

What changed:

- **Whole questions.** "Is anything all three?" is a headline; "is there anything that does all three?" is a question
  someone asks.
- **The joint is said, not punctuated.** A colon or a semicolon that joins two clauses is a pause to a listener. Say
  the link ("which is", "so", "because", "and") or make it two sentences.
- **A name and its explanation are two sentences.** "X, the Y:" explains in passing, and the listener is still
  holding X when Y arrives. Say the name, then "These are ...", "That is ...", "It is ...". (The term check accepts
  the explanation in the sentence just after the name.)
- **Every clause has its subject and verb.** "then is outgrown" leaves the listener to work out what is outgrown, and
  by whom; "but eventually the models outgrow it" says it. Fragments that a reader fills in from the page are lost aloud.
- **No ", where ..." or ", which ..." hung on the end** of a sentence to explain its last word: say it as the next sentence.
- **Verbs, not lists of qualities.** "real-time, adaptive, and complete" is three labels; "they work in real time,
  they adapt, and they keep everything" is three things they do.
- **No asides in brackets or between two dashes, no "e.g.", "i.e.", "vs." or slashes**: a listener loses the main
  clause, and the voice reads the abbreviation literally.
- **Signposts are welcome.** "So", "Yes", "Here's the trick", "Now" sound padded on a page and natural aloud. They
  are what makes it sound like someone explaining rather than someone reading.

Spoken sentences are longer: the same facts take more words. The video keeps its length, so the time comes from
fewer details (the scene's `point` says which ones matter), not from squeezing the sentences back.

A question followed by its answer in one line ("Why does it work? The robot learns from what it sees.") is fine: `p2v
tts` voices each sentence of a line on its own, so the question gets its rise, and puts a short pause (0.35 s) before
the answer. The subtitle stays one line. (`"tts": {"split": false}` in script.json turns this off.)

Narration and subtitle are two texts (`[subtitle, narration]`). The subtitle may keep digits and names as they are
written ("H.264", "CodecMem"); the narration spells them the way the voice should say them ("H dot 264", "Codec
Mem"). Both are written for the ear: the subtitle is the narration as text, not a shorter written version of it.

## Say what it means

Spoken is not enough: a sentence also has to make sense the first time it is heard, to someone who was never in your
head. After reading the paper, its words feel ordinary, and a sentence that is perfectly clear to you can be shorthand
to the viewer.

Before (true, short, no colon, and still hard to follow):

> The usual agent rebuilds one prompt every turn, with the task and every step so far.

After:

> Here's how most agents work today. Every time they take a step, they write one big prompt from scratch. It holds the
> task, plus everything they have done so far, and the model reads all of it again.

What changed:

- **Name the thing before what it does.** "The usual agent" assumes the viewer already pictures one; "Here's how most
  agents work today" sets it up.
- **Say a special verb plainly.** "Rebuilds one prompt" is the paper's shorthand; "write one big prompt from scratch"
  is what happens.
- **One idea per sentence.** ", with the task and every step so far" packs a second idea onto the end; it gets its own
  sentence ("It holds ...").
- **Say what it is for, or what it costs.** "and the model reads all of it again" is why the viewer should care, and
  it sets up the next step of the paragraph.

The test: could the viewer say back what the sentence means, in their own words? If not, unpack it into two or three
plain sentences, and drop a detail to keep the length (not onto the screen as text: the screen is for the picture).

## Follows, or jumps

**A scene follows** when the viewer knows, as it begins, why it comes next. **It jumps** when it starts over, or only
follows the paper's table of contents ("Next, tracking.", "④ 3D Detection"). Numbered chapter labels are fine on
screen; they are not a reason to go on. The first sentence of a scene carries the link:

- the question the scene before left: "So far, every frame is handled on its own. But a car that drives behind a truck
  must still be the same car a second later."
- or the end of the scene before sets it up: "... and now the model knows where every pixel is. What it does not know
  yet is which of them belong to an object."

## Make the viewer want the next step

- **Problem before solution.** A mechanism is the answer to a difficulty: say the difficulty first ("attending to every
  patch costs the square of the token count"), then the mechanism resolves it.
- **Results answer the question of the video.** A results scene says what the numbers mean for the question from the
  start, not only which bar is taller.
- **The end closes the question.** The last content scene comes back to the story's question and gives the answer in
  the words of `story.answer`; limits say where that answer stops holding.
- **Cut what serves no point.** A fact that is not a step toward any scene's `point` is a detail: leave it out, or in
  the picture (a value on the chart), never as a sentence on screen. Fewer topics is allowed, not required: a scene can keep its topic and still be told as a paragraph.

## Hints from `p2v check`

`p2v check` lists three kinds of hint (never counted; English scripts only; also in the "Story hints" section of
`build/VERIFY_auto.md`):

- `facts`: sentences after the first of a scene that **stand alone**. A sentence holds on to the one before when it
  opens on it ("That ...", "So ...", "But ...", "The price ...", "To test ...") or picks up a word of it that is not just
  the scene's topic (every item of a list about boxes says "box"; that does not tie them). A sentence that only adds one
  more item ("It also ...", "Another ...", "Next, ...") stands alone too. The hint names the sentences.
- `jump`: a scene whose first sentence shares nothing with the end of the scene before and gives no reason to go on.
- `written`: narration with punctuation a listener cannot hear: a colon or semicolon joining clauses, an aside in
  brackets or between two dashes, a name explained in passing ("X, the Y,"), a second idea tacked on with ", with
  ...", "e.g.", "i.e.", "vs." or a slash. The hint names the sentences and what it found.

A hint is a question: a sentence can open on a fresh word and still follow. The story reader rules on each.

Colons, semicolons, asides and abbreviations in the narration are more than a hint: `p2v check` WARNs on each sentence
that has one, in every job with a story plan. A voice never says them, so there is nothing to rule on. A sentence that
really has to keep one (a quoted title): script.json `"allow_punctuation": {"scene.k": "why"}`, which the verifier sees.

## The story reader

`p2v story <job>` runs after `p2v check` is clean and before the narration is recorded, because a story is cheapest to
fix while it is only text. The reader is a fresh subagent (or a command-line tool, `p2v models story=...`) that gets:

- `transcript.md`: the scene titles and the narration, sentence by sentence, in order, nothing else: what the viewer
  hears. It reads this first, as a viewer, and writes down how it would retell the video before it reads anything else.
- `abstract.txt`: to judge whether what a viewer keeps is the paper's main idea (`core: landed | missed`).
- `plan.md`: the question and the point the writer meant each scene to have. It reads this last: it judges what the
  transcript does, not what the plan says it does.
- `hints.md`: the hints above. It rules on each.

It does not get the paper or the claims, and it does not check facts: the verifier and the second reviewer do that.

One row per scene:

| column | values | what it asks |
|---|---|---|
| link | start / follows / jump | does the viewer know why this scene comes next? |
| shape | paragraph / facts | does each sentence need the one before and take it a step further, or could they be bullet points? |
| point | delivered / missed | at the end of the scene, does the viewer have its one message? |
| teach | taught / reported | does the scene find the part that is hard for this viewer and make it click, or say what the paper says, in order? |
| ear | spoken / written | would someone explaining this out loud say these sentences as they are? |
| sense | clear / shorthand | does every sentence make sense the first time it is heard, without the paper? |

plus a note with the sentence ids, and for a `jump`, a `facts`, a `missed`, a `reported`, a `written` or a `shorthand` one concrete
direction to fix it (for `written`, the sentence as it would be said; for `shorthand`, what it means in plain
sentences). `p2v story` reads the rows: any `jump`, any `facts`, any point `missed`, any `reported`, any `written`, any `shorthand`, a
`core: missed`, or a scene without a row is `story: FIX`, whatever the reader's last line says.

On FIX: rewrite what it lists (a scene marked `facts`: draft it again as one paragraph toward its point, then split),
run `p2v check` again (a new sentence is a new claim like any other), and run `p2v story` again. The next round goes to
a fresh reader with the earlier report, and it reads the whole transcript again from the start (a fix in one scene can
break the link into the next). A finding you think is wrong: say why in `STORY_reply.md` and run it again; the reader
judges the reply on the transcript. At most 3 rounds, then BLOCKED.

The verdict is recorded in `STORY.md` with the script it judged (`inputs:` names the plan and every sentence, subtitle and narration). Any later
change to a subtitle or to the plan, a fact fix after verification included, makes it stale: `p2v verify` and
`p2v render` wait until the story read passes again. A fact fix keeps the paragraph: it corrects the sentence in place,
with its "so" and "but". Scene code and claims are not part of the story read, so a fix to a drawing does not send the
job back.

Jobs whose `script.json` has no `"story"` were made before this step and are not held to it.
