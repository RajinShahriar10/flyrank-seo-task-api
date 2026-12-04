import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "DecisionFlow — visual AI decision flows",
  description:
    "Design AI yes/no decision trees on a React Flow canvas and execute every node as an Inngest step.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="dark">
      <body>{children}</body>
    </html>
  );
}
