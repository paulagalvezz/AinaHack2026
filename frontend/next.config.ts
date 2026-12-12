import type { NextConfig } from "next";

// Punt crític: reescrivim /api i /media cap al backend perquè el navegador ho vegi tot
// com el mateix origen i no hi hagi CORS (CLAUDE.md §6). El vídeo passa per aquí, i el
// proxy conserva les peticions per rang (Range → 206), que és el que permet saltar.
const BACKEND = process.env.URL_BACKEND ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  // Sense la «N» de Next a la cantonada: a la demo es veu com si fos part de la interfície.
  devIndicators: false,
  async rewrites() {
    return [
      { source: "/api/:ruta*", destination: `${BACKEND}/api/:ruta*` },
      { source: "/media/:ruta*", destination: `${BACKEND}/media/:ruta*` },
    ];
  },
};

export default nextConfig;
