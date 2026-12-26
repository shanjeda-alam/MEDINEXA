import { Barlow_Condensed, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";

const barlowCondensed = Barlow_Condensed({
  variable: "--font-display",
  subsets: ["latin"],
  weight: ["600", "700", "800"],
});

const plusJakartaSans = Plus_Jakarta_Sans({
  variable: "--font-sans",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

export const metadata = {
  title: "Doctor SphareAi — Smarter Healthcare. Right When You Need It.",
  description:
    "Explore healthcare information, discover doctors near you, and find potential blood donors with Doctor SphareAi.",
};

export default function RootLayout({ children }) {
  return (
    <html
      lang="en"
      className={`${barlowCondensed.variable} ${plusJakartaSans.variable} scroll-smooth antialiased`}
    >
      <body className="min-h-screen bg-[#F4D8CC] font-sans text-[#111111] selection:bg-[#E9432E] selection:text-white">
        {children}
      </body>
    </html>
  );
}
