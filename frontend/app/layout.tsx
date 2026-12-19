import type { Metadata } from "next";
import { Inter, Playfair_Display } from "next/font/google";
import type { ReactNode } from "react";

import Header from "@/components/Header";

import "./globals.css";

const serif = Playfair_Display({ subsets: ["latin"], variable: "--font-serif", display: "swap" });
const sans = Inter({ subsets: ["latin"], variable: "--font-sans", display: "swap" });

export const metadata: Metadata = {
  title: "EasyPay - UPI payment gateway",
  description: "Accept UPI payments in any application with a simple API and a ready-made checkout page.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className={`${serif.variable} ${sans.variable}`}>
        <Header />
        <main className="page">{children}</main>
        <footer className="site-footer">
          <div className="container">
            EasyPay is a college project demonstrating UPI payment flows. It is not a licensed payment service.
          </div>
        </footer>
      </body>
    </html>
  );
}
