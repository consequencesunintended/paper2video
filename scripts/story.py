#!/usr/bin/env python3
"""The story of a video: does it tell, scene after scene, or does it read out facts?

The checks and both readers of verification judge sentences against the paper. None of them asks whether the video as a
whole is one explanation that a viewer can follow: each scene answering the question the scene before left open, as one
paragraph that builds to its point. A script can pass every fact check and still sound like bullet points read aloud:
questions that chain well, answered by sentences that each stand alone. This file holds the parts of the story step that
need no reader:

  plan_gaps(script)    WARN rows: the story plan in script.json is missing or incomplete
  hints(script)        sentences that stand alone in their scene, scene openings that start over, and narration written for
                       the eye rather than the ear (heuristic; for the writer and the story reader)
  digest(script)       12 hex characters naming what the story reader judged (the plan and every subtitle, in order)
  state(J, script)     where the story read stands: none | stale | fix | answered | pass
  packet / report      what the story reader gets, and how its report is read

The command itself is `p2v story <job>` (scripts/review.py, which runs the readers). references/story.md says what a
story plan is and what the reader looks for.

The plan (script.json, from the job template):
  "story": {"question": "the one question the video answers", "answer": "the answer, in a sentence a viewer can repeat"}
  every scene but the last: "q": "the question the viewer has as this scene starts, and that this scene answers"
                             "point": "the one message the scene's paragraph builds to (its answer to q, one sentence)"
A job whose script.json has no "story" key was made before this step and is not held to it.
"""
import datetime, hashlib, json, os, re

TEMPLATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'templates', 'job', 'script.json')

def _starter():
    """The placeholder texts of the job template, which a plan has to replace."""
    try: t = json.load(open(TEMPLATE, encoding='utf-8'))
    except (OSError, ValueError): return set()
    return ({str(v).strip() for v in (t.get('story') or {}).values()} | {str(s.get(f, '')).strip() for s in t.get('scenes', []) for f in ('q', 'point', 'hard', 'teach')}) - {''}

MAX_ROUNDS = 3
SHAPES_BAD = ('facts', 'lists')   # "lists": the word of the first version of the reader's report
POINTS_BAD = ('missed',)
EARS_BAD = ('written',)
SENSE_BAD = ('shorthand',)
TEACH_BAD = ('reported',)

# Narration is heard once, not read: punctuation that joins or nests clauses on a page ("Video codecs, the compression
# inside video files: real-time, adaptive, and complete.") comes out of a voice as a short pause between fragments. The
# spoken form says the joint ("which is", "so", "because") or makes it two sentences.
WRITTEN = [
    ('colon', re.compile(r'(?<!\d):(?!\d)'), 'a colon joins two parts on a page; aloud it is a pause. Say the link ("which is", "so", "because") or split it'),
    ('semicolon', re.compile(r';'), 'a semicolon is not heard: make it two sentences, or join them with "and", "but", "so"'),
    ('aside', re.compile(r'\(|—[^—]+—|–[^–]+–| - [^-]+ - '), 'an aside in brackets or between two dashes: a listener loses the main clause. Give it its own sentence'),
    ('apposition', re.compile(r'\w, (?:the|a|an) [^,.:;?!]{3,60}[,:]'), '"X, the Y," explains a name in passing: aloud, say it as its own sentence ("These are ...", "That is ...")'),
    ('tacked', re.compile(r', with (?:the|a|an|every|each|all|its|their|no) ', re.I), 'a ", with ..." on the end packs a second idea into the sentence: give it its own ("It holds ...", "That includes ...")'),
    ('abbreviation', re.compile(r'\b(?:e\.g|i\.e|etc|vs|cf)\b\.?|\w/\w', re.I), 'a written abbreviation or slash: say it in words ("for example", "that is", "versus", "or")'),
]
LINKS_BAD = ('jump',)

# Words that carry a reason or a turn from one sentence to the next. A scene whose sentences hold almost none of them is
# facts side by side; a scene that opens with none of them, and shares no word with the end of the scene before, starts over.
LINK = re.compile(r"\b(?:because|since|so|so that|therefore|thus|hence|which means|that means|this means|meaning|that's why|this is why|"
                  r"that is why|why|but|yet|however|instead|rather|unlike|whereas|while|although|though|despite|even|still|"
                  r"if|when|until|unless|then|otherwise|as a result|to do that|to fix|to solve|to get|to make|in order to|"
                  r"the catch|the problem|the trouble|the trick|the idea|the answer|the reason|the key|the result)\b", re.I)
