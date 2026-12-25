"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight, Eye, EyeOff, Loader2, Lock, Mail, Plus } from "lucide-react";
import { apiFetch } from "@/lib/api";
import LanguageSwitch from "@/components/LanguageSwitch";
import { useI18n } from "@/i18n/I18nProvider";

export default function LoginPage() {
  const { t, te } = useI18n();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !password) {
      setError("Please enter both your email address and password.");
      return;
    }

    setLoading(true);
    try {
      const { user } = await apiFetch("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: trimmedEmail,
          password,
          remember_me: rememberMe,
        }),
      });
      // Full load, so nothing from an earlier user of this device stays in memory.
       
      window.location.assign(user.role === "doctor" ? "/doctor" : "/dashboard");
    } catch (err) {
      setError(err.message || "Unable to sign in. Please check your credentials.");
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
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#FF6333]">{t("Patient Portal")}</p>
            <h1 className="font-editorial mt-3 text-4xl font-extrabold uppercase leading-[0.98]">{t("WELCOME BACK TO")}<span className="block text-[#FF6333]">{t("SMARTER CARE.")}</span>
            </h1>
            <p className="mt-4 text-sm leading-relaxed text-white/75">{t("Sign in to access your patient profile, AI Healthcare Assistant, and personalized care history.")}</p>
          </div>

          <p className="text-xs text-white/50">{t("Protected with encrypted passwords and HTTP-only session cookies.")}</p>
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

            <h2 className="font-editorial text-3xl font-extrabold uppercase text-[#111111] sm:text-4xl">{t("Patient Sign In")}</h2>
            <p className="mt-2 text-sm text-[#666666]">{t("Enter your account credentials to continue to your dashboard.")}</p>

            {error && (
              <div
                role="alert"
                className="mt-5 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 px-4 py-3 text-sm font-medium text-[#E9432E]"
              >
                {te(error)}
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-7 space-y-5" noValidate>
              <div>
                <label
                  htmlFor="login-email"
                  className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
                >{t("Email Address")}</label>
                <div className="relative mt-2">
                  <Mail
                    className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[#666666]"
                    aria-hidden="true"
                  />
                  <input
                    id="login-email"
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
                  htmlFor="login-password"
                  className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
                >{t("Password")}</label>
                <div className="relative mt-2">
                  <Lock
                    className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[#666666]"
                    aria-hidden="true"
                  />
                  <input
                    id="login-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={t("Enter your password")}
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

              <div className="flex flex-wrap items-center justify-between gap-2">
                <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-[#666666]">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="h-4 w-4 rounded border-black/20 accent-[#E9432E]"
                  />{t("Keep me signed in for 7 days")}</label>
                <Link
                  href="/forgot-password"
                  className="text-xs font-semibold text-[#E9432E] hover:text-[#FF6333]"
                >{t("Forgot your password?")}</Link>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#E9432E] px-7 py-3.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-[#FF6333] disabled:cursor-not-allowed disabled:opacity-70"
              >
                {loading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />{t("Signing In...")}</>
                ) : (
                  <>{t("Sign In")}<ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </>
                )}
              </button>
            </form>

            <p className="mt-7 text-center text-sm text-[#666666]">{t("New to Medinexa AI?")}{" "}<Link
                href="/register"
                className="font-semibold text-[#E9432E] hover:text-[#FF6333]"
              >{t("Create a patient account")}</Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
