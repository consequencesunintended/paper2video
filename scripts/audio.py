#!/usr/bin/env python3
"""Audio mode: a recorded narration (a podcast about the paper, a talk) in place of the synthesized voice. The words
are fixed, so the video is built around them: the scenes, the pictures and the checks on screen.

  p2v audio <job> <file or URL> [--words FILE] [--model NAME] [--max-words N]
      Copies the audio into <job>/audio/, transcribes it with a time for every word (faster-whisper, installed on
      first use; or --words: word timings from any tool, e.g. WhisperX JSON) and splits it into sentences:
        audio/source.<ext>   the file as given        audio/voice.wav       16-bit mono, what the video plays
        audio/words.json     every word with its time  audio/sentences.json  sentences s0, s1, ... with start and end
        audio/transcript.md  the sentences with their ids and times, to group into scenes
      and marks script.json "audio" so `p2v tts` will not replace the recording.

  p2v align <job>
      Each scene of script.json names the sentences it covers: "span": [first, last] (ids of transcript.md, inclusive).
      Spans run in order and cover every sentence once. A first scene without a span is the title card, shown in
      silence before the recording; a last one is the end card, after it. align fills each scene's "s" with its
      sentences ([subtitle, what was said]; a subtitle you edited is kept) and writes build/narration.wav and
      build/timing.json from the word times. Run it again after any change to the spans: it takes seconds.

Standard library only for align (numbers in the tests run without the tools); transcription needs the venv.
"""
import argparse, json, os, re, shutil, subprocess, sys, urllib.parse, urllib.request, wave
from array import array

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p2v_paths import JOBS, TOOLS  # noqa: E402

MAX_WORDS = 24           # a sentence longer than this is split at a comma or the longest pause (one subtitle each)
TITLE_HOLD = 3.0         # seconds of silence for a title card without a span, before the recording starts
END_HOLD = 4.0           # seconds for an end card without a span, after the recording (it needs at least 3 s alone)
TAIL = 1.0               # seconds after the recording when there is no end card scene
FILLERS = re.compile(r"(?i)(?:^|(?<=\s))(?:um+|uh+|erm+|hmm+|mm+)[,.]?(?=\s|$)")
ABBR = re.compile(r"(?i)^(?:[a-z]|e\.g|i\.e|vs|etc|dr|mr|mrs|ms|fig|eq|al|approx|no)\.$")


def is_audio(script):
    return isinstance(script, dict) and bool(script.get('audio'))


# ---------- words and sentences ----------
def load_words(path):
    """[{w, start, end, speaker?}] from a word list, {"words": [...]}, or WhisperX / faster-whisper style {"segments":
    [{"words": [...], "speaker"?}]}. A word is {word|w|text, start, end, speaker?}; words without times are dropped."""
    doc = json.load(open(path, encoding='utf-8'))
    raw = []
    if isinstance(doc, dict) and isinstance(doc.get('segments'), list):
        for seg in doc['segments']:
            for w in seg.get('words') or []: raw.append(dict(w, speaker=w.get('speaker', seg.get('speaker'))))
    elif isinstance(doc, dict): raw = doc.get('words') or []
    elif isinstance(doc, list): raw = doc
    out = []
    for w in raw:
        t = str(w.get('word', w.get('w', w.get('text', '')))).strip()
        if not t or w.get('start') is None or w.get('end') is None: continue
        x = {'w': t, 'start': round(float(w['start']), 3), 'end': round(float(w['end']), 3)}
        if w.get('speaker') not in (None, ''): x['speaker'] = str(w['speaker'])
        out.append(x)
    out.sort(key=lambda x: x['start'])   # crosstalk: in the order it was said
    return out

def _ends(t): return bool(re.search(r'[.?!]["\')\]]*$', t)) and not ABBR.match(t)

