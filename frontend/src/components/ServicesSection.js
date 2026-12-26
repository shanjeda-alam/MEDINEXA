import Link from "next/link";
import { ArrowUpRight, Brain, Droplet, Stethoscope } from "lucide-react";

const SERVICES = [
  {
    title: "AI Healthcare Assistant",
    description:
      "Explore health information and receive helpful guidance through an AI-powered conversational experience.",
    cta: "Explore AI",
    href: "#ai-assistant",
    icon: Brain,
  },
  {
    title: "Find a Doctor",
    description:
      "Search doctors by specialty, location, qualifications, and hospital.",
    cta: "Find Doctors",
    href: "#doctor-search",
    icon: Stethoscope,
  },
  {
    title: "Blood Donor Search",
    description:
      "Search available blood donors by blood group, division, district, and area.",
    cta: "Find Donors",
    href: "#blood-donors",
    icon: Droplet,
  },
];

export default function ServicesSection() {
  return (
    <section className="bg-[#FFFFFF] px-6 py-20 lg:px-12 lg:py-24">
      <div className="mx-auto max-w-7xl">
        {/* Centered Editorial Headline */}
        <div className="mx-auto max-w-3xl text-center">
          <h2 className="font-editorial text-4xl font-extrabold uppercase leading-[0.98] tracking-tight text-[#111111] sm:text-5xl lg:text-6xl">
            YOUR HEALTH. YOUR CHOICE.
            <span className="mt-1 block text-[#E9432E]">
              SMARTER CARE STARTS HERE.
            </span>
          </h2>
        </div>

        {/* Three Equal Minimal Columns */}
        <div className="mt-16 grid gap-10 md:grid-cols-3 md:gap-12">
          {SERVICES.map((service) => {
            const Icon = service.icon;
            return (
              <article
                key={service.title}
                className="group flex flex-col items-start border-t border-black/10 pt-8 transition-colors hover:border-[#E9432E]"
              >
                <div className="mb-6 flex h-12 w-12 items-center justify-center rounded-full bg-[#F8F7F4] text-[#E9432E] transition-colors group-hover:bg-[#E9432E] group-hover:text-white">
                  <Icon className="h-6 w-6 stroke-[1.75]" aria-hidden="true" />
                </div>

                <h3 className="font-editorial text-2xl font-bold uppercase tracking-tight text-[#111111]">
                  {service.title}
                </h3>

                <p className="mt-3 flex-1 text-sm leading-relaxed text-[#666666] sm:text-base">
                  {service.description}
                </p>

                <Link
                  href={service.href}
                  className="mt-6 inline-flex items-center gap-1.5 text-sm font-semibold text-[#E9432E] transition-colors hover:text-[#FF6333]"
                >
                  {service.cta}
                  <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
