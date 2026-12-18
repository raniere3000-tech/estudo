/**
 * Monta o plano de estudos semanal de um edital.
 *
 * Prioridade de cada tópico = peso da disciplina na prova (quadro de provas)
 *                            × peso do tópico no ranking da banca
 *                            × ajuste pelo seu desempenho nas questões daquele assunto.
 * As horas de estudo são divididas por essa prioridade (mínimo de 30 min por tópico),
 * na ordem do mais importante para o menos importante. A partir da 2ª semana, parte do
 * tempo vai para revisão espaçada (tópicos vistos 1 e 3 semanas antes). Com 3 semanas
 * ou mais, a última é a reta final: simulado do cargo e revisão dos tópicos de chance alta.
 */

import type { Topico } from "./tipos";

export type TipoItem = "estudo" | "revisao" | "simulado" | "questoes";

export type ItemPlano = {
  id: string;
  tipo: TipoItem;
  titulo: string;
  disciplina: string | null;
  assunto: string | null;
  horas: number;
  chance: Topico["chance"];
};

export type SemanaPlano = {
  numero: number;
  inicio: string; // AAAA-MM-DD
  fim: string;
  retaFinal: boolean;
  itens: ItemPlano[];
};

export type EntradaPlano = {
  topicos: Topico[];
  distribuicao: Record<string, number>;
  inicio: string; // AAAA-MM-DD
  prova: string; // AAAA-MM-DD
  horasSemana: number;
  /** assunto -> { acertos, total } vindo do histórico de respostas */
  desempenho?: Record<string, { acertos: number; total: number }>;
  temSimulado?: boolean;
};

export type Plano = {
  semanas: SemanaPlano[];
  diasAteProva: number;
  horasTotais: number;
  avisos: string[];
};

const DIA = 86_400_000;
const MINIMO = 0.5;

function data(s: string) {
  const [a, m, d] = s.split("-").map(Number);
  return Date.UTC(a, m - 1, d);
}
function texto(ms: number) {
  return new Date(ms).toISOString().slice(0, 10);
}
function meiaHora(h: number) {
  return Math.max(MINIMO, Math.round(h * 2) / 2);
}
function normalizar(s: string) {
  return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
}

/** Peso de cada disciplina na prova: pelo quadro de provas, ou pelo nº de tópicos. */
export function pesoDisciplinas(topicos: Topico[], distribuicao: Record<string, number>): Record<string, number> {
  const disciplinas = [...new Set(topicos.map((t) => t.disciplina))];
  const quadro = Object.entries(distribuicao ?? {});
  const pesos: Record<string, number> = {};
  if (quadro.length) {
    for (const d of disciplinas) {
      const nd = normalizar(d);
      const achado = quadro.find(([nome]) => {
        const n = normalizar(nome);
        return n === nd || n.includes(nd) || nd.includes(n);
      });
      pesos[d] = achado ? achado[1] : 0;
    }
    // Disciplina do conteúdo programático que não aparece no quadro: peso mínimo, mas não zero
    const menor = Math.min(...Object.values(pesos).filter((v) => v > 0), Infinity);
    for (const d of disciplinas) if (!pesos[d]) pesos[d] = Number.isFinite(menor) ? menor / 2 : 1;
  } else {
    for (const t of topicos) pesos[t.disciplina] = (pesos[t.disciplina] ?? 0) + 1;
  }
  const soma = Object.values(pesos).reduce((a, b) => a + b, 0) || 1;
  for (const d of disciplinas) pesos[d] /= soma;
  return pesos;
}

export function fatorDesempenho(d?: { acertos: number; total: number }): number {
  if (!d || d.total < 3) return 1;
  const taxa = d.acertos / d.total;
  if (taxa < 0.5) return 1.4;
  if (taxa < 0.7) return 1.2;
  if (taxa >= 0.85 && d.total >= 5) return 0.8;
  return 1;
}

