"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, Loader2, Plus } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { getSupabaseClient } from "@/lib/supabase";

export default function AuthCallbackPage() {
  const router = useRouter();
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function completeOAuth() {
      const supabase = getSupabaseClient();
      if (!supabase) {
        if (active) {
          setError(
            "Supabase is not configured. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY."
          );
        }
        return;
      }

      try {
        const params = new URLSearchParams(window.location.search);
        const oauthError = params.get("error_description") || params.get("error");
        if (oauthError) {
          throw new Error(oauthError);
        }

        const code = params.get("code");
        if (code) {
          const { error: exchangeError } = await supabase.auth.exchangeCodeForSession(code);
          if (exchangeError) throw exchangeError;
        }

        const {
          data: { session },
          error: sessionError,
        } = await supabase.auth.getSession();

        if (sessionError) throw sessionError;
        if (!session?.access_token) {
          throw new Error("No active Supabase session was returned from Google sign-in.");
        }

        await apiFetch("/api/auth/supabase-session", {
          method: "POST",
          body: JSON.stringify({
            access_token: session.access_token,
            remember_me: true,
          }),
        });

        if (active) {
          router.replace("/dashboard");
          router.refresh();
        }
      } catch (err) {
        if (active) {
          setError(err.message || "Google authentication could not be completed.");
        }
      }
    }

    completeOAuth();
    return () => {
      active = false;
    };
  }, [router]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F4D8CC] px-4 py-8">
      <div className="w-full max-w-md rounded-[2rem] bg-[#FFFFFF] p-8 text-center shadow-2xl">
        <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-[#E9432E] text-white">
          <Plus className="h-5 w-5 stroke-[2.75]" aria-hidden="true" />
        </div>

        {error ? (
          <div className="mt-5 space-y-4">
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 p-4 text-left text-sm text-[#A52A1C]"
            >
              <AlertCircle className="h-5 w-5 shrink-0" />
              <span>{error}</span>
            </div>
            <Link
              href="/login"
              className="inline-flex rounded-full bg-[#111111] px-6 py-2.5 text-sm font-semibold text-white hover:bg-[#E9432E]"
            >
              Back to Sign In
            </Link>
          </div>
        ) : (
          <div className="mt-5 flex flex-col items-center gap-3">
            <Loader2 className="h-6 w-6 animate-spin text-[#E9432E]" />
            <p className="text-sm font-semibold text-[#111111]">
              Completing Google sign-in...
            </p>
            <p className="text-xs text-[#666666]">
              Verifying your session and preparing your patient dashboard.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
