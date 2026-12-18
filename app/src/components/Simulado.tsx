"use client";

import { useEffect, useMemo, useState } from "react";
import QuestaoCard from "./QuestaoCard";
import type { Questao } from "@/lib/tipos";
import { registrarResposta } from "@/lib/historico";

function formatar(segundos: number) {
  const m = Math.floor(segundos / 60);
  const s = segundos % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

export default function Simulado({ questoes, minutos }: { questoes: Questao[]; minutos: number }) {
  const [respostas, setRespostas] = useState<Record<string, string>>({});
  const [finalizado, setFinalizado] = useState(false);
  const [restante, setRestante] = useState(minutos * 60);

  useEffect(() => {
    if (!minutos || finalizado) return;
    const t = setInterval(() => setRestante((r) => Math.max(0, r - 1)), 1000);
    return () => clearInterval(t);
  }, [minutos, finalizado]);

  useEffect(() => {
    if (minutos && restante === 0 && !finalizado) finalizar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [restante]);

  const acertos = useMemo(() => questoes.filter((q) => respostas[q.id] === q.gabarito).length, [questoes, respostas]);
  const respondidas = Object.keys(respostas).length;

  function finalizar() {
    setFinalizado(true);
    for (const q of questoes) {
      const r = respostas[q.id];
      if (!r) continue;
      registrarResposta({
        questaoId: q.id,
        disciplina: q.disciplina,
        assunto: q.assunto,
        banca: q.banca,
        resposta: r,
        acertou: r === q.gabarito,
      });
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <div className="space-y-5">
      <div className="cartao sticky top-16 z-[5] flex flex-wrap items-center justify-between gap-3 py-3">
        {finalizado ? (
          <p className="font-semibold">
            Resultado: {acertos} de {questoes.length} ({Math.round((100 * acertos) / questoes.length)}%)
          </p>
        ) : (
          <p className="text-sm">
            Respondidas: <b>{respondidas}</b> de {questoes.length}
            {minutos > 0 && (
              <>
                {" "}
                · Tempo: <b className={restante < 60 ? "text-erro" : ""}>{formatar(restante)}</b>
              </>
            )}
          </p>
        )}
        {finalizado ? (
          <a href="/simulado" className="botao-claro">
            Novo simulado
          </a>
        ) : (
          <button className="botao" onClick={finalizar}>
            Finalizar
          </button>
        )}
      </div>
      {questoes.map((q, i) => (
        <QuestaoCard
          key={q.id}
          questao={q}
          indice={i + 1}
          modoSimulado
          respostaSimulado={respostas[q.id] ?? null}
          onEscolher={(l) => !finalizado && setRespostas((r) => ({ ...r, [q.id]: l }))}
          mostrarResultado={finalizado}
        />
      ))}
    </div>
  );
}
