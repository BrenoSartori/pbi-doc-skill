"""Cria o .zip de instalação da skill, só com os arquivos necessários."""

import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ARQUIVOS = ("SKILL.md", "SEGURANCA.md", "scripts/extrair.py", "scripts/cores.py", "scripts/gerar_docx.py")

destino = RAIZ / "dist" / "pbi-doc-skill.zip"
destino.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
    for nome in ARQUIVOS:
        z.write(RAIZ / "skills" / "pbi-doc-skill" / nome, f"pbi-doc-skill/{nome}")
print(destino)
