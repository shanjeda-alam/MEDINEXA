"use client";

import { useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Mail,
  Plus,
  User,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useSiteOptions } from "@/lib/options";
import LanguageSwitch from "@/components/LanguageSwitch";
import { useI18n } from "@/i18n/I18nProvider";

export default function RegisterPage() {
  const { t, te } = useI18n();
  const options = useSiteOptions();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    const trimmedName = fullName.trim();
    const trimmedEmail = email.trim();

    if (trimmedName.length < 2) {
      setError("Full name must be at least 2 characters.");
      return;
    }
    if (!trimmedEmail) {
      setError("Please enter a valid email address.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setLoading(true);
    try {
      await apiFetch("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({
          full_name: trimmedName,
          email: trimmedEmail,
          password,
          confirm_password: confirmPassword,
        }),
      });
      // Full load, so nothing from an earlier user of this device stays in memory.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign("/dashboard");
    } catch (err) {
      setError(err.message || "Registration failed. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#F4D8CC] px-4 py-8 sm:p-8 flex items-center justify-center">
      <div className="w-full max-w-5xl overflow-hidden rounded-[2.25rem] bg-[#FFFFFF] shadow-2xl grid lg:grid-cols-12">
        {/* Left Editorial Panel */}
        <div className="hidden lg:flex lg:col-span-5 flex-col justify-between bg-[#111111] p-10 text-white">
          <Link href="/" className="inline-flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#E9432E] text-white">
              <Plus className="h-5 w-5 stroke-[2.75]" aria-hidden="true" />
            </span>
            <span className="font-editorial text-2xl font-extrabold tracking-tight">Medinexa{" "}<span className="text-[#FF6333]">AI</span>
            </span>
          </Link>

          <div>
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#FF6333]">{t("Patient Registration")}</p>
            <h1 className="font-editorial mt-3 text-4xl font-extrabold uppercase leading-[0.98]">{t("YOUR HEALTH,")}<span className="block text-[#FF6333]">{t("PERSONALIZED.")}</span>
            </h1>
            <p className="mt-4 text-sm leading-relaxed text-white/75">{t("Create your patient account to save your health profile, chat with our AI Healthcare Assistant, and access care discovery tools.")}</p>
          </div>

          <p className="text-xs text-white/50">{t("Patient-focused platform · Encrypted credentials · Private chat history")}</p>
        </div>

        {/* Right Form Panel */}
        <div className="lg:col-span-7 bg-[#F8F7F4] p-7 sm:p-12">
          <div className="flex items-center justify-between gap-3 lg:hidden mb-8">
            <Link href="/" className="inline-flex items-center gap-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#E9432E] text-white">
                <Plus className="h-4 w-4 stroke-[2.75]" aria-hidden="true" />
              </span>
              <span className="font-editorial text-xl font-extrabold text-[#111111]">Medinexa{" "}<span className="text-[#E9432E]">AI</span>
              </span>
            </Link>
            <Link href="/" className="hidden text-xs font-semibold text-[#666666] hover:text-[#E9432E] sm:inline">{t("Back to Home")}</Link>
            <LanguageSwitch />
          </div>

          <div className="max-w-md mx-auto">
            <div className="hidden lg:flex items-center justify-between mb-4">
              <LanguageSwitch />
              <Link href="/" className="text-xs font-semibold text-[#666666] hover:text-[#E9432E]">{t("← Back to Home")}</Link>
            </div>

            <h2 className="font-editorial text-3xl font-extrabold uppercase text-[#111111] sm:text-4xl">{t("Create Account")}</h2>
            <p className="mt-2 text-sm text-[#666666]">{t("Register as a patient to get started with Medinexa AI.")}</p>

            {error && (
              <div
                role="alert"
                className="mt-5 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 px-4 py-3 text-sm font-medium text-[#E9432E]"
              >
                {te(error)}
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
              <div>
                <label
                  htmlFor="reg-name"
                  className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
                >{t("Full Name")}</label>
                <div className="relative mt-1.5">
                  <User
                    className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[#666666]"
                    aria-hidden="true"
                  />
                  <input
                    id="reg-name"
                    type="text"
                    autoComplete="name"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder={t("Your full name")}
                    className="w-full rounded-full border border-black/10 bg-[#FFFFFF] py-3 pl-11 pr-4 text-sm text-[#111111] placeholder:text-[#666666]/60 focus:border-[#E9432E] focus:outline-none focus:ring-2 focus:ring-[#E9432E]/20"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="reg-email"
                  className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
                >{t("Email Address")}</label>
                <div className="relative mt-1.5">
                  <Mail
                    className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[#666666]"
                    aria-hidden="true"
                  />
                  <input
                    id="reg-email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full rounded-full border border-black/10 bg-[#FFFFFF] py-3 pl-11 pr-4 text-sm text-[#111111] placeholder:text-[#666666]/60 focus:border-[#E9432E] focus:outline-none focus:ring-2 focus:ring-[#E9432E]/20"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="reg-password"
                  className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
                >{t("Password")}</label>
                <div className="relative mt-1.5">
                  <Lock
                    className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[#666666]"
                    aria-hidden="true"
                  />
                  <input
                    id="reg-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="new-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={t("Minimum 8 characters")}
                    className="w-full rounded-full border border-black/10 bg-[#FFFFFF] py-3 pl-11 pr-12 text-sm text-[#111111] placeholder:text-[#666666]/60 focus:border-[#E9432E] focus:outline-none focus:ring-2 focus:ring-[#E9432E]/20"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? t("Hide password") : t("Show password")}
                    className="absolute right-4 top-1/2 -translate-y-1/2 text-[#666666] hover:text-[#111111]"
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                  </button>
                </div>
              </div>

              <div>
                <label
                  htmlFor="reg-confirm"
                  className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
                >{t("Confirm Password")}</label>
                <div className="relative mt-1.5">
                  <Lock
                    className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[#666666]"
                    aria-hidden="true"
                  />
                  <input
                    id="reg-confirm"
                    type={showPassword ? "text" : "password"}
                    autoComplete="new-password"
                    required
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder={t("Re-enter your password")}
                    className="w-full rounded-full border border-black/10 bg-[#FFFFFF] py-3 pl-11 pr-4 text-sm text-[#111111] placeholder:text-[#666666]/60 focus:border-[#E9432E] focus:outline-none focus:ring-2 focus:ring-[#E9432E]/20"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#E9432E] px-7 py-3.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-[#FF6333] disabled:cursor-not-allowed disabled:opacity-70"
              >
                {loading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />{t("Creating Account...")}</>
                ) : (
                  <>{t("Create Account")}<ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </>
                )}
              </button>
            </form>

            <p className="mt-4 text-center text-xs leading-relaxed text-[#666666]">{t("By creating an account you accept the")}{" "}<Link href="/terms" className="font-semibold text-[#E9432E] hover:text-[#FF6333]">{t("Terms")}</Link>{" "}{t("and")}{" "}<Link href="/privacy" className="font-semibold text-[#E9432E] hover:text-[#FF6333]">{t("Privacy Policy")}</Link>
              .
            </p>

            <p className="mt-6 text-center text-sm text-[#666666]">{t("Already have an account?")}{" "}<Link
                href="/login"
                className="font-semibold text-[#E9432E] hover:text-[#FF6333]"
              >{t("Sign in")}</Link>
            </p>
            {options?.doctor_registration && (
              <p className="mt-2 text-center text-sm text-[#666666]">{t("Are you a doctor?")}{" "}<Link
                  href="/doctor-register"
                  className="font-semibold text-[#E9432E] hover:text-[#FF6333]"
                >{t("Doctor registration")}</Link>
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
