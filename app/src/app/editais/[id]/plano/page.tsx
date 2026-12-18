import Link from "next/link";
import { notFound } from "next/navigation";
import PlanoEstudos from "@/components/PlanoEstudos";
import { buscarEdital } from "@/lib/dados";

export const dynamic = "force-dynamic";

export default async function PaginaPlano({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const edital = await buscarEdital(id);
  if (!edital) notFound();
  return (
    <div className="space-y-5">
      <div>
        <Link href={`/editais/${id}`} className="text-sm text-marca">
          ← {edital.nome}
        </Link>
        <h1 className="mt-1 font-serif text-2xl font-bold">Plano de estudos</h1>
        <p className="text-sm text-black/60">{[edital.cargo, edital.banca].filter(Boolean).join(" · ")}</p>
      </div>
      <PlanoEstudos edital={edital} />
    </div>
  );
}
