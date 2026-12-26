import Image from "next/image";
import Link from "next/link";
import { ArrowRight, Building2, GraduationCap, MapPin, Stethoscope } from "lucide-react";

const SEARCH_FILTERS = [
  { label: "Specialty", detail: "Cardiology, Pediatrics, Dermatology & more", icon: Stethoscope },
  { label: "Location", detail: "Division, district, or neighborhood", icon: MapPin },
  { label: "Qualifications", detail: "Degrees, fellowships & board certifications", icon: GraduationCap },
  { label: "Hospital", detail: "Clinics, diagnostic centers & hospitals", icon: Building2 },
];

export default function DoctorSearchSection() {
  return (
    <section
      id="doctor-search"
      className="bg-[#FFFFFF] px-6 py-20 lg:px-12 lg:py-28"
    >
      <div className="mx-auto grid max-w-7xl items-center gap-14 lg:grid-cols-12">
        {/* Left Illustration */}
        <div className="relative order-2 flex justify-center lg:order-1 lg:col-span-6">
          <div className="relative h-[320px] w-[320px] sm:h-[400px] sm:w-[400px]">
            <div
              aria-hidden="true"
              className="absolute -left-5 -top-5 h-[80%] w-[80%] rounded-full bg-[#E9432E]"
            />
            <div className="relative z-10 h-full w-full overflow-hidden rounded-full border-8 border-[#F8F7F4] bg-[#F8F7F4] shadow-xl">
              <Image
                src="/images/doctor-discovery.png"
                alt="Editorial illustration of doctor discovery with stethoscope, location pin, and care card"
                fill
                sizes="(max-width: 640px) 320px, 400px"
                className="object-cover"
              />
            </div>
          </div>
        </div>

        {/* Right Content */}
        <div className="order-1 lg:order-2 lg:col-span-6">
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#E9432E]">
            Doctor Discovery
          </p>
          <h2 className="font-editorial mt-3 text-4xl font-extrabold uppercase leading-[0.98] text-[#111111] sm:text-5xl">
            FIND THE RIGHT DOCTOR
            <span className="block text-[#E9432E]">NEAR YOU.</span>
          </h2>
          <p className="mt-5 max-w-xl text-base leading-relaxed text-[#666666]">
            Filter and discover verified healthcare specialists by the criteria
            that matter most for your visit—without clutter or guesswork.
          </p>

          <div className="mt-8 grid gap-4 sm:grid-cols-2">
            {SEARCH_FILTERS.map((filter) => {
              const Icon = filter.icon;
              return (
                <div
                  key={filter.label}
                  className="rounded-2xl bg-[#F8F7F4] p-4 transition-colors hover:bg-[#F4D8CC]/45"
                >
                  <div className="flex items-center gap-2.5">
                    <Icon className="h-4 w-4 text-[#E9432E]" aria-hidden="true" />
                    <span className="text-sm font-bold text-[#111111]">
                      {filter.label}
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#666666]">
                    {filter.detail}
                  </p>
                </div>
              );
            })}
          </div>

          <div className="mt-8">
            <Link
              href="#cta"
              className="inline-flex items-center gap-2 rounded-full bg-[#111111] px-7 py-3.5 text-sm font-semibold text-white transition-all hover:bg-[#E9432E]"
            >
              Search Doctors
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
