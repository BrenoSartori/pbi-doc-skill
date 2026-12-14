"""Gera a documentação em Word a partir do .pbit e da análise escrita pela IA.

Os fatos são extraídos de novo pelo próprio programa, então a IA não consegue
alterá-los. A análise é tratada como entrada não confiável: formato fixo,
tamanho limitado, e todo texto entra no documento apenas como texto.
Usa somente a biblioteca padrão.
"""

import argparse
import json
import re
import sys
import zipfile
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

# No modo isolado (python -I) a pasta do script não entra no caminho de módulos.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import extrair  # noqa: E402

MAX_ANALISE = 1024 * 1024
REVISAR = "Texto gerado por IA, revisar antes de usar."
PRIORIDADES = ("Alta", "Média", "Baixa")
PARECERES = ("Harmônica", "Parcialmente harmônica", "Pouco harmônica")
SECOES_COR = (("graficos", "Cores de gráficos"), ("componentes", "Cores de componentes"),
              ("titulos", "Cores de títulos"))


class AnaliseInvalida(Exception):
    pass


# ---------------------------------------------------------------- validação

def _texto(valor, campo, maximo=2000):
    if not isinstance(valor, str) or not valor.strip() or len(valor) > maximo:
        raise AnaliseInvalida(f"Campo inválido: {campo}")
    return valor.strip()


def _lista(valor, campo, maximo=200):
    if not isinstance(valor, list) or len(valor) > maximo:
        raise AnaliseInvalida(f"Campo inválido: {campo}")
    return valor


def _objeto(valor, campo, chaves):
    if not isinstance(valor, dict) or set(valor) != set(chaves):
        raise AnaliseInvalida(f"Campo inválido: {campo} (esperado: {', '.join(chaves)})")
    return valor


def validar(analise, medidas, filtro):
    raiz = _objeto(analise, "raiz", ("visao_geral", "glossario", "pontos_de_atencao", "melhorias", "harmonia"))

    def limpo(valor, campo):
        return filtro.texto(_texto(valor, campo), "análise")

    geral = _objeto(raiz["visao_geral"], "visao_geral", ("proposito", "publico", "perguntas"))
    saida = {"visao_geral": {
        "proposito": limpo(geral["proposito"], "proposito"),
        "publico": limpo(geral["publico"], "publico"),
        "perguntas": [limpo(p, "perguntas") for p in _lista(geral["perguntas"], "perguntas", 20)]}}

    saida["glossario"] = []
    for item in _lista(raiz["glossario"], "glossario", 1000):
        _objeto(item, "glossario", ("medida", "significado", "como_interpretar"))
        if item["medida"] not in medidas:
            raise AnaliseInvalida("O glossário cita uma medida que não existe no modelo.")
        saida["glossario"].append({"medida": item["medida"],
                                   "significado": limpo(item["significado"], "significado"),
                                   "como_interpretar": limpo(item["como_interpretar"], "como_interpretar")})

    harmonia = _objeto(raiz["harmonia"], "harmonia", ("parecer", "justificativa", "sugestoes"))
    if harmonia["parecer"] not in PARECERES:
        raise AnaliseInvalida("Parecer de harmonia inválido.")
    saida["harmonia"] = {
        "parecer": harmonia["parecer"], "justificativa": limpo(harmonia["justificativa"], "justificativa"),
        "sugestoes": [limpo(s, "sugestoes") for s in _lista(harmonia["sugestoes"], "sugestoes", 20)]}

    saida["pontos_de_atencao"] = [limpo(p, "pontos_de_atencao")
                                  for p in _lista(raiz["pontos_de_atencao"], "pontos_de_atencao", 50)]
    saida["melhorias"] = []
    for item in _lista(raiz["melhorias"], "melhorias", 50):
        _objeto(item, "melhorias", ("titulo", "pratica", "motivo", "prioridade"))
        if item["prioridade"] not in PRIORIDADES:
            raise AnaliseInvalida("Prioridade deve ser Alta, Média ou Baixa.")
        saida["melhorias"].append({k: limpo(item[k], k) for k in ("titulo", "pratica", "motivo")}
                                  | {"prioridade": item["prioridade"]})
    return saida


