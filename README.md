# PlayPhrase TikTok Generator

Prérequis : Python 3.10+, FFmpeg (avec libass) dans le PATH, police Montserrat conseillée.

    python -m venv .venv
    source .venv/bin/activate      # Windows : .venv\Scripts\activate
    pip install -r requirements.txt
    python test_core.py
    streamlit run app.py

1. Collez le texte, corrigez le découpage.
2. Ouvrez les liens, écoutez, téléchargez à la main 2 ou 3 extraits par expression.
3. Importez-les, cliquez sur GÉNÉRER. Au premier lancement, le modèle Whisper est téléchargé.

Limites :
- PlayPhrase n'a pas d'API : aucune recherche ni récupération automatique.
  https://www.playphrase.me/fair-use-policy.html
- Extraits protégés : usage personnel, éducatif, non commercial. TikTok peut bloquer la vidéo.
- Si l'extrait téléchargé contient déjà du texte incrusté, il restera visible.
- La netteté est estimée par la confiance de Whisper : vérifiez à l'oreille.
- Le découpage suit des règles simples, sans compréhension du sens.

## Sur téléphone
Mettre ces fichiers dans un dépôt GitHub, puis déployer app.py sur https://share.streamlit.io