# A sentence that opens on what was just said ("That alone ...", "This is ...", "It ...") holds on to it, which is how a spoken
# explanation holds together. Openers that only add one more item ("Also", "Next", "Another") do the opposite: they mark a list.
BACK = re.compile(r"^\s*(?:that|this|these|those|it|its|it's|they|here|here's|there)\b", re.I)
ADDITIVE = re.compile(r"^\s*(?:also|additionally|in addition|another|next|plus|moreover|furthermore|finally|lastly|second(?:ly)?|third(?:ly)?)\b", re.I)
# Inside a scene, a sentence holds on to the one before when it opens on it ("That's what makes size useful", "So choosing
# is simple", "The price shows up elsewhere", "To test only the memory, ...") or picks up a word of it that is not just the
# scene's topic. One that does neither, or only adds one more item ("It also ...", "And another ..."), stands alone: it
# could be a bullet point.
OPEN_LINK = re.compile(r"^\s*(?:(?:and|but|or)\s*,?\s*)?(?:because|since|so|therefore|thus|hence|which|that|this|these|those|it|its|it's|they|their|"
                       r"here|here's|there|then|yet|but|however|instead|still|even|without|with that|with this|to do|to test|to see|to fix|to make|"
                       r"to get|to solve|for that|for this|in other words|the catch|the problem|the trouble|the trick|the idea|the answer|the reason|"
                       r"the key|the result|the price|the cost|the payoff|the upshot|once|now|until|unless|if|when|whatever|either way)\b", re.I)
ADDS = re.compile(r"^\s*(?:and\s+)?(?:also|additionally|in addition|another|next|plus|moreover|furthermore|finally|lastly|second(?:ly)?|third(?:ly)?)\b"
                  r"|^\s*\S+(?:\s+\S+)?\s+also\b", re.I)
STOP = set('the a an of on in at to for with and or by from per as is are was were be been its it their this that these those each than '
           'into out over under more less most least can could will would may might has have had not no only also very just about '
           'one two three four five six seven eight nine ten every all any some such what which who how where when why there here '
           'they them we our you your he she his her let lets let\'s s'.split())


def sentences(script):
    return [(f"{s['id']}.{k}", s['id'], sub, tts) for s in script.get('scenes', []) for k, (sub, tts) in enumerate(s.get('s', []))]

def applies(script):
    """A job made from the current template carries a story plan, so it is held to the story step."""
    return isinstance(script, dict) and 'story' in script

def is_audio(script):
    """Audio mode: the narration is a recording (script.json "audio"), so its words cannot be rewritten. The plan (q,
    point, hard, teach) still holds and steers the pictures; the checks on wording and the story read do not apply."""
    return isinstance(script, dict) and bool(script.get('audio'))

def needs_read(script):
    """Is the job held to the story read? A job with a plan, unless its words are a recording."""
    return applies(script) and not is_audio(script)

def is_question(q): return bool(re.search(r'[?？]\s*$', str(q or '').strip()))

