import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Live Companion — AI Trainer",
  description: "Live AI upskilling trainer that teaches workflows in real time.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}