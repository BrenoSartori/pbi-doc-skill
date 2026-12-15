<p align="center">
  <img src="assets/banner.png" alt="PBI Doc Skill: documentação de modelos Power BI em Word, com ajuda de IA" width="900">
</p>

# PBI Doc Skill — documentação de Power BI com Claude

<p align="center">
  <img src="https://img.shields.io/badge/Claude-Skill-D97757" alt="Claude Skill">
  <img src="https://img.shields.io/badge/Power%20BI-.pbit-F2C811" alt="Power BI .pbit">
  <img src="https://img.shields.io/badge/Python-somente%20biblioteca%20padr%C3%A3o-3776AB" alt="Python, somente biblioteca padrão">
  <img src="https://img.shields.io/badge/licen%C3%A7a-MIT-green" alt="Licença MIT">
</p>

**Anexe um modelo do Power BI e receba a documentação em Word**, em linguagem técnica e
de negócio: o que cada indicador significa, de onde vêm os dados, como estão as cores e
o que pode melhorar.

## Instalação

### claude.ai e aplicativo do Claude
1. Baixe [`dist/pbi-doc-skill.zip`](dist/pbi-doc-skill.zip).
2. Nas configurações, ative **Execução de código e criação de arquivos**.
3. Em **Personalizar → Skills**, envie o arquivo `.zip`.

### Claude Code
Requer Python 3.9 ou mais recente.

    /plugin marketplace add BrenoSartori/pbi-doc-skill
    /plugin install pbi-doc-skill@pbi-doc-skill

### Outras ferramentas
Quem usa o padrão Agent Skills pode copiar a pasta `skills/pbi-doc-skill/`. Testei
apenas no Claude.

## O que você pode fazer
No Power BI Desktop, use **Arquivo → Exportar → Modelo do Power BI** para gerar o
`.pbit`. Anexe em uma conversa nova e peça, por exemplo:

> Documente este relatório do Power BI.

> Gere a documentação deste dashboard para eu entregar à área de negócio.

> Documente este modelo e destaque as melhorias mais importantes.

### Dica: conte o contexto do painel
Ao pedir a documentação, inclua também o contexto: o assunto do painel e o que ele
mostra. Com o objetivo do painel, a explicação das medidas fica mais ligada ao negócio,
e não só à fórmula. Por exemplo:

> Documente o dashboard anexado. Ele reúne indicadores de vendas de produtos eletrônicos
> e mostra vendas por produto e por período, comparativo entre meses, comissão por
> vendedor e percentual atingido da meta anual.

## O que o documento traz

| Seção | Conteúdo |
|---|---|
| Ficha do relatório | Campos em branco: responsável, atualização, acesso e versão |
| 1. Sobre o relatório | Propósito, público e perguntas que ele responde |
| 2. De onde vêm os dados | Tabela, tipo de origem e forma de busca |
| 3. O que cada indicador significa | Cada medida em linguagem de negócio |
| 4. Estrutura técnica | Relacionamentos com cardinalidade, tabelas e medidas com descrições, parâmetros, páginas e visuais |
| 5. Identidade visual | Cores em hexadecimal, contraste, daltonismo e harmonia |
| 6. Riscos e pontos de atenção | O que revisar antes de confiar ou compartilhar |
| 7. Sugestões de melhorias | Boas práticas, com o motivo de cada uma |
| 8. Anexo: código das tabelas | Funções e consultas que geram as tabelas |

## Veja um exemplo
Gerado a partir de um modelo **fictício** de gestão de prazos.

**De onde vêm os dados**, com servidores e bancos ocultos:

<p align="center"><img src="assets/origens.png" alt="Tabela de origens dos dados, com servidores e bancos ocultos" width="720"></p>

**Identidade visual**, com amostra e hexadecimal de cada cor:

<p align="center"><img src="assets/cores.png" alt="Cores de gráficos, componentes e títulos com amostras" width="720"></p>


