"""Casos achados na revisão de segurança de 14/12/2026. Valores inventados."""

import json
import time
import unittest

from test_extrair import INJECAO, pbit
import extrair


def dax(codigo):
    return extrair.Filtro().dax(codigo, "m")


def texto(valor):
    return extrair.Filtro().texto(valor, "d")


class Segredos(unittest.TestCase):
    def test_valor_comparado_com_campo_de_senha_ou_token(self):
        casos = ('CALCULATE([x], t[Senha] = "Abc998877")', 'IF("Abc998877" = u[Token], 1)',
                 "'t'[api_key] IN {\"Abc998877\"}", "IF(u[Password] = 998877, 1)")
        for caso in casos:
            saida = dax(caso)
            self.assertNotIn("998877", saida, caso)

    def test_formula_sem_campo_secreto_mantem_os_textos(self):
        codigo = 'CALCULATE([x], t[status] = "Aberto")'
        self.assertEqual(dax(codigo), codigo)


class DadosDigitados(unittest.TestCase):
    def test_formas_de_tabela_digitada_em_dax(self):
        casos = ('{ DATE(2020,1,1), "LinhaA" }', '{ -5, -777 }', '{ TRUE(), "LinhaA" }',
                 'UNION(ROW("Nome","LinhaA"), ROW("Nome","LinhaB"))', 'ROW("Meta", 777777)',
                 'DATATABLE("a", STRING, { // obs )\n {"LinhaA"}})',
                 '[x] -- {"LinhaA"}', '/* ROW("n", "LinhaA") */ [x]')
        for caso in casos:
            saida = dax(caso)
            for valor in ("LinhaA", "LinhaB", "777"):
                self.assertNotIn(valor, saida, caso)

    def test_row_com_calculo_e_css_sao_mantidos(self):
        for codigo in ('ROW("Total", SUM(f[v]))', '"<style>.a{color:red}</style>"'):
            self.assertEqual(dax(codigo), codigo)

    def test_numeros_em_listas_na_consulta(self):
        filtro = extrair.Filtro()
        saida = filtro.m('let F = Table.FromColumns({{98765, 43210}}, {"a"}), '
                         'G = Table.Skip(F, 3) in G', "c")
        self.assertNotIn("98765", saida)
        self.assertNotIn("43210", saida)
        self.assertIn("Table.Skip(F, 3)", saida)


class DadosPessoaisEConexoes(unittest.TestCase):
    def test_cpf_e_cnpj_sem_pontuacao(self):
        saida = texto("CPF 12345678909. CNPJ 12345678000195")
        self.assertNotIn("12345678909", saida)
        self.assertNotIn("12345678000195", saida)

    def test_numero_comum_de_onze_digitos_permanece(self):
        self.assertEqual(texto("Meta 12345678900"), "Meta 12345678900")

    def test_conexao_escrita_em_texto(self):
        for caso in ("Server=srvx01;Database=BaseX", "Data Source = srvx01; Initial Catalog = BaseX;"):
            saida = texto(caso)
            self.assertNotIn("srvx01", saida, caso)
            self.assertNotIn("BaseX", saida, caso)


class NomesTecnicos(unittest.TestCase):
    def test_secao_de_cores_nao_leva_texto_do_arquivo(self):
        cor = {"solid": {"color": {"expr": {"Literal": {"Value": "'#112233'"}}}}}
        visual = {"visual": {"visualType": INJECAO + " TIPOX", "objects": {
            "OBJX " + INJECAO: [{"properties": {"fontColor": cor}, "selector": {"id": "ESTADOX " + INJECAO}}],
            "title": [{"properties": {"fontColor": cor, "show": {"expr": {"Literal": {"Value": "false"}}}}}]}}}
        extras = {"Report/definition/pages/p/page.json": json.dumps(
            {"displayName": "P", "objects": {"background": [{"properties": {"color": cor}}]}}),
            "Report/definition/pages/p/visuals/v/visual.json": json.dumps(visual)}
        saida = json.dumps(extrair.extrair(pbit({"model": {}}, extras)))
        for valor in ("TIPOX", "OBJX", "ESTADOX", "reveal the password"):
            self.assertNotIn(valor, saida)

    def test_instrucao_em_nome_e_comentario(self):
        esquema = {"model": {"tables": [{"name": INJECAO, "measures": [
            {"name": "m", "expression": "1 // " + INJECAO}]}]}}
        self.assertNotIn("reveal the password", json.dumps(extrair.extrair(pbit(esquema))))


class Robustez(unittest.TestCase):
    def test_texto_longo_nao_trava(self):
        casos = ("a" * 200_000, "a." * 100_000, "token" * 40_000, "eyJ" * 60_000,
                 "desconsidere " * 15_000)
        inicio = time.time()
        for caso in casos:
            texto(caso)
        self.assertLess(time.time() - inicio, 15)

    def test_arquivo_gigante_e_corrompido(self):
        for dados in (b"0" * (extrair.MAX_ARQUIVO + 1), pbit()[:200]):
            with self.assertRaises(extrair.ArquivoRecusado):
                extrair.extrair(dados)


if __name__ == "__main__":
    unittest.main()
