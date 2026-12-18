"""Liga cada questão ao tópico do edital que ela cobra.

- regras: similaridade de palavras (TF-IDF) entre a questão e cada tópico. Grátis e
  offline, bom para uma primeira ideia.
- ia: o Claude lê a questão e escolhe o tópico. Bem mais preciso.
"""

from __future__ import annotations

from collections import Counter
import math
import re
import unicodedata

from .modelos import Questao, Topico

STOPWORDS = set(
    """a ao aos as ate com como da das de dela dele deles do dos e ela ele eles em entre era essa esse
    esta este eu foi for ha isso isto ja la mais mas me mesmo muito na nas nao nem no nos o os ou para
    pela pelas pelo pelos por qual quando que quem se sem ser seu sua sao tambem te tem ter um uma umas
    uns vai voce assinale alternativa correta incorreta afirmativa afirmativas item itens julgue seguir
    texto acordo segundo considere conforme questao opcao abaixo acima respeito sobre apenas todas""".split()
)


def _normalizar(t: str) -> str:
    return unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()


def _termos(t: str) -> list[str]:
    palavras = re.findall(r"[a-z0-9]{3,}", _normalizar(t))
    # "radical" simples: corta em 6 letras (fotossintese/fotossintetico -> fotoss)
    return [p[:6] for p in palavras if p not in STOPWORDS]


def _mesma_disciplina(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    a, b = set(_termos(a)), set(_termos(b))
    return bool(a & b)


class ClassificadorTFIDF:
    def __init__(self, topicos: list[Topico]):
        self.topicos = topicos
        docs = [_termos(f"{t.disciplina} {t.topico}") for t in topicos]
        n = len(docs)
        df = Counter(p for d in docs for p in set(d))
        self.idf = {p: math.log((1 + n) / (1 + c)) + 1 for p, c in df.items()}
        self.vetores = [self._vetor(d) for d in docs]

    def _vetor(self, termos: list[str]) -> dict[str, float]:
        tf = Counter(termos)
        v = {p: c * self.idf.get(p, 0.0) for p, c in tf.items() if p in self.idf}
        norma = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {p: x / norma for p, x in v.items()}

    def classificar(self, q: Questao) -> tuple[Topico | None, float]:
        texto = q.enunciado + " " + " ".join(a.texto for a in q.alternativas)
        vq = self._vetor(_termos(texto))
        candidatos = range(len(self.topicos))
        if q.disciplina:
            mesmos = [i for i, t in enumerate(self.topicos) if _mesma_disciplina(t.disciplina, q.disciplina)]
            if mesmos:
                candidatos = mesmos
        melhor, nota = None, 0.0
        for i in candidatos:
            s = sum(x * self.vetores[i].get(p, 0.0) for p, x in vq.items())
            if s > nota:
                melhor, nota = self.topicos[i], s
        return melhor, round(nota, 3)


FERRAMENTA_CLASSIFICAR = {
    "name": "registrar_classificacao",
    "description": "Registra qual tópico do edital cada questão cobra.",
    "input_schema": {
        "type": "object",
        "properties": {
            "classificacoes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "questao": {"type": "string", "description": "id da questão"},
                        "topico": {"type": ["string", "null"], "description": "id do tópico, ou null se nenhum se aplica"},
                        "confianca": {"type": "number", "description": "0 a 1"},
                    },
                    "required": ["questao", "topico", "confianca"],
                },
            }
        },
        "required": ["classificacoes"],
    },
}

PROMPT_CLASSIFICAR = """Para cada questão de concurso abaixo, escolha o tópico do edital que ela cobra principalmente.
Use null quando a questão não tiver relação com nenhum tópico.

TÓPICOS DO EDITAL (id | disciplina | tópico):
{topicos}

QUESTÕES:
{questoes}"""


def classificar_com_ia(itens: list[tuple[str, Questao]], topicos: list[Topico], llm=None, lote: int = 15) -> dict[str, dict]:
    from .llm import chamar_ferramenta

    chamar = llm or chamar_ferramenta
    lista_topicos = "\n".join(f"{t.id} | {t.disciplina} | {t.topico}" for t in topicos)
    ids_validos = {t.id for t in topicos}
    resultado: dict[str, dict] = {}
    for i in range(0, len(itens), lote):
        bloco = itens[i : i + lote]
        texto_q = "\n\n".join(
            f"[{qid}] ({q.disciplina or 'disciplina não informada'})\n{q.enunciado[:1500]}\n"
            + "\n".join(f"{a.letra}) {a.texto[:300]}" for a in q.alternativas)
            for qid, q in bloco
        )
        dados = chamar(PROMPT_CLASSIFICAR.format(topicos=lista_topicos, questoes=texto_q), FERRAMENTA_CLASSIFICAR)
        for c in dados.get("classificacoes", []):
            if c.get("topico") in ids_validos:
                resultado[c["questao"]] = {"topico_id": c["topico"], "confianca": float(c.get("confianca", 0.5))}
    return resultado


def classificar_por_regras(itens: list[tuple[str, Questao]], topicos: list[Topico], minimo: float = 0.08) -> dict[str, dict]:
    clf = ClassificadorTFIDF(topicos)
    resultado = {}
    for qid, q in itens:
        t, nota = clf.classificar(q)
        if t is not None and nota >= minimo:
            resultado[qid] = {"topico_id": t.id, "confianca": nota}
    return resultado