- [Documentação gerada (.docx)](demonstracao/Gestao%20de%20Prazos%20-%20Documentacao.docx)
- [Modelo de entrada (.pbit)](demonstracao/Gestao%20de%20Prazos%20(ficticio).pbit),
  criado por script para demonstrar a ferramenta; não foi feito para abrir no Power BI

## Segurança
- O arquivo é tratado como dado, nunca como instrução.
- Nada é executado e nenhuma fonte de dados é acessada.
- Senhas e tokens reconhecidos, e-mails, CPF e CNPJ (com ou sem pontuação) são
  mascarados.
- Servidores, bancos, caminhos de arquivo e consultas SQL são ocultados, sem opção
  para exibi-los. Se a informação for necessária, complete-a por conta própria.
- Endereços, caminhos e IPs são ocultados também em DAX, descrições e títulos.
- Outros textos fixos em DAX, como nomes de clientes, **permanecem**. O documento
  aponta quais fórmulas revisar antes de compartilhar.
- Um nome de servidor solto no meio de uma frase pode não ser reconhecido.
- Dados digitados dentro do modelo não são reproduzidos.

Regras completas em [`SEGURANCA.md`](skills/pbi-doc-skill/SEGURANCA.md).

### Limites
- **Instrução não é trava.** Em um dos testes, a IA descompactou o arquivo antes de ler
  as regras. As instruções foram reforçadas, mas não há garantia.
- O arquivo anexado é enviado à IA. Não envie modelos confidenciais sem autorização de
  quem responde pelos dados.
- O mascaramento usa padrões e pode deixar passar informações escritas dentro de DAX.
- Cores e contraste vêm da configuração do arquivo. Confirme na tela.
- Os textos interpretativos são gerados por IA e precisam de revisão.

## Próximos passos
Ainda não são documentados:
- Modo de armazenamento (Import ou DirectQuery).
- Filtros de página e de visual, e páginas ocultas.
- Medidas e colunas sem uso aparente.
- Hierarquias e grupos de cálculo.

## Problemas comuns

| Problema | Solução |
|---|---|
| Enviei um `.pbix` | Exporte como modelo (`.pbit`) |
| O Claude não usou a skill | Confira se está ativada e abra uma conversa nova |
| O documento saiu no formato antigo | Remova a skill, envie o `.zip` novo e abra outra conversa |
| `Python was not found` no Windows | Instale o Python pelo [python.org](https://www.python.org/downloads/); o comando `py` já basta |
| Uma etapa falhou | Copie o erro e [abra uma issue](https://github.com/BrenoSartori/pbi-doc-skill/issues), sem anexar modelos reais |

## Como a IA foi usada
O projeto nasceu do curso **AI Fluency: Framework and Foundations**, da Anthropic, e o
código foi escrito com ajuda do Claude.

| Pilar | Neste projeto |
|---|---|
| Delegação | A IA escreveu código e textos; a ideia, os requisitos e as decisões foram meus |
| Descrição | Requisitos e regras de segurança definidos por escrito antes de construir |
| Discernimento | Testes no Claude revelaram uma falha no código e uma regra descumprida, ambas tratadas |
| Diligência | Dados protegidos, limites declarados e uso de IA informado |

<details>
<summary><b>Para quem desenvolve</b></summary>

    skills/pbi-doc-skill/   instruções, regras de segurança e programas
    .claude-plugin/         instalação pelo Claude Code
    demonstracao/           exemplo fictício
    testes/                 testes de segurança e do documento
    dist/                   pacote para o claude.ai

Rodar no próprio computador:

    python skills/pbi-doc-skill/scripts/extrair.py modelo.pbit --saida extracao.json
    python -m unittest discover -s testes
    python empacotar.py

</details>

## English summary
PBI Doc Skill is a Claude skill that turns a Power BI template (`.pbit`) into a Word
document with business and technical documentation: data sources, measure glossary,
colour palette review, risks and improvement suggestions. Output is in Portuguese.
Server names, paths, SQL queries and recognised secrets are hidden.

## Licença
[MIT](LICENSE) · Feito por [Breno Sartori](https://www.linkedin.com/in/brenosartori/)
