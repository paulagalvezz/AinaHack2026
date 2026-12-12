"use client";

import { useEffect, useState } from "react";

import { obteIdiomesOrdenats, type IdiomaTraduccio as Idioma } from "@/lib/traduccio";

export function useIdiomes(): { idiomes: Idioma[] | null; error: string | null } {
  const [estat, setEstat] = useState<{ idiomes: Idioma[] | null; error: string | null }>({
    idiomes: null,
    error: null,
  });
  useEffect(() => {
    let viu = true;
    obteIdiomesOrdenats()
      .then((idiomes) => viu && setEstat({ idiomes, error: null }))
      .catch((e: Error) => viu && setEstat({ idiomes: null, error: e.message }));
    return () => {
      viu = false;
    };
  }, []);
  return estat;
}

interface Props {
  id: string;
  idiomes: Idioma[] | null;
  valor: string | null;
  alCanviar: (codi: string) => void;
  desactivat?: boolean;
}

export function SelectorIdioma({ id, idiomes, valor, alCanviar, desactivat }: Props) {
  return (
    <select
      id={id}
      className="camp"
      value={valor ?? ""}
      required
      disabled={desactivat || !idiomes}
      onChange={(e) => alCanviar(e.target.value)}
    >
      {idiomes ? null : <option value="">Carregant els idiomes…</option>}
      {idiomes?.map(({ codi, nom }) => (
        <option key={codi} value={codi}>
          {nom}
        </option>
      ))}
    </select>
  );
}