def plan_gaps(script):
    """[(where, what is missing)] for the story plan of a job that has one."""
    if not applies(script): return []
    st = script.get('story') if isinstance(script.get('story'), dict) else {}
    out, starter = [], _starter()
    if str(st.get('question', '')).strip() in starter or str(st.get('answer', '')).strip() in starter:
        out.append(('story', 'script.json "story" still holds the template\'s placeholder text: write the question this video answers and its answer'))
    if not str(st.get('question', '')).strip():
        out.append(('story', 'script.json "story" has no "question": the one question the whole video answers, as a viewer would ask it'))
    elif not is_question(st['question']):
        out.append(('story', f'"story.question" ("{st["question"][:80]}") is not a question: write it as the viewer would ask it, ending in "?"'))
    if not str(st.get('answer', '')).strip():
        out.append(('story', 'script.json "story" has no "answer": the answer to that question in one sentence a viewer can repeat after watching'))
    scenes = script.get('scenes', [])
    seen = {}
    for s in scenes[:-1]:   # the last scene is the end card
        q = str(s.get('q', '')).strip()
        if q in starter: out.append((s.get('id', '?'), '"q" still holds the template\'s placeholder text: write the question the viewer has as this scene starts'))
        elif not q: out.append((s.get('id', '?'), 'scene has no "q": the question the viewer has as it starts (the one the scene before left open) and that it answers'))
        elif not is_question(q): out.append((s.get('id', '?'), f'"q" ("{q[:80]}") is not a question: write what the viewer is wondering, ending in "?"'))
        else:
            k = ' '.join(q.lower().split())
            if k in seen: out.append((s.get('id', '?'), f'"q" is the same as scene {seen[k]}: two scenes answering one question is one scene, or one of them has no job'))
            seen.setdefault(k, s.get('id', '?'))
        pt = str(s.get('point', '')).strip()
        if pt in starter and pt: out.append((s.get('id', '?'), '"point" still holds the template\'s placeholder text: write the one message this scene builds to'))
        elif not pt: out.append((s.get('id', '?'), 'scene has no "point": the one message its paragraph builds to, its answer to "q" in one sentence. '
                                                     'Decide it before the sentences: every sentence of the scene is a step toward it'))
        elif is_question(pt): out.append((s.get('id', '?'), f'"point" ("{pt[:80]}") is a question: it is the answer the scene gives, as a statement'))
        if str(s.get('id', '')).startswith('title'): continue   # the title card teaches nothing yet
        hard, teach = str(s.get('hard', '')).strip(), str(s.get('teach', '')).strip()
        if hard in starter and hard: out.append((s.get('id', '?'), '"hard" still holds the template\'s placeholder text: write what this viewer would find new, hard or get wrong here'))
        elif not hard: out.append((s.get('id', '?'), 'scene has no "hard": what in it is new, hard or counterintuitive for a viewer who knows basic ML but not this subfield '
                                                     '(what they would get wrong, or where the paper\'s own explanation is dense). The scene is built around making that click'))
        if teach in starter and teach: out.append((s.get('id', '?'), '"teach" still holds the template\'s placeholder text: write how the scene makes the hard part click'))
        elif not teach: out.append((s.get('id', '?'), 'scene has no "teach": how it makes "hard" click (an analogy, a toy case worked through, the naive way first and why it fails, '
                                                       'what you would expect against what happens). Restating the paper is not a way to teach'))
        elif hard and ' '.join(teach.lower().split()) == ' '.join(hard.lower().split()): out.append((s.get('id', '?'), '"teach" repeats "hard": say how the scene makes it click'))
    return out


def _content(s): return {w for w in re.findall(r"[a-z][a-z0-9'-]{3,}", str(s).lower()) if w not in STOP}

def _words(s):
    """Content words, lightly stemmed ("boxes" and "box", "predicted" and "predict" meet)."""
    return {re.sub(r'(?:es|s|ed|ing)$', '', w) if len(w) > 4 else w for w in re.findall(r"[a-z][a-z0-9'-]{2,}", str(s).lower()) if w not in STOP}

def alone(script):
    """{scene id: [(sentence key, adds)]}: sentences after the first of a scene that stand alone (see OPEN_LINK, ADDS).
    Words of the scene's question and of the title do not tie two sentences: every sentence of a list shares its topic."""
    title = _words(script.get('title', ''))
    out = {}
    for s in script.get('scenes', [])[:-1]:
        subs = [x[0] for x in s.get('s', [])]
        given = _words(s.get('q', '')) | title
        for k in range(1, len(subs)):
            adds = bool(ADDS.match(subs[k]))
            tied = bool(OPEN_LINK.match(subs[k])) or bool((_words(subs[k]) & _words(subs[k - 1])) - given)
            if adds or not tied: out.setdefault(s['id'], []).append((f"{s['id']}.{k}", adds))
    return out

WRITTEN_APPOSITION = next((k, a) for k, _, a in WRITTEN if k == 'apposition')
# a clause that opens like this is an introduction, not a name: "Whatever its size, a box is shrunk ...", "Still, the answer holds"
INTRO = set('whatever if when whenever since after before once while although though because as so but and yes no now then still '
            'in on at for to with without by from of over under during instead here there today first finally later meanwhile'.split())

def _apposition(text, m):
    """Is the ", the Y," at m a name explained in passing? Not in a list joined by ", and" / ", or", and not after an
    introductory clause."""
    if re.search(r',\s+(?:and|or)\s', text): return False
    clause = re.split(r'[.?!;:]\s+', text[:m.start() + 1])[-1].strip()
    first = re.match(r"[A-Za-z']+", clause)
    return not (first and first.group(0).lower() in INTRO)

