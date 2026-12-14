"""Coleta e analisa as cores do relatório. Só códigos de cor saem daqui.

Exceção registrada em SEGURANCA.md: dentro de DAX e de dados digitados, apenas o
código da cor é extraído, nunca a linha ou o texto ao redor.
"""

import re
from itertools import combinations

TITULOS, COMPONENTES, GRAFICOS = "titulos", "componentes", "graficos"
RE_HEX = re.compile(r"#[0-9A-Fa-f]{6}")
# Em DAX, o hexadecimal só vale se for o texto inteiro ou o valor de um atributo
# de cor, para não capturar pedaços de outros textos.
RE_HEX_DAX = re.compile(
    r"(?:\"(#[0-9A-Fa-f]{6})\"|(?:fill|stroke|stop-color|color)\s*[=:]\s*['\"]?(?:#|%23)([0-9A-Fa-f]{6})\b)")
RE_RGB = re.compile(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(?:,\s*[\d.]+\s*)?\)")
RE_NOMEADA = re.compile(r"(?:fill|stroke)\s*=\s*'(white|black)'")
NOMEADAS = {"white": "#FFFFFF", "black": "#000000"}
TIPOS_GRAFICO = re.compile(r"chart|map|treemap|funnel|gauge|scatter|donut|pie|waterfall|ribbon", re.I)


def _dic(v):
    return v if isinstance(v, dict) else {}


def _lista(v):
    return [i for i in v if isinstance(i, dict)] if isinstance(v, list) else []


