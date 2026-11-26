import type { Metadata } from "next";
import "./globals.css";
import { SidebarNav } from "@/components/SidebarNav";

export const metadata: Metadata = {
  title: "GrowwPulse AI — Stock Analysis & AI Telegram Alerts",
  description:
    "Upload Groww Excel reports, track best buy prices, analyze with AI, and get live Telegram alerts.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full">
      <body className="h-full bg-[#090d16] text-slate-100 antialiased overflow-hidden">
        <div className="h-screen w-screen flex flex-col md:flex-row overflow-hidden">
          <SidebarNav />
          <main className="flex-1 min-w-0 h-full overflow-y-auto">
            <div className="max-w-7xl w-full mx-auto p-4 sm:p-6 lg:p-8 pb-16">
              {children}
            </div>
          </main>
        </div>
      </body>
    </html>
  );
}

