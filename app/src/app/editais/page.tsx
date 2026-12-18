import Link from "next/link";
import { listarEditais } from "@/lib/dados";

export const dynamic = "force-dynamic";

export default async function PaginaEditais() {
  const editais = await listarEditais();
  return (
    <div className="space-y-5">
      <h1 className="font-serif text-2xl font-bold">Editais analisados</h1>
      <p className="text-sm text-black/70">
        Para cada edital, o agente liga as questões de provas anteriores aos tópicos do conteúdo programático e calcula o
        peso de cada assunto, dando mais importância à banca do edital e às provas mais recentes.
      </p>
      {editais.length === 0 && <p className="cartao">Nenhum edital ainda. Rode o agente para importar um.</p>}
      <ul className="space-y-3">
        {editais.map((e) => (
          <li key={e.id}>
            <Link href={`/editais/${e.id}`} className="cartao block hover:border-marca/40">
              <p className="font-semibold">{e.nome}</p>
              <p className="text-sm text-black/60">
                {[e.banca, e.cargo, e.data_prova && `prova em ${new Date(e.data_prova + "T12:00").toLocaleDateString("pt-BR")}`]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