# ---------------------------------------------------------------- Word

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
INVALIDOS_XML = re.compile("[^\t\n\r -퟿-�\U00010000-\U0010ffff]")


def _x(texto):
    return escape(INVALIDOS_XML.sub("", str(texto)), {'"': "&quot;"})


def trecho(texto, negrito=False):
    props = "<w:rPr><w:b/></w:rPr>" if negrito else ""
    linhas = str(texto).replace("\r", "").split("\n")
    corpo = "<w:br/>".join(f'<w:t xml:space="preserve">{_x(l)}</w:t>' for l in linhas)
    return f"<w:r>{props}{corpo}</w:r>"


def paragrafo(texto="", estilo=None, rotulo=None, lista=False):
    props = f'<w:pStyle w:val="{estilo}"/>' if estilo else ""
    if lista:
        props += '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'
    runs = (trecho(rotulo + ": ", True) if rotulo else "") + trecho(texto)
    return f"<w:p><w:pPr>{props}</w:pPr>{runs}</w:p>"


def titulo(texto, nivel=1):
    return paragrafo(texto, f"Heading{nivel}")


class Amostra(str):
    """Célula pintada com a cor indicada."""


def tabela(cabecalho, linhas, larguras):
    def celula(texto, largura, topo):
        fundo = '<w:shd w:val="clear" w:color="auto" w:fill="1F3864"/>' if topo else ""
        if isinstance(texto, Amostra):
            if not re.fullmatch(r"#[0-9A-F]{6}", texto):
                raise AnaliseInvalida("Cor inválida.")
            fundo = f'<w:shd w:val="clear" w:color="auto" w:fill="{texto[1:]}"/>'
            texto = " "
        estilo = "TableHead" if topo else "TableText"
        return (f'<w:tc><w:tcPr><w:tcW w:w="{largura}" w:type="dxa"/>{fundo}</w:tcPr>'
                f"{paragrafo(texto, estilo)}</w:tc>")

    def linha(valores, topo=False):
        marca = "<w:trPr><w:cantSplit/>" + ("<w:tblHeader/>" if topo else "") + "</w:trPr>"
        return f"<w:tr>{marca}" + "".join(celula(v, l, topo) for v, l in zip(valores, larguras)) + "</w:tr>"

    bordas = "".join(f'<w:{b} w:val="single" w:sz="4" w:color="BFBFBF"/>'
                     for b in ("top", "left", "bottom", "right", "insideH", "insideV"))
    grade = "".join(f'<w:gridCol w:w="{l}"/>' for l in larguras)
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(larguras)}" w:type="dxa"/>'
            f"<w:tblBorders>{bordas}</w:tblBorders><w:tblLayout w:type=\"fixed\"/></w:tblPr>"
            f"<w:tblGrid>{grade}</w:tblGrid>{linha(cabecalho, True)}"
            + "".join(linha(l) for l in linhas) + "</w:tbl>" + paragrafo())


def estilos():
    def estilo(nome, rotulo, tamanho, cor="262626", extra_p="", extra_r="", fonte="Calibri"):
        return (f'<w:style w:type="paragraph" w:styleId="{nome}"><w:name w:val="{rotulo}"/>'
                f'<w:basedOn w:val="Normal"/><w:qFormat/><w:pPr>{extra_p}</w:pPr><w:rPr>'
                f'<w:rFonts w:ascii="{fonte}" w:hAnsi="{fonte}"/>{extra_r}<w:color w:val="{cor}"/>'
                f'<w:sz w:val="{tamanho}"/></w:rPr></w:style>')

    def cabecalho(n, tamanho, cor):
        return estilo(f"Heading{n}", f"heading {n}", tamanho, cor,
                      f'<w:keepNext/><w:spacing w:before="240" w:after="120"/><w:outlineLvl w:val="{n - 1}"/>',
                      "<w:b/>")

    return (f'<?xml version="1.0" encoding="UTF-8"?><w:styles xmlns:w="{W}">'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>'
            '<w:pPr><w:spacing w:after="120" w:line="264" w:lineRule="auto"/></w:pPr>'
            '<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="21"/>'
            '<w:lang w:val="pt-BR"/></w:rPr></w:style>'
            + estilo("Title", "Title", 48, "1F3864", extra_r="<w:b/>")
            + cabecalho(1, 32, "1F3864") + cabecalho(2, 26, "2E5597") + cabecalho(3, 22, "262626")
            + estilo("Note", "Note", 18, "7F7F7F", extra_r="<w:i/>")
            + estilo("TableHead", "Table Head", 18, "FFFFFF", '<w:spacing w:after="0"/>', "<w:b/>")
            + estilo("TableText", "Table Text", 18, extra_p='<w:spacing w:after="0"/>')
            + estilo("Code", "Code", 16,
                     extra_p='<w:shd w:val="clear" w:color="auto" w:fill="F2F2F2"/>'
                             '<w:spacing w:after="160" w:line="240" w:lineRule="auto"/>',
                     fonte="Consolas")
            + "</w:styles>")


