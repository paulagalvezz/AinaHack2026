"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import { Capcalera } from "@/components/Capcalera";
import { useSessio } from "@/lib/sessio";

export function RequereixSessio({ children }: { children: React.ReactNode }) {
  const { usuari, carregant } = useSessio();
  const router = useRouter();
  const ruta = usePathname();

  useEffect(() => {
    if (!carregant && !usuari) router.replace(`/entra?seguent=${encodeURIComponent(ruta)}`);
  }, [carregant, usuari, router, ruta]);

  if (usuari) return <>{children}</>;

  return (
    <>
      <Capcalera />
      <main className="contenidor pagina">
        <div className="esquelet" style={{ height: 160 }} aria-busy="true" aria-label="Comprovant la sessió" />
      </main>
    </>
  );
}
