"use client";

import { useI18n } from "@/i18n/I18nProvider";
import { FIELD_LABELS } from "@/lib/doctor";

export default function ChangeList({ profile }) {
  const { t } = useI18n();
  const show = (field, value) => (field === "specialization" ? t(value) : <span data-source-text>{value}</span>);
  return (
    <dl className="mt-2 space-y-2 text-sm">
      {Object.entries(profile.pending_changes).map(([field, value]) => (
        <div key={field}>
          <dt className="text-xs text-[#666666]">{t(FIELD_LABELS[field])}</dt>
          <dd><s className="text-[#666666]">{show(field, profile[field])}</s> → <strong>{show(field, value)}</strong></dd>
        </div>
      ))}
    </dl>
  );
}