def funcao_principal(dax):
    """Nome da função mais externa de uma tabela calculada."""
    codigo = re.sub(r"//[^\n]*|--[^\n]*|/\*[\s\S]*?(?:\*/|$)", "", dax)
    codigo = re.split(r"\bRETURN\b", codigo, flags=re.I)[-1]
    achado = re.match(r"\s*([A-Za-z][\w.]*)\s*\(", codigo)
    return achado[1].upper() if achado else "não identificada"


def montar(dados, analise, nome):
    modelo, paginas = dados["modelo"], dados["paginas"]
    tabelas = modelo["tabelas"]
    medidas = [(t["nome"], m) for t in tabelas for m in t["medidas"]]
    c = [paragrafo(nome, "Title"),
         paragrafo(f"Documentação do modelo Power BI · {date.today():%d/%m/%Y} · PBI Doc Skill", "Note"),
         paragrafo("Os textos sobre o relatório, os indicadores, os riscos e as sugestões são "
                   "interpretação de IA. Origens e estrutura técnica são extraídas do arquivo.", "Note")]

    c.append(paragrafo("Por segurança, servidores, bancos de dados, caminhos de arquivo, endereços e "
                       "consultas SQL são ocultados. Se essa informação for necessária, complete-a por "
                       "conta própria.", rotulo="Aviso"))

    c += [titulo("Ficha do relatório"),
          paragrafo("Estas informações não estão no arquivo. Preencha à mão.", "Note"),
          tabela(["Campo", "Informação"],
                 [[campo, ""] for campo in (
                     "Responsável pelo relatório", "Área solicitante", "Onde está publicado",
                     "Frequência de atualização", "Quem tem acesso", "Versão e data",
                     "Histórico de mudanças")], [3200, 5800])]

    geral = analise["visao_geral"]
    c += [titulo("1. Sobre o relatório"), paragrafo(REVISAR, "Note"),
          paragrafo(geral["proposito"]), paragrafo(geral["publico"], rotulo="Para quem é")]
    c += [titulo("Perguntas que o relatório responde", 2)]
    c += [paragrafo(p, lista=True) for p in geral["perguntas"]]
    c += [titulo("Em números", 2),
          tabela(["Tabelas", "Medidas", "Relacionamentos", "Páginas", "Visuais"],
                 [[len(tabelas), len(medidas), len(modelo["relacionamentos"]), len(paginas),
                   sum(len(p["visuais"]) for p in paginas)]], [1800] * 5)]

    c += [titulo("2. De onde vêm os dados")]
    c.append(paragrafo("Servidores, bancos, caminhos e consultas SQL estão ocultos.", "Note"))
    linhas = []
    for t in tabelas:
        for p in t["particoes"]:
            o = p["origem"]
            externa = o["descricao"] == "Fonte externa"
            linhas.append([t["nome"], o["tipo"] if externa else o["descricao"],
                           (o.get("servidor_ou_arquivo") or "não identificado") if externa else "não se aplica",
                           (o.get("banco") or "não se aplica") if externa else "não se aplica",
                           o["forma_de_busca"] if externa else o.get("detalhe", "não se aplica")])
    c.append(tabela(["Tabela no Power BI", "Origem", "Servidor ou arquivo", "Banco", "Como busca"],
                    linhas, [2100, 2400, 1600, 1100, 1800]))

    c += [titulo("3. O que cada indicador significa"), paragrafo(REVISAR, "Note")]
    c.append(tabela(["Indicador", "O que significa", "Como interpretar"],
                    [[g["medida"], g["significado"], g["como_interpretar"]] for g in analise["glossario"]],
                    [2100, 3450, 3450]))

    c += [titulo("4. Estrutura técnica"), titulo("Relacionamentos", 2)]
    if modelo["relacionamentos"]:
        c.append(tabela(["De", "Para", "Cardinalidade", "Ativo", "Filtro bidirecional"],
                        [[r["de"], r["para"], r["cardinalidade"], "Sim" if r["ativo"] else "Não",
                          "Sim" if r["filtro_bidirecional"] else "Não"] for r in modelo["relacionamentos"]],
                        [2900, 2900, 1400, 700, 1100]))
    else:
        c.append(paragrafo("O modelo não tem relacionamentos."))

    completas = []  # código que cria tabelas, reunido no final do documento
    c.append(titulo("Tabelas e colunas", 2))
    for t in tabelas:
        c.append(titulo(t["nome"], 3))
        if t["descricao"]:
            c.append(paragrafo(t["descricao"], rotulo="Descrição"))
        cabecalho = ["Coluna", "Tipo", "Oculta", "Ordenada por"]
        celulas = [[k["nome"], k["tipo"] or "não identificado", "Sim" if k["oculta"] else "Não",
                    k.get("ordenada_por", "")] for k in t["colunas"]]
        larguras = [3600, 2000, 1000, 2400]
        # A coluna de descrição só aparece quando há alguma descrição no modelo.
        if any(k["descricao"] for k in t["colunas"]):
            cabecalho.append("Descrição")
            celulas = [linha + [k["descricao"]] for linha, k in zip(celulas, t["colunas"])]
            larguras = [2200, 1300, 800, 1500, 3200]
        c.append(tabela(cabecalho, celulas, larguras))
        for k in t["colunas"]:
            if k.get("dax"):
                c += [paragrafo(k["nome"], rotulo="Coluna calculada"), paragrafo(k["dax"], "Code")]
        for p in t["particoes"]:
            if p.get("dax"):
                c.append(paragrafo(f"Tabela gerada pela função {funcao_principal(p['dax'])} (DAX). "
                                   "Código completo na seção 8."))
                completas.append((t["nome"], "DAX", p["dax"]))
            if p.get("m"):
                c.append(paragrafo("Tabela gerada por consulta M. Código completo na seção 8."))
                completas.append((t["nome"], "Consulta M", p["m"]))

    compartilhadas = modelo["consultas_compartilhadas"]
    if compartilhadas:
        c.append(titulo("Parâmetros e consultas compartilhadas", 2))
        c.append(tabela(["Nome", "Tipo"],
                        [[q["nome"], "Parâmetro" if "IsParameterQuery" in q["m"] else "Consulta ou função"]
                         for q in compartilhadas], [6000, 3000]))
        c.append(paragrafo("Código na seção 8. Textos e valores entre aspas ficam ocultos.", "Note"))
        completas_compartilhadas = [(q["nome"], "Consulta M compartilhada", q["m"]) for q in compartilhadas]
    else:
        completas_compartilhadas = []

    c.append(titulo("Medidas", 2))
    for nome_tabela, m in medidas:
        c += [titulo(m["nome"], 3), paragrafo(nome_tabela, rotulo="Tabela")]
        c += [paragrafo(m[chave], rotulo=rotulo) for chave, rotulo in
              (("descricao", "Descrição"), ("formato", "Formato"), ("pasta", "Pasta")) if m[chave]]
        if m["oculta"]:
            c.append(paragrafo("Sim", rotulo="Oculta"))
        c.append(paragrafo(m["dax"].strip(), "Code"))

    c.append(titulo("Páginas e visuais", 2))
    for p in paginas:
        c.append(titulo(p["nome"], 3))
        c.append(tabela(["Tipo de visual", "Título ou texto", "Campos"],
                        [[v["tipo"], v["titulo"] or v["texto"] or "sem título",
                          "\n".join(v["campos"]) or "nenhum"] for v in p["visuais"]], [2300, 3200, 3500]))

    paleta, harmonia = dados["cores"], analise["harmonia"]
    c += [titulo("5. Identidade visual"),
          paragrafo("Cores marcadas com * vêm do tema e o tom é aproximado.", "Note")]
    for chave, rotulo in SECOES_COR:
        c.append(titulo(rotulo, 2))
        itens = paleta["secoes"][chave]
        if itens:
            c.append(tabela(["Amostra", "Hexadecimal", "Onde é usada"],
                            [[Amostra(i["hex"]), i["hex"] + (" *" if i["aproximada"] else ""),
                              "\n".join(i["onde"])] for i in itens], [1100, 1500, 6400]))
        else:
            c.append(paragrafo("Nenhuma cor definida no arquivo para esta seção."))
    if paleta["desativadas"]:
        c += [titulo("Configuradas, mas desativadas", 2),
              paragrafo(", ".join(i["hex"] for i in paleta["desativadas"]))]
    c.append(titulo("Contraste entre texto e fundo", 2))
    c.append(paragrafo("Cálculo estimado a partir da configuração. Confirme na tela.", "Note"))
    if paleta["contrastes"]:
        c.append(tabela(["Texto", "Fundo", "Contraste", "Leitura", "Onde"],
                        [[x["texto"], x["fundo"], f"{x['razao']}:1".replace(".", ",", 1), x["leitura"], x["onde"]]
                         for x in paleta["contrastes"]], [1100, 1100, 1000, 1500, 4300]))
    else:
        c.append(paragrafo("Não foi possível identificar pares de texto e fundo."))
    c.append(titulo("Cores que podem se confundir", 2))
    for chave, rotulo in (("quase_iguais", "Quase iguais"),
                          ("confusas_para_daltonismo", "Difíceis de distinguir com daltonismo (verde e vermelho)")):
        pares = "; ".join(f"{a} e {b}" for a, b in paleta[chave]) or "nenhum par identificado"
        c.append(paragrafo(pares, rotulo=rotulo))
    c += [titulo("Harmonia da paleta", 2),
          paragrafo("Opinião gerada por IA: harmonia envolve gosto e contexto.", "Note"),
          paragrafo(harmonia["parecer"], rotulo="Parecer"), paragrafo(harmonia["justificativa"])]
    c += [paragrafo(s, lista=True) for s in harmonia["sugestoes"]]

    c += [titulo("6. Riscos e pontos de atenção"), titulo("Encontrados na leitura do arquivo", 2)]
    c += [paragrafo(f"{a['tipo'].capitalize()}: {a['onde']}", lista=True) for a in dados["alertas"]] \
        or [paragrafo("Nenhum alerta automático.")]
    if modelo["perfis_de_acesso_rls"]:
        c.append(paragrafo(f"Perfis de acesso (RLS): {modelo['perfis_de_acesso_rls']}", lista=True))
    c += [titulo("Observações da análise", 2), paragrafo(REVISAR, "Note")]
    c += [paragrafo(p, lista=True) for p in analise["pontos_de_atencao"]]
    c += [titulo("Limites desta documentação", 2)]
    c += [paragrafo(x, lista=True) for x in (
        "O mascaramento usa padrões e pode deixar passar informações escritas dentro de DAX.",
        "Dados embutidos no modelo não são reproduzidos.",
        "As cores vêm da configuração do arquivo; padrões herdados do tema podem não aparecer.",
        "Revise o documento antes de compartilhar.")]

    c += [titulo("7. Sugestões de melhorias"), paragrafo(REVISAR, "Note")]
    ordenadas = sorted(analise["melhorias"], key=lambda s: PRIORIDADES.index(s["prioridade"]))
    for i, s in enumerate(ordenadas, 1):
        c += [titulo(f"7.{i} {s['titulo']}", 2), paragrafo(s["prioridade"], rotulo="Prioridade"),
              paragrafo(s["pratica"], rotulo="Boa prática"), paragrafo(s["motivo"], rotulo="Por quê")]

    c.append(titulo("8. Anexo: código das tabelas"))
    c.append(paragrafo("Dados digitados dentro das funções ficam ocultos.", "Note"))
    for nome_tabela, linguagem, codigo in completas + completas_compartilhadas:
        c += [titulo(nome_tabela, 2), paragrafo(linguagem, rotulo="Linguagem"),
              paragrafo(codigo.strip(), "Code")]

    secao = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" '
             'w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr>')
    return (f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{W}"><w:body>'
            + "".join(c) + secao + "</w:body></w:document>")


