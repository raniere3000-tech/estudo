import Link from "next/link";
import { notFound } from "next/navigation";
import Simulado from "@/components/Simulado";
import { buscarEdital, questoesPorIds } from "@/lib/dados";

export const dynamic = "force-dynamic";

type Props = {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

export default async function PaginaSimuladoEdital({ params, searchParams }: Props) {
  const { id } = await params;
  const sp = await searchParams;
  const edital = await buscarEdital(id);
  if (!edital) notFound();
  const sim = edital.simulados.find((s) => s.id === sp.s) ?? edital.simulados[0];
  const questoes = sim ? await questoesPorIds(sim.questoes) : [];
  const iniciar = sp.iniciar === "1";
  // Tempo de prova típico: 3 minutos por questão
  const minutos = sp.tempo === "prova" ? questoes.length * 3 : 0;

  return (
    <div className="space-y-5">
      <div>
        <Link href={`/editais/${id}`} className="text-sm text-marca">
          ← {edital.nome}
        </Link>
        <h1 className="mt-1 font-serif text-2xl font-bold">{sim?.nome ?? "Simulado do cargo"}</h1>
      </div>
      {!sim || questoes.length === 0 ? (
        <p className="cartao">Este edital ainda não tem simulado. Rode <code>agente processar</code> depois de importar as provas.</p>
      ) : !iniciar ? (
        <div className="cartao space-y-4">
          <p className="text-sm text-black/70">
            {questoes.length} questões escolhidas pelo agente seguindo o quadro de provas do edital, com mais peso para os
            assuntos que a banca mais cobra e para as provas recentes. O gabarito aparece no final.
          </p>
          {Object.keys(edital.distribuicao).length > 0 && (
            <ul className="text-sm">
              {Object.entries(edital.distribuicao).map(([d, n]) => (
                <li key={d}>
                  {d}: <b>{n}</b> {n === 1 ? "questão" : "questões"}
                </li>
              ))}
            </ul>
          )}
          <div className="flex flex-wrap gap-2">
            <Link className="botao" href={`/editais/${id}/simulado?s=${sim.id}&iniciar=1&tempo=prova`}>
              Começar com tempo de prova ({questoes.length * 3} min)
            </Link>
            <Link className="botao-claro" href={`/editais/${id}/simulado?s=${sim.id}&iniciar=1`}>
              Começar sem tempo
            </Link>
          </div>
        </div>
      ) : (
        <Simulado questoes={questoes} minutos={minutos} />
      )}
    </div>
  );
}
