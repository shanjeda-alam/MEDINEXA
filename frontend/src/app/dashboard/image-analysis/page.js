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
import { preparePhoto } from "@/lib/photo";
import DoctorRecommendationsSection from "@/components/dashboard/DoctorRecommendationsSection";
import PhotoConsent from "@/components/dashboard/PhotoConsent";
import NearbyHospitalsSection from "@/components/dashboard/NearbyHospitalsSection";
import { useI18n } from "@/i18n/I18nProvider";

function inferSpecialtyFilterParam(text) {
  const lower = String(text || "").toLowerCase();
  if (lower.includes("চর্ম") || lower.includes("dermat")) return "Dermatology";
  if (lower.includes("অর্থোপেডিক") || lower.includes("হাড়") || lower.includes("orthoped")) {
    return "Orthopedic";
  }
  if (lower.includes("নাক") || lower.includes("কান") || /\bent\b/.test(lower)) return "ENT";
  if (lower.includes("দাঁত") || lower.includes("dent")) return "Dental";
  if (lower.includes("হৃদ") || lower.includes("cardio")) return "Cardiologist";
  if (lower.includes("গাইন") || lower.includes("স্ত্রীরোগ") || lower.includes("gyn")) return "Gynecologist";
  if (lower.includes("মেডিসিন") || lower.includes("সাধারণ") || lower.includes("medicine")) {
    return "Medicine";
  }
  return "";
}

