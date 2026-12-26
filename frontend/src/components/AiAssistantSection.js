import Image from "next/image";
import Link from "next/link";
import { ArrowRight, MessageSquareText, ShieldCheck } from "lucide-react";

const SAMPLE_TOPICS = [
  "Understanding common lab report terms",
  "Preparing questions before a specialist visit",
  "General wellness & preventive care guidance",
];

export default function AiAssistantSection() {
  return (
    <section
      id="ai-assistant"
      className="bg-[#F8F7F4] px-6 py-20 lg:px-12 lg:py-28"
    >
      <div className="mx-auto grid max-w-7xl items-center gap-14 lg:grid-cols-12">
        {/* Left Copy */}
        <div className="lg:col-span-6">
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#E9432E]">
            AI Healthcare Assistant
          </p>
          <h2 className="font-editorial mt-3 text-4xl font-extrabold uppercase leading-[0.98] text-[#111111] sm:text-5xl">
            CLEAR HEALTH ANSWERS,
            <span className="block text-[#E9432E]">CONVERSATIONALLY.</span>
          </h2>
          <p className="mt-5 max-w-xl text-base leading-relaxed text-[#666666]">
            Navigate complex medical terminology and everyday health questions
            with an approachable AI-powered conversational assistant designed
            for clarity and peace of mind.
          </p>

          <ul className="mt-7 space-y-3">
            {SAMPLE_TOPICS.map((topic) => (
              <li
                key={topic}
                className="flex items-center gap-3 text-sm font-medium text-[#111111]"
              >
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#F4D8CC] text-[#E9432E]">
                  <MessageSquareText className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
                {topic}
              </li>
            ))}
          </ul>

          <div className="mt-8 flex flex-wrap items-center gap-4">
            <Link
              href="#cta"
              className="inline-flex items-center gap-2 rounded-full bg-[#E9432E] px-7 py-3.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-[#FF6333]"
            >
              Start a Conversation
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <span className="inline-flex items-center gap-1.5 text-xs text-[#666666]">
              <ShieldCheck className="h-4 w-4 text-[#E9432E]" aria-hidden="true" />
              Informational guidance — not a medical diagnosis
            </span>
          </div>
        </div>

        {/* Right Visual */}
        <div className="relative flex justify-center lg:col-span-6">
          <div className="relative h-[320px] w-[320px] sm:h-[400px] sm:w-[400px]">
            <div
              aria-hidden="true"
              className="absolute -right-4 -bottom-4 h-[85%] w-[85%] rounded-full bg-[#F4D8CC]"
            />
            <div className="relative z-10 h-full w-full overflow-hidden rounded-[2.5rem] border-8 border-[#FFFFFF] bg-[#FFFFFF] shadow-xl">
              <Image
                src="/images/ai-healthcare.png"
                alt="Minimalist AI-assisted healthcare interface with pulse waveform and neural care nodes"
                fill
                sizes="(max-width: 640px) 320px, 400px"
                className="object-cover"
              />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
