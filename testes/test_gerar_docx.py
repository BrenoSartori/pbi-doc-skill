"""Testes de segurança do documento Word."""

import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.dom import minidom

from test_extrair import LINHAS, PESSOAIS, SEGREDOS, pbit
import gerar_docx

MARCACAO = '</w:t></w:r><w:fldSimple w:instr="INCLUDETEXT x"/> <script>alert(1)</script> \x01'


def analise(texto="Resumo."):
    return {"visao_geral": {"proposito": texto, "publico": "Equipe.", "perguntas": ["Quanto?"]},
            "glossario": [{"medida": "Total", "significado": texto, "como_interpretar": "Maior."}],
            "harmonia": {"parecer": "Harmônica", "justificativa": texto, "sugestoes": []},
            "pontos_de_atencao": ["senha = SenhaFalsa123"],
            "melhorias": [{"titulo": "T", "pratica": "P", "motivo": "M", "prioridade": "Alta"}]}


def documento(conteudo):
    with tempfile.TemporaryDirectory() as pasta:
        caminho = Path(pasta) / "d.docx"
        gerar_docx.gravar(caminho, gerar_docx.gerar(pbit(), conteudo, "teste"))
        dados = caminho.read_bytes()
    return zipfile.ZipFile(io.BytesIO(dados))


class ModoIsolado(unittest.TestCase):
    def test_scripts_rodam_com_python_isolado(self):
        scripts = Path(__file__).resolve().parents[1] / "skills" / "pbi-doc-skill" / "scripts"
        with tempfile.TemporaryDirectory() as pasta:
            (Path(pasta) / "m.pbit").write_bytes(pbit())
            (Path(pasta) / "a.json").write_text(json.dumps(analise()), encoding="utf-8")
            for comando in (["extrair.py", "m.pbit", "--saida", "e.json"],
                            ["gerar_docx.py", "m.pbit", "a.json", "d.docx"]):
                r = subprocess.run([sys.executable, "-I", "-B", str(scripts / comando[0]), *comando[1:]],
                                   cwd=pasta, capture_output=True, timeout=60)
                self.assertEqual(r.returncode, 0, comando[0])


class Word(unittest.TestCase):
    def test_xml_valido_e_sem_conteudo_ativo(self):
        z = documento(analise(MARCACAO))
        for nome in z.namelist():
            minidom.parseString(z.read(nome))  # falha se o XML estiver quebrado
            self.assertNotIn("External", z.read(nome).decode())
            self.assertNotIn("vba", nome.lower())
        xml = z.read("word/document.xml").decode()
        for proibido in ("<w:fldSimple", "<w:instrText", "<w:hyperlink", "<w:object", "<w:drawing", "<script"):
            self.assertNotIn(proibido, xml)

    def test_sem_segredos_no_documento(self):
        xml = documento(analise()).read("word/document.xml").decode()
        for valor in SEGREDOS + PESSOAIS + LINHAS:
            self.assertNotIn(valor, xml)

    def test_analise_fora_do_formato(self):
        ruins = [{}, analise() | {"extra": 1},
                 analise() | {"glossario": [{"medida": "Inventada", "significado": "x",
                                              "como_interpretar": "y"}]},
                 analise("x" * 5000)]
        for conteudo in ruins:
            with self.assertRaises(gerar_docx.AnaliseInvalida):
                gerar_docx.gerar(pbit(), conteudo, "teste")


class Conteudo(unittest.TestCase):
    def test_descricoes_cardinalidade_parametros_e_ficha(self):
        esquema = {"model": {
            "tables": [
                {"name": "fA", "description": "Descricao da tabela",
                 "columns": [{"name": "Id", "dataType": "int64", "description": "Descricao da coluna"}],
                 "measures": [{"name": "M", "expression": "1", "description": "Descricao da medida",
                               "formatString": "0.0%", "displayFolder": "Pasta de medidas"}]},
                {"name": "dB", "columns": [{"name": "Id", "dataType": "int64"}]}],
            "relationships": [{"fromTable": "fA", "fromColumn": "Id", "toTable": "dB", "toColumn": "Id"}],
            "expressions": [{"name": "pServidor", "expression":
                             '"srv-secreto" meta [IsParameterQuery=true, Type="Text"]'}]}}
        dados = gerar_docx.extrair.extrair(pbit(esquema))
        self.assertEqual(dados["modelo"]["relacionamentos"][0]["cardinalidade"], "N:1")
        analise = {"visao_geral": {"proposito": "p", "publico": "q", "perguntas": []}, "glossario": [],
                   "pontos_de_atencao": [], "melhorias": [],
                   "harmonia": {"parecer": "Harmônica", "justificativa": "j", "sugestoes": []}}
        xml = gerar_docx.montar(dados, analise, "teste")
        for esperado in ("Ficha do relatório", "Descricao da tabela", "Descricao da coluna",
                         "Descricao da medida", "0.0%", "Pasta de medidas", "Cardinalidade",
                         "pServidor", "Parâmetro"):
            self.assertIn(esperado, xml)
        self.assertNotIn("srv-secreto", xml)


if __name__ == "__main__":
    unittest.main()
