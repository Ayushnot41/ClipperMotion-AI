import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import { StudioProvider } from "@/lib/store";
import "./globals.css";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
});

const jetbrainsMono = JetBrains_Mono({
  variable: "--font-jetbrains-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "ClipperMotion AI — Free AI Video Clipping & Stream Repurposing",
  description:
    "Turn long YouTube videos, live streams, Twitch, and Kick VODs into viral 1080p/2K shorts with zero watermark.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${jetbrainsMono.variable} dark h-full antialiased`}
    >
      <body className="min-h-full bg-[#09090b] font-sans text-[#fafafa]">
        <StudioProvider>{children}</StudioProvider>
      </body>
    </html>
  );
}
