import Link from "next/link";
import { ArrowRight, Plus } from "lucide-react";

export default function CtaAndFooter() {
  return (
    <>
      {/* Patient-Focused Call-To-Action */}
      <section id="cta" className="bg-[#F8F7F4] px-6 py-20 lg:px-12">
        <div className="mx-auto max-w-7xl overflow-hidden rounded-[2.5rem] bg-[#111111] px-8 py-14 text-white shadow-xl sm:px-14 lg:flex lg:items-center lg:justify-between lg:py-16">
          <div className="max-w-2xl">
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#FF6333]">
              Ready When You Are
            </p>
            <h2 className="font-editorial mt-3 text-4xl font-extrabold uppercase leading-[0.98] text-white sm:text-5xl">
              TAKE THE NEXT STEP TOWARD
              <span className="block text-[#FF6333]">INFORMED CARE TODAY.</span>
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-white/75 sm:text-base">
              Start with our AI Healthcare Assistant, search doctors by
              specialty and location, or locate blood donors in your area.
            </p>
          </div>

          <div className="mt-8 flex flex-wrap gap-4 lg:mt-0 lg:shrink-0">
            <Link
              href="/register"
              className="inline-flex items-center gap-2 rounded-full bg-[#E9432E] px-7 py-3.5 text-sm font-semibold text-white transition-all hover:bg-[#FF6333]"
            >
              Get Started
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <Link
              href="/login"
              className="inline-flex items-center rounded-full border border-white/25 px-7 py-3.5 text-sm font-semibold text-white transition-colors hover:border-white hover:bg-white/10"
            >
              Patient Login
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-black/5 bg-[#FFFFFF] px-6 py-14 lg:px-12">
        <div className="mx-auto max-w-7xl">
          <div className="grid gap-10 md:grid-cols-12">
            <div className="md:col-span-5">
              <Link href="#home" className="inline-flex items-center gap-2.5">
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#E9432E] text-white">
                  <Plus className="h-4 w-4 stroke-[2.75]" aria-hidden="true" />
                </span>
                <span className="font-editorial text-2xl font-extrabold tracking-tight text-[#111111]">
                  Doctor <span className="text-[#E9432E]">SphareAi</span>
                </span>
              </Link>
              <p className="mt-4 max-w-sm text-sm leading-relaxed text-[#666666]">
                Helping patients explore healthcare information, discover
                doctors near them, and find potential blood donors with clarity.
              </p>
            </div>

            <div className="md:col-span-3">
              <h3 className="text-xs font-bold uppercase tracking-[0.16em] text-[#111111]">
                Services
              </h3>
              <ul className="mt-4 space-y-2.5 text-sm text-[#666666]">
                <li>
                  <Link href="#ai-assistant" className="hover:text-[#E9432E]">
                    AI Healthcare Assistant
                  </Link>
                </li>
                <li>
                  <Link href="#doctor-search" className="hover:text-[#E9432E]">
                    Find a Doctor
                  </Link>
                </li>
                <li>
                  <Link href="#blood-donors" className="hover:text-[#E9432E]">
                    Blood Donor Search
                  </Link>
                </li>
              </ul>
            </div>

            <div className="md:col-span-4">
              <h3 className="text-xs font-bold uppercase tracking-[0.16em] text-[#111111]">
                Platform Note
              </h3>
              <p className="mt-4 text-xs leading-relaxed text-[#666666]">
                Doctor SphareAi provides general healthcare information and
                service discovery tools. In case of a medical emergency, please
                contact local emergency services or visit the nearest hospital.
              </p>
            </div>
          </div>

          <div className="mt-12 flex flex-col items-start justify-between gap-4 border-t border-black/5 pt-6 text-xs text-[#666666] sm:flex-row sm:items-center">
            <p>© 2026 Doctor SphareAi. All rights reserved.</p>
            <div className="flex gap-6">
              <Link href="#home" className="hover:text-[#E9432E]">
                Home
              </Link>
              <Link href="#healthcare-feature" className="hover:text-[#E9432E]">
                About
              </Link>
              <Link href="#cta" className="hover:text-[#E9432E]">
                Get Started
              </Link>
            </div>
          </div>
        </div>
      </footer>
    </>
  );
}
