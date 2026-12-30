import tempfile
from pathlib import Path
import core

assert core.split("C'est ma femme, c'est plus qu'un ami.") == ["C'est ma femme", "c'est plus", "qu'un ami"]
d = Path(tempfile.mkdtemp())
clip = d / "a.mp4"
core.run("ffmpeg", "-f", "lavfi", "-i", "testsrc=s=640x360:d=3", "-f", "lavfi", "-i", "sine=d=3",
         "-shortest", "-pix_fmt", "yuv420p", str(clip))
dur = core.probe(clip)
assert core.audible(clip)
# transcription simulée : Whisper n'est pas testé ici
words = [{"w": w, "s": .5+i*.4, "e": .8+i*.4, "p": .9} for i, w in enumerate(["C'est", "ma", "femme."])]
clips = {str(clip): (words, dur)}
hits, missing = core.find("c'est ma femme", clips)
assert len(hits) == 1 and not missing
assert core.find("ma voiture", clips)[1] == ["voiture"]
final = core.render(hits * 2, d / "out")
core.run("ffmpeg", "-y", "-ss", "0.3", "-i", str(final), "-frames:v", "1", "frame.png")
print("OK", core.probe(final), core.run("ffprobe", "-v", "error", "-show_entries",
      "stream=codec_name,width,height", "-of", "csv=p=0", str(final)).stdout)