class Coletor:
    def __init__(self, tema, identificador):
        # Todo nome vindo do arquivo passa por este filtro antes de sair.
        self.id = identificador
        tema = _dic(tema)
        validas = lambda c: isinstance(c, str) and RE_HEX.fullmatch(c)
        self.paleta = [c.upper() for c in tema.get("dataColors", []) if validas(c)][:10]
        self.fundo_tema = tema["background"].upper() if validas(tema.get("background")) else "#FFFFFF"
        self.texto_tema = tema["foreground"].upper() if validas(tema.get("foreground")) else "#000000"
        self.usos = {TITULOS: {}, COMPONENTES: {}, GRAFICOS: {}}
        self.desativadas = {}
        self.pares = []          # (cor do texto, cor do fundo, onde)
        self.fundo_pagina = {}

    def registrar(self, secao, cor, onde, aproximada=False):
        item = self.usos[secao].setdefault(cor.upper(), {"onde": [], "aproximada": aproximada})
        if onde not in item["onde"]:
            item["onde"].append(onde)

    # ------------------------------------------------------------ leitura

    def _cor(self, valor):
        """Devolve (hex, aproximada) a partir de uma propriedade de cor."""
        expr = _dic(_dic(_dic(valor).get("solid")).get("color")).get("expr")
        expr = _dic(expr)
        literal = _dic(expr.get("Literal")).get("Value")
        if isinstance(literal, str):
            literal = literal.strip("'")
            return (literal.upper(), False) if RE_HEX.fullmatch(literal) else None
        ref = _dic(expr.get("ThemeDataColor"))
        indice = ref.get("ColorId")
        if not isinstance(indice, int):
            return None
        if indice == 0:
            base = self.fundo_tema
        elif indice == 1:
            base = self.texto_tema
        elif 2 <= indice < 2 + len(self.paleta):
            base = self.paleta[indice - 2]
        else:
            return None
        pct = ref.get("Percent") if isinstance(ref.get("Percent"), (int, float)) else 0
        pct = max(-1.0, min(1.0, float(pct)))
        alvo = 255 if pct > 0 else 0
        rgb = [round(c + (alvo - c) * abs(pct)) for c in _rgb(base)]
        return "#%02X%02X%02X" % tuple(rgb), True

    def _blocos(self, objetos):
        """(objeto, estado, propriedades, ativo) de cada bloco de formatação."""
        for objeto, entradas in _dic(objetos).items():
            for entrada in _lista(entradas):
                props = _dic(entrada.get("properties"))
                exibir = _dic(_dic(_dic(props.get("show")).get("expr")).get("Literal")).get("Value")
                estado = _dic(entrada.get("selector")).get("id", "default")
                yield str(objeto), str(estado), props, exibir != "false"

    def pagina(self, objetos, nome):
        for objeto, _, props, ativo in self._blocos(objetos):
            for valor in props.values():
                cor = self._cor(valor)
                if cor and ativo:
                    self.registrar(COMPONENTES, cor[0], f"fundo da página {nome}", cor[1])
                    if objeto == "background":
                        self.fundo_pagina[nome] = cor[0]

    def visual(self, config, pagina):
        tipo = self.id(config.get("visualType", "visual"))
        onde = f"{tipo} na página {pagina}"
        grafico = bool(TIPOS_GRAFICO.search(tipo))
        fundos, textos, fundo_caixa = {}, [], None
        containers = config.get("visualContainerObjects") or config.get("vcObjects")
        for origem, objetos in (("caixa", containers), ("visual", config.get("objects"))):
            for objeto, estado, props, ativo in self._blocos(objetos):
                eh_titulo = origem == "caixa" and objeto in ("title", "subTitle")
                secao = TITULOS if eh_titulo else (GRAFICOS if grafico and origem == "visual" else COMPONENTES)
                for chave, valor in props.items():
                    cor = self._cor(valor)
                    if not cor:
                        continue
                    descricao = f"{self.id(objeto)} ({onde})"
                    if not ativo:
                        self.desativadas.setdefault(cor[0], descricao)
                        continue
                    self.registrar(secao, cor[0], descricao, cor[1])
                    if estado.startswith(("interaction", "selection")):
                        continue
                    if chave == "fontColor":
                        textos.append((cor[0], estado, objeto, eh_titulo))
                    elif chave == "fillColor" and objeto.startswith("fill"):
                        fundos[estado] = cor[0]
                    elif origem == "caixa" and objeto == "background":
                        fundo_caixa = cor[0]
        for geral in _lista(_dic(config.get("objects")).get("general")):
            for paragrafo in _lista(_dic(geral.get("properties")).get("paragraphs")):
                for trecho in _lista(paragrafo.get("textRuns")):
                    cor = _dic(trecho.get("textStyle")).get("color")
                    if isinstance(cor, str) and RE_HEX.fullmatch(cor):
                        self.registrar(TITULOS, cor, f"caixa de texto na página {pagina}")
                        textos.append((cor.upper(), "default", "texto", True))
        base = fundo_caixa or self.fundo_pagina.get(pagina)
        for cor, estado, objeto, eh_titulo in textos:
            fundo = base if eh_titulo else (fundos.get(estado) or base)
            if fundo:
                par = (cor, fundo, f"{self.id(objeto)} ({onde}, estado {self.id(estado)})")
                if par not in self.pares:
                    self.pares.append(par)

    def dax(self, codigo, onde):
        achadas = [(a[1] or "#" + a[2]) for a in RE_HEX_DAX.finditer(codigo)]
        for a in RE_RGB.finditer(codigo):
            valores = [int(v) for v in a.groups()]
            if max(valores) <= 255:
                achadas.append("#%02X%02X%02X" % tuple(valores))
        achadas += [NOMEADAS[a[1]] for a in RE_NOMEADA.finditer(codigo)]
        for cor in achadas[:200]:
            self.registrar(GRAFICOS, cor, f"desenho ou regra em DAX ({onde})")

    # ------------------------------------------------------------ análise

    def resultado(self):
        secoes = {s: [{"hex": h, "onde": i["onde"][:4], "aproximada": i["aproximada"]}
                      for h, i in sorted(v.items())] for s, v in self.usos.items()}
        em_uso = sorted({h for v in self.usos.values() for h in v})[:60]
        contrastes = []
        for texto, fundo, onde in self.pares[:60]:
            razao = contraste(texto, fundo)
            leitura = "Bom" if razao >= 4.5 else "Só para texto grande" if razao >= 3 else "Baixo"
            contrastes.append({"texto": texto, "fundo": fundo, "razao": int(razao * 10) / 10,
                               "leitura": leitura, "onde": onde})
        parecidas, daltonismo = [], []
        for a, b in combinations(em_uso, 2):
            normal = distancia(a, b)
            if normal < 8:
                parecidas.append([a, b])
            elif normal > 30 and distancia(simular(a), simular(b)) < 12:
                daltonismo.append([a, b])
        return {"secoes": secoes,
                "desativadas": [{"hex": h, "onde": o} for h, o in sorted(self.desativadas.items())
                                if h not in em_uso],
                "paleta_do_tema": self.paleta, "contrastes": contrastes,
                "quase_iguais": parecidas[:20], "confusas_para_daltonismo": daltonismo[:20]}


# ---------------------------------------------------------------- cálculo de cor

def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def _linear(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def contraste(a, b):
    """Razão de contraste das diretrizes de acessibilidade (WCAG)."""
    def luz(h):
        r, g, b_ = (_linear(c) for c in _rgb(h))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b_
    claro, escuro = sorted((luz(a), luz(b)), reverse=True)
    return (claro + 0.05) / (escuro + 0.05)


def _lab(h):
    r, g, b = (_linear(c) for c in _rgb(h))
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def distancia(a, b):
    return sum((p - q) ** 2 for p, q in zip(_lab(a), _lab(b))) ** 0.5


def simular(h):
    """Aproximação de deuteranopia (dificuldade com verde e vermelho)."""
    r, g, b = (_linear(c) for c in _rgb(h))
    matriz = ((0.367, 0.861, -0.228), (0.280, 0.673, 0.047), (-0.012, 0.043, 0.969))
    saida = []
    for linha in matriz:
        v = max(0.0, min(1.0, linha[0] * r + linha[1] * g + linha[2] * b))
        v = 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055
        saida.append(round(v * 255))
    return "#%02X%02X%02X" % tuple(saida)
