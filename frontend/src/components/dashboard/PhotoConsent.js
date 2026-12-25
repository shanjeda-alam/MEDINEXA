"use client";

import Link from "next/link";
import { useAiProvider } from "@/components/AiProvider";
import { useI18n } from "@/i18n/I18nProvider";

// Shown only after a photo is chosen. The backend refuses photos without this consent.
export default function PhotoConsent({ checked, onChange, disabled }) {
  const { t } = useI18n();
  const provider = useAiProvider();
  return (
    <div className="flex items-start gap-3 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/5 p-4 text-xs leading-relaxed text-[#333333]">
      <input
        id="photo-consent"
        type="checkbox"
        checked={checked}
        disabled={disabled}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-0.5 h-4 w-4 shrink-0 accent-[#E9432E]"
      />
      <div>
        <label htmlFor="photo-consent" className="cursor-pointer">{t("I agree to send this photo and my notes to {0}, an AI service outside Bangladesh. Location and camera details are removed first. Medinexa does not store the photo.", provider)}</label>
        <Link
          href="/privacy"
          target="_blank"
          className="mt-1 block font-semibold text-[#E9432E] underline"
        >{t("Privacy policy")}</Link>
      </div>
    </div>
  );
}
