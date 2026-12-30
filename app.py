import tempfile
from pathlib import Path
from urllib.parse import quote
import streamlit as st
import core

st.set_page_config(page_title="PlayPhrase TikTok Generator", page_icon="🎬")
st.title("PlayPhrase TikTok Generator")
text = st.text_area("Votre texte", placeholder="C'est ma femme, c'est plus qu'un ami.")
edited = st.text_area("Découpage (une expression par ligne, modifiable)", "\n".join(core.split(text)))
phrases = [p.strip() for p in edited.splitlines() if p.strip()]
for p in phrases:
    st.link_button(f"Chercher « {p} » sur PlayPhrase",
                   f"https://www.playphrase.me/#/search?q={quote(p)}&language=fr")
files = st.file_uploader("Extraits téléchargés (plusieurs par expression)",
                         type=["mp4", "mov", "webm", "mkv"], accept_multiple_files=True)
size = st.selectbox("Précision Whisper", ["base", "small"])
threshold = st.slider("Netteté minimale", 0.3, 0.9, 0.6)

if st.button("GÉNÉRER", type="primary", disabled=not (phrases and files)):
    st.session_state.pop("video", None)
    work = Path(tempfile.mkdtemp())
    bar, clips, seen = st.progress(0.0, "Analyse des extraits"), {}, set()
    for i, f in enumerate(files):
        path = work / f"src{i}{Path(f.name).suffix}"
        path.write_bytes(f.getvalue())
        try:
            h = core.file_hash(path)
            if h not in seen:
                seen.add(h)
                dur = core.probe(path)
                if not core.audible(path): raise ValueError("son inaudible")
                clips[str(path)] = (core.transcribe(path, size), dur)
        except Exception as e:
            st.warning(f"{f.name} ignoré : {e}")
        bar.progress((i+1) / len(files), "Analyse des extraits")
    hits, missing, used = [], [], set()
    for p in phrases:
        h, m = core.find(p, clips, threshold, used)
        hits += h; missing += m
    if missing:
        st.error("Passages introuvables : " + " | ".join(missing))
        for m in missing:
            st.link_button(f"Chercher « {m} »", f"https://www.playphrase.me/#/search?q={quote(m)}&language=fr")
    for h in hits:
        st.write(f"**{h['phrase']}** (netteté {h['score']:.0%})")
        st.video(h["path"], start_time=h["start"], end_time=h["end"])
    if hits and not missing:
        try:
            final = core.render(hits, work / "out", lambda x: bar.progress(x, "Montage"))
            st.session_state.video = final.read_bytes()
        except Exception as e:
            st.error(f"Échec du montage : {e}")

if "video" in st.session_state:
    st.subheader("Dernier montage")
    st.video(st.session_state.video)
    st.download_button("Exporter le MP4", st.session_state.video, "montage.mp4", "video/mp4")
