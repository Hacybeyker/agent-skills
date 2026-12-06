import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Cartelera de cine: estrenos y horarios",
  description: "Los estrenos y los horarios de las salas de tu ciudad.",
  openGraph: { title: "Cartelera de cine", images: ["/og.png"] },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es">
      <body>{children}</body>
    </html>
  );
}
