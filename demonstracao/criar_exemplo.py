"""Cria o modelo FICTÍCIO usado na demonstração. Nenhum dado é real.

O arquivo imita a estrutura de um .pbit para demonstrar a ferramenta; ele não foi
feito para ser aberto no Power BI Desktop.
"""

import json
import zipfile
from pathlib import Path


def coluna(nome, tipo, **extra):
    return {"name": nome, "dataType": tipo, **extra}


def medida(nome, dax, descricao="", formato=""):
    m = {"name": nome, "expression": dax}
    if descricao:
        m["description"] = descricao
    if formato:
        m["formatString"] = formato
    return m


def consulta(*linhas):
    return [{"source": {"type": "m", "expression": list(linhas)}}]


tabelas = [
    {"name": "fTarefas", "description": "Uma linha por tarefa registrada.",
     "columns": [coluna("IdTarefa", "int64"), coluna("IdEquipe", "int64"), coluna("IdCliente", "int64"),
                 coluna("DataAbertura", "dateTime"), coluna("Prazo", "dateTime", description="Data limite para concluir a tarefa."),
                 coluna("DataConclusao", "dateTime")],
     "measures": [
         medida("Total de Tarefas", "COUNTROWS(fTarefas)", "Quantidade de tarefas.", "#,0"),
         medida("Tarefas Concluídas",
                "CALCULATE([Total de Tarefas], NOT ISBLANK(fTarefas[DataConclusao]))", formato="#,0"),
         medida("% no Prazo",
                "DIVIDE(\n    CALCULATE([Tarefas Concluídas], FILTER(fTarefas, fTarefas[DataConclusao] <= fTarefas[Prazo])),\n"
                "    [Tarefas Concluídas]\n)", formato="0.0%"),
         medida("Tarefas Atrasadas",
                "CALCULATE(\n    [Total de Tarefas],\n    FILTER(fTarefas, ISBLANK(fTarefas[DataConclusao]) && fTarefas[Prazo] < TODAY())\n)"),
         medida("Tempo Médio de Conclusão",
                "AVERAGEX(\n    FILTER(fTarefas, NOT ISBLANK(fTarefas[DataConclusao])),\n"
                "    DATEDIFF(fTarefas[DataAbertura], fTarefas[DataConclusao], DAY)\n)", formato="0.0"),
     ],
     "partitions": consulta(
         "let",
         '    Fonte = Sql.Database("srv-exemplo", "DW_Exemplo", [Query="SELECT IdTarefa, IdEquipe, IdCliente, '
         'DataAbertura, Prazo, DataConclusao FROM demo.Tarefas"])',
         "in", "    Fonte")},
    {"name": "dEquipe", "description": "Equipes responsáveis pelas tarefas.",
     "columns": [coluna("IdEquipe", "int64"), coluna("Equipe", "string")],
     "partitions": consulta(
         "let",
         '    Fonte = Sql.Database("srv-exemplo", "DW_Exemplo"),',
         '    Equipe = Fonte{[Schema="demo", Item="Equipe"]}[Data]',
         "in", "    Equipe")},
    {"name": "dCliente",
     "columns": [coluna("IdCliente", "int64"), coluna("Cliente", "string"), coluna("Segmento", "string")],
     "partitions": consulta(
         "let",
         r'    Fonte = Excel.Workbook(File.Contents("C:\Exemplo\clientes_ficticios.xlsx"), null, true),',
         '    Planilha = Fonte{[Item="Clientes", Kind="Sheet"]}[Data]',
         "in", "    Planilha")},
    {"name": "dCalendario",
     "columns": [coluna("Data", "dateTime")],
     "partitions": [{"source": {"type": "calculated",
                                "expression": "CALENDAR(DATE(2025, 1, 1), DATE(2026, 12, 31))"}}]},
    {"name": "dMetas",
     "columns": [coluna("Indicador", "string"), coluna("Meta", "double")],
     "partitions": consulta('#table({"Indicador", "Meta"}, {{"% no Prazo", 0.9}})')},
]


def relacao(de, coluna_de, para, coluna_para):
    return {"fromTable": de, "fromColumn": coluna_de, "toTable": para, "toColumn": coluna_para}


modelo = {"model": {"tables": tabelas, "relationships": [
    relacao("fTarefas", "IdEquipe", "dEquipe", "IdEquipe"),
    relacao("fTarefas", "IdCliente", "dCliente", "IdCliente"),
    relacao("fTarefas", "DataAbertura", "dCalendario", "Data"),
]}}


def cor(valor):
    return {"solid": {"color": {"expr": {"Literal": {"Value": f"'{valor}'"}}}}}


def literal(valor):
    return {"expr": {"Literal": {"Value": f"'{valor}'"}}}


def visual(tipo, campos, titulo, extra=None):
    config = {"visualType": tipo,
              "prototypeQuery": {"Select": [{"Name": c} for c in campos]},
              "vcObjects": {"title": [{"properties": {"text": literal(titulo), "fontColor": cor("#1F3864")}}],
                            "background": [{"properties": {"color": cor("#FFFFFF")}}]},
              "objects": extra or {}}
    return {"config": json.dumps({"singleVisual": config})}


layout = {"sections": [{
    "displayName": "Prazos",
    "config": json.dumps({"objects": {"background": [{"properties": {"color": cor("#F3F2F1")}}]}}),
    "visualContainers": [
        visual("card", ["fTarefas.% no Prazo"], "Entregas no prazo",
               {"labels": [{"properties": {"fontColor": cor("#1F7A45")}}]}),
        visual("card", ["fTarefas.Tarefas Atrasadas"], "Atrasadas",
               {"labels": [{"properties": {"fontColor": cor("#D62828")}}]}),
        visual("clusteredColumnChart", ["dEquipe.Equipe", "fTarefas.Total de Tarefas"], "Tarefas por equipe",
               {"dataPoint": [{"properties": {"fill": cor("#2E5597")}}]}),
        visual("slicer", ["dCliente.Segmento"], "Segmento"),
    ]}]}

tema = {"name": "Exemplo", "background": "#FFFFFF", "foreground": "#252423",
        "dataColors": ["#2E5597", "#1F7A45", "#D62828", "#E0A100"]}


def utf16(objeto):
    return json.dumps(objeto, ensure_ascii=False).encode("utf-16-le")


destino = Path(__file__).with_name("Gestao de Prazos (ficticio).pbit")
with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("DataModelSchema", utf16(modelo))
    z.writestr("Report/Layout", utf16(layout))
    z.writestr("Report/StaticResources/RegisteredResources/exemplo.json", json.dumps(tema))
print(destino)