def written(script):
    """{sentence key: [(kind, advice)]}: narration (the TTS text, what is heard) written for the eye. English only."""
    if (script.get('lang') or 'en') != 'en': return {}
    out = {}
    for key, _, sub, tts in sentences({'scenes': script.get('scenes', [])[:-1]}):   # not the end card
        text = tts or sub
        found = [(kind, advice) for kind, rx, advice in WRITTEN if kind not in ('apposition',) and rx.search(text)]
        if any(_apposition(text, m) for m in dict((k, rx) for k, rx, _ in WRITTEN)['apposition'].finditer(text)): found.insert(len([f for f in found if f[0] in ('colon', 'semicolon', 'aside')]), WRITTEN_APPOSITION)
        if found: out[key] = found
    return out

# Punctuation the voice cannot say. Unlike the rest of `written` (a name explained in passing can be fine), these are
# never how someone talks, so `p2v check` WARNs on them in the narration of a job with a story plan.
HARD = ('colon', 'semicolon', 'aside', 'abbreviation')

def ear_gaps(script):
    """[(sentence key, [kinds])]: narration with a colon, a semicolon, an aside or a written abbreviation, for a job held
    to the story step. A sentence that has to keep one: script.json "allow_punctuation": {"scene.k": "why"}."""
    if not applies(script) or is_audio(script): return []
    excused = set((script.get('allow_punctuation') or {}).keys())
    out = []
    for key, kinds in written(script).items():
        hard = [kind for kind, _ in kinds if kind in HARD]
        if hard and key not in excused: out.append((key, hard))
    return out

def hints(script):
    """[(where, kind, text)]: scenes with sentences that stand alone, scene openings that start over, and narration
    written for the eye. English only: the
    word lists are English. A hint is a question for the writer and the story reader, never a verdict."""
    if (script.get('lang') or 'en') != 'en': return []
    scenes = script.get('scenes', [])
    out = []
    lone = alone(script)
    for i, s in enumerate(scenes[:-1]):
        subs = [x[0] for x in s.get('s', [])]
        if not subs: continue
        if s['id'] in lone:
            keys = lone[s['id']]
            out.append((s['id'], 'facts', f'{len(keys)} of {len(subs) - 1} sentences after the first stand alone: '
                        + ', '.join(k + (' (only adds one more)' if a else '') for k, a in keys)
                        + '. Each could be a bullet point: does it pick up what the sentence before said and take it one step further?'))
        if i <= 1: continue   # the first scene after the title card opens the story: nothing to follow yet
        prev = [x[0] for x in scenes[i - 1].get('s', [])][-2:]
        first = subs[0]
        if not (_content(first) & _content(' '.join(prev))) and not (LINK.search(first) and not ADDITIVE.match(first)) and '?' not in first:
            out.append((s['id'], 'jump', f'opens with "{first[:90]}", which shares no word with the end of {scenes[i - 1]["id"]} and gives no reason to go on: '
                                         'does the viewer know why this comes next?'))
    w = written(script)
    for s in scenes[:-1]:
        keys = [k for k in w if k.rsplit('.', 1)[0] == s['id']]
        if keys:
            out.append((s['id'], 'written', 'narration written for the eye: ' + '; '.join(f'{k} {", ".join(kind for kind, _ in w[k])}' for k in keys)
                        + '. Read it aloud: would someone explaining this say it so? ' + ' '.join(sorted({a for k in keys for _, a in w[k]}))))
    return out


