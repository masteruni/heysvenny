"""Split each generated voice block into per-line clips.

Uses faster-whisper word timestamps + fuzzy alignment to the script lines,
then snaps every cut to the middle of the nearest silence.
Output: clips/<id>.wav and clips/index.json
"""
import json, re, subprocess, sys, wave, difflib, os
import numpy as np
from faster_whisper import WhisperModel

ROOT = os.path.dirname(os.path.abspath(__file__))
lines = json.load(open(f"{ROOT}/lines.json"))
blocks = json.load(open(f"{ROOT}/blocks.json"))
os.makedirs(f"{ROOT}/clips", exist_ok=True)
SR = 44100


def norm(t):
    t = re.sub(r"\[[^\]]*\]", " ", t).lower()
    t = t.replace("1872", "eighteen seventy two")
    return re.findall(r"[a-zñáéíóú0-9]+", t)


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def silences(a, min_len=0.25, thr_db=-40):
    hop = int(SR * 0.01)
    n = len(a) // hop
    rms = np.sqrt(np.mean(a[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    quiet = db < thr_db
    out, s = [], None
    for i, q in enumerate(list(quiet) + [False]):
        if q and s is None:
            s = i
        elif not q and s is not None:
            if (i - s) * 0.01 >= min_len:
                out.append((s * 0.01, i * 0.01))
            s = None
    return out


model = WhisperModel("small", device="cpu", compute_type="int8")
index = json.load(open(f"{ROOT}/clips/index.json")) if os.path.exists(f"{ROOT}/clips/index.json") else {}

for spk, chunks in blocks.items():
    for ci, ids in enumerate(chunks):
        path = f"{ROOT}/audio/{spk}_{ci}.mp3"
        if not os.path.exists(path) or (len(sys.argv) > 1 and f"{spk}_{ci}" not in sys.argv[1:]):
            continue
        a = load(path)
        sil = silences(a)
        segs, _ = model.transcribe(a[:: 1].astype(np.float32) if SR == 16000 else
                                   np.interp(np.arange(0, len(a), SR / 16000), np.arange(len(a)), a).astype(np.float32),
                                   language="tl", word_timestamps=True, vad_filter=False)
        words = [(w.word, w.start, w.end) for s in segs for w in s.words]
        hyp = []
        for w, s, e in words:
            for tok in norm(w):
                hyp.append((tok, s, e))
        ref, owner = [], []
        for k, i in enumerate(ids):
            for tok in norm(lines[i]["text"]):
                ref.append(tok); owner.append(k)
        sm = difflib.SequenceMatcher(None, ref, [h[0] for h in hyp], autojunk=False)
        first = [None] * len(ids); last = [None] * len(ids)
        matched = [False] * len(ids)
        for blk in sm.get_matching_blocks():
            for d in range(blk.size):
                k = owner[blk.a + d]; s, e = hyp[blk.b + d][1], hyp[blk.b + d][2]
                matched[k] = True
                if first[k] is None or s < first[k]: first[k] = s
                if last[k] is None or e > last[k]: last[k] = e
        # fill unmatched lines by interpolation
        for k in range(len(ids)):
            if first[k] is None:
                prev = max([last[j] for j in range(k) if last[j] is not None] or [0])
                nxt = min([first[j] for j in range(k + 1, len(ids)) if first[j] is not None] or [len(a) / SR])
                first[k], last[k] = prev, nxt
                print("  WARN unmatched line", ids[k], lines[ids[k]]["text"][:50])
        # cut points between lines: middle of the longest silence between last[k] and first[k+1]
        cuts = [0.0]
        for k in range(len(ids) - 1):
            lo = (last[k] if matched[k] else first[k]) - 0.3
            hi = (first[k + 1] if matched[k + 1] else last[k + 1]) + 0.3
            cand = [(e - s, (s + e) / 2) for s, e in sil if (s + e) / 2 >= lo and (s + e) / 2 <= hi and (s + e) / 2 > cuts[-1]]
            cuts.append(max(cand)[1] if cand else (last[k] + first[k + 1]) / 2)
        cuts.append(len(a) / SR)
        for k, i in enumerate(ids):
            seg = a[int(cuts[k] * SR): int(cuts[k + 1] * SR)]
            # trim silence at both ends, keep 60ms padding
            env = np.abs(seg) > 10 ** (-40 / 20)
            nz = np.nonzero(np.convolve(env, np.ones(441), "same") > 20)[0]
            if len(nz):
                seg = seg[max(0, nz[0] - 2600): nz[-1] + 2600]
            with wave.open(f"{ROOT}/clips/{i}.wav", "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
                w.writeframes((np.clip(seg, -1, 1) * 32767).astype(np.int16).tobytes())
            heard = " ".join(h[0] for h in hyp if cuts[k] <= h[1] < cuts[k + 1])
            index[str(i)] = dict(dur=round(len(seg) / SR, 3), heard=heard)
            print(f"{spk}_{ci} line {i:2d} {len(seg)/SR:5.2f}s | {lines[i]['text'][:45]!r:50} | heard: {heard[:60]}")
json.dump(index, open(f"{ROOT}/clips/index.json", "w"), indent=1, ensure_ascii=False)
