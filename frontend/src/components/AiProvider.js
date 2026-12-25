"use client";

import { useI18n } from "@/i18n/I18nProvider";
import { useSiteOptions } from "@/lib/options";

/** The company that receives messages, photos and reports. The server says who it is. */
export function useAiProvider() {
  const { t } = useI18n();
  return useSiteOptions()?.ai_provider || t("our AI provider");
}

export default function AiProvider() {
  return <span data-source-text>{useAiProvider()}</span>;
}
