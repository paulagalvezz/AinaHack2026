"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useSyncExternalStore } from "react";

import * as api from "./api";
import { pujaParaulesConvidat } from "./colleccio";
import { pujaProgresConvidat } from "./progres";
import {
  canviaSessio,
  estatSessio,
  estatSessioServidor,
  refrescaResum,
  subscriuSessio,
} from "./sessioEstat";

interface ValorSessio {
  usuari: api.Usuari | null;
  resum: api.Resum | null;
  carregant: boolean;
  entra: (email: string, contrasenya: string) => Promise<void>;
  registra: (nom: string, email: string, contrasenya: string, idioma: string) => Promise<void>;
  actualitza: (canvis: { nom?: string; idioma?: string }) => Promise<void>;
  surt: () => Promise<void>;
  refresca: () => Promise<void>;
}

const ContextSessio = createContext<ValorSessio | null>(null);

async function obre(usuari: api.Usuari): Promise<void> {
  await Promise.all([pujaProgresConvidat(), pujaParaulesConvidat()]);
  canviaSessio({ usuari, carregant: false });
  await refrescaResum();
}

export function SessioProvider({ children }: { children: React.ReactNode }) {
  const { usuari, resum, carregant, avis } = useSyncExternalStore(
    subscriuSessio,
    estatSessio,
    estatSessioServidor,
  );

  useEffect(() => {
    api
      .obteJo()
      .then(async (jo) => {
        canviaSessio({ usuari: jo });
        await refrescaResum();
      })
      .catch(() => canviaSessio({ usuari: null, resum: null }))
      .finally(() => canviaSessio({ carregant: false }));
  }, []);

  useEffect(() => {
    const alTornar = () => {
      if (document.visibilityState === "visible" && estatSessio().usuari) void refrescaResum();
    };
    window.addEventListener("focus", alTornar);
    document.addEventListener("visibilitychange", alTornar);
    return () => {
      window.removeEventListener("focus", alTornar);
      document.removeEventListener("visibilitychange", alTornar);
    };
  }, []);

  useEffect(() => {
    if (!avis) return;
    const temporitzador = setTimeout(() => canviaSessio({ avis: null }), 2500);
    return () => clearTimeout(temporitzador);
  }, [avis]);

  const entra = useCallback(async (email: string, contrasenya: string) => {
    await obre(await api.entra(email, contrasenya));
  }, []);

  const registra = useCallback(async (nom: string, email: string, contrasenya: string, idioma: string) => {
    await obre(await api.registra(nom, email, contrasenya, idioma));
  }, []);

  const actualitza = useCallback(async (canvis: { nom?: string; idioma?: string }) => {
    canviaSessio({ usuari: await api.actualitzaJo(canvis) });
  }, []);

  const surt = useCallback(async () => {
    try {
      await api.surt();
    } finally {
      canviaSessio({ usuari: null, resum: null });
    }
  }, []);

  const valor = useMemo<ValorSessio>(
    () => ({ usuari, resum, carregant, entra, registra, actualitza, surt, refresca: refrescaResum }),
    [usuari, resum, carregant, entra, registra, actualitza, surt],
  );

  return (
    <ContextSessio.Provider value={valor}>
      {children}
      {avis ? (
        <div key={avis.numero} className="avis-punts" role="status">
          {avis.text}
        </div>
      ) : null}
    </ContextSessio.Provider>
  );
}

export function useSessio(): ValorSessio {
  const valor = useContext(ContextSessio);
  if (!valor) throw new Error("useSessio s'ha de fer servir dins de SessioProvider");
  return valor;
}
