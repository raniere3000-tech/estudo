"""Estruturas de dados usadas pelo agente."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
import unicodedata


def slug(texto: str) -> str:
    """'Prefeitura de Itálva - RJ' -> 'prefeitura-de-italva-rj'."""
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower()
    return t or "sem-nome"


@dataclass
class Alternativa:
    letra: str
    texto: str


@dataclass
class Questao:
    numero: int
    enunciado: str
    alternativas: list[Alternativa] = field(default_factory=list)
    gabarito: str | None = None
    anulada: bool = False
    disciplina: str | None = None
    assunto: str | None = None

    @property
    def tipo(self) -> str:
        return "multipla" if self.alternativas else "certo_errado"

    def para_dict(self) -> dict:
        d = asdict(self)
        d["tipo"] = self.tipo
        return d

    @classmethod
    def de_dict(cls, d: dict) -> "Questao":
        alts = [Alternativa(**a) for a in d.get("alternativas", [])]
        return cls(
            numero=d["numero"],
            enunciado=d["enunciado"],
            alternativas=alts,
            gabarito=d.get("gabarito"),
            anulada=d.get("anulada", False),
            disciplina=d.get("disciplina"),
            assunto=d.get("assunto"),
        )


@dataclass
class Prova:
    id: str
    banca: str
    orgao: str
    cargo: str
    ano: int
    fonte: str | None = None
    questoes: list[Questao] = field(default_factory=list)

    def questao_id(self, q: Questao) -> str:
        return f"{self.id}-q{q.numero}"

    def para_dict(self) -> dict:
        return {
            "id": self.id,
            "banca": self.banca,
            "orgao": self.orgao,
            "cargo": self.cargo,
            "ano": self.ano,
            "fonte": self.fonte,
            "questoes": [q.para_dict() for q in self.questoes],
        }

    @classmethod
    def de_dict(cls, d: dict) -> "Prova":
        return cls(
            id=d["id"],
            banca=d["banca"],
            orgao=d["orgao"],
            cargo=d["cargo"],
            ano=int(d["ano"]),
            fonte=d.get("fonte"),
            questoes=[Questao.de_dict(q) for q in d.get("questoes", [])],
        )


@dataclass
class Topico:
    id: str
    disciplina: str
    topico: str
    ordem: int
    questoes_encontradas: int = 0
    peso: float = 0.0
    chance: str | None = None


@dataclass
class Edital:
    id: str
    nome: str
    banca: str | None = None
    cargo: str | None = None
    data_prova: str | None = None
    topicos: list[Topico] = field(default_factory=list)
    # questao_id -> {"topico_id": ..., "confianca": ...}
    classificacoes: dict[str, dict] = field(default_factory=dict)
    # disciplina -> número de questões na prova (quadro de provas do edital)
    distribuicao: dict[str, int] = field(default_factory=dict)
    # [{"id", "nome", "questoes": [questao_id, ...]}]
    simulados: list[dict] = field(default_factory=list)

    def para_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def de_dict(cls, d: dict) -> "Edital":
        return cls(
            id=d["id"],
            nome=d["nome"],
            banca=d.get("banca"),
            cargo=d.get("cargo"),
            data_prova=d.get("data_prova"),
            topicos=[Topico(**t) for t in d.get("topicos", [])],
            classificacoes=d.get("classificacoes", {}),
            distribuicao={k: int(v) for k, v in d.get("distribuicao", {}).items()},
            simulados=d.get("simulados", []),
        )


def ler_distribuicao(texto: str | None) -> dict[str, int]:
    """'Língua Portuguesa=10; Conhecimentos Específicos=20' -> {'Língua Portuguesa': 10, ...}"""
    resultado: dict[str, int] = {}
    for parte in re.split(r"[;|]", texto or ""):
        if "=" in parte:
            nome, n = parte.rsplit("=", 1)
            if nome.strip() and n.strip().isdigit():
                resultado[nome.strip()] = int(n.strip())
    return resultado