export function montarPlano(e: EntradaPlano): Plano {
  const avisos: string[] = [];
  const inicio = data(e.inicio);
  const prova = data(e.prova);
  const diasAteProva = Math.round((prova - inicio) / DIA);
  if (!e.topicos.length) return { semanas: [], diasAteProva, horasTotais: 0, avisos: ["O edital ainda não tem tópicos."] };
  if (diasAteProva < 1) return { semanas: [], diasAteProva, horasTotais: 0, avisos: ["A data da prova precisa ser depois da data de início."] };

  const nSemanas = Math.max(1, Math.ceil(diasAteProva / 7));
  const temRetaFinal = nSemanas >= 3;
  const semanasEstudo = temRetaFinal ? nSemanas - 1 : nSemanas;
  const horas = Math.max(1, e.horasSemana);

  // Capacidade de estudo de cada semana (a 1ª não tem revisão; a última pode ser incompleta)
  const capacidade = Array.from({ length: semanasEstudo }, (_, i) => {
    const diasNaSemana = Math.min(7, diasAteProva - i * 7);
    const base = (horas * diasNaSemana) / 7;
    return i === 0 ? base : base * 0.75;
  });
  const horasEstudo = capacidade.reduce((a, b) => a + b, 0);

  // Prioridade e horas de cada tópico
  const pesosDisc = pesoDisciplinas(e.topicos, e.distribuicao);
  const comPrioridade = e.topicos.map((t) => ({
    t,
    prioridade: pesosDisc[t.disciplina] * Math.max(Number(t.peso) || 0, 1) * fatorDesempenho(e.desempenho?.[t.topico]),
  }));
  const somaPrioridade = comPrioridade.reduce((a, x) => a + x.prioridade, 0) || 1;
  const fila = comPrioridade
    .map((x) => ({ ...x, horas: meiaHora((x.prioridade / somaPrioridade) * horasEstudo) }))
    .sort((a, b) => b.prioridade - a.prioridade);

  const necessario = fila.reduce((a, x) => a + x.horas, 0);
  if (necessario > horasEstudo * 1.15) {
    avisos.push(
      `Pouco tempo para o edital inteiro: seriam necessárias cerca de ${Math.round(necessario)} h e há ${Math.round(horasEstudo)} h. ` +
        "Os tópicos menos cobrados ficaram para o fim; aumente as horas por semana se puder.",
    );
  }

  // Distribui os tópicos pelas semanas, dividindo os que não cabem
  const semanas: SemanaPlano[] = Array.from({ length: nSemanas }, (_, i) => ({
    numero: i + 1,
    inicio: texto(inicio + i * 7 * DIA),
    fim: texto(Math.min(inicio + (i * 7 + 6) * DIA, prova - DIA)),
    retaFinal: temRetaFinal && i === nSemanas - 1,
    itens: [],
  }));
  const vistoNaSemana: Map<number, Topico[]> = new Map();
  // Cada semana percorre a fila por prioridade e dá a cada tópico no máximo metade da
  // semana (mín. 2h); o que sobrar dele continua na semana seguinte.
  const pendentes = fila.map((x) => ({ ...x, resta: x.horas, partes: [] as { semana: number; horas: number }[] }));
  for (let s = 0; s < semanasEstudo; s++) {
    let livre = capacidade[s];
    const maxBloco = Math.max(2, Math.round(capacidade[s]) / 2);
    for (const x of pendentes) {
      if (livre < MINIMO / 2) break;
      if (x.resta <= 0) continue;
      const agora = Math.min(x.resta, maxBloco, Math.max(MINIMO, Math.round(livre * 2) / 2));
      x.partes.push({ semana: s, horas: agora });
      x.resta -= agora;
      livre -= agora;
    }
  }
  for (const x of pendentes) {
    // Não coube: entra na última semana de estudo como leitura rápida
    if (!x.partes.length) x.partes.push({ semana: semanasEstudo - 1, horas: MINIMO });
    const total = x.partes.length;
    x.partes.forEach((p, i) => {
      semanas[p.semana].itens.push({
        id: `e-${x.t.id}-${i + 1}`,
        tipo: "estudo",
        titulo: total > 1 ? `${x.t.topico} (parte ${i + 1} de ${total})` : x.t.topico,
        disciplina: x.t.disciplina,
        assunto: x.t.topico,
        horas: p.horas,
        chance: x.t.chance,
      });
    });
    const ultima = x.partes[x.partes.length - 1].semana;
    vistoNaSemana.set(ultima, [...(vistoNaSemana.get(ultima) ?? []), x.t]);
  }

  // Revisão espaçada: tópicos vistos 1 e 3 semanas antes
  for (let i = 1; i < semanasEstudo; i++) {
    let orcamento = (horas * Math.min(7, diasAteProva - i * 7)) / 7 * 0.25;
    const candidatos = [...(vistoNaSemana.get(i - 1) ?? []), ...(vistoNaSemana.get(i - 3) ?? [])];
    for (const t of candidatos) {
      if (orcamento < MINIMO) break;
      semanas[i].itens.push({
        id: `r-${t.id}-w${i + 1}`,
        tipo: "revisao",
        titulo: `Revisar e fazer questões: ${t.topico}`,
        disciplina: t.disciplina,
        assunto: t.topico,
        horas: MINIMO,
        chance: t.chance,
      });
      orcamento -= MINIMO;
    }
  }

  // Reta final
  const final = semanas[nSemanas - 1];
  if (temRetaFinal) {
    const horasFinal = (horas * Math.min(7, diasAteProva - (nSemanas - 1) * 7)) / 7;
    let orcamento = horasFinal;
    if (e.temSimulado) {
      final.itens.push({ id: "simulado-final", tipo: "simulado", titulo: "Simulado do cargo (com tempo de prova)", disciplina: null, assunto: null, horas: Math.min(4, meiaHora(horasFinal / 3)), chance: null });
      orcamento -= final.itens[0].horas;
    }
    final.itens.push({ id: "erradas-final", tipo: "questoes", titulo: "Refazer as questões que você errou", disciplina: null, assunto: null, horas: Math.min(2, meiaHora(orcamento / 4)), chance: null });
    orcamento -= final.itens[final.itens.length - 1].horas;
    const altas = fila.filter((x) => x.t.chance === "alta").map((x) => x.t);
    for (const t of altas.length ? altas : fila.slice(0, 5).map((x) => x.t)) {
      if (orcamento < MINIMO) break;
      final.itens.push({ id: `rf-${t.id}`, tipo: "revisao", titulo: `Revisão final: ${t.topico}`, disciplina: t.disciplina, assunto: t.topico, horas: MINIMO, chance: t.chance });
      orcamento -= MINIMO;
    }
  } else if (e.temSimulado) {
    final.itens.push({ id: "simulado-final", tipo: "simulado", titulo: "Simulado do cargo", disciplina: null, assunto: null, horas: 2, chance: null });
    avisos.push("Com menos de 3 semanas não há reta final separada: o simulado entrou na última semana.");
  }

  const horasTotais = semanas.reduce((a, w) => a + w.itens.reduce((b, i) => b + i.horas, 0), 0);
  return { semanas, diasAteProva, horasTotais, avisos };
}
