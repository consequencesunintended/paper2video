# BRIEF: <arXiv id> <short title>

## 0. License (from paper/meta.json)
- Paper license: 
- Figure reuse: 
- Dataset imagery inside figures: (avoid unless its own terms allow)
- Narration voice + license: Kokoro af_heart (Apache-2.0)
- Music: none

## 1. One-sentence takeaway

Title card picture (the key visual): what it shows of the core idea, and which scene's drawing it reuses.

### Settings per benchmark (→ claims.json "settings")
For every benchmark or environment whose results the video reports: what the paper fixes for all results there (model size,
environment variant such as sticky actions or difficulty, step budget, data), from its setup section and appendix.
| benchmark | settings | the paper's words (section) |
|---|---|---|

## 2. Audience + angle
Who is this for, what do they already know, what is the "so what" (industry relevance).

## 3. Story (references/story.md; → script.json "story" and each scene's "q")
The question the video answers (one, as a viewer would ask it):
Its answer (one sentence a viewer can repeat after watching):

Each scene answers the question the scene before left open, and leaves the next one. Write the chain before the script.
The point is the one message the scene's paragraph builds to; write it before the sentences.
Running example (one concrete case the mechanism scenes keep coming back to, if the paper has one):
| # | scene id | the viewer is wondering (q) | point: the one message it builds to | which leaves the question |
|---|---|---|---|---|

## 3a. What is hard here (→ each scene's "hard" and "teach")
Before the outline: the 3 to 5 things in this paper that this viewer would find new, hard or counterintuitive, or would
get wrong, and for each how it will click. The paper explains to reviewers; the video explains to a newcomer, so the
hard parts are often where the paper is shortest. Each gets the scene built around it; the easy parts get a sentence.
| the hard part | why it is hard (what the viewer expects or gets wrong) | how it clicks (analogy / toy case / naive way first / expectation vs outcome) | where the analogy breaks | scene |
|---|---|---|---|---|

## 3b. Outline (follows the paper's own logic)
| # | scene id | point | evidence (claim ids) |
|---|---|---|---|

## 4. Shot list
| scene id | 2D/3D | template / custom | what moves, per sentence (S.P(k)) | on-screen numbers |
|---|---|---|---|---|

### Mechanism scenes (references/mechanism-scenes.md), one row per scene drawn for this paper
| scene id | after it the viewer can say (one sentence, no "and") | the concrete case | the change one can see | where cue |
|---|---|---|---|---|

## 5. Approximations and opinions (must be labeled on screen)

## 6. Open questions for the verifier
