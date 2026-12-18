// Rode com: node --experimental-strip-types --test tests/plano.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { montarPlano, pesoDisciplinas } from "../src/lib/plano.ts";
import type { Topico } from "../src/lib/tipos.ts";

function topicos(): Topico[] {
  const lista: Topico[] = [];
  const disc = { "Língua Portuguesa": 8, "Conhecimentos Específicos": 15, Informática: 5 };
  let ordem = 0;
  for (const [d, n] of Object.entries(disc)) {
    for (let i = 0; i < n; i++) {
      ordem++;
      const peso = 100 / n * (i === 0 ? 3 : 1) / (1 + 2 / n);
      lista.push({ id: `t${ordem}`, disciplina: d, topico: `${d} ${i + 1}`, ordem, questoes_encontradas: i === 0 ? 9 : 1, peso, chance: i === 0 ? "alta" : "media" });
    }
  }
  return lista;
}
const quadro = { "Português": 10, "Conhecimentos Específicos": 25, "Noções de Informática": 5 };

test("peso das disciplinas segue o quadro de provas, aceitando nomes parecidos", () => {
  const p = pesoDisciplinas(topicos(), quadro);
  assert.equal(Math.round(p["Conhecimentos Específicos"] * 40), 25);
  assert.ok(p["Informática"] > 0 && p["Informática"] < p["Língua Portuguesa"] * 1.01);
});

test("8 semanas: todos os tópicos entram, reta final e horas dentro do limite", () => {
  const ts = topicos();
  const p = montarPlano({ topicos: ts, distribuicao: quadro, inicio: "2026-12-21", prova: "2027-02-14", horasSemana: 12, temSimulado: true });
  assert.equal(p.semanas.length, 8);
  assert.ok(p.semanas[7].retaFinal);
  assert.equal(p.semanas[7].itens[0].tipo, "simulado");
  const estudados = new Set(p.semanas.flatMap((s) => s.itens).filter((i) => i.tipo === "estudo").map((i) => i.assunto));
  assert.equal(estudados.size, ts.length);
  for (const s of p.semanas) {
    const h = s.itens.reduce((a, i) => a + i.horas, 0);
    assert.ok(h <= 12 + 1, `semana ${s.numero} com ${h}h`);
  }
  // Primeiro tópico estudado é o de maior prioridade (alta, de Conhecimentos Específicos)
  assert.equal(p.semanas[0].itens[0].assunto, "Conhecimentos Específicos 1");
  // Revisão espaçada aparece a partir da 2ª semana
  assert.equal(p.semanas[0].itens.filter((i) => i.tipo === "revisao").length, 0);
  assert.ok(p.semanas[1].itens.some((i) => i.tipo === "revisao"));
  assert.equal(p.avisos.length, 0);
  const ids = p.semanas.flatMap((s) => s.itens.map((i) => i.id));
  assert.equal(new Set(ids).size, ids.length);
});

test("pouco tempo gera aviso, mas o plano continua", () => {
  const p = montarPlano({ topicos: topicos(), distribuicao: quadro, inicio: "2027-02-01", prova: "2027-02-14", horasSemana: 3 });
  assert.equal(p.semanas.length, 2);
  assert.ok(p.avisos.some((a) => a.includes("Pouco tempo")));
});

test("desempenho ruim num assunto aumenta o tempo dele", () => {
  const base = { topicos: topicos(), distribuicao: quadro, inicio: "2026-12-21", prova: "2027-02-14", horasSemana: 12 };
  const horas = (pl: ReturnType<typeof montarPlano>, a: string) =>
    pl.semanas.flatMap((s) => s.itens).filter((i) => i.tipo === "estudo" && i.assunto === a).reduce((x, i) => x + i.horas, 0);
  const normal = montarPlano(base);
  const ruim = montarPlano({ ...base, desempenho: { "Informática 2": { acertos: 1, total: 6 } } });
  assert.ok(horas(ruim, "Informática 2") > horas(normal, "Informática 2"));
});

test("data da prova antes do início", () => {
  const p = montarPlano({ topicos: topicos(), distribuicao: {}, inicio: "2027-03-01", prova: "2027-02-14", horasSemana: 10 });
  assert.equal(p.semanas.length, 0);
  assert.ok(p.avisos[0].includes("depois"));
});
