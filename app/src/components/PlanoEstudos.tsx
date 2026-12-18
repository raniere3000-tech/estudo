"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { lerHistorico } from "@/lib/historico";
import { montarPlano, type ItemPlano } from "@/lib/plano";
import type { Edital } from "@/lib/tipos";

const hoje = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
const somarDias = (s: string, dias: number) => {
  const d = new Date(s + "T12:00:00");
  d.setDate(d.getDate() + dias);
  return d.toISOString().slice(0, 10);
};
const br = (s: string) => new Date(s + "T12:00:00").toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" });
const horasTxt = (h: number) => (h % 1 ? `${Math.floor(h)}h30` : `${h}h`).replace(/^0h30$/, "30 min");

const corTipo: Record<ItemPlano["tipo"], string> = {
  estudo: "bg-marca/10 text-marca-escura",
  revisao: "bg-sky-100 text-sky-900",
  simulado: "bg-erro/10 text-erro",
  questoes: "bg-amber-100 text-amber-900",
};
const rotuloTipo: Record<ItemPlano["tipo"], string> = { estudo: "Estudo", revisao: "Revisão", simulado: "Simulado", questoes: "Questões" };

type Config = { inicio: string; prova: string; horasSemana: number };

export default function PlanoEstudos({ edital }: { edital: Edital }) {
  const chave = `estudo:plano:${edital.id}`;
  const [config, setConfig] = useState<Config | null>(null);
  const [feitos, setFeitos] = useState<Record<string, boolean>>({});
  const [desempenho, setDesempenho] = useState<Record<string, { acertos: number; total: number }>>({});

  useEffect(() => {
    let salvo: { config?: Config; feitos?: Record<string, boolean> } = {};
    try {
      salvo = JSON.parse(localStorage.getItem(chave) ?? "{}");
    } catch {
      /* sem armazenamento */
    }
    const inicio = hoje();
    setConfig(salvo.config ?? { inicio, prova: edital.data_prova ?? somarDias(inicio, 56), horasSemana: 12 });
    setFeitos(salvo.feitos ?? {});
    const d: Record<string, { acertos: number; total: number }> = {};
    for (const r of lerHistorico()) {
      if (!r.assunto) continue;
      d[r.assunto] ??= { acertos: 0, total: 0 };
      d[r.assunto].total++;
      if (r.acertou) d[r.assunto].acertos++;
    }
    setDesempenho(d);
  }, [chave, edital.data_prova]);

  useEffect(() => {
    if (!config) return;
    try {
      localStorage.setItem(chave, JSON.stringify({ config, feitos }));
    } catch {
      /* sem armazenamento */
    }
  }, [chave, config, feitos]);

  const plano = useMemo(
    () =>
      config &&
      montarPlano({
        topicos: edital.topicos,
        distribuicao: edital.distribuicao,
        inicio: config.inicio,
        prova: config.prova,
        horasSemana: config.horasSemana,
        desempenho,
        temSimulado: edital.simulados.length > 0,
      }),
    [config, edital, desempenho],
  );

  if (!config || !plano) return null;
  const todos = plano.semanas.flatMap((s) => s.itens);
  const concluidos = todos.filter((i) => feitos[i.id]).length;
  const pct = todos.length ? Math.round((100 * concluidos) / todos.length) : 0;
  const semanaAtual = plano.semanas.find((s) => hoje() >= s.inicio && hoje() <= s.fim)?.numero;

  return (
    <div className="space-y-5">
      <form className="cartao grid gap-3 sm:grid-cols-3" onSubmit={(e) => e.preventDefault()}>
        <label className="space-y-1 text-xs font-medium text-black/70">
          Começar em
          <input type="date" className="w-full rounded-md border border-black/15 bg-white px-3 py-2 text-sm" value={config.inicio}
            onChange={(e) => e.target.value && setConfig({ ...config, inicio: e.target.value })} />
        </label>
        <label className="space-y-1 text-xs font-medium text-black/70">
          Data da prova
          <input type="date" className="w-full rounded-md border border-black/15 bg-white px-3 py-2 text-sm" value={config.prova}
            onChange={(e) => e.target.value && setConfig({ ...config, prova: e.target.value })} />
        </label>
        <label className="space-y-1 text-xs font-medium text-black/70">
          Horas de estudo por semana
          <input type="number" min={1} max={80} value={config.horasSemana}
            onChange={(e) => setConfig({ ...config, horasSemana: Math.min(80, Math.max(1, Number(e.target.value) || 1)) })} />
        </label>
      </form>

      {plano.avisos.map((a) => (
        <p key={a} className="rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-900">{a}</p>
      ))}

      {plano.semanas.length > 0 && (
        <div className="cartao space-y-2">
          <div className="flex flex-wrap justify-between gap-2 text-sm">
            <span><b>{plano.semanas.length}</b> semanas · <b>{plano.diasAteProva}</b> dias até a prova · <b>{Math.round(plano.horasTotais)}</b> h planejadas</span>
            <span className="font-semibold">{pct}% concluído</span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-black/5">
            <div className="h-full bg-marca" style={{ width: `${pct}%` }} />
          </div>
          <p className="text-xs text-black/55">
            A ordem segue o peso de cada disciplina na prova e o ranking da banca. Assuntos em que você erra muito ganham mais tempo.
            O progresso fica salvo neste navegador.
          </p>
        </div>
      )}

      {plano.semanas.map((s) => {
        const horas = s.itens.reduce((a, i) => a + i.horas, 0);
        return (
          <section key={s.numero} className={`cartao space-y-3 ${s.numero === semanaAtual ? "ring-2 ring-marca" : ""}`}>
            <header className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="font-semibold">
                {s.retaFinal ? "Reta final" : `Semana ${s.numero}`}
                {s.numero === semanaAtual && <span className="ml-2 rounded bg-marca px-1.5 py-0.5 text-xs text-white">esta semana</span>}
              </h2>
              <span className="text-xs text-black/60">{br(s.inicio)} a {br(s.fim)} · {horasTxt(horas)}</span>
            </header>
            <ul className="space-y-2">
              {s.itens.map((i) => (
                <li key={i.id} className={`flex items-start gap-3 rounded-lg border border-black/10 px-3 py-2 ${feitos[i.id] ? "opacity-55" : ""}`}>
                  <input type="checkbox" className="mt-1 h-4 w-4 shrink-0 accent-[#1f6f5c]" checked={!!feitos[i.id]}
                    onChange={(e) => setFeitos({ ...feitos, [i.id]: e.target.checked })} aria-label={`Concluir: ${i.titulo}`} />
                  <div className="min-w-0 flex-1 space-y-1">
                    <p className={`text-sm leading-snug ${feitos[i.id] ? "line-through" : ""}`}>{i.titulo}</p>
                    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-black/60">
                      <span className={`rounded px-1.5 py-0.5 font-semibold ${corTipo[i.tipo]}`}>{rotuloTipo[i.tipo]}</span>
                      {i.disciplina && <span>{i.disciplina}</span>}
                      {i.chance === "alta" && <span className="font-semibold text-erro">chance alta</span>}
                      <span>· {horasTxt(i.horas)}</span>
                      {i.assunto && (
                        <Link className="text-marca underline" href={`/questoes?assunto=${encodeURIComponent(i.assunto)}`}>questões</Link>
                      )}
                      {i.tipo === "simulado" && (
                        <Link className="text-marca underline" href={`/editais/${edital.id}/simulado`}>abrir simulado</Link>
                      )}
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
