"use client";

import { FIELD } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { SPECIALIZATIONS } from "@/lib/doctor";

const LABEL = "block text-xs font-bold text-[#111111]";
const AREA = FIELD.replace("rounded-full", "rounded-2xl");

export function TextField({ id, label, hint, value, onChange, area = false, optional = false, ...props }) {
  const { t } = useI18n();
  const Input = area ? "textarea" : "input";
  return (
    <div>
      <label htmlFor={id} className={LABEL}>
        {t(label)}{optional && <span className="font-normal text-[#666666]"> {t("(optional)")}</span>}
      </label>
      <Input
        id={id}
        value={value}
        required={!optional}
        onChange={(e) => onChange(e.target.value)}
        aria-describedby={hint ? `${id}-hint` : undefined}
        rows={area ? 3 : undefined}
        className={`mt-1.5 ${area ? AREA : FIELD}`}
        {...props}
      />
      {hint && <p id={`${id}-hint`} className="mt-1 text-xs text-[#666666]">{t(hint)}</p>}
    </div>
  );
}

export function SelectField({ id, label, value, onChange, options }) {
  const { t } = useI18n();
  return (
    <div>
      <label htmlFor={id} className={LABEL}>{t(label)}</label>
      <select id={id} required value={value} onChange={(e) => onChange(e.target.value)} className={`mt-1.5 ${FIELD}`}>
        <option value="">{t("Please choose")}</option>
        {options.map(([key, text]) => <option key={key} value={key}>{t(text)}</option>)}
      </select>
    </div>
  );
}

/** Facts that an admin checks. */
export function ReviewedFields({ form, set }) {
  return (
    <>
      <TextField id="doc-name" label="Full name, as on the BMDC certificate" value={form.full_name} onChange={(v) => set({ full_name: v })} maxLength={150} autoComplete="name" />
      <SelectField id="doc-spec" label="Specialization" value={form.specialization} onChange={(v) => set({ specialization: v })} options={SPECIALIZATIONS.map((s) => [s, s])} />
      <TextField id="doc-qual" label="Qualifications" hint="For example: MBBS, FCPS (Medicine)" value={form.qualifications} onChange={(v) => set({ qualifications: v })} maxLength={500} />
      <TextField id="doc-years" label="Years of experience" type="number" min={0} max={70} inputMode="numeric" value={form.experience_years} onChange={(v) => set({ experience_years: v })} />
      <TextField id="doc-work" label="Hospital or clinic" value={form.workplace} onChange={(v) => set({ workplace: v })} maxLength={255} />
    </>
  );
}

export function ContactFields({ form, set }) {
  return (
    <>
      <TextField id="doc-phone" label="Mobile number" type="tel" autoComplete="tel" placeholder="01712345678" value={form.phone} onChange={(v) => set({ phone: v })} maxLength={30} />
      <TextField id="doc-address" label="Hospital or clinic address" value={form.workplace_address} onChange={(v) => set({ workplace_address: v })} maxLength={500} />
      <div className="sm:col-span-2">
        <TextField id="doc-bio" label="About you" optional area value={form.bio} onChange={(v) => set({ bio: v })} maxLength={1000} />
      </div>
    </>
  );
}

export function emptyDetails(profile, name = "") {
  const p = profile || {};
  return {
    full_name: p.full_name || name, phone: p.phone || "", bmdc_type: p.bmdc_type || "", bmdc_number: p.bmdc_number || "",
    specialization: p.specialization || "", qualifications: p.qualifications || "",
    experience_years: p.experience_years ?? "", workplace: p.workplace || "",
    workplace_address: p.workplace_address || "", bio: p.bio || "",
  };
}

/** Quick check in the browser. The server checks everything again. */
export function detailsProblem(form, keys) {
  const missing = keys.some((key) => String(form[key]).trim() === "");
  if (missing) return "Please fill in every required field.";
  if (keys.includes("phone") && !/^(\+?880|0)1[3-9]\d{8}$/.test(form.phone.replace(/[\s()-]/g, "")))
    return "Please enter a valid Bangladesh mobile number, for example 01712345678.";
  if (keys.includes("bmdc_number") && !/^[A-Za-z]?[\s-]*0*[1-9]\d{0,6}$/.test(form.bmdc_number.trim()))
    return "Please enter a valid BMDC registration number.";
  return "";
}

export const toBody = (form) => JSON.stringify({ ...form, experience_years: Number(form.experience_years) });