export default function MedicalImageAnalysisPage() {
  const { t, te, language } = useI18n();
  const [visionStatus, setVisionStatus] = useState(null);
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [symptoms, setSymptoms] = useState("");
  const [consent, setConsent] = useState(false);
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

  async function validateAndSetFile(chosen) {
    setError("");
    setResult(null);
    if (!chosen) return;

    let selected;
    try {
      selected = await preparePhoto(chosen);
    } catch (err) {
      setFile(null);
      setPreviewUrl("");
      setError(err.message);
      return;
    }

    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setConsent(false);
    setFile(selected);
    setPreviewUrl(URL.createObjectURL(selected));
  }

  function handleDrop(e) {
    e.preventDefault();
    setDragging(false);
    validateAndSetFile(e.dataTransfer?.files?.[0]);
  }

  async function runAnalysis() {
    if (!file || !consent || loading) return;

    setLoading(true);
    setError("");
    setResult(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("symptoms", symptoms.trim());
      formData.append("consent", "true");
      formData.append("language", language);

      const response = await fetch(`${API_BASE_URL}/api/image-analysis`, {
        method: "POST",
        credentials: "include",
        body: formData,
      });

      const data = await response.json().catch(() => null);
      if (!response.ok) {
        throw new Error(typeof data?.detail === "string" ? data.detail : "The image could not be analyzed. Please try again.");
      }
      setResult(data);
    } catch (err) {
      setError(err.message || "There was a problem analyzing the image. Please try again.");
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
            <p className="font-bold text-[#111111]">{t("Medical warning and emergency instructions")}</p>
            <p className="mt-1">{t("This AI analysis is only for preliminary information.")}{" "}<strong>{t("An image cannot confirm any disease,")}</strong>{" "}{t("and it does not replace advice from a registered doctor. For severe pain, heavy bleeding, trouble breathing or any emergency, call 999 or go to the nearest hospital emergency department without delay.")}</p>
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
              <h2 className="font-editorial text-2xl sm:text-3xl font-bold text-[#111111]">{t("Medical Image Analysis")}</h2>
              <p className="text-xs text-[#666666]">{t("Upload a photo of an injury or skin problem (JPEG, PNG or WebP).")}</p>
            </div>
          </div>
        </div>

        {visionStatus && !visionStatus.vision_enabled && (
          <div className="mt-4 rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-900">{t("Image analysis is not available right now.")}</div>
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
              {file ? file.name : t("Upload a photo of an injury or skin problem")}
            </span>
            <span className="mt-1 text-xs text-[#666666]">
              {file
                ? `${(file.size / 1024).toFixed(0)} KB · ${file.type}`
                : t("Drag an image here, or click to choose a JPEG, PNG or WebP")}
            </span>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => { validateAndSetFile(e.target.files?.[0]); e.target.value = ""; }}
              className="sr-only"
            />
          </label>

          {previewUrl && (
            <div className="overflow-hidden rounded-2xl border border-black/10 bg-[#F8F7F4] p-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={previewUrl}
                alt={t("Preview of the uploaded image")}
                className="mx-auto max-h-64 rounded-xl object-contain"
              />
            </div>
          )}

          <div>
            <label
              htmlFor="medical-symptoms"
              className="block text-xs font-bold text-[#111111]"
            >{t("Describe your symptoms (optional)")}</label>
            <textarea
              id="medical-symptoms"
              rows={3}
              value={symptoms}
              maxLength={2000}
              onChange={(e) => setSymptoms(e.target.value)}
              placeholder={t("Briefly describe how it happened, how long you have had it, and whether it hurts or itches...")}
              className="mt-2 w-full rounded-2xl border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] placeholder:text-[#666666]/70 focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>

          {file && <PhotoConsent checked={consent} onChange={setConsent} disabled={loading} />}

          {error && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 px-4 py-3 text-xs font-medium text-[#A52A1C]"
            >
              <span className="flex items-start gap-2">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                <span className="whitespace-pre-line">{te(error)}</span>
              </span>
              {file && !loading && (
                <button
                  type="button"
                  onClick={() => void runAnalysis()}
                  className="inline-flex items-center gap-1.5 rounded-full bg-[#E9432E] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#FF6333]"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />{t("Try again")}</button>
              )}
            </div>
          )}

          <button
            type="submit"
            disabled={!file || !consent || loading || visionStatus?.vision_enabled === false}
            className="inline-flex items-center gap-2 rounded-full bg-[#E9432E] px-7 py-3 text-sm font-semibold text-white transition-all hover:bg-[#FF6333] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {loading ? t("Analyzing image...") : t("Analyze Image")}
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
                <h3 className="font-editorial text-2xl font-bold text-[#111111]">{t("Preliminary results")}</h3>
              </div>
              <span className="rounded-full bg-amber-50 px-3 py-1 text-[11px] font-semibold text-amber-900">{t("Written by AI. Not a diagnosis.")}</span>
            </div>

            {/* 1. ছবিতে কী দেখা যাচ্ছে */}
            <div>
              <h4 className="text-sm font-bold text-[#E9432E]">{t("What is visible in the image")}</h4>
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
              <h4 className="text-sm font-bold text-[#111111]">{t("Possible conditions or problems")}</h4>
              {result.possible_explanations?.length > 0 ? (
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[#333333]">
                  {result.possible_explanations.map((exp, i) => (
                    <li key={i}>{exp}</li>
                  ))}
                </ul>
              ) : (
                <p className="mt-1.5 text-sm text-[#555555]">{t("No specific disease can be confirmed from an image alone.")}</p>
              )}
              {result.uncertainty && (
                <p className="mt-2 rounded-xl bg-[#F8F7F4] p-3 text-xs leading-relaxed text-[#555555]">
                  <strong>{t("Uncertainty:")}</strong> {result.uncertainty}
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
              <h4 className="text-sm font-bold text-[#111111]">{t("How urgent this is")}</h4>
              <p className="mt-1.5 text-sm leading-relaxed text-[#333333]">
                {result.urgency_level ||
                  t("A doctor should assess this based on your symptoms and how severe they are.")}
              </p>
            </div>

            {/* 4. এখন কী করবেন */}
            <div>
              <h4 className="text-sm font-bold text-[#111111]">{t("What to do now")}</h4>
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
                  <p className="text-xs font-bold text-[#111111]">{t("Information you can share with a doctor:")}</p>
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
              <h4 className="text-sm font-bold text-[#E9432E]">{t("Which specialist to see")}</h4>
              <p className="mt-1.5 text-sm leading-relaxed text-[#333333]">
                {result.suggested_specialist ||
                  t("Start with a general physician (internal medicine) or a relevant specialist.")}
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
              >{t("Find doctors and nearby hospitals")}<ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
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
                <AlertTriangle className="h-4 w-4 shrink-0" />{t("When to seek emergency care")}</h4>
              {result.emergency_warning_signs?.length > 0 ? (
                <>
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[#111111]">
                    {result.emergency_warning_signs.map((sign, i) => (
                      <li key={i}>{sign}</li>
                    ))}
                  </ul>
                  <p className="mt-2 font-semibold text-[#A52A1C]">{t("If you notice any emergency warning sign, do not wait to find a doctor. Go to the nearest hospital emergency department or call 999 immediately.")}</p>
                </>
              ) : (
                <p className="mt-1.5 text-sm">{t("Seek emergency care immediately if pain suddenly gets much worse, bleeding is heavy, you develop a fever, the wound spreads quickly, or you have trouble breathing.")}</p>
              )}
            </div>

            <p className="border-t border-black/5 pt-3 text-xs text-[#666666]">
              {result.disclaimer}
            </p>
          </section>

          <DoctorRecommendationsSection />

          <NearbyHospitalsSection
            title={t("Nearby Hospitals")}
            subtitle={t("Around your location")}
            compact
           
          />
        </>
      )}
    </div>
  );
}
