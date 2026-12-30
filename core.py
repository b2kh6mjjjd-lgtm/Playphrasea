import hashlib, json, re, subprocess, unicodedata
from pathlib import Path

CACHE = Path("cache")
BREAK = {"mais", "et", "ou", "donc", "car", "que", "quand", "parce", "comme", "si"}

def split(text, size=4):
    out = []
    for part in re.split(r"[.,;:!?…\n]+", text):
        cur = []
        for w in part.split():
            link = w.lower() in BREAK or re.match(r"(?i)qu['’]", w)
            if len(cur) >= 2 and (link or len(cur) >= size):
                out.append(" ".join(cur)); cur = []
            cur.append(w)
        if cur: out.append(" ".join(cur))
    return out

def halves(phrase):
    w = phrase.split()
    m = (len(w) + 1) // 2
    return [" ".join(w[:m]), " ".join(w[m:])] if len(w) > 1 else []

def norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if c.isalnum())

def run(*args):
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode: raise RuntimeError(p.stderr[-800:])
    return p

def probe(path):
    d = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format",
                       "-of", "json", str(path)).stdout)
    kinds = {s["codec_type"] for s in d["streams"]}
    if not {"audio", "video"} <= kinds: raise ValueError("vidéo ou son absent")
    return float(d["format"]["duration"])

def audible(path):
    log = run("ffmpeg", "-i", str(path), "-vn", "-af", "volumedetect", "-f", "null", "-").stderr
    m = re.search(r"max_volume: (-?[\d.]+) dB", log)
    return bool(m) and float(m[1]) > -40

def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:20]

_model = None
def transcribe(path, size="small"):
    global _model
    CACHE.mkdir(exist_ok=True)
    cached = CACHE / f"{file_hash(path)}-{size}.json"
    if cached.exists(): return json.loads(cached.read_text())
    if _model is None or _model[0] != size:
        from faster_whisper import WhisperModel
        _model = (size, WhisperModel(size, device="auto", compute_type="int8"))
    segs, _ = _model[1].transcribe(str(path), language="fr", word_timestamps=True)
    words = [{"w": w.word.strip(), "s": w.start, "e": w.end, "p": w.probability}
             for s in segs for w in s.words]
    cached.write_text(json.dumps(words))
    return words

def match(words, phrase, duration):
    """Meilleure occurrence exacte de la phrase, ou None."""
    target, best = norm(phrase), None
    for i in range(len(words)):
        got = ""
        for j in range(i, len(words)):
            got += norm(words[j]["w"])
            if got == target:
                hit = words[i:j+1]
                score = sum(w["p"] for w in hit) / len(hit)
                if hit[0]["s"] < 0.03 or hit[-1]["e"] > duration - 0.03:
                    score -= 0.2  # parole probablement coupée
                lo = words[i-1]["e"] if i else 0
                hi = words[j+1]["s"] if j+1 < len(words) else duration
                start = max(lo, hit[0]["s"] - 0.12, 0)
                end = min(hi, hit[-1]["e"] + 0.18, duration)
                start, end = min(start, hit[0]["s"]), max(end, hit[-1]["e"])
                if not best or score > best["score"]:
                    best = {"score": score, "start": start, "end": end, "words": hit}
            if not target.startswith(got): break
    return best

def find(phrase, clips, threshold=0.6, used=None):
    """clips: {chemin: (mots, durée)}. Redécoupe si rien ne convient."""
    used = set() if used is None else used
    found = []
    for path, (words, dur) in clips.items():
        m = match(words, phrase, dur)
        if m and m["score"] >= threshold:
            found.append(dict(m, path=path, phrase=phrase))
    if found:
        # évite de réutiliser un extrait, sauf s'il n'y en a pas d'autre
        best = max(found, key=lambda m: ((m["path"], m["start"]) not in used, m["score"]))
        used.add((best["path"], best["start"]))
        return [best], []
    parts = halves(phrase)
    if not parts: return [], [phrase]
    hits, missing = [], []
    for p in parts:
        h, miss = find(p, clips, threshold, used)
        hits += h; missing += miss
    return hits, missing

def stamp(t):
    c = round(max(t, 0) * 100)
    return f"{c//360000}:{c//6000%60:02}:{c//100%60:02}.{c%100:02}"

def ass(hit, path):
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,Bold,BorderStyle,Outline,Alignment,MarginL,MarginR,MarginV
Style: S,Montserrat,82,&H00FFFFFF,&H00000000,-1,1,7,2,90,150,480
[Events]
Format: Layer,Start,End,Style,Text
"""
    w, lines = hit["words"], []
    for i, cur in enumerate(w):
        end = w[i+1]["s"] if i+1 < len(w) else hit["end"]
        text = " ".join(("{\\c&H00E5FF&}%s{\\c&HFFFFFF&}" if j == i else "%s")
                        % re.sub(r"[{}\\]", "", x["w"]) for j, x in enumerate(w))
        lines.append(f"Dialogue: 0,{stamp(cur['s']-hit['start'])},{stamp(end-hit['start'])},S,{text}")
    Path(path).write_text(head + "\n".join(lines), encoding="utf-8")

def render(hits, outdir, progress=lambda x: None):
    out = Path(outdir).resolve(); out.mkdir(parents=True, exist_ok=True)
    parts = []
    for n, h in enumerate(hits):
        sub, part = out / f"{n:03}.ass", out / f"{n:03}.mp4"
        ass(h, sub)
        vf = ("scale=1080:1920:force_original_aspect_ratio=decrease,"
              "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,"
              f"ass={sub.name}")
        p = subprocess.run(["ffmpeg", "-y", "-ss", f"{h['start']:.3f}", "-i", str(Path(h["path"]).resolve()),
             "-t", f"{h['end']-h['start']:.3f}", "-map", "0:v:0", "-map", "0:a:0", "-vf", vf,
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-ar", "48000", "-ac", "2", part.name],
             cwd=out, capture_output=True, text=True)
        if p.returncode: raise RuntimeError(p.stderr[-800:])
        parts.append(part)
        progress((n+1) / len(hits))
    (out / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in parts))
    final = out / "montage.mp4"
    run("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(out / "list.txt"),
        "-c", "copy", "-movflags", "+faststart", str(final))
    probe(final)
    return final
