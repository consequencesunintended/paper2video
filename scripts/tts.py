#!/usr/bin/env python3
"""Narration + timing for a job.

    ./p2v tts <job> [--engine kokoro|supertonic|pocket|silent] [--voice af_heart] [--speed 1.0]
    python scripts/tts.py --download-models     (used by ./p2v setup)
    python scripts/tts.py --add-voice FILE.wav NAME   (./p2v voice add: a sample of your voice for Pocket TTS)
    python scripts/tts.py --check-pocket              (./p2v setup pocket: is it installed, can it clone)

Reads <jobs>/<job>/script.json and writes
    <jobs>/<job>/build/narration.wav, build/timing.json

timing.json drives the video: one entry per scene with sentence start/dur, so scene
animations can key off sentence boundaries (S.P(k) in scenes.js).

Engines (picked from script.json "lang" unless tts.engine is set)
  kokoro      English (default for lang "en"). Local, Apache-2.0 weights. Voices: af_heart, am_michael, bf_emma, ...
              Models auto-download to <tools>/models/ (see scripts/p2v_paths.py).
  supertonic  Korean and 30 other languages (default for any lang other than "en"). Local ONNX, Supertonic 3,
              OpenRAIL-M weights. Voices: F1-F5, M1-M5. Model auto-downloads on first use (Hugging Face cache).
  pocket      Kyutai Pocket TTS, optional (./p2v setup pocket: CPU-only PyTorch). Clones a voice from a short sample:
              voice "me" is <work>/voices/me.wav (./p2v voice add). Built-in voices too (alba, ...). English, French,
              German, Portuguese, Italian, Spanish, Dutch. CC-BY-4.0 weights, gated on Hugging Face (accept the terms,
              log in once). No speed setting of its own: speed other than 1 time-stretches the voice (pitch kept).
  silent      no audio; durations estimated from word count. For layout previews only.
"""
import argparse, hashlib, json, os, re, sys, wave, urllib.request
np = None  # imported in main(): `--download-models` must work before the venv is proven importable

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p2v_paths import JOBS, MODELS, VOICES  # noqa: E402
SR = 24000  # set per engine in main()
REL = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'
KOKORO_FILES = {  # name: (size, sha256) of the model-files-v1.0 release assets
    'kokoro-v1.0.onnx': (325532387, '7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5'),
    'voices-v1.0.bin': (28214398, 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d'),
}

def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

def ensure_models(full_check=False):
    """Download the Kokoro files once and verify size + SHA-256. Every run checks the size; setup
    (full_check) also re-hashes existing files, so a corrupt or replaced file is downloaded again."""
    os.makedirs(MODELS, exist_ok=True)
    for name, (size, digest) in KOKORO_FILES.items():
        p = os.path.join(MODELS, name)
        if os.path.exists(p) and os.path.getsize(p) == size and (not full_check or sha256(p) == digest):
            continue
        print(f'downloading {name} ({size / 1e6:.0f} MB) ...', flush=True)
        urllib.request.urlretrieve(REL + name, p + '.part')
        if os.path.getsize(p + '.part') != size or sha256(p + '.part') != digest:
            os.remove(p + '.part'); sys.exit(f'{name}: download does not match the expected size/SHA-256; not installed')
        os.replace(p + '.part', p)

def load_kokoro():
    # phonemizer copies libespeak-ng into a temp dir before dlopen; on hardened/sandboxed macOS
    # the copy can fail library validation. Symlink to the original instead.
    try:
        import phonemizer.backend.espeak.api as _api
        _orig_copy = _api.shutil.copy
        def _copy(src, dst, follow_symlinks=True):
            try: os.symlink(os.path.abspath(src), dst); return dst
            except OSError: return _orig_copy(src, dst, follow_symlinks=follow_symlinks)
        _api.shutil.copy = _copy
    except (ImportError, AttributeError):
        pass  # phonemizer internals changed: keep its default behaviour
    from kokoro_onnx import Kokoro
    ensure_models()
    return Kokoro(os.path.join(MODELS, 'kokoro-v1.0.onnx'), os.path.join(MODELS, 'voices-v1.0.bin'))

def load_supertonic():
    from supertonic import TTS
    return TTS(auto_download=True)

# ---------- Pocket TTS ----------
POCKET_LANG = {'en': None, 'fr': 'french', 'de': 'german', 'pt': 'portuguese', 'it': 'italian', 'es': 'spanish', 'nl': 'dutch'}
POCKET_GATE = ('Pocket TTS cannot clone a voice yet: its cloning weights are gated on Hugging Face. Once: open '
               'https://huggingface.co/kyutai/pocket-tts and accept the conditions, then log in with a token '
               '(<tools>/.venv/bin/hf auth login, or set HF_TOKEN). Built-in voices (alba, ...) work without it.')
AUDIO_EXT = ('.wav', '.mp3', '.flac', '.ogg', '.m4a')

def pocket_voice(voice, job_dir=None):
    """What to give Pocket TTS for `voice`: ('file', path) for a sample of a voice (a name in <work>/voices/, or a path),
    ('builtin', name) for one of its own voices. A name with no file is a built-in voice."""
    v = str(voice).strip()
    looks_like_file = v.lower().endswith(AUDIO_EXT) or os.sep in v or '/' in v
    cands = [os.path.expanduser(v)] if os.path.isabs(os.path.expanduser(v)) else []
    if not cands:
        names = [v] if looks_like_file else [v + e for e in AUDIO_EXT]
        cands = [os.path.join(VOICES, n) for n in names] + ([os.path.join(job_dir, n) for n in names] if job_dir else [])
    for c in cands:
        if os.path.isfile(c): return 'file', os.path.abspath(c)
    if looks_like_file:
        sys.exit(f'voice "{v}": no such file (looked in {VOICES}' + (f' and {job_dir}' if job_dir else '') + '). Add one with: p2v voice add <file.wav> <name>')
    return 'builtin', v

def pocket_cache(path, language):
    """Where the encoded voice of a sample is kept: encoding a sample is slow, loading this is quick. A new sample
    under the same name gets a new cache file (the name holds the sample's hash)."""
    stem = os.path.splitext(os.path.basename(path))[0]
    return os.path.join(VOICES, '.cache', f'{stem}-{sha256(path)[:12]}-{language or "english"}.safetensors')

def load_pocket(voice, slang, job_dir=None):
    if slang not in POCKET_LANG:
        sys.exit(f'pocket has no "{slang}" model (it speaks {", ".join(POCKET_LANG)}); use --engine supertonic')
    try:
        from pocket_tts import TTSModel, export_model_state
    except ImportError:
        sys.exit('Pocket TTS is not installed: run p2v setup pocket (CPU-only PyTorch, about 1 GB, once)')
    language = POCKET_LANG[slang]
    model = TTSModel.load_model(language=language)
    kind, ref = pocket_voice(voice, job_dir)
    if kind == 'builtin':
        return model, model.get_state_for_audio_prompt(ref)
    cache = pocket_cache(ref, language)
    if os.path.exists(cache):
        return model, model.get_state_for_audio_prompt(cache)
    print(f'encoding the voice sample {ref} (once) ...', flush=True)
    try:
        state = model.get_state_for_audio_prompt(ref, truncate=True)
    except ValueError as e:
        if not getattr(model, 'has_voice_cloning', True): sys.exit(POCKET_GATE)
        raise
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    export_model_state(state, cache)
    return model, state

def time_stretch(x, rate, n=1024):
    """x played `rate` times as fast, pitch kept (WSOLA: overlapping windows, each placed where it best continues the
    last one). For the small changes a narration needs (0.85 to 1.15); len(result) is about len(x) / rate."""
    if abs(rate - 1) < 1e-3 or len(x) < 4 * n: return x
    hs, tol, win = n // 2, n // 8, np.hanning(n).astype(np.float32)
    want = int(round(len(x) / rate))
    y = np.zeros(want + 2 * n, dtype=np.float32); w = np.zeros_like(y)
    prev, k = 0, 0
    while True:
        nominal = int(round(k * hs * rate))
        if nominal + n > len(x) or k * hs + n > len(y): break
        if k == 0: pos = 0
        else:
            target = x[prev + hs: prev + hs + n // 2]
            lo, hi = max(0, nominal - tol), min(len(x) - n, nominal + tol)
            if len(target) < n // 2 or hi <= lo: pos = min(max(nominal, 0), len(x) - n)
            else: pos = lo + int(np.argmax(np.correlate(x[lo: hi + n // 2], target, mode='valid')))
        y[k * hs: k * hs + n] += x[pos: pos + n] * win; w[k * hs: k * hs + n] += win
        prev, k = pos, k + 1
    out = np.where(w > 1e-3, y / np.maximum(w, 1e-3), 0)[:want]
    return out.astype(np.float32)

def add_voice(src, name):
    """p2v voice add: copy a sample of a voice into <work>/voices/<name>.wav after checking it."""
    import shutil
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,40}', name): sys.exit('name: letters, digits, - and _ only (e.g. me, alex)')
    if not os.path.isfile(src): sys.exit(f'{src}: no such file')
    if not src.lower().endswith('.wav'): sys.exit('a .wav file, please (convert with: ffmpeg -i in.m4a -ac 1 -ar 24000 out.wav)')
    try:
        with wave.open(src) as wf: sec = wf.getnframes() / wf.getframerate()
    except wave.Error as e: sys.exit(f'{src}: not a PCM wav file ({e}); convert with: ffmpeg -i {src} -ac 1 -ar 24000 out.wav')
    if sec < 5: sys.exit(f'{src} is {sec:.1f} s: record 15 to 30 s of yourself reading in your normal voice')
    os.makedirs(VOICES, exist_ok=True); dst = os.path.join(VOICES, name + '.wav')
    shutil.copyfile(src, dst)
    print(f'voice "{name}": {dst} ({sec:.0f} s' + ('; only the first 30 s are used' if sec > 30 else '') + ')')
    if sec < 12: print('note: 15-30 s of clean speech clones better than a few seconds')
    print(f'use it: script.json "tts": {{"engine": "pocket", "voice": "{name}"}}, or p2v tts <job> --engine pocket --voice {name}')

def check_pocket():
    try:
        import torch
        from pocket_tts import TTSModel
    except ImportError as e:
        sys.exit(f'Pocket TTS is not installed ({e}): run p2v setup pocket')
    print(f'torch {torch.__version__} ' + ('(CPU build)' if torch.version.cuda is None else f'(CUDA {torch.version.cuda} build: not the CPU-only one)'))
    m = TTSModel.load_model()
    if getattr(m, 'has_voice_cloning', True): print('pocket  ok: voice cloning available')
    else: print('pocket  ok, built-in voices only. ' + POCKET_GATE)

# A line with a question in it ("Why is it like that? The robot learns from what it sees.") is read by the voice as one
# flat run: the question gets no rise and no pause before its answer. So the narration is voiced one sentence at a time
# and joined with a short pause. Subtitles and timing.json are unchanged: the pause is inside the sentence's window.
QUESTION_PAUSE = 0.35      # seconds after a question (or "!") inside a line
SENTENCE_PAUSE = 0.2       # after a full stop inside a line
NOT_AN_END = re.compile(r"(?:\b(?:[A-Za-z]|e\.g|i\.e|vs|etc|cf|al|fig|eq|dr|mr|mrs|ms|no|approx)\.)$", re.I)

def spoken_parts(text):
    """[(piece, pause after it)]: the narration split after "?" and "!" (and "?" / "!" in full-width), and after a
    full stop that ends a sentence (a space, then a capital; not "e.g.", "Fig.", "U.S."). The last pause is 0."""
    t = str(text).strip()
    out, start = [], 0
    for m in re.finditer(r'([?!？！]+|\.)["\'”’)\]]*\s+(?=\S)', t):
        piece = t[start:m.end()].strip()
        nxt = t[m.end():m.end() + 1]
        if m.group(1) == '.':
            if not nxt.isupper() or NOT_AN_END.search(t[start:m.start() + 1]): continue
        elif m.group(0).rstrip()[-1] in '"\'”’)]' and nxt.islower(): continue   # a quoted question inside a sentence: 'asked "why?" and left'

        out.append((piece, QUESTION_PAUSE if m.group(1) != '.' else SENTENCE_PAUSE)); start = m.end()
    rest = t[start:].strip()
    if rest: out.append((rest, 0.0))
    elif out: out[-1] = (out[-1][0], 0.0)
    return out or [(t, 0.0)]

def trim(x, thr=10 ** (-45 / 20)):
    idx = np.where(np.abs(x) > thr)[0]
    return x[idx[0]: idx[-1] + 1] if len(idx) else x

def main():
    if sys.argv[1:] == ['--download-models']:
        ensure_models(full_check=True); print('kokoro models ok (SHA-256 verified)'); return
    if sys.argv[1:2] == ['--add-voice']:
        if len(sys.argv) != 4: sys.exit('usage: p2v voice add <file.wav> <name>')
        add_voice(sys.argv[2], sys.argv[3]); return
    if sys.argv[1:] == ['--check-pocket']:
        check_pocket(); return
    global np
    try:
        import numpy as np
    except Exception as e:
        sys.exit(f'numpy cannot be imported ({e.__class__.__name__}): run ./p2v setup, then ./p2v tts <job>')
    ap = argparse.ArgumentParser()
    ap.add_argument('job')
    ap.add_argument('--engine'); ap.add_argument('--voice'); ap.add_argument('--speed', type=float)
    a = ap.parse_args()
    J = os.path.join(JOBS, a.job)
    with open(os.path.join(J, 'script.json'), encoding='utf-8') as f: script = json.load(f)
    if script.get('audio'):
        sys.exit(f'{a.job} is in audio mode: its narration is a recording (script.json "audio"). Run p2v align {a.job} instead; '
                 'tts would replace the recording with a synthesized voice')
    cfg = script.get('tts', {})
    global SR
    slang = (script.get('lang') or 'en').lower()
    engine = a.engine or cfg.get('engine') or ('kokoro' if slang == 'en' else 'supertonic')
    if engine == 'kokoro' and slang != 'en':
        sys.exit(f'kokoro has no "{slang}" voice; use --engine supertonic (or remove tts.engine from script.json)')
    voice = a.voice or cfg.get('voice') or {'kokoro': 'af_heart', 'pocket': 'alba'}.get(engine, 'F1')
    speed = a.speed or cfg.get('speed') or (1.05 if engine == 'supertonic' else 1.0)
    lang = ('en-gb' if voice.startswith('b') else 'en-us') if engine == 'kokoro' else slang
    B = os.path.join(J, 'build'); os.makedirs(B, exist_ok=True)
    for f in ('timing.json', 'narration.wav'):
        if os.path.exists(os.path.join(B, f)): os.remove(os.path.join(B, f))
    k = load_kokoro() if engine == 'kokoro' else load_supertonic() if engine == 'supertonic' else None
    if engine == 'supertonic':
        SR = int(k.sample_rate); style = k.get_voice_style(voice_name=voice)
    if engine == 'pocket':
        k, pstate = load_pocket(voice, slang, J); SR = int(k.sample_rate)

    def synth(text):
        if engine == 'kokoro':
            s, sr = k.create(text, voice=voice, speed=speed, lang=lang)
            assert sr == SR, sr
            return trim(np.asarray(s, dtype=np.float32))
        if engine == 'supertonic':
            w, _ = k.synthesize(text, voice_style=style, lang=lang, speed=speed)
            return trim(np.asarray(w, dtype=np.float32).reshape(-1))
        if engine == 'pocket':
            w = k.generate_audio(pstate, text).detach().cpu().numpy().astype(np.float32)
            w = w.mean(axis=0) if w.ndim > 1 else w   # [channels, samples]
            return trim(time_stretch(w, speed))
        if engine == 'silent':
            return np.zeros(int(SR * max(1.2, len(text.split()) / 2.6 / speed)), dtype=np.float32)
        sys.exit(f'unknown engine {engine}')

    split = cfg.get('split', True) is not False   # script.json "tts": {"split": false} voices each line in one piece

    def speak(text):
        """One line of narration: each sentence voiced on its own (a question gets its rise), joined by short pauses."""
        parts = spoken_parts(text) if split else [(text, 0.0)]
        if len(parts) == 1: return synth(text)
        out = []
        for piece, pause in parts:
            out.append(synth(piece))
            if pause: out.append(np.zeros(int(round(pause * SR)), dtype=np.float32))
        return np.concatenate(out)

    pcm = []; T = 0.0; timeline = []
    def add(x):
        nonlocal T; pcm.append(x); T += len(x) / SR
    def silence(sec): add(np.zeros(int(round(sec * SR)), dtype=np.float32))
    scenes = script['scenes']
    # Silences in seconds: before the first sentence of a scene (first scene, others), between sentences, and after
    # the last sentence (first scene, last scene, others). A portrait job (a short: script.json "format" with h > w)
    # speaks almost at once and keeps the gaps short; a landscape job keeps the pauses it always had.
    fmt = script.get('format') or {}
    portrait = (fmt.get('h') or 1080) > (fmt.get('w') or 1920)
    LEAD0, LEAD, GAP, TAIL0, TAIL_LAST, TAIL = (0.3, 0.3, 0.35, 0.6, 2.5, 0.6) if portrait else (1.4, 0.6, 0.45, 1.6, 3.5, 0.9)
    # A short may set how long its end card stays after the last word: "short": { "end_hold": seconds } (1.5 to 5).
    hold = (script.get('short') or {}).get('end_hold') if portrait else None
    if isinstance(hold, (int, float)) and not isinstance(hold, bool): TAIL_LAST = min(5.0, max(1.5, float(hold)))
    def pauses(x):
        """Where the voice pauses inside a sentence, as shares of its length (the middle of every silence of 80 ms or
        more that is not at an end). A short shows a long sentence as caption chunks, and the TTS gives no word
        timings: the player moves a chunk boundary that follows punctuation to the nearest pause."""
        n = int(SR * 0.01); m = len(x) // n
        if m < 30: return []
        e = np.sqrt((np.asarray(x[:m * n], dtype=np.float64).reshape(m, n) ** 2).mean(axis=1)); quiet = e < max(1e-4, float(e.max()) * 0.03)
        out, i = [], 0
        while i < m:
            if not quiet[i]: i += 1; continue
            j = i
            while j < m and quiet[j]: j += 1
            if i > 5 and j < m - 5 and j - i >= 8: out.append(round((i + j) / 2 * n / len(x), 4))
            i = j
        return out
    for si, sc in enumerate(scenes):
        lead = LEAD0 if si == 0 else LEAD
        tail = TAIL0 if si == 0 else (TAIL_LAST if si == len(scenes) - 1 else TAIL)
        start = T; silence(lead); sents = []
        for kk, (sub, tts) in enumerate(sc['s']):
            x = speak(tts)
            s0 = T - start; add(x)
            sents.append({'start': round(s0, 3), 'dur': round(T - start - s0, 3), 'sub': sub})
            ps = pauses(x) if portrait else []   # landscape timing.json keeps exactly the keys it always had
            if ps: sents[-1]['pauses'] = ps
            if kk < len(sc['s']) - 1: silence(GAP)
            print(f'  {sc["id"]}.{kk}  {len(x) / SR:5.2f}s', flush=True)
        silence(tail)
        timeline.append({'id': sc['id'], 'start': round(start, 3), 'dur': round(T - start, 3), 'sents': sents})
    audio = np.clip(np.concatenate(pcm), -1, 1)
    with wave.open(os.path.join(B, 'narration.wav'), 'wb') as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((audio * 32767).astype('<i2').tobytes())
    with open(os.path.join(B, 'timing.json'), 'w', encoding='utf-8') as f: json.dump(timeline, f, ensure_ascii=False, indent=1)
    print(f'total {T:.1f}s  engine={engine}' + (f' voice={voice}' if engine != 'silent' else '') + f' lang={slang}  -> {B}/timing.json')

if __name__ == '__main__':
    main()
