import type { Metadata, Viewport } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Estudo — questões e análise de bancas",
  description: "Resolva questões de concursos e veja os assuntos que mais caem em cada edital.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#1f6f5c" };

const links = [
  { href: "/questoes", rotulo: "Questões" },
  { href: "/simulado", rotulo: "Simulado" },
  { href: "/editais", rotulo: "Editais" },
  { href: "/desempenho", rotulo: "Desempenho" },
];

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body className="min-h-screen antialiased">
        <header className="sticky top-0 z-10 border-b border-black/10 bg-papel/90 backdrop-blur">
          <nav className="mx-auto flex max-w-4xl items-center gap-1 overflow-x-auto px-4 py-3 text-sm">
            <Link href="/" className="mr-3 shrink-0 font-serif text-lg font-bold text-marca">
              Estudo
            </Link>
            {links.map((l) => (
              <Link key={l.href} href={l.href} className="shrink-0 rounded-md px-3 py-1.5 font-medium hover:bg-black/5">
                {l.rotulo}
              </Link>
            ))}
          </nav>
        </header>
        <main className="mx-auto max-w-4xl px-4 py-6">{children}</main>
      </body>
    </html>
  );
}
