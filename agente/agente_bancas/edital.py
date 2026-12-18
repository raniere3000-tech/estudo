"""Lê o conteúdo programático de um edital e transforma em tópicos.

Modo regras: aceita um texto simples, que você pode copiar do edital:

    LÍNGUA PORTUGUESA:
    Compreensão e interpretação de textos. Ortografia oficial; acentuação gráfica.

    CONHECIMENTOS ESPECÍFICOS:
    1. Lei nº 14.133/2021. 2. Pregão eletrônico. 3. Dispensa e inexigibilidade.

Também aceita títulos de disciplina em Markdown ("# Língua Portuguesa").
Modo IA: recebe o PDF inteiro do edital e o nome do cargo, e o Claude acha
o conteúdo programático daquele cargo.
"""

from __future__ import annotations

import re

from .modelos import Topico

RE_TITULO = re.compile(
    r"^[ \t]*(?:#+[ \t]*(?P<md>.+?)|(?P<caps>[A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9 /,()\-–]{2,80}?)[ \t]*:?|(?P<dois>[^\n:.;]{3,80}):)[ \t]*$",
    re.MULTILINE,
)
RE_NUMERACAO = re.compile(r"(?:^|\s)(?:\d{1,2}(?:\.\d{1,2})*[.)]|[a-z]\))\s+")


def _dividir_topicos(texto: str) -> list[str]:
    texto = re.sub(r"\s+", " ", texto).strip()
    if not texto:
        return []
    # Itens numerados ("1. ... 2. ...") têm prioridade
    if len(RE_NUMERACAO.findall(" " + texto)) >= 2:
        partes = RE_NUMERACAO.split(" " + texto)
    else:
        # Divide em ponto final seguido de maiúscula, ou ponto e vírgula
        partes = re.split(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9])", texto)
    topicos = []
    for p in partes:
        p = p.strip(" .;-–")
        if len(p) >= 4:
            topicos.append(p)
    return topicos


def topicos_por_regras(texto: str, edital_id: str) -> list[Topico]:
    titulos = list(RE_TITULO.finditer(texto))
    secoes: list[tuple[str, str]] = []
    if not titulos:
        secoes.append(("Geral", texto))
    for i, m in enumerate(titulos):
        nome = (m.group("md") or m.group("caps") or m.group("dois")).strip(" :#")
        fim = titulos[i + 1].start() if i + 1 < len(titulos) else len(texto)
        secoes.append((nome.title() if nome.isupper() else nome, texto[m.end():fim]))

    topicos: list[Topico] = []
    for disciplina, corpo in secoes:
        for t in _dividir_topicos(corpo):
            ordem = len(topicos) + 1
            topicos.append(Topico(id=f"{edital_id}-t{ordem}", disciplina=disciplina, topico=t, ordem=ordem))
    return topicos


FERRAMENTA_EDITAL = {
    "name": "registrar_conteudo_programatico",
    "description": "Registra o conteúdo programático do cargo, dividido em disciplinas e tópicos.",
    "input_schema": {
        "type": "object",
        "properties": {
            "disciplinas": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "nome": {"type": "string"},
                        "topicos": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["nome", "topicos"],
                },
            }
        },
        "required": ["disciplinas"],
    },
}

PROMPT_EDITAL = """Abaixo está o texto de um edital de concurso público.
Encontre o CONTEÚDO PROGRAMÁTICO do cargo "{cargo}" (incluindo os conhecimentos gerais/básicos
que se aplicam a ele) e devolva-o dividido em disciplinas e tópicos.
- Cada tópico é um assunto que pode ser cobrado isoladamente; quebre listas longas em itens.
- Mantenha a redação do edital, sem inventar assuntos.
<edital>
{texto}
</edital>"""


def topicos_com_ia(texto: str, edital_id: str, cargo: str, llm=None) -> list[Topico]:
    from .llm import chamar_ferramenta

    chamar = llm or chamar_ferramenta
    # Editais podem ser enormes; os ~180 mil caracteres finais costumam conter os anexos.
    if len(texto) > 180_000:
        texto = texto[:20_000] + "\n[...]\n" + texto[-160_000:]
    dados = chamar(PROMPT_EDITAL.format(cargo=cargo, texto=texto), FERRAMENTA_EDITAL)
    topicos: list[Topico] = []
    for d in dados.get("disciplinas", []):
        for t in d.get("topicos", []):
            ordem = len(topicos) + 1
            topicos.append(Topico(id=f"{edital_id}-t{ordem}", disciplina=d["nome"].strip(), topico=t.strip(), ordem=ordem))
    return topicos
