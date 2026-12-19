import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Pune FloodLens AI — Wakad Urban Flood Intelligence",
  description:
    "Civic-tech decision-support platform for Pimpri-Chinchwad Municipal Corporation (PCMC), focused on Wakad.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased selection:bg-blue-600 selection:text-white">
        {children}
      </body>
    </html>
  );
}
