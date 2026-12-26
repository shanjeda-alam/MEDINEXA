"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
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
import { signInWithGoogle } from "@/lib/supabase";

export default function RegisterPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleGoogleRegister() {
    setError("");
    setGoogleLoading(true);
    try {
      await signInWithGoogle();
    } catch (err) {
      setError(err.message || "Unable to start Google sign-up.");
      setGoogleLoading(false);
    }
  }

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
      router.push("/dashboard");
      router.refresh();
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
            <span className="font-editorial text-2xl font-extrabold tracking-tight">
              Doctor <span className="text-[#FF6333]">SphareAi</span>
            </span>
          </Link>

          <div>
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#FF6333]">
              Patient Registration
            </p>
            <h1 className="font-editorial mt-3 text-4xl font-extrabold uppercase leading-[0.98]">
              YOUR HEALTH,
              <span className="block text-[#FF6333]">PERSONALIZED.</span>
            </h1>
            <p className="mt-4 text-sm leading-relaxed text-white/75">
              Create your patient account to save your health profile, chat
              with our AI Healthcare Assistant, and access care discovery tools.
            </p>
          </div>

          <p className="text-xs text-white/50">
            Patient-focused platform · Encrypted credentials · Private chat history
          </p>
        </div>

        {/* Right Form Panel */}
        <div className="lg:col-span-7 bg-[#F8F7F4] p-7 sm:p-12">
          <div className="flex items-center justify-between lg:hidden mb-8">
            <Link href="/" className="inline-flex items-center gap-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#E9432E] text-white">
                <Plus className="h-4 w-4 stroke-[2.75]" aria-hidden="true" />
              </span>
              <span className="font-editorial text-xl font-extrabold text-[#111111]">
                Doctor <span className="text-[#E9432E]">SphareAi</span>
              </span>
            </Link>
            <Link href="/" className="text-xs font-semibold text-[#666666] hover:text-[#E9432E]">
              Back to Home
            </Link>
          </div>

          <div className="max-w-md mx-auto">
            <div className="hidden lg:flex justify-end mb-4">
              <Link href="/" className="text-xs font-semibold text-[#666666] hover:text-[#E9432E]">
                ← Back to Home
              </Link>
            </div>

            <h2 className="font-editorial text-3xl font-extrabold uppercase text-[#111111] sm:text-4xl">
              Create Account
            </h2>
            <p className="mt-2 text-sm text-[#666666]">
              Register as a patient to get started with Doctor SphareAi.
            </p>

            <div className="mt-6">
              <button
                type="button"
                onClick={handleGoogleRegister}
                disabled={googleLoading || loading}
                className="inline-flex w-full items-center justify-center gap-2.5 rounded-full border border-black/15 bg-[#FFFFFF] px-6 py-3 text-sm font-semibold text-[#111111] shadow-xs transition-colors hover:border-[#E9432E] hover:text-[#E9432E] disabled:cursor-not-allowed disabled:opacity-70"
              >
                {googleLoading ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
                    <path
                      fill="#4285F4"
                      d="M23.745 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-8.97Z"
                    />
                    <path
                      fill="#34A853"
                      d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
                    />
                    <path
                      fill="#FBBC05"
                      d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
                    />
                    <path
                      fill="#EA4335"
                      d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
                    />
                  </svg>
                )}
                Continue with Google
              </button>

              <div className="my-5 flex items-center gap-3 text-xs font-medium text-[#666666]">
                <span className="h-px flex-1 bg-black/10" />
                <span>or register with email</span>
                <span className="h-px flex-1 bg-black/10" />
              </div>
            </div>

            {error && (
              <div
                role="alert"
                className="mt-5 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 px-4 py-3 text-sm font-medium text-[#E9432E]"
              >
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
              <div>
                <label
                  htmlFor="reg-name"
                  className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
                >
                  Full Name
                </label>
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
                    placeholder="Your full name"
                    className="w-full rounded-full border border-black/10 bg-[#FFFFFF] py-3 pl-11 pr-4 text-sm text-[#111111] placeholder:text-[#666666]/60 focus:border-[#E9432E] focus:outline-none focus:ring-2 focus:ring-[#E9432E]/20"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="reg-email"
                  className="block text-xs font-bold uppercase tracking-wider text-[#111111]"
                >
                  Email Address
                </label>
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
                >
                  Password
                </label>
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
                    placeholder="Minimum 8 characters"
                    className="w-full rounded-full border border-black/10 bg-[#FFFFFF] py-3 pl-11 pr-12 text-sm text-[#111111] placeholder:text-[#666666]/60 focus:border-[#E9432E] focus:outline-none focus:ring-2 focus:ring-[#E9432E]/20"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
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
                >
                  Confirm Password
                </label>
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
                    placeholder="Re-enter your password"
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
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    Creating Account...
                  </>
                ) : (
                  <>
                    Create Account
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </>
                )}
              </button>
            </form>

            <p className="mt-6 text-center text-sm text-[#666666]">
              Already have an account?{" "}
              <Link
                href="/login"
                className="font-semibold text-[#E9432E] hover:text-[#FF6333]"
              >
                Sign in
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
