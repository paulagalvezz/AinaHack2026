import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

import { SessioProvider } from "@/lib/sessio";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Aprèn català amb vídeos",
  description: "Mira vídeos en català amb la transcripció al costat i entén cada paraula.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ca" className={`${geistSans.variable} ${geistMono.variable}`}>
      <body>
        <SessioProvider>{children}</SessioProvider>
      </body>
    </html>
  );
}
