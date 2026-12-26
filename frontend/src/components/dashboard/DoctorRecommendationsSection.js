"use client";

import { useEffect, useState } from "react";
import {
  Building2,
  ExternalLink,
  Loader2,
  MapPin,
  Search,
  Stethoscope,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

const QUICK_SPECIALTY_CHIPS_EN = [
  { label: "All Specialties", value: "" },
  { label: "Medicine Specialist", value: "Medicine Specialist" },
  { label: "Cardiologist (Heart)", value: "Cardiologist" },
  { label: "Gynecologist", value: "Gynecologist" },
  { label: "Obstetrician", value: "Obstetrician" },
  { label: "Laparoscopic Surgeon", value: "Laparoscopic Surgeon" },
];

const QUICK_SPECIALTY_CHIPS_BN = [
  { label: "সকল বিশেষজ্ঞ", value: "" },
  { label: "মেডিসিন বিশেষজ্ঞ", value: "Medicine Specialist" },
  { label: "হৃদরোগ বিশেষজ্ঞ", value: "Cardiologist" },
  { label: "গাইনী বিশেষজ্ঞ", value: "Gynecologist" },
  { label: "প্রসূতি বিশেষজ্ঞ", value: "Obstetrician" },
  { label: "ল্যাপারোস্কোপিক সার্জন", value: "Laparoscopic Surgeon" },
];

export default function DoctorRecommendationsSection({ defaultLocation = "", lang = "en" }) {
  const bn = lang === "bn";
  const [doctors, setDoctors] = useState([]);
  const [specializations, setSpecializations] = useState([]);
  const [branches, setBranches] = useState([]);
  const [selectedSpec, setSelectedSpec] = useState("");
  const [selectedLocation, setSelectedLocation] = useState(defaultLocation);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const params = new URLSearchParams();
    if (query.trim()) params.set("q", query.trim());
    if (selectedSpec) params.set("specialization", selectedSpec);
    if (selectedLocation) params.set("location", selectedLocation);

    apiFetch(`/api/doctors?${params.toString()}`)
      .then((data) => {
        if (!active) return;
        setDoctors(data?.items || []);
        if (Array.isArray(data?.specializations)) setSpecializations(data.specializations);
        if (Array.isArray(data?.branches)) setBranches(data.branches);
        setError("");
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err.message ||
            (bn
              ? "ডাক্তারদের তালিকা লোড করা যায়নি। অনুগ্রহ করে আবার চেষ্টা করুন।"
              : "Could not load doctor recommendations.")
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [selectedSpec, selectedLocation, query, bn]);

  const chips = bn ? QUICK_SPECIALTY_CHIPS_BN : QUICK_SPECIALTY_CHIPS_EN;

  return (
    <section className="space-y-5 rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-5 sm:p-8 shadow-sm ring-1 ring-black/5">
      <div className="border-b border-black/5 pb-4">
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#E9432E]">
          {bn ? "বিশেষজ্ঞ ডাক্তার তালিকা" : "Suggested Care Directory"}
        </p>
        <h3 className="font-editorial mt-1 flex items-center gap-2 text-2xl font-bold text-[#111111]">
          <Stethoscope className="h-5 w-5 text-[#E9432E]" aria-hidden="true" />
          {bn ? "কোন বিশেষজ্ঞ ডাক্তার দেখাবেন" : "Find a Suitable Doctor"}
        </h3>
        <p className="mt-1.5 text-xs leading-relaxed text-[#666666]">
          {bn
            ? "আমাদের প্রকৃত ডাটাবেস থেকে বিশেষজ্ঞতা বা এলাকা অনুযায়ী ডাক্তার খুঁজুন। এগুলো শুধুমাত্র তথ্যগত পরামর্শ, কোনো নিশ্চিত রোগ নির্ণয় নয়। (ডাটাবেসে হাসপাতাল ও শহরের নাম রয়েছে; ফোন নম্বর ও স্থানাঙ্ক সংরক্ষিত নেই।)"
            : "Filter real specialists from our directory by specialty or city. These are directory suggestions only, not a medical diagnosis."}
        </p>
      </div>

      {/* Quick Specialty Suggestions */}
      <div className="flex flex-wrap gap-2">
        {chips.map((chip) => {
          const active = selectedSpec === chip.value;
          return (
            <button
              key={chip.label}
              type="button"
              onClick={() => setSelectedSpec(chip.value)}
              className={`rounded-full px-3 py-1.5 text-xs font-semibold transition-colors ${
                active
                  ? "bg-[#E9432E] text-white"
                  : "border border-black/10 bg-[#F8F7F4] text-[#111111] hover:border-[#E9432E] hover:text-[#E9432E]"
              }`}
            >
              {chip.label}
            </button>
          );
        })}
      </div>

      {/* Search & Filter Controls */}
      <div className="grid gap-3 rounded-2xl bg-[#F8F7F4] p-4 sm:grid-cols-3">
        <div className="relative">
          <Search
            className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#666666]"
            aria-hidden="true"
          />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={
              bn ? "ডাক্তার বা হাসপাতালের নাম লিখুন..." : "Search doctor, hospital, or keyword..."
            }
            aria-label={bn ? "ডাক্তার খুঁজুন" : "Search doctors"}
            className="w-full rounded-full border border-black/10 bg-white py-2.5 pl-10 pr-4 text-xs text-[#111111] focus:border-[#E9432E] focus:outline-none"
          />
        </div>

        <select
          value={selectedSpec}
          onChange={(e) => setSelectedSpec(e.target.value)}
          aria-label={bn ? "বিশেষজ্ঞতা নির্বাচন করুন" : "Filter by specialty"}
          className="rounded-full border border-black/10 bg-white px-4 py-2.5 text-xs font-medium text-[#111111] focus:border-[#E9432E] focus:outline-none"
        >
          <option value="">{bn ? "সকল বিশেষজ্ঞতা" : "All Dataset Specialties"}</option>
          {specializations.map((spec) => (
            <option key={spec} value={spec}>
              {spec}
            </option>
          ))}
        </select>

        <select
          value={selectedLocation}
          onChange={(e) => setSelectedLocation(e.target.value)}
          aria-label={bn ? "এলাকা নির্বাচন করুন" : "Filter by location"}
          className="rounded-full border border-black/10 bg-white px-4 py-2.5 text-xs font-medium text-[#111111] focus:border-[#E9432E] focus:outline-none"
        >
          <option value="">{bn ? "সকল এলাকা" : "All Locations"}</option>
          {branches.map((loc) => (
            <option key={loc} value={loc}>
              {loc}
            </option>
          ))}
        </select>
      </div>

      {/* Results */}
      {loading ? (
        <div className="flex items-center gap-2 rounded-2xl bg-[#F8F7F4] p-5 text-xs text-[#666666]">
          <Loader2 className="h-4 w-4 animate-spin text-[#E9432E]" />
          {bn ? "ডাক্তারদের তথ্য লোড হচ্ছে..." : "Loading doctors from dataset..."}
        </div>
      ) : error ? (
        <div
          role="alert"
          className="rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 p-4 text-xs font-medium text-[#A52A1C]"
        >
          {error}
        </div>
      ) : doctors.length === 0 ? (
        <div className="rounded-2xl bg-[#F8F7F4] p-5 text-xs leading-relaxed text-[#666666]">
          <p className="font-semibold text-[#111111]">
            {bn
              ? "বর্তমান ডাটাবেসে এই শর্ত অনুযায়ী কোনো ডাক্তার পাওয়া যায়নি।"
              : "No matching doctor was found in the current dataset."}
          </p>
          <p className="mt-1">
            {bn
              ? "আপনি ফিল্টার রিসেট করে সকল ডাক্তার দেখতে পারেন অথবা নিচের কাছাকাছি হাসপাতাল সেকশনে ক্লিনিক খুঁজতে পারেন।"
              : "You can clear filters to browse all available specialists, or use the Nearby Hospitals section below."}
          </p>
          <button
            type="button"
            onClick={() => {
              setSelectedSpec("");
              setSelectedLocation("");
              setQuery("");
            }}
            className="mt-3 rounded-full bg-[#111111] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#E9432E]"
          >
            {bn ? "সকল ডাক্তার দেখুন" : "Reset Filters"}
          </button>
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {doctors.map((doc) => {
            const mapQuery = [doc.hospital, doc.location || "Bangladesh"]
              .filter(Boolean)
              .join(", ");
            const mapSearchUrl = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(
              mapQuery
            )}`;

            return (
              <article
                key={doc.id}
                className="flex flex-col justify-between rounded-2xl border border-black/5 bg-[#F8F7F4] p-4 transition-shadow hover:shadow-sm"
              >
                <div>
                  <h4 className="font-semibold text-[#111111]">{doc.name}</h4>
                  <p className="mt-1 text-xs font-semibold text-[#E9432E]">
                    {doc.specialization || (bn ? "তথ্য পাওয়া যায়নি" : "Specialty: Not available")}
                  </p>
                  {doc.qualifications && (
                    <p className="mt-1 text-[11px] text-[#555555]">{doc.qualifications}</p>
                  )}

                  <dl className="mt-3 space-y-1 text-xs text-[#666666]">
                    <div>
                      <dt className="inline font-semibold text-[#111111]">
                        {bn ? "হাসপাতাল/চেম্বার: " : "Hospital/Chamber: "}
                      </dt>
                      <dd className="inline">
                        {doc.chamber || doc.hospital || (bn ? "তথ্য পাওয়া যায়নি" : "Not available")}
                      </dd>
                    </div>
                    <div>
                      <dt className="inline font-semibold text-[#111111]">
                        {bn ? "ঠিকানা/এলাকা: " : "Address/Area: "}
                      </dt>
                      <dd className="inline">
                        {doc.address || doc.location || (bn ? "তথ্য পাওয়া যায়নি" : "Not available")}
                      </dd>
                    </div>
                    <div>
                      <dt className="inline font-semibold text-[#111111]">
                        {bn ? "সময়সূচি: " : "Visiting Hours: "}
                      </dt>
                      <dd className="inline">
                        {doc.visiting_hours || (bn ? "তথ্য পাওয়া যায়নি" : "Not available")}
                      </dd>
                    </div>
                    <div>
                      <dt className="inline font-semibold text-[#111111]">
                        {bn ? "সিরিয়াল/যোগাযোগ: " : "Serial/Contact: "}
                      </dt>
                      <dd className="inline">
                        {doc.phone || (bn ? "তথ্য পাওয়া যায়নি" : "Not available")}
                      </dd>
                    </div>
                  </dl>
                </div>

                <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-black/5 pt-3">
                  <a
                    href={mapSearchUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-full bg-[#111111] px-3.5 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-[#E9432E]"
                  >
                    <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                    {bn ? "ম্যাপে দেখুন" : "Find on Map"}
                  </a>
                  {doc.profile_url && (
                    <a
                      href={doc.profile_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded-full border border-black/10 bg-white px-3 py-1.5 text-xs font-semibold text-[#555555] hover:border-[#E9432E] hover:text-[#E9432E]"
                    >
                      <Building2 className="h-3.5 w-3.5" aria-hidden="true" />
                      {bn ? "ডিরেক্টরি উৎস" : "Source Directory"}
                      <ExternalLink className="h-3 w-3" aria-hidden="true" />
                    </a>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
