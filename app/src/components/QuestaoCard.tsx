"use client";

import { useState } from "react";
import type { Questao } from "@/lib/tipos";
import { registrarResposta } from "@/lib/historico";

type Props = {
  questao: Questao;
  indice?: number;
  /** No simulado o gabarito só aparece no fim: o card apenas avisa a escolha. */
  modoSimulado?: boolean;
  respostaSimulado?: string | null;
  onEscolher?: (letra: string) => void;
  mostrarResultado?: boolean;
};

export default function QuestaoCard({ questao: q, indice, modoSimulado, respostaSimulado, onEscolher, mostrarResultado }: Props) {
  const [escolha, setEscolha] = useState<string | null>(null);
  const [respondida, setRespondida] = useState(false);

  const opcoes =
    q.tipo === "certo_errado"
      ? [
          { letra: "C", texto: "Certo" },
          { letra: "E", texto: "Errado" },
        ]
      : q.alternativas;

  const marcada = modoSimulado ? respostaSimulado ?? null : escolha;
  const revelar = modoSimulado ? !!mostrarResultado : respondida;

  function responder() {
    if (!escolha || !q.gabarito) return;
    setRespondida(true);
    registrarResposta({
      questaoId: q.id,
      disciplina: q.disciplina,
      assunto: q.assunto,
      banca: q.banca,
      resposta: escolha,
      acertou: escolha === q.gabarito,
    });
  }

  function cor(letra: string) {
    if (!revelar) return letra === marcada ? "border-marca bg-marca/5" : "border-black/10 hover:bg-black/[.03]";
    if (letra === q.gabarito) return "border-acerto bg-acerto/10";
    if (letra === marcada) return "border-erro bg-erro/10";
    return "border-black/10 opacity-70";
  }

  return (
    <article className="cartao space-y-4">
      <header className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-black/60">
        {indice !== undefined && <span className="font-bold text-tinta">Questão {indice}</span>}
        <span className="font-semibold text-marca">{q.banca}</span>
        <span>{q.ano}</span>
        <span>{q.orgao}</span>
        <span>{q.cargo}</span>
        {q.anulada && <span className="rounded bg-black/10 px-1.5 py-0.5 font-semibold">Anulada</span>}
      </header>
      {(q.disciplina || q.assunto) && (
        <p className="text-xs text-black/60">
          {q.disciplina}
          {q.assunto && <> · {q.assunto}</>}
        </p>
      )}
      <p className="enunciado">{q.enunciado}</p>
      <ul className="space-y-2">
        {opcoes.map((a) => (
          <li key={a.letra}>
            <button
              type="button"
              disabled={revelar || q.anulada}
              onClick={() => (modoSimulado ? onEscolher?.(a.letra) : setEscolha(a.letra))}
              className={`flex w-full items-start gap-3 rounded-lg border px-3 py-2.5 text-left transition ${cor(a.letra)}`}
            >
              <span className="mt-px inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-current text-xs font-bold">
                {a.letra}
              </span>
              <span className="text-[0.95rem] leading-snug">{a.texto}</span>
            </button>
          </li>
        ))}
      </ul>
      {!modoSimulado && (
        <footer className="flex items-center gap-3">
          {!respondida ? (
            <button className="botao" disabled={!escolha || !q.gabarito || q.anulada} onClick={responder}>
              Responder
            </button>
          ) : (
            <p className={`text-sm font-semibold ${escolha === q.gabarito ? "text-acerto" : "text-erro"}`}>
              {escolha === q.gabarito ? "Você acertou!" : `Você errou. Gabarito: ${q.gabarito}`}
            </p>
          )}
          {!q.gabarito && !q.anulada && <span className="text-xs text-black/50">Sem gabarito cadastrado</span>}
        </footer>
      )}
    </article>
  );
}