def digest(script):
    """What the story reader judged: the plan and every sentence (subtitle and narration), in order (not the claims, not the scene code)."""
    # "hard" and "teach" only where a scene has them, so a job judged before they existed keeps its digest
    doc = {'story': script.get('story'), 'scenes': [[s.get('id'), s.get('label', ''), s.get('q', ''), s.get('point', ''), [x[:2] for x in s.get('s', [])]]
                                                    + [s[f] for f in ('hard', 'teach') if f in s] for s in script.get('scenes', [])]}
    return hashlib.sha256(json.dumps(doc, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


# ---------- what the reader gets ----------
def transcript(script):
    """The video as a viewer hears it: scene titles and the narration, sentence by sentence, in order, nothing else.
    The narration is the text the voice reads (names may be spelled out for it: "Codec Mem", "H dot 264")."""
    out = [f'# {script.get("title") or "the video"}', '', '(what the narrator says, one line per sentence; names may be spelled out the way the voice reads them)', '']
    for i, s in enumerate(script.get('scenes', [])):
        out.append(f'## {s["id"]}' + (f' ({s["label"]})' if s.get('label') else ''))
        out += [f'{s["id"]}.{k}  ' + ((x[1] if len(x) > 1 and x[1] else x[0])) for k, x in enumerate(s.get('s', []))] + ['']
    return '\n'.join(out)

def plan(script):
    st = script.get('story') or {}
    out = ['# What the writer meant the story to be', '', f'question the video answers: {st.get("question", "")}', f'its answer: {st.get("answer", "")}', '',
           '| scene | the question the writer says this scene answers | the point the writer says it builds to | what the writer thinks is hard here | how the writer means to make it click |',
           '|---|---|---|---|---|']
    one = lambda x: ' '.join(str(x).split()) or '-'
    out += [f'| {s["id"]} | {one(s.get("q", ""))} | {one(s.get("point", ""))} | {one(s.get("hard", ""))} | {one(s.get("teach", ""))} |' for s in script.get('scenes', [])[:-1]]
    return '\n'.join(out) + '\n'

PROMPT = '''You are the story reader of ONE explainer video about an arXiv paper ({job}), before its narration is recorded.
Other readers check every fact against the paper. You do not: you judge whether the video, heard once from start to
end, TELLS the paper as a story that teaches, or reads out facts one after another.

TEACHING is the bar, not reporting. A video that picks sentences out of the paper and says them in order, however
clearly, leaves the viewer with what the paper says, not with why it works. A scene that teaches knows which part of
it is hard for this viewer (new, counterintuitive, or easy to get wrong) and spends its time making that part click:
an analogy from everyday life ("think of each box as a parcel with flat-rate shipping"), a toy case worked through
with small numbers, the naive way first and why it fails, or what you would expect against what actually happens. The
easy parts get a sentence; the hard part gets the scene.

The viewer: knows basic ML, not this subfield, watches once without pausing, and keeps only what the video made them
care about. Each scene should answer a question the viewer already has (because the scene before raised it), and
leave the next one. Inside a scene, the sentences are ONE PARAGRAPH split into subtitles: each picks up what the one
before said and takes it one step further, toward the one message of the scene. Facts arrive as steps of that
paragraph (the stakes, then the move, then what it buys, then the price), not as items. A video can have questions
that chain perfectly and still fail here: every scene answered by sentences that each stand alone.
And it is HEARD, not read: a sentence that works on a page can fail aloud. Colons and semicolons that join clauses,
asides in dashes or brackets, "X, the Y:" explanations in passing, and clipped fragments ("Is anything all three?
Video codecs, the compression inside video files: real-time, adaptive, and complete.") come out of a voice as
fragments. Spoken, the same thing is: "So, is there anything that does all three? Yes, video codecs. These are the
systems that compress video files. They work in real time, they adapt, and they keep everything."
And it has to MAKE SENSE the first time it is heard, to someone who was not in the writer's head. A sentence can be
true, short and spoken and still be shorthand: "The usual agent rebuilds one prompt every turn, with the task and every
step so far." Which agent, rebuilds from what, and why does it matter? Said so that it makes sense: "Here's how most
agents work today. Every time they take a step, they write one big prompt from scratch. It holds the task, plus
everything they have done so far, and the model reads all of it again."

Files in this folder:
- transcript.md: the video's scenes in order, with every sentence the narrator says. Read it FIRST, from start to end,
  as the viewer would hear it (read it aloud in your head), before you open anything else.
- abstract.txt: the paper's title and abstract (what the paper contributes). Read it after your first pass.
- plan.md: the question the writer meant the video to answer, and per scene the question it answers and the point it
  builds to. Read it last: judge what the transcript does, not what the plan says it does.
- hints.md: sentences a word count found standing alone in their scene, scene openings that start over, and
  narration with written-only punctuation. Most are real; some are not. Rule on each.

What to do:
1. After your first pass through transcript.md, before reading anything else, write `retell:` — the video in 3 to 5
   sentences as this viewer would retell it to a friend. Then `question:` — the question the video seemed to answer.
2. One row per scene except the last (the end card), in order:
   - "for the viewer": what the viewer gets from this scene, in a few words.
   - "link": `start` for the first scene; otherwise `follows` when the viewer knows, as the scene begins, why it comes
     next (the scene before left this question, or the scene says why it turns here); `jump` when it starts over, or
     only follows the paper's table of contents ("Next, the detection head").
   - "shape": `paragraph` when the scene reads as one paragraph: each sentence needs the one before to make sense and
     takes it one step further, and they could not be reordered or turned into bullet points without losing something.
     `facts` when the sentences stand alone: true, maybe even linked by a "so", but each a separate item about the
     scene's topic (the test: read them as a bulleted list; if nothing is lost, it is `facts`). A short scene of two
     sentences can be a paragraph; a scene of results or limits can be one too, when each number or limit is a step
     ("cheap is no use if the video drifts" -> the test -> what it showed -> the price). When the video set up a concrete
     example (a scene, a case), a mechanism scene that drops it for abstract statements leans to `facts`.
   - "point": `delivered` when, at the end of the scene, the viewer has its one message (the scene's point in plan.md,
     or, if that is off, the message you would expect); `missed` when the scene ends on a loose fact, or its point is
     never said.
   - "ear": `spoken` when a person explaining this out loud would say these sentences as they are; `written` when one
     or more only works on a page (joints a listener cannot hear, asides, names explained in passing, verbless
     fragments, a question cut short, abbreviations, a clause with no subject like "then is outgrown", a ", where ..."
     hung on the end). Example: "So the crutch for weaker models becomes a cage for frontier ones: the Bitter Lesson,
     where built-in knowledge helps at first, then is outgrown." is `written`; said, it is "So, what starts as a crutch
     for weaker models becomes a cage for frontier ones. That's the Bitter Lesson. Built-in knowledge helps at first,
     but eventually the models outgrow it." Name each such sentence in the note.
   - "teach": `taught` when the scene finds the part that is hard for this viewer and makes it click (an analogy, a toy
     case, the naive way and why it fails, expectation against outcome), so the viewer could explain WHY, not only
     WHAT; `reported` when it says what the paper says, in order, at the same depth everywhere, and the hard part goes
     by as one more sentence. Also `reported`: an analogy that is decoration (said, then dropped, explaining nothing)
     or that gets the mechanism wrong on the point it is used for. Title-card scenes are `taught` when they set up the
     question; results and limits scenes are `taught` when they say what the numbers mean for the question.
   - "sense": `clear` when every sentence makes sense the first time it is heard, to this viewer, without the paper;
     `shorthand` when one is compressed past that: a verb used in a special sense ("rebuilds one prompt"), a thing named
     as if the viewer already knew it ("the usual agent"), nouns stacked into a label, a ", with ..." that packs a second
     idea onto the end, an action given without what it is for. The test: could the viewer say back what the sentence
     means, in their own words? Name each such sentence in the note.
   - "note": why, with the sentence ids (scene id.index, counted from 0) you mean.
   - "fix": for a `jump`, a `facts`, a `missed`, a `written`, a `reported` or a `shorthand`: one concrete rewrite direction (the question to open
     with, the sentence that should pick up the one before and how, the stakes to say first, the running example to
     bring back, the point to end on; for `written`, the sentence as it would be said; for `shorthand`, the sentence
     unpacked into what it means, as two or three plain ones if needed; for `reported`, the part that is hard for this
     viewer and one way to make it click: an analogy, a toy case, or the naive way first). Not a full rewrite. "none"
     otherwise.
3. `core:` landed | missed — compare your retell with the abstract's main contribution: is what this viewer would keep
   the paper's main idea? `missed` when they would keep side details, or nothing that holds together.
4. One line per hint in hints.md: `hint <where>: agree | disagree — why`.

Do not check facts or numbers, do not report style preferences, do not rewrite the script. Create or edit no file{report_file}.
Write in English.
{round_note}
The report, in exactly this format:

# Story {job}
retell: ...
question: ...
| scene | for the viewer | link | shape | point | teach | ear | sense | note | fix |
|---|---|---|---|---|---|---|---|---|---|
| problem | ... | start | paragraph | delivered | taught | spoken | clear | ... | none |
core: landed
hint ...: agree — ...
story: PASS

The LAST line is exactly `story: PASS` (no `jump`, no `facts`, no point `missed`, no `reported`, no `written`, no `shorthand`, core landed) or `story: FIX`.
'''

KICK = ('You are the story reader of one explainer video. Follow PROMPT.md in the current folder exactly: read only the files in this folder, '
        'create or edit nothing. Your final answer is the report itself, ending with the story: line.')


def write_packet(P, job, script, abstract, prev_report='', changed=None, reply='', agent=True):
    os.makedirs(P, exist_ok=True)
    w = lambda f, s: open(os.path.join(P, f), 'w', encoding='utf-8').write(s)
    w('transcript.md', transcript(script))
    w('plan.md', plan(script))
    w('abstract.txt', abstract or '(no abstract found in paper.txt)\n')
    hs = hints(script)
    w('hints.md', '# Hints (found by counting words; rule on each)\n\n' + ('\n'.join(f'- {where} ({kind}): {text}' for where, kind, text in hs) if hs else 'none') + '\n')
    note = ''
    if prev_report:
        note = ('\nThis is a later round. Your earlier report is below. The writer changed the script since then'
                + (f' (scenes changed: {", ".join(changed)})' if changed else '') + '. Read the whole transcript again from the start:\n'
                'a fix in one scene can break the link into the next. Give every scene a row again. Withdraw a `jump`, `facts`, `missed` or `written` only\n'
                'if the transcript now reads differently' + (', or if the writer\'s reply below convinces you on the transcript itself' if reply else '') + '.\n\n'
                '--- earlier report ---\n' + prev_report.strip() + '\n--- end ---\n' + (f'\n--- the writer\'s reply ---\n{reply.strip()}\n--- end ---\n' if reply else ''))
    w('PROMPT.md', PROMPT.format(job=job, round_note=note, report_file=' except REPORT.md, which holds your report and nothing else' if agent else ''))
    w('inputs', digest(script) + '\n')
    return P


# ---------- what the reader said ----------
def _rows(text):
    out = []
    for line in text.splitlines():
        if not line.lstrip().startswith('|'): continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if all(re.fullmatch(r':?-{2,}:?', c or '--') for c in cells) or (cells and cells[0].lower() == 'scene'): continue
        out.append(cells)
    return out

def extract(text):
    """The report inside a reader's output: from the last '# Story' heading to the last `story:` line."""
    i = text.rfind('# Story ')
    if i < 0: return None
    body = text[i:]
    m = list(re.finditer(r'^\s*story:\s*(PASS|FIX)\b.*$', body, re.M | re.I))
    if not m or not _rows(body): return None
    return body[:m[-1].end()].strip()

def _header(text):
    """Column names of the report's table, lower case, or None when it has no header row naming 'scene'."""
    for line in text.splitlines():
        cells = [c.strip().lower() for c in line.strip().strip('|').split('|')] if line.lstrip().startswith('|') else []
        if cells and cells[0] == 'scene': return cells
    return None

# The columns of the earlier versions of the report, for a table without a header: (link, shape, note, fix), then point added
OLD_COLUMNS = {6: ['scene', 'for the viewer', 'link', 'shape', 'note', 'fix'], 7: ['scene', 'for the viewer', 'link', 'shape', 'point', 'note', 'fix'],
               8: ['scene', 'for the viewer', 'link', 'shape', 'point', 'ear', 'note', 'fix'],
               9: ['scene', 'for the viewer', 'link', 'shape', 'point', 'ear', 'sense', 'note', 'fix'],
               10: ['scene', 'for the viewer', 'link', 'shape', 'point', 'teach', 'ear', 'sense', 'note', 'fix']}

def judge(report, script):
    """(verdict, problems): FIX when a scene is a jump, reads as facts, misses its point, is written for the eye, the core
    idea is missed, or a scene has no row; the rows decide, whatever the reader's last line says. Columns are found by
    the table's header (scene, for the viewer, link, shape, point, teach, ear, sense, note, fix); reports of earlier versions, without
    the point or the ear column, are read too."""
    ids = [s['id'] for s in script.get('scenes', [])[:-1]]
    rows = {r[0].strip('` '): r for r in _rows(report) if r}
    head = _header(report)
    probs = []
    for sid in ids:
        r = rows.get(sid)
        if not r or len(r) < 4: probs.append(f'{sid}: no row'); continue
        cols = head if head and len(head) == len(r) else OLD_COLUMNS.get(len(r), OLD_COLUMNS[6])
        cell = lambda name: r[cols.index(name)].strip() if name in cols and cols.index(name) < len(r) else ''
        fix = cell('fix')
        why = f' ({fix})' if fix.lower() not in ('', 'none', '-') else ''
        if any(b in cell('link').lower() for b in LINKS_BAD): probs.append(f'{sid}: jump{why}')
        bad = next((b for b in SHAPES_BAD if b in cell('shape').lower()), None)
        if bad: probs.append(f'{sid}: {bad}{why}')
        if any(b in cell('point').lower() for b in POINTS_BAD): probs.append(f'{sid}: point missed{why}')
        if any(b in cell('ear').lower() for b in EARS_BAD): probs.append(f'{sid}: written for the eye{why}')
        if any(b in cell('sense').lower() for b in SENSE_BAD): probs.append(f'{sid}: shorthand{why}')
        if any(b in cell('teach').lower() for b in TEACH_BAD): probs.append(f'{sid}: reported, not taught{why}')
    core = re.findall(r'^\s*core:\s*(landed|missed)\b', report, re.I | re.M)
    if not core: probs.append('core: no core line')
    elif core[-1].lower() == 'missed': probs.append('core: missed (a viewer would not keep the paper\'s main idea)')
    return ('FIX' if probs else 'PASS'), probs


# ---------- STORY.md ----------
def read(f):
    try: return open(f, encoding='utf-8').read()
    except OSError: return ''

def last_round(text):
    marks = [m.start() for m in re.finditer(r'^## Round \d+', text, re.M)]
    return text[marks[-1]:] if marks else text

def state(J, script):
    """{'status': none | stale | fix | answered | pass, 'why', 'rounds', 'open', 'digest'}"""
    d = digest(script); text = read(os.path.join(J, 'STORY.md'))
    rounds = len(re.findall(r'^## Round \d+', text, re.M))
    verdicts = [v.upper() for v in re.findall(r'^story:\s*(PASS|FIX)\b', text, re.M | re.I)]
    st = {'digest': d, 'rounds': rounds, 'open': next((i for i, v in enumerate(reversed(verdicts)) if v == 'PASS'), len(verdicts))}
    seen = re.findall(r'^inputs:\s*([0-9a-f]{12})\b', text, re.M)
    if not rounds or not verdicts: return {**st, 'status': 'none', 'why': 'there is no STORY.md yet'}
    if seen[-1:] != [d]: return {**st, 'status': 'stale', 'why': f'STORY.md covers the script as it was ({seen[-1] if seen else "?"}); the story plan or a subtitle changed since ({d})'}
    if verdicts[-1] == 'PASS': return {**st, 'status': 'pass', 'why': f'STORY.md: story PASS for the script as it is ({d})'}
    reply = os.path.join(J, 'STORY_reply.md')
    if os.path.exists(reply) and os.path.getmtime(reply) > os.path.getmtime(os.path.join(J, 'STORY.md')):
        return {**st, 'status': 'answered', 'why': 'STORY.md ends in story: FIX and STORY_reply.md answers it'}
    return {**st, 'status': 'fix', 'why': 'STORY.md ends in story: FIX'}

def file_round(J, job, report, script, n, spec):
    verdict, probs = judge(report, script)
    said = (re.findall(r'^\s*story:\s*(PASS|FIX)\b', report, re.M | re.I) or [''])[-1].upper()
    body = re.sub(r'^\s*story:\s*(PASS|FIX)\b.*$', '', report, flags=re.M | re.I).strip()
    sec = [f'## Round {n}', f'reader: {spec}, {datetime.date.today().isoformat()}', f'inputs: {digest(script)}',
           f'to fix: {"; ".join(probs)}' if probs else 'to fix: none',
           *([f'(the reader\'s own last line said {said}; the rows decide)'] if said and said != verdict else []), '', body, '', f'story: {verdict}', '']
    f = os.path.join(J, 'STORY.md'); old = read(f)
    with open(f, 'w', encoding='utf-8') as fh: fh.write((old.rstrip() + '\n\n' if old.strip() else f'# Story: {job}\n\n') + '\n'.join(sec))
    return verdict, probs

def changed_scenes(old_script, script):
    a = {s.get('id'): (s.get('q'), [x[0] for x in s.get('s', [])]) for s in (old_script or {}).get('scenes', [])}
    b = {s.get('id'): (s.get('q'), [x[0] for x in s.get('s', [])]) for s in script.get('scenes', [])}
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
