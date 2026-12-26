"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ImagePlus,
  Loader2,
  RefreshCw,
  ShieldAlert,
  UploadCloud,
} from "lucide-react";
import { API_BASE_URL, apiFetch } from "@/lib/api";
import DoctorRecommendationsSection from "@/components/dashboard/DoctorRecommendationsSection";
import NearbyHospitalsSection from "@/components/dashboard/NearbyHospitalsSection";

const ALLOWED_TYPES = ["image/png", "image/jpeg", "image/webp"];
const MAX_SIZE_BYTES = 5 * 1024 * 1024;

function inferSpecialtyFilterParam(text) {
  const lower = String(text || "").toLowerCase();
  if (lower.includes("চর্ম") || lower.includes("dermat")) return "Dermatology";
  if (lower.includes("অর্থোপেডিক") || lower.includes("হাড়") || lower.includes("orthoped")) {
    return "Orthopedic";
  }
  if (lower.includes("নাক") || lower.includes("কান") || lower.includes("ent")) return "ENT";
  if (lower.includes("দাঁত") || lower.includes("dental")) return "Dental";
  if (lower.includes("মেডিসিন") || lower.includes("সাধারণ") || lower.includes("medicine")) {
    return "Medicine";
  }
  return "";
}

export default function MedicalImageAnalysisPage() {
  const [visionStatus, setVisionStatus] = useState(null);
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [symptoms, setSymptoms] = useState("");
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  useEffect(() => {
    let active = true;
    apiFetch("/api/image-analysis/status")
      .then((data) => {
        if (active) setVisionStatus(data);
      })
      .catch(() => {
        if (active) setVisionStatus(null);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  function validateAndSetFile(selected) {
    setError("");
    setResult(null);
    if (!selected) return;

    if (!ALLOWED_TYPES.includes(selected.type)) {
      setError("অসমর্থিত ছবির ফরম্যাট। অনুগ্রহ করে JPEG, PNG, অথবা WebP ছবি আপলোড করুন।");
      return;
    }
    if (selected.size > MAX_SIZE_BYTES) {
      setError("ছবির আকার ৫ মেগাবাইট (5 MB) সীমার চেয়ে বেশি। অনুগ্রহ করে ছোট ছবি নির্বাচন করুন।");
      return;
    }

    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(selected);
    setPreviewUrl(URL.createObjectURL(selected));
  }

  function handleDrop(e) {
    e.preventDefault();
    setDragging(false);
    validateAndSetFile(e.dataTransfer?.files?.[0]);
  }

  async function runAnalysis() {
    if (!file || loading) return;

    setLoading(true);
    setError("");
    setResult(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("symptoms", symptoms.trim());

      const response = await fetch(`${API_BASE_URL}/api/image-analysis`, {
        method: "POST",
        credentials: "include",
        body: formData,
      });

      const data = await response.json().catch(() => null);
      if (!response.ok) {
        throw new Error(data?.detail || "ছবি বিশ্লেষণ করা সম্ভব হয়নি। অনুগ্রহ করে আবার চেষ্টা করুন।");
      }
      setResult(data);
    } catch (err) {
      setError(err.message || "ছবি বিশ্লেষণ করতে সমস্যা হয়েছে। অনুগ্রহ করে আবার চেষ্টা করুন।");
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e) {
    e.preventDefault();
    void runAnalysis();
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      {/* Medical Disclaimer */}
      <div className="rounded-2xl border border-[#E9432E]/30 bg-white p-5 shadow-sm">
        <div className="flex items-start gap-3">
          <AlertTriangle className="h-5 w-5 shrink-0 text-[#E9432E]" aria-hidden="true" />
          <div className="text-xs leading-relaxed text-[#666666]">
            <p className="font-bold text-[#111111]">
              চিকিৎসা বিষয়ক সতর্কতা ও জরুরি নির্দেশনা
            </p>
            <p className="mt-1">
              এই এআই বিশ্লেষণ শুধুমাত্র প্রাথমিক তথ্য ও ধারণার জন্য।{" "}
              <strong>ছবি দেখে কোনো রোগ নিশ্চিত করা সম্ভব নয়</strong> এবং এটি কোনো নিবন্ধিত
              চিকিৎসকের পরামর্শের বিকল্প নয়। তীব্র ব্যথা, প্রচুর রক্তপাত, শ্বাসকষ্ট বা জরুরি
              অবস্থায় দেরি না করে ৯৯৯ নম্বরে কল করুন বা নিকটস্থ হাসপাতালের জরুরি বিভাগে যান।
            </p>
          </div>
        </div>
      </div>

      {/* Upload & Symptoms Card */}
      <section className="rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-5 sm:p-8 shadow-sm ring-1 ring-black/5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#F4D8CC] text-[#E9432E]">
              <ImagePlus className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h2 className="font-editorial text-2xl sm:text-3xl font-bold text-[#111111]">
                মেডিকেল ইমেজ বিশ্লেষণ
              </h2>
              <p className="text-xs text-[#666666]">
                আঘাত বা চর্মরোগের ছবি আপলোড করুন (JPEG, PNG, বা WebP, সর্বোচ্চ ৫ MB)।
              </p>
            </div>
          </div>

          {visionStatus && (
            <span
              className={`rounded-full px-3 py-1.5 text-[11px] font-semibold ${
                visionStatus.vision_enabled
                  ? "bg-emerald-50 text-emerald-800"
                  : "bg-amber-50 text-amber-800"
              }`}
            >
              {visionStatus.vision_enabled
                ? `ভিশন মডেল প্রস্তুত: ${visionStatus.vision_model}`
                : "ভিশন মডেল কনফিগার করা নেই"}
            </span>
          )}
        </div>

        {visionStatus && !visionStatus.vision_enabled && visionStatus.note && (
          <div className="mt-4 rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-900">
            ভিশন মডেল সক্রিয় নেই: {visionStatus.note}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-5">
          <label
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            className={`flex cursor-pointer flex-col items-center justify-center rounded-3xl border-2 border-dashed p-8 text-center transition-colors ${
              dragging
                ? "border-[#E9432E] bg-[#F4D8CC]/30"
                : "border-black/15 bg-[#F8F7F4] hover:border-[#E9432E]"
            }`}
          >
            <UploadCloud className="h-8 w-8 text-[#E9432E]" aria-hidden="true" />
            <span className="mt-2 text-sm font-semibold text-[#111111]">
              {file ? file.name : "আঘাত বা চর্মরোগের ছবি আপলোড করুন"}
            </span>
            <span className="mt-1 text-xs text-[#666666]">
              {file
                ? `${(file.size / 1024).toFixed(0)} KB · ${file.type}`
                : "ছবি টেনে আনুন অথবা ক্লিক করে JPEG, PNG বা WebP নির্বাচন করুন (সর্বোচ্চ ৫ MB)"}
            </span>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => validateAndSetFile(e.target.files?.[0])}
              className="sr-only"
            />
          </label>

          {previewUrl && (
            <div className="overflow-hidden rounded-2xl border border-black/10 bg-[#F8F7F4] p-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={previewUrl}
                alt="আপলোড করা ছবির প্রিভিউ"
                className="mx-auto max-h-64 rounded-xl object-contain"
              />
            </div>
          )}

          <div>
            <label
              htmlFor="medical-symptoms"
              className="block text-xs font-bold text-[#111111]"
            >
              আপনার উপসর্গ বর্ণনা করুন (ঐচ্ছিক)
            </label>
            <textarea
              id="medical-symptoms"
              rows={3}
              value={symptoms}
              onChange={(e) => setSymptoms(e.target.value)}
              placeholder="কীভাবে হয়েছে, কতদিন ধরে সমস্যা, ব্যথা বা চুলকানি আছে কি না সংক্ষেপে লিখুন..."
              className="mt-2 w-full rounded-2xl border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] placeholder:text-[#666666]/70 focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>

          {error && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 px-4 py-3 text-xs font-medium text-[#A52A1C]"
            >
              <span className="flex items-start gap-2">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </span>
              {file && !loading && (
                <button
                  type="button"
                  onClick={() => void runAnalysis()}
                  className="inline-flex items-center gap-1.5 rounded-full bg-[#E9432E] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#FF6333]"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  আবার চেষ্টা করুন
                </button>
              )}
            </div>
          )}

          <button
            type="submit"
            disabled={!file || loading}
            className="inline-flex items-center gap-2 rounded-full bg-[#E9432E] px-7 py-3 text-sm font-semibold text-white transition-all hover:bg-[#FF6333] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {loading ? "ছবি বিশ্লেষণ করা হচ্ছে..." : "ছবি বিশ্লেষণ করুন"}
          </button>
        </form>
      </section>

      {/* Structured Bengali Medical Analysis Results */}
      {result && (
        <>
          <section className="space-y-5 rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-5 sm:p-8 shadow-sm ring-1 ring-black/5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-black/5 pb-4">
              <div className="flex items-center gap-2 text-emerald-700">
                <CheckCircle2 className="h-5 w-5" />
                <h3 className="font-editorial text-2xl font-bold text-[#111111]">
                  প্রাথমিক বিশ্লেষণ ফলাফল
                </h3>
              </div>
              <span className="rounded-full bg-[#F8F7F4] px-3 py-1 text-[11px] font-semibold text-[#666666]">
                মডেল: {result.model}
              </span>
            </div>

            {/* 1. ছবিতে কী দেখা যাচ্ছে */}
            <div>
              <h4 className="text-sm font-bold text-[#E9432E]">
                ছবিতে কী দেখা যাচ্ছে
              </h4>
              <p className="mt-1.5 text-sm leading-relaxed text-[#111111]">{result.summary}</p>
              {result.observations?.length > 0 && (
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[#333333]">
                  {result.observations.map((obs, i) => (
                    <li key={i}>{obs}</li>
                  ))}
                </ul>
              )}
            </div>

            {/* 2. সম্ভাব্য রোগ বা সমস্যা */}
            <div>
              <h4 className="text-sm font-bold text-[#111111]">
                সম্ভাব্য রোগ বা সমস্যা
              </h4>
              {result.possible_explanations?.length > 0 ? (
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[#333333]">
                  {result.possible_explanations.map((exp, i) => (
                    <li key={i}>{exp}</li>
                  ))}
                </ul>
              ) : (
                <p className="mt-1.5 text-sm text-[#555555]">
                  শুধুমাত্র ছবি থেকে নির্দিষ্ট কোনো রোগ নিশ্চিতভাবে বলা সম্ভব নয়।
                </p>
              )}
              {result.uncertainty && (
                <p className="mt-2 rounded-xl bg-[#F8F7F4] p-3 text-xs leading-relaxed text-[#555555]">
                  <strong>অনিশ্চয়তা:</strong> {result.uncertainty}
                </p>
              )}
              {result.limitations?.length > 0 && (
                <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-[#666666]">
                  {result.limitations.map((lim, i) => (
                    <li key={i}>{lim}</li>
                  ))}
                </ul>
              )}
            </div>

            {/* 3. সমস্যাটি কতটা জরুরি */}
            <div>
              <h4 className="text-sm font-bold text-[#111111]">
                সমস্যাটি কতটা জরুরি
              </h4>
              <p className="mt-1.5 text-sm leading-relaxed text-[#333333]">
                {result.urgency_level ||
                  "লক্ষণ ও তীব্রতার ওপর ভিত্তি করে একজন চিকিৎসকের মাধ্যমে মূল্যায়ন করানো প্রয়োজন।"}
              </p>
            </div>

            {/* 4. এখন কী করবেন */}
            <div>
              <h4 className="text-sm font-bold text-[#111111]">
                এখন কী করবেন
              </h4>
              {result.first_aid_guidance?.length > 0 && (
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[#333333]">
                  {result.first_aid_guidance.map((step, i) => (
                    <li key={i}>{step}</li>
                  ))}
                </ul>
              )}
              {result.recommended_next_steps?.length > 0 && (
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[#111111]">
                  {result.recommended_next_steps.map((step, i) => (
                    <li key={i}>{step}</li>
                  ))}
                </ul>
              )}
              {result.follow_up_questions?.length > 0 && (
                <div className="mt-3 rounded-xl bg-[#F8F7F4] p-3">
                  <p className="text-xs font-bold text-[#111111]">
                    চিকিৎসককে জানাতে পারেন এমন তথ্য:
                  </p>
                  <ul className="mt-1.5 list-disc space-y-1 pl-5 text-xs text-[#555555]">
                    {result.follow_up_questions.map((q, i) => (
                      <li key={i}>{q}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {/* 5. কোন বিশেষজ্ঞ ডাক্তার দেখাবেন */}
            <div>
              <h4 className="text-sm font-bold text-[#E9432E]">
                কোন বিশেষজ্ঞ ডাক্তার দেখাবেন
              </h4>
              <p className="mt-1.5 text-sm leading-relaxed text-[#333333]">
                {result.suggested_specialist ||
                  "প্রাথমিকভাবে একজন সাধারণ চিকিৎসক (Internal Medicine) অথবা সংশ্লিষ্ট বিশেষজ্ঞ ডাক্তারের পরামর্শ নিন।"}
              </p>
              <Link
                href={`/dashboard/location${
                  inferSpecialtyFilterParam(result.suggested_specialist)
                    ? `?specialty=${encodeURIComponent(
                        inferSpecialtyFilterParam(result.suggested_specialist)
                      )}`
                    : ""
                }`}
                className="mt-2.5 inline-flex items-center gap-1.5 rounded-full bg-[#111111] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#E9432E]"
              >
                ডাক্তার ও কাছাকাছি হাসপাতাল খুঁজুন
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>

            {/* 7. কখন জরুরি চিকিৎসা নিতে হবে */}
            <div
              role={result.emergency_warning_signs?.length > 0 ? "alert" : undefined}
              className={`rounded-2xl border p-4 text-xs leading-relaxed ${
                result.emergency_warning_signs?.length > 0
                  ? "border-[#E9432E] bg-[#E9432E]/10 text-[#111111]"
                  : "border-black/10 bg-[#F8F7F4] text-[#333333]"
              }`}
            >
              <h4 className="flex items-center gap-2 text-sm font-bold text-[#E9432E]">
                <AlertTriangle className="h-4 w-4 shrink-0" />
                কখন জরুরি চিকিৎসা নিতে হবে
              </h4>
              {result.emergency_warning_signs?.length > 0 ? (
                <>
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[#111111]">
                    {result.emergency_warning_signs.map((sign, i) => (
                      <li key={i}>{sign}</li>
                    ))}
                  </ul>
                  <p className="mt-2 font-semibold text-[#A52A1C]">
                    জরুরি সতর্কতামূলক লক্ষণ দেখা দিলে ডাক্তার খোঁজার জন্য অপেক্ষা না করে অবিলম্বে
                    নিকটস্থ হাসপাতালের জরুরি বিভাগে যান বা ৯৯৯ নম্বরে কল করুন।
                  </p>
                </>
              ) : (
                <p className="mt-1.5 text-sm">
                  হঠাৎ তীব্র ব্যথা বেড়ে গেলে, প্রচুর রক্তপাত হলে, জ্বর এলে, ক্ষত দ্রুত ছড়িয়ে
                  পড়লে বা শ্বাসকষ্ট দেখা দিলে অবিলম্বে জরুরি চিকিৎসা নিন।
                </p>
              )}
            </div>

            <p className="border-t border-black/5 pt-3 text-xs text-[#666666]">
              {result.disclaimer}
            </p>
          </section>

          <DoctorRecommendationsSection lang="bn" />

          <NearbyHospitalsSection
            title="কাছাকাছি হাসপাতাল"
            subtitle="আপনার বর্তমান অবস্থান অনুযায়ী"
            compact
            lang="bn"
          />
        </>
      )}
    </div>
  );
}
