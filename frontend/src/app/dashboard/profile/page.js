"use client";

import { useState } from "react";
import { CheckCircle2, Loader2, Mail, MapPin, User } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useDashboardUser } from "@/components/dashboard/DashboardContext";
import AccountSettings from "@/components/dashboard/AccountSettings";
import { useI18n } from "@/i18n/I18nProvider";

const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

export default function ProfilePage() {
  const { t, te } = useI18n();
  const { user, setUser } = useDashboardUser();
  const [bloodGroup, setBloodGroup] = useState(user?.profile?.blood_group || "");
  const [division, setDivision] = useState(user?.profile?.division || "");
  const [district, setDistrict] = useState(user?.profile?.district || "");
  const [area, setArea] = useState(user?.profile?.area || "");
  const [dob, setDob] = useState(user?.profile?.date_of_birth || "");
  const [saving, setSaving] = useState(false);
  const [successMsg, setSuccessMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  if (!user) return null;

  async function handleSave(e) {
    e.preventDefault();
    setSuccessMsg("");
    setErrorMsg("");
    setSaving(true);
    try {
      const updated = await apiFetch("/api/auth/profile", {
        method: "PUT",
        body: JSON.stringify({
          blood_group: bloodGroup || null,
          division: division || null,
          district: district || null,
          area: area || null,
          date_of_birth: dob || null,
        }),
      });
      setUser((prev) => (prev ? { ...prev, profile: updated } : prev));
      setSuccessMsg("Saved.");
    } catch (err) {
      setErrorMsg(err.message || "Could not update profile.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      {/* Account Summary */}
      <section className="rounded-[2rem] bg-[#FFFFFF] p-7 shadow-sm ring-1 ring-black/5">
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#E9432E]">{t("Account Details")}</p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div className="flex items-center gap-3 rounded-2xl bg-[#F8F7F4] p-4">
            <User className="h-5 w-5 text-[#E9432E]" aria-hidden="true" />
            <div>
              <p className="text-[11px] font-bold uppercase text-[#666666]">{t("Full Name")}</p>
              <p className="text-sm font-semibold text-[#111111]">{user.full_name}</p>
            </div>
          </div>
          <div className="flex items-center gap-3 rounded-2xl bg-[#F8F7F4] p-4">
            <Mail className="h-5 w-5 text-[#E9432E]" aria-hidden="true" />
            <div>
              <p className="text-[11px] font-bold uppercase text-[#666666]">{t("Email")}</p>
              <p className="text-sm font-semibold text-[#111111]">{user.email}</p>
            </div>
          </div>
        </div>
      </section>

      {/* Editable Patient Profile */}
      <section className="rounded-[2rem] bg-[#FFFFFF] p-7 shadow-sm ring-1 ring-black/5">
        <div className="flex items-center gap-2.5">
          <MapPin className="h-5 w-5 text-[#E9432E]" aria-hidden="true" />
          <h2 className="font-editorial text-2xl font-bold uppercase text-[#111111]">{t("Patient Health & Location Profile")}</h2>
        </div>

        {successMsg && (
          <div
            role="status"
            className="mt-4 flex items-center gap-2 rounded-2xl border border-emerald-600/20 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {te(successMsg)}
          </div>
        )}

        {errorMsg && (
          <div
            role="alert"
            className="mt-4 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 px-4 py-3 text-xs font-semibold text-[#E9432E]"
          >
            {te(errorMsg)}
          </div>
        )}

        <form onSubmit={handleSave} className="mt-6 space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="profile-blood-group"
                className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
              >{t("Blood Group")}</label>
              <select
                id="profile-blood-group"
                value={bloodGroup}
                onChange={(e) => setBloodGroup(e.target.value)}
                className="mt-2 w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
              >
                <option value="">{t("Select blood group")}</option>
                {BLOOD_GROUPS.map((g) => (
                  <option key={g} value={g}>
                    {g}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="profile-dob"
                className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
              >{t("Date of Birth")}</label>
              <input
                id="profile-dob"
                type="date"
                value={dob}
                onChange={(e) => setDob(e.target.value)}
                className="mt-2 w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label
                htmlFor="profile-division"
                className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
              >{t("Division")}</label>
              <input
                id="profile-division"
                type="text"
                value={division}
                onChange={(e) => setDivision(e.target.value)}
                placeholder={t("e.g. Dhaka")}
                className="mt-2 w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="profile-district"
                className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
              >{t("District")}</label>
              <input
                id="profile-district"
                type="text"
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
                placeholder={t("e.g. Dhaka")}
                className="mt-2 w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="profile-area"
                className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
              >{t("Area")}</label>
              <input
                id="profile-area"
                type="text"
                value={area}
                onChange={(e) => setArea(e.target.value)}
                placeholder={t("e.g. Dhanmondi")}
                className="mt-2 w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-full bg-[#E9432E] px-7 py-3 text-sm font-semibold text-white transition-colors hover:bg-[#FF6333] disabled:opacity-60"
          >
            {saving && <Loader2 className="h-4 w-4 animate-spin" />}
            {saving ? t("Saving...") : t("Save Profile")}
          </button>
        </form>
      </section>

      <AccountSettings />
    </div>
  );
}