def split_sentences(words, max_words=MAX_WORDS):
    """[(first word, last word)]: a sentence ends at . ? ! or where the speaker changes; one longer than max_words is
    split after a comma (leaving 6 words or more on each side) or else at the longest pause."""
    out, cur = [], []
    def cut(seq):
        n = len(seq)
        ok = range(5, n - 6)
        commas = [k for k in ok if re.search(r'[,;:]$', words[seq[k]]['w'])]
        if commas: return min(commas, key=lambda k: abs(k - n // 2))
        if not ok: return n // 2
        return max(ok, key=lambda k: words[seq[k + 1]]['start'] - words[seq[k]]['end'])
    for i, w in enumerate(words):
        cur.append(i)
        nxt = words[i + 1] if i + 1 < len(words) else None
        if _ends(w['w']) or nxt is None or nxt.get('speaker') != w.get('speaker'):
            while len(cur) > max_words:
                k = cut(cur); out.append(cur[:k + 1]); cur = cur[k + 1:]
            out.append(cur); cur = []
    return [(s[0], s[-1]) for s in out if s]

def sentences_of(words, max_words=MAX_WORDS):
    out = []
    for n, (a, b) in enumerate(split_sentences(words, max_words)):
        s = {'id': f's{n}', 'start': words[a]['start'], 'end': words[b]['end'], 'words': [a, b],
             'text': ' '.join(w['w'] for w in words[a:b + 1])}
        if words[a].get('speaker'): s['speaker'] = words[a]['speaker']
        out.append(s)
    return out

def clean(text):
    """A subtitle from what was said: fillers out, a doubled word once, a capital to start."""
    t = FILLERS.sub('', text)
    t = re.sub(r'\b(\w+)(\s+\1\b)+', r'\1', t, flags=re.I)
    t = re.sub(r'\s+([,.?!])', r'\1', re.sub(r'\s{2,}', ' ', t)).strip(' ,')
    return t[:1].upper() + t[1:] if t else text

def mmss(t): return f'{int(t // 60):02d}:{t % 60:04.1f}'

def transcript_md(sents):
    lines = ['# Transcript', '',
             'Every sentence of the recording, with its id and start time. Group them into scenes: each scene of script.json',
             'gets "span": ["s<first>", "s<last>"] (or the numbers), in order, covering every sentence once. A first scene',
             'without a span is the title card and a last one the end card; both are shown in silence. Then `p2v align <job>`.', '']
    for s in sents:
        who = f'  ({s["speaker"]})' if s.get('speaker') else ''
        lines.append(f'{s["id"]:>5}  {mmss(s["start"])}{who}  {s["text"]}')
    return '\n'.join(lines) + '\n'


# ---------- audio files ----------
def ffmpeg():
    if os.environ.get('FFMPEG'): return os.environ['FFMPEG']
    if shutil.which('ffmpeg'): return 'ffmpeg'
    p = os.path.join(TOOLS, 'node_modules', 'ffmpeg-static', 'ffmpeg')
    if os.path.exists(p): return p
    sys.exit('ffmpeg not found: run ./p2v setup, install ffmpeg, or set FFMPEG=/path/to/ffmpeg')

def read_wav(path):
    """(sample rate, array('h') mono) of a 16-bit PCM WAV, or None for any other file."""
    try:
        with wave.open(path, 'rb') as wf:
            if wf.getsampwidth() != 2: return None
            sr, ch, data = wf.getframerate(), wf.getnchannels(), array('h', wf.readframes(wf.getnframes()))
    except (wave.Error, EOFError): return None
    if sys.byteorder == 'big': data.byteswap()
    if ch > 1: data = array('h', (sum(data[i:i + ch]) // ch for i in range(0, len(data), ch)))
    return sr, data

def write_wav(path, sr, data):
    if sys.byteorder == 'big': data = array('h', data); data.byteswap()
    with wave.open(path, 'wb') as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(data.tobytes())

def to_voice(src, dst):
    """audio/voice.wav: 16-bit mono at the source's rate (a WAV is read as it is; anything else goes through ffmpeg at 24 kHz)."""
    got = read_wav(src)
    if got: write_wav(dst, *got); return
    r = subprocess.run([ffmpeg(), '-y', '-loglevel', 'error', '-i', src, '-ac', '1', '-ar', '24000', '-c:a', 'pcm_s16le', dst])
    if r.returncode != 0 or not read_wav(dst): sys.exit(f'could not decode {src} (ffmpeg exit {r.returncode})')

def fetch(src, A):
    """Copy a local file or download a URL into <job>/audio/source.<ext>."""
    if re.match(r'https?://', src):
        ext = os.path.splitext(urllib.parse.urlparse(src).path)[1].lower() or '.mp3'
        dst = os.path.join(A, 'source' + (ext if re.fullmatch(r'\.[a-z0-9]{2,5}', ext) else '.mp3'))
        print(f'downloading {src}', flush=True)
        with urllib.request.urlopen(urllib.request.Request(src, headers={'User-Agent': 'paper2video'}), timeout=120) as r, open(dst, 'wb') as f:
            shutil.copyfileobj(r, f)
        return dst
    path = os.path.abspath(os.path.expanduser(src))
    if not os.path.isfile(path): sys.exit(f'no such file: {src}')
    dst = os.path.join(A, 'source' + os.path.splitext(path)[1].lower())
    if os.path.abspath(dst) != path: shutil.copyfile(path, dst)
    return dst

def transcribe(path, lang, model):
    """Word timings with faster-whisper (installed into this Python on first use; the model downloads on first use)."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print('installing faster-whisper (first use of audio mode)', flush=True)
        r = subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'faster-whisper'])
        if r.returncode != 0: sys.exit('could not install faster-whisper: install it into the tools venv, or give word timings with --words FILE')
        from faster_whisper import WhisperModel
    name = model or ('small.en' if lang == 'en' else 'small')
    print(f'transcribing with faster-whisper {name} (CPU is fine; a 20-minute podcast takes a few minutes)', flush=True)
    m = WhisperModel(name, device='auto', compute_type='auto')
    segs, _ = m.transcribe(path, language=lang or None, word_timestamps=True, vad_filter=True)
    return [{'w': w.word.strip(), 'start': round(w.start, 3), 'end': round(w.end, 3)} for s in segs for w in (s.words or []) if w.word.strip()]


# ---------- commands ----------
def read_json(path, default=None):
    try: return json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError): return default

def write_json(path, doc):
    with open(path, 'w', encoding='utf-8') as f: json.dump(doc, f, ensure_ascii=False, indent=1); f.write('\n')

def import_audio(J, src, words_file=None, model=None, max_words=MAX_WORDS):
    A = os.path.join(J, 'audio'); os.makedirs(A, exist_ok=True)
    script = read_json(os.path.join(J, 'script.json'), {}) or {}
    source = fetch(src, A)
    to_voice(source, os.path.join(A, 'voice.wav'))
    words = load_words(words_file) if words_file else transcribe(source, (script.get('lang') or 'en').lower(), model)
    if not words: sys.exit('no words with times: is the recording silent, or the word file empty?')
    sents = sentences_of(words, max_words)
    write_json(os.path.join(A, 'words.json'), words)
    write_json(os.path.join(A, 'sentences.json'), sents)
    open(os.path.join(A, 'transcript.md'), 'w', encoding='utf-8').write(transcript_md(sents))
    script['audio'] = dict(script.get('audio') or {}, source=os.path.relpath(source, J))
    write_json(os.path.join(J, 'script.json'), script)
    sr, data = read_wav(os.path.join(A, 'voice.wav'))
    print(f'{len(words)} words, {len(sents)} sentences, {len(data) / sr / 60:.1f} min -> {A}/transcript.md\n'
          f'Next: group the sentences into scenes ("span" in script.json, SKILL.md "Audio mode"), then p2v align')
    return sents

def _sid(x, n):
    """A span end as an index: "s12", 12 or "12"."""
    m = re.fullmatch(r's?(\d+)', str(x).strip())
    if not m: raise ValueError(f'"{x}" is not a sentence id (s0 ... s{n - 1})')
    return int(m.group(1))

def plan_spans(script, n):
    """[(scene index, first, last) for scenes with a span], or raises ValueError saying what is wrong."""
    scenes = script.get('scenes', [])
    spanned = [i for i, s in enumerate(scenes) if 'span' in s]
    if not spanned: raise ValueError('no scene has a "span": give every scene but the title card and the end card the sentences it covers')
    loose = [scenes[i].get('id', i) for i in range(len(scenes)) if 'span' not in scenes[i] and spanned[0] < i < spanned[-1]]
    if loose: raise ValueError(f'scene(s) {", ".join(map(str, loose))} have no "span" but sit inside the recording: every scene between the title card and the end card covers sentences')
    if spanned[0] > 1 or len(scenes) - 1 - spanned[-1] > 1:
        raise ValueError('only one scene before the recording (the title card) and one after it (the end card) can be without a "span"')
    out, want = [], 0
    for i in spanned:
        sp = scenes[i]['span']
        if not (isinstance(sp, list) and len(sp) == 2): raise ValueError(f'scene {scenes[i].get("id")}: "span" is [first, last], e.g. ["s0", "s7"]')
        a, b = _sid(sp[0], n), _sid(sp[1], n)
        if b < a: raise ValueError(f'scene {scenes[i].get("id")}: span ends (s{b}) before it starts (s{a})')
        if a > want: raise ValueError(f'sentences s{want} to s{a - 1} are in no scene (before {scenes[i].get("id")})')
        if a < want: raise ValueError(f'scene {scenes[i].get("id")} starts at s{a}, which the scene before already covers (it should start at s{want})')
        if b >= n: raise ValueError(f'scene {scenes[i].get("id")}: s{b} does not exist (the recording has s0 to s{n - 1})')
        out.append((i, a, b)); want = b + 1
    if want < n: raise ValueError(f'sentences s{want} to s{n - 1} are in no scene (after {scenes[spanned[-1]].get("id")})')
    return out

def align(J):
    A, B = os.path.join(J, 'audio'), os.path.join(J, 'build')
    script = read_json(os.path.join(J, 'script.json'))
    sents = read_json(os.path.join(A, 'sentences.json'))
    if not is_audio(script) or sents is None: sys.exit('this job has no recording yet: p2v audio <job> <file or URL> first')
    got = read_wav(os.path.join(A, 'voice.wav'))
    if not got: sys.exit(f'{A}/voice.wav is missing or unreadable: run p2v audio again')
    sr, voice = got
    try: spans = plan_spans(script, len(sents))
    except ValueError as e: sys.exit(f'p2v align: {e}')
    scenes = script['scenes']
    first, last = spans[0][0], spans[-1][0]
    lead = TITLE_HOLD if first == 1 else 0.0
    tail = END_HOLD if last == len(scenes) - 2 else TAIL
    length = len(voice) / sr
    # fill "s": what was said is fixed; a subtitle edited for the same words is kept
    for i, a, b in spans:
        old = {said: sub for sub, said, *_ in scenes[i].get('s', [])}
        scenes[i]['s'] = [[old.get(s['text']) or clean(s['text']), s['text']] for s in sents[a:b + 1]]
    for i in range(len(scenes)):
        if 'span' not in scenes[i] and scenes[i].get('s'):
            print(f'  {scenes[i].get("id")}: not in the recording, so it has no sentences ("s" emptied; it is shown in silence)')
            scenes[i]['s'] = []
    # scene edges: the recording's start and end, and between two scenes the middle of the pause that separates them
    edges = {}
    for k, (i, a, b) in enumerate(spans):
        st = 0.0 if k == 0 else (sents[spans[k - 1][2]]['end'] + sents[a]['start']) / 2
        en = length if k == len(spans) - 1 else (sents[b]['end'] + sents[spans[k + 1][1]]['start']) / 2
        edges[i] = (lead + st, lead + en, a, b)
    timeline, total = [], lead + length + tail
    if first == 1: timeline.append({'id': scenes[0]['id'], 'start': 0.0, 'dur': round(lead, 3), 'sents': []})
    for i, a, b in spans:
        st, en, _, _ = edges[i]
        if i == last and last == len(scenes) - 1: en = total   # no end card: the last scene holds the tail
        sl = [{'start': round(lead + s['start'] - st, 3), 'dur': round(s['end'] - s['start'], 3), 'sub': sub}
              for s, (sub, _) in zip(sents[a:b + 1], scenes[i]['s'])]
        timeline.append({'id': scenes[i]['id'], 'start': round(st, 3), 'dur': round(en - st, 3), 'sents': sl})
    if last == len(scenes) - 2: timeline.append({'id': scenes[-1]['id'], 'start': round(lead + length, 3), 'dur': round(tail, 3), 'sents': []})
    write_json(os.path.join(J, 'script.json'), script)
    os.makedirs(B, exist_ok=True)
    pad = lambda sec: array('h', bytes(2 * int(round(sec * sr))))
    write_wav(os.path.join(B, 'narration.wav'), sr, pad(lead) + voice + pad(tail))
    with open(os.path.join(B, 'timing.json'), 'w', encoding='utf-8') as f: json.dump(timeline, f, ensure_ascii=False, indent=1)
    for t in timeline: print(f'  {t["id"]:<14} {mmss(t["start"])}  {t["dur"]:6.1f}s  {len(t["sents"])} sentences')
    print(f'total {total:.1f}s ({len(spans)} scenes in the recording) -> {B}/timing.json')
    return timeline

def main(argv):
    if not argv or argv[0] not in ('import', 'align'): sys.exit(__doc__)
    cmd, rest = argv[0], argv[1:]
    if cmd == 'align':
        if not rest: sys.exit('usage: p2v align <job>')
        align(os.path.join(JOBS, rest[0])); return 0
    ap = argparse.ArgumentParser(prog='p2v audio')
    ap.add_argument('job'); ap.add_argument('src'); ap.add_argument('--words'); ap.add_argument('--model')
    ap.add_argument('--max-words', type=int, default=MAX_WORDS)
    a = ap.parse_args(rest)
    import_audio(os.path.join(JOBS, a.job), a.src, a.words, a.model, a.max_words); return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
