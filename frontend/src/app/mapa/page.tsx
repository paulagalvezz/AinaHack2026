import type { Metadata } from "next";
import { ExecutionMap } from "./ExecutionMap";

export const metadata: Metadata = {
  title: "Mapa de ejecución · AinaHack",
  description: "Explora los pasos del proyecto y las llamadas a los modelos de AinaKIT.",
};

export default function Page() {
  return <ExecutionMap />;
}
