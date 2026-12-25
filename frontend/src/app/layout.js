import localFont from "next/font/local";
import { I18nProvider } from "@/i18n/I18nProvider";
import "./globals.css";

// The fonts are part of the project, so a build needs no internet and visitors' browsers ask no other company for them.
const barlowCondensed = localFont({
  variable: "--font-display",
  src: [
    { path: "../fonts/b600.woff2", weight: "600" },
    { path: "../fonts/b700.woff2", weight: "700" },
    { path: "../fonts/b800.woff2", weight: "800" },
  ],
});

const plusJakartaSans = localFont({
  variable: "--font-sans",
  src: [
    { path: "../fonts/p400.woff2", weight: "400" },
    { path: "../fonts/p500.woff2", weight: "500" },
    { path: "../fonts/p600.woff2", weight: "600" },
    { path: "../fonts/p700.woff2", weight: "700" },
  ],
});

const hindSiliguri = localFont({
  variable: "--font-bengali",
  src: [
    { path: "../fonts/h400.woff2", weight: "400" },
    { path: "../fonts/h500.woff2", weight: "500" },
    { path: "../fonts/h600.woff2", weight: "600" },
    { path: "../fonts/h700.woff2", weight: "700" },
  ],
  preload: false,
});

// Runs before the first paint, so a Bangla reader never sees a flash of English.
const LANGUAGE_BOOT = `try{if(localStorage.getItem("medinexa_language")==="bn"){var r=document.documentElement;r.lang="bn";r.setAttribute("data-language-pending","");setTimeout(function(){r.removeAttribute("data-language-pending")},2500)}}catch(e){}`;

export const metadata = {
  title: "Medinexa AI — Smarter Healthcare. Right When You Need It.",
  description:
    "Explore healthcare information and find hospitals near you with Medinexa AI.",
};

export default function RootLayout({ children }) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${barlowCondensed.variable} ${plusJakartaSans.variable} ${hindSiliguri.variable} scroll-smooth antialiased`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: LANGUAGE_BOOT }} />
      </head>
      <body className="min-h-screen bg-[#F4D8CC] font-sans text-[#111111] selection:bg-[#E9432E] selection:text-white">
        <I18nProvider>{children}</I18nProvider>
      </body>
    </html>
  );
}