def gravar(caminho, documento):
    tipo = "application/vnd.openxmlformats-officedocument.wordprocessingml"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    cab = '<?xml version="1.0" encoding="UTF-8"?>'
    pacote = "http://schemas.openxmlformats.org/package/2006"
    partes = {
        "[Content_Types].xml": f'{cab}<Types xmlns="{pacote}/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            f'<Override PartName="/word/document.xml" ContentType="{tipo}.document.main+xml"/>'
            f'<Override PartName="/word/styles.xml" ContentType="{tipo}.styles+xml"/>'
            f'<Override PartName="/word/numbering.xml" ContentType="{tipo}.numbering+xml"/></Types>',
        "_rels/.rels": f'{cab}<Relationships xmlns="{pacote}/relationships">'
            f'<Relationship Id="rId1" Type="{rel}/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/_rels/document.xml.rels": f'{cab}<Relationships xmlns="{pacote}/relationships">'
            f'<Relationship Id="rId1" Type="{rel}/styles" Target="styles.xml"/>'
            f'<Relationship Id="rId2" Type="{rel}/numbering" Target="numbering.xml"/></Relationships>',
        "word/numbering.xml": f'{cab}<w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="0">'
            '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/>'
            '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
            '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>',
        "word/styles.xml": estilos(),
        "word/document.xml": documento,
    }
    # "x": nunca sobrescreve um documento existente.
    with zipfile.ZipFile(caminho, "x", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in partes.items():
            z.writestr(nome, conteudo)


def gerar(dados_pbit, analise, nome):
    dados = extrair.extrair(dados_pbit)
    medidas = {m["nome"] for t in dados["modelo"]["tabelas"] for m in t["medidas"]}
    filtro = extrair.Filtro()
    limpa = validar(analise, medidas, filtro)
    return montar(dados, limpa, filtro.texto(nome, "nome do arquivo"))


def main():
    ap = argparse.ArgumentParser(description="Gera a documentação em Word.")
    ap.add_argument("pbit")
    ap.add_argument("analise", help="JSON no formato descrito no SKILL.md")
    ap.add_argument("saida", help="arquivo .docx a criar")
    args = ap.parse_args()
    if not args.saida.lower().endswith(".docx"):
        sys.exit("A saída precisa ser um arquivo .docx.")
    try:
        with open(args.pbit, "rb") as f:
            dados = f.read(extrair.MAX_ARQUIVO + 1)
        with open(args.analise, "rb") as f:
            bruto = f.read(MAX_ANALISE + 1)
        if len(bruto) > MAX_ANALISE:
            raise AnaliseInvalida("Análise grande demais.")
        analise = json.loads(bruto.decode("utf-8-sig"))
        nome = re.split(r"[\\/]", args.pbit)[-1].rsplit(".", 1)[0]
        gravar(args.saida, gerar(dados, analise, nome))
        print("Documento criado.")
    except (extrair.ArquivoRecusado, AnaliseInvalida) as erro:
        sys.exit(str(erro))
    except FileExistsError:
        sys.exit("O arquivo de saída já existe. Escolha outro nome.")
    except Exception:
        sys.exit("Não foi possível gerar o documento.")


if __name__ == "__main__":
    main()
