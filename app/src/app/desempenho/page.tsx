"use client";

import { useEffect, useState } from "react";
import { lerHistorico, limparHistorico, type Resposta } from "@/lib/historico";

type Linha = { nome: string; total: number; acertos: number };

function agrupar(lista: Resposta[], chave: (r: Resposta) => string | null): Linha[] {
  const m = new Map<string, Linha>();
  for (const r of lista) {
    const nome = chave(r) ?? "Sem classificação";
    const l = m.get(nome) ?? { nome, total: 0, acertos: 0 };
    l.total++;
    if (r.acertou) l.acertos++;
    m.set(nome, l);
  }
  return [...m.values()].sort((a, b) => b.total - a.total);
}

function Tabela({ titulo, linhas }: { titulo: string; linhas: Linha[] }) {
  return (
    <section className="cartao space-y-3">
      <h2 className="font-semibold">{titulo}</h2>
      <ul className="space-y-3">
        {linhas.map((l) => {
          const pct = Math.round((100 * l.acertos) / l.total);
          return (
            <li key={l.nome} className="space-y-1">
              <div className="flex justify-between gap-3 text-sm">
                <span className="leading-snug">{l.nome}</span>
                <span className="shrink-0 text-black/60">
                  {l.acertos}/{l.total} · <b className={pct >= 70 ? "text-acerto" : pct < 50 ? "text-erro" : ""}>{pct}%</b>
                </span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-erro/15">
                <div className="h-full bg-acerto" style={{ width: `${pct}%` }} />
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

export default function PaginaDesempenho() {
  const [lista, setLista] = useState<Resposta[] | null>(null);
  useEffect(() => setLista(lerHistorico()), []);

  if (lista === null) return null;
  const acertos = lista.filter((r) => r.acertou).length;

  return (
    <div className="space-y-5">
      <h1 className="font-serif text-2xl font-bold">Meu desempenho</h1>
      {lista.length === 0 ? (
        <p className="cartao">Você ainda não respondeu nenhuma questão.</p>
      ) : (
        <>
          <div className="grid grid-cols-3 gap-3">
            {[
              ["Respondidas", lista.length],
              ["Acertos", acertos],
              ["Aproveitamento", `${Math.round((100 * acertos) / lista.length)}%`],
            ].map(([r, v]) => (
              <div key={r} className="cartao p-4 text-center">
                <p className="text-2xl font-bold">{v}</p>
                <p className="text-xs text-black/60">{r}</p>
              </div>
            ))}
          </div>
          <Tabela titulo="Por disciplina" linhas={agrupar(lista, (r) => r.disciplina)} />
          <Tabela titulo="Por assunto" linhas={agrupar(lista, (r) => r.assunto)} />
          <p className="text-xs text-black/50">
            O histórico fica salvo neste navegador.{" "}
            <button
              className="underline"
              onClick={() => {
                if (confirm("Apagar todo o histórico de respostas deste navegador?")) {
                  limparHistorico();
                  setLista([]);
                }
              }}
            >
              Apagar histórico
            </button>
          </p>
        </>
      )}
    </div>
  );
}
