"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Compass,
  ExternalLink,
  Globe,
  Loader2,
  Map as MapIcon,
  MapPin,
  Navigation,
  Phone,
  RefreshCw,
  Search,
  Stethoscope,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useDashboardUser } from "@/components/dashboard/DashboardContext";

const HospitalMap = dynamic(
  () => import("@/components/dashboard/HospitalMap"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[280px] sm:h-[340px] items-center justify-center rounded-2xl border border-black/10 bg-[#F8F7F4] text-xs font-medium text-[#666666]">
        <Loader2 className="mr-2 h-4 w-4 animate-spin text-[#E9432E]" />
        ম্যাপ লোড হচ্ছে...
      </div>
    ),
  }
);

const RADII_KM = [5, 10, 20];

function matchDoctorsToHospital(hospitalName, allDoctors) {
  if (!hospitalName || !Array.isArray(allDoctors) || allDoctors.length === 0) return [];
  const normHospital = hospitalName.toLowerCase();
  const tokens = normHospital
    .replaceAll(/[^a-z0-9\s]/g, " ")
    .split(/\s+/)
    .filter((t) => t.length >= 4 && !["hospital", "medical", "clinic", "college", "general", "limited"].includes(t));

  return allDoctors.filter((doc) => {
    const docHosp = (doc.hospital || "").toLowerCase();
    if (!docHosp) return false;
    if (docHosp.includes(normHospital) || normHospital.includes(docHosp)) return true;
    return tokens.some((tok) => docHosp.includes(tok));
  });
}

function DoctorTextRow({ doc }) {
  return (
    <div className="rounded-2xl border border-black/10 bg-white p-4 text-xs leading-relaxed text-[#333333]">
      <p className="text-sm font-bold text-[#111111]">{doc.name}</p>
      <dl className="mt-2 grid gap-1 sm:grid-cols-2">
        <div>
          <dt className="inline font-semibold text-[#111111]">বিশেষজ্ঞতা: </dt>
          <dd className="inline text-[#E9432E] font-medium">
            {doc.specialization || "তথ্য পাওয়া যায়নি"}
          </dd>
        </div>
        <div>
          <dt className="inline font-semibold text-[#111111]">হাসপাতাল বা চেম্বার: </dt>
          <dd className="inline">{doc.hospital || "তথ্য পাওয়া যায়নি"}</dd>
        </div>
        <div>
          <dt className="inline font-semibold text-[#111111]">যোগ্যতা: </dt>
          <dd className="inline">{doc.qualifications || "তথ্য পাওয়া যায়নি"}</dd>
        </div>
        <div>
          <dt className="inline font-semibold text-[#111111]">চেম্বারের ঠিকানা: </dt>
          <dd className="inline">
            {doc.location
              ? `${doc.location} (বিস্তারিত সড়ক ঠিকানা ডেটাবেসে নেই)`
              : "তথ্য পাওয়া যায়নি"}
          </dd>
        </div>
        <div>
          <dt className="inline font-semibold text-[#111111]">ফোন নম্বর: </dt>
          <dd className="inline">তথ্য পাওয়া যায়নি</dd>
        </div>
        <div>
          <dt className="inline font-semibold text-[#111111]">চেম্বারের সময়সূচি: </dt>
          <dd className="inline">তথ্য পাওয়া যায়নি</dd>
        </div>
        <div className="sm:col-span-2">
          <dt className="inline font-semibold text-[#111111]">বর্তমান অবস্থা: </dt>
          <dd className="inline font-medium text-[#666666]">
            বর্তমান availability যাচাই করা যায়নি
          </dd>
        </div>
      </dl>
      {doc.profile_url && (
        <div className="mt-2.5 border-t border-black/5 pt-2">
          <a
            href={doc.profile_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 font-semibold text-[#E9432E] hover:underline"
          >
            অফিশিয়াল প্রোফাইল লিংক
            <ExternalLink className="h-3 w-3" aria-hidden="true" />
          </a>
        </div>
      )}
    </div>
  );
}

export default function LocationPage() {
  const { user, setUser } = useDashboardUser();

  // Location & Hospital Search State
  const [coords, setCoords] = useState(null);
  const [locating, setLocating] = useState(false);
  const [geoError, setGeoError] = useState("");
  const [radiusKm, setRadiusKm] = useState(5);

  const [manualQuery, setManualQuery] = useState("");
  const [searchingPlace, setSearchingPlace] = useState(false);
  const [placeSuggestions, setPlaceSuggestions] = useState([]);
  const [placeSearchError, setPlaceSearchError] = useState("");

  const [hospitals, setHospitals] = useState([]);
  const [searchedRadiusKm, setSearchedRadiusKm] = useState(5);
  const [loadingHospitals, setLoadingHospitals] = useState(false);
  const [searchComplete, setSearchComplete] = useState(false);
  const [hospitalError, setHospitalError] = useState("");

  const [expandedDetailsId, setExpandedDetailsId] = useState(null);
  const [expandedDoctorsId, setExpandedDoctorsId] = useState(null);
  const [selectedHospitalId, setSelectedHospitalId] = useState(null);
  const [showMap, setShowMap] = useState(false);
  const mapSectionRef = useRef(null);

  // Doctor Dataset & Text Filters State
  const [allDoctors, setAllDoctors] = useState([]);
  const [loadingDoctors, setLoadingDoctors] = useState(true);
  const [doctorsError, setDoctorsError] = useState("");
  const [filterHospital, setFilterHospital] = useState("");
  const [filterSpec, setFilterSpec] = useState(() => {
    if (typeof window === "undefined") return "";
    return new URLSearchParams(window.location.search).get("specialty") || "";
  });
  const [filterDoctorQuery, setFilterDoctorQuery] = useState("");
  const [filterAreaQuery, setFilterAreaQuery] = useState("");

  // Saved Profile Location State
  const [division, setDivision] = useState(user?.profile?.division || "");
  const [district, setDistrict] = useState(user?.profile?.district || "");
  const [area, setArea] = useState(user?.profile?.area || "");
  const [saving, setSaving] = useState(false);
  const [profileError, setProfileError] = useState("");
  const [saveMessage, setSaveMessage] = useState("");

  useEffect(() => {
    let active = true;
    apiFetch("/api/doctors")
      .then((data) => {
        if (!active) return;
        setAllDoctors(data?.items || []);
        setDoctorsError("");
      })
      .catch((err) => {
        if (!active) return;
        setDoctorsError(err.message || "ডাক্তারদের তালিকা লোড করা যায়নি।");
      })
      .finally(() => {
        if (active) setLoadingDoctors(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const loadNearbyHospitals = useCallback(
    async (latitude, longitude, searchRadius = radiusKm) => {
      setLoadingHospitals(true);
      setSearchComplete(false);
      setHospitalError("");
      setHospitals([]);
      setSelectedHospitalId(null);
      setExpandedDetailsId(null);
      setExpandedDoctorsId(null);

      try {
        const data = await apiFetch("/api/hospitals/nearby", {
          method: "POST",
          body: JSON.stringify({
            latitude: Number(latitude),
            longitude: Number(longitude),
            radius_km: Number(searchRadius),
          }),
        });
        const list = data?.hospitals || [];
        setHospitals(list);
        setSearchedRadiusKm(Number(data?.radius_km || searchRadius));
        setSearchComplete(true);
        if (list.length > 0) setSelectedHospitalId(list[0].id);
      } catch (err) {
        setHospitalError(
          err.message ||
            "কাছাকাছি হাসপাতাল খুঁজে পাওয়া যায়নি। অনুগ্রহ করে আবার চেষ্টা করুন।"
        );
      } finally {
        setLoadingHospitals(false);
      }
    },
    [radiusKm]
  );

  function handleRequestLocation() {
    setGeoError("");
    setPlaceSearchError("");
    if (typeof window === "undefined" || !("geolocation" in navigator)) {
      setGeoError(
        "আপনার ব্রাউজারে GPS লোকেশন সমর্থিত নয়। অনুগ্রহ করে নিচে আপনার এলাকা বা শহরের নাম লিখে খুঁজুন।"
      );
      return;
    }

    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const latitude = position.coords.latitude;
        const longitude = position.coords.longitude;
        setCoords({
          latitude: Number(latitude.toFixed(5)),
          longitude: Number(longitude.toFixed(5)),
          accuracy: Math.round(position.coords.accuracy),
          label: "আপনার বর্তমান GPS অবস্থান",
        });
        setPlaceSuggestions([]);
        setLocating(false);
        void loadNearbyHospitals(latitude, longitude, radiusKm);
      },
      (err) => {
        setLocating(false);
        if (err.code === err.PERMISSION_DENIED) {
          setGeoError(
            "লোকেশন অনুমতি বাতিল করা হয়েছে। আপনি নিচে আপনার এলাকা, ঠিকানা বা শহরের নাম লিখে হাসপাতাল খুঁজতে পারবেন।"
          );
        } else {
          setGeoError(
            "আপনার বর্তমান GPS অবস্থান পাওয়া যায়নি। অনুগ্রহ করে নিচে এলাকার নাম লিখে খুঁজুন।"
          );
        }
      },
      { enableHighAccuracy: false, timeout: 10000 }
    );
  }

  async function handleManualPlaceSearch(e) {
    e.preventDefault();
    const trimmed = manualQuery.trim();
    if (trimmed.length < 2 || searchingPlace) return;

    setPlaceSearchError("");
    setSearchingPlace(true);
    setPlaceSuggestions([]);
    try {
      const data = await apiFetch(
        `/api/hospitals/geocode?q=${encodeURIComponent(trimmed)}`
      );
      const results = data?.results || [];
      if (results.length === 0) {
        setPlaceSearchError(
          "এই নামে কোনো অবস্থান পাওয়া যায়নি। অনুগ্রহ করে শহর বা এলাকার নাম লিখুন (যেমন: Dhanmondi, Dhaka)।"
        );
      } else if (results.length === 1) {
        selectManualPlace(results[0]);
      } else {
        setPlaceSuggestions(results);
      }
    } catch (err) {
      setPlaceSearchError(err.message || "অবস্থান অনুসন্ধান করা যায়নি।");
    } finally {
      setSearchingPlace(false);
    }
  }

  function selectManualPlace(place) {
    setPlaceSuggestions([]);
    setGeoError("");
    setPlaceSearchError("");
    setCoords({
      latitude: Number(place.latitude.toFixed(5)),
      longitude: Number(place.longitude.toFixed(5)),
      accuracy: null,
      label: place.label,
    });
    void loadNearbyHospitals(place.latitude, place.longitude, radiusKm);
  }

  function handleRadiusChange(nextRadius) {
    setRadiusKm(nextRadius);
    if (coords && !loadingHospitals) {
      void loadNearbyHospitals(coords.latitude, coords.longitude, nextRadius);
    }
  }

  function handleFocusMap(hospitalId) {
    setSelectedHospitalId(hospitalId);
    setShowMap(true);
    setTimeout(() => {
      mapSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }, 100);
  }

  async function handleSaveLocation(e) {
    e.preventDefault();
    setSaveMessage("");
    setProfileError("");
    setSaving(true);
    try {
      const updated = await apiFetch("/api/auth/profile", {
        method: "PUT",
        body: JSON.stringify({
          blood_group: user?.profile?.blood_group || null,
          division: division || null,
          district: district || null,
          area: area || null,
          date_of_birth: user?.profile?.date_of_birth || null,
        }),
      });
      setUser((prev) => (prev ? { ...prev, profile: updated } : prev));
      setSaveMessage("আপনার প্রোফাইলে অবস্থান সফলভাবে সংরক্ষণ করা হয়েছে।");
    } catch (err) {
      setProfileError(err.message || "অবস্থান সংরক্ষণ করা যায়নি।");
    } finally {
      setSaving(false);
    }
  }

  const datasetHospitals = useMemo(
    () => Array.from(new Set(allDoctors.map((d) => d.hospital).filter(Boolean))).sort(),
    [allDoctors]
  );

  const datasetSpecs = useMemo(
    () => Array.from(new Set(allDoctors.map((d) => d.specialization).filter(Boolean))).sort(),
    [allDoctors]
  );

  const filteredDoctors = useMemo(() => {
    const qDoc = filterDoctorQuery.trim().toLowerCase();
    const qArea = filterAreaQuery.trim().toLowerCase();

    return allDoctors.filter((doc) => {
      if (filterHospital && doc.hospital !== filterHospital) return false;
      if (filterSpec && doc.specialization !== filterSpec) return false;
      if (qArea) {
        const locText = `${doc.location || ""} ${doc.hospital || ""}`.toLowerCase();
        if (!locText.includes(qArea)) return false;
      }
      if (qDoc) {
        const docText = `${doc.name || ""} ${doc.specialization || ""} ${doc.qualifications || ""} ${doc.hospital || ""}`.toLowerCase();
        if (!docText.includes(qDoc)) return false;
      }
      return true;
    });
  }, [allDoctors, filterHospital, filterSpec, filterDoctorQuery, filterAreaQuery]);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {/* 1. Location Controls & Text-First Nearby Hospitals */}
      <section className="rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-5 sm:p-7 shadow-sm ring-1 ring-black/5">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-black/5 pb-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-[#E9432E]">
              অবস্থান ও নিকটস্থ চিকিৎসাসেবা
            </p>
            <h2 className="font-editorial mt-1 text-2xl sm:text-3xl font-bold text-[#111111]">
              কাছাকাছি হাসপাতাল ও ডাক্তার খুঁজুন
            </h2>
            <p className="mt-1 text-xs text-[#666666]">
              আপনার বর্তমান GPS অবস্থান দিন অথবা এলাকার নাম লিখে আপনার আশেপাশের প্রকৃত হাসপাতালের
              তালিকা দেখুন।
            </p>
          </div>

          <button
            type="button"
            onClick={handleRequestLocation}
            disabled={locating || loadingHospitals}
            className="inline-flex w-full sm:w-auto items-center justify-center gap-2 rounded-full bg-[#E9432E] px-5 py-2.5 text-xs font-semibold text-white transition-all hover:bg-[#FF6333] disabled:opacity-60"
          >
            {locating ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Navigation className="h-4 w-4" />
            )}
            {locating
              ? "অবস্থান নির্ণয় হচ্ছে..."
              : loadingHospitals
                ? "খোঁজা হচ্ছে..."
                : "আমার বর্তমান অবস্থান ব্যবহার করুন"}
          </button>
        </div>

        {/* Manual area search */}
        <form
          onSubmit={handleManualPlaceSearch}
          className="mt-4 flex flex-col gap-2.5 rounded-2xl bg-[#F8F7F4] p-3.5 sm:flex-row sm:items-center"
        >
          <div className="relative flex-1">
            <Search
              className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#666666]"
              aria-hidden="true"
            />
            <input
              type="text"
              value={manualQuery}
              onChange={(e) => setManualQuery(e.target.value)}
              placeholder="অথবা আপনার এলাকা, ঠিকানা বা শহরের নাম লিখুন (যেমন: Dhanmondi, Dhaka)"
              aria-label="এলাকা বা ঠিকানা লিখুন"
              className="w-full rounded-full border border-black/10 bg-white py-2.5 pl-10 pr-4 text-sm text-[#111111] placeholder:text-[#666666]/70 focus:border-[#E9432E] focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={searchingPlace || manualQuery.trim().length < 2}
            className="inline-flex items-center justify-center gap-2 rounded-full bg-[#111111] px-5 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-[#E9432E] disabled:opacity-50"
          >
            {searchingPlace && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            এলাকা খুঁজুন
          </button>
        </form>

        {placeSearchError && (
          <p role="alert" className="mt-2 text-xs font-medium text-[#E9432E]">
            {placeSearchError}
          </p>
        )}

        {placeSuggestions.length > 0 && (
          <div className="mt-3 rounded-2xl border border-black/10 bg-[#FFFFFF] p-2 shadow-sm">
            <p className="px-2 py-1 text-[11px] font-bold text-[#666666]">
              সঠিক অবস্থানটি নির্বাচন করুন:
            </p>
            <ul className="divide-y divide-black/5">
              {placeSuggestions.map((place, idx) => (
                <li key={`${place.latitude}-${place.longitude}-${idx}`}>
                  <button
                    type="button"
                    onClick={() => selectManualPlace(place)}
                    className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs text-[#111111] transition-colors hover:bg-[#F8F7F4]"
                  >
                    <MapPin className="h-4 w-4 shrink-0 text-[#E9432E]" aria-hidden="true" />
                    <span className="line-clamp-2">{place.label}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}

        {geoError && (
          <div
            role="alert"
            className="mt-4 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 px-4 py-3 text-xs font-medium text-[#E9432E]"
          >
            {geoError}
          </div>
        )}

        {coords && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#F8F7F4] p-3.5 text-xs">
            <div className="flex items-center gap-3 min-w-0">
              <Compass className="h-5 w-5 shrink-0 text-[#E9432E]" aria-hidden="true" />
              <div className="min-w-0">
                <p className="font-bold text-[#111111] break-words">
                  সক্রিয় স্থানাঙ্ক: {coords.latitude}, {coords.longitude}
                </p>
                <p className="text-[#666666] break-words">
                  {coords.accuracy ? `GPS নির্ভুলতা: ±${coords.accuracy} মিটার` : coords.label}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-[11px] font-bold text-[#666666]">দূরত্ব সীমা:</span>
              {RADII_KM.map((r) => (
                <button
                  key={r}
                  type="button"
                  disabled={loadingHospitals}
                  onClick={() => handleRadiusChange(r)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold transition-colors ${
                    radiusKm === r
                      ? "bg-[#E9432E] text-white"
                      : "border border-black/10 bg-white text-[#111111] hover:border-[#E9432E] hover:text-[#E9432E]"
                  }`}
                >
                  {r} কিমি
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Heading & Scrollable Text List of Hospitals */}
        <div className="mt-6">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-black/5 pb-3">
            <h3 className="font-editorial text-xl sm:text-2xl font-bold text-[#111111]">
              আপনার কাছাকাছি হাসপাতাল
            </h3>
            {searchComplete && (
              <span className="text-xs font-semibold text-[#666666]">
                মোট {hospitals.length}টি হাসপাতাল পাওয়া গেছে ({searchedRadiusKm} কিমি-এর মধ্যে)
              </span>
            )}
          </div>

          <div aria-live="polite" className="mt-4">
            {!coords && !loadingHospitals && !searchComplete && (
              <div className="rounded-2xl bg-[#F8F7F4] p-5 text-sm leading-relaxed text-[#666666]">
                আপনার কাছাকাছি হাসপাতাল দেখতে উপরে{" "}
                <strong className="text-[#111111]">আমার বর্তমান অবস্থান ব্যবহার করুন</strong> বাটনে
                ক্লিক করুন অথবা আপনার এলাকার নাম লিখে খুঁজুন।
              </div>
            )}

            {loadingHospitals && (
              <div className="flex items-center gap-3 rounded-2xl bg-[#F8F7F4] p-5 text-sm text-[#666666]">
                <Loader2 className="h-5 w-5 animate-spin text-[#E9432E]" />
                {radiusKm} কিমি-এর মধ্যে ওপেনস্ট্রিটম্যাপ থেকে প্রকৃত হাসপাতাল খোঁজা হচ্ছে...
              </div>
            )}

            {hospitalError && (
              <div
                role="alert"
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E9432E]/25 bg-[#E9432E]/5 p-4 text-sm text-[#A52A1C]"
              >
                <span>{hospitalError}</span>
                {coords && (
                  <button
                    type="button"
                    onClick={() =>
                      loadNearbyHospitals(coords.latitude, coords.longitude, radiusKm)
                    }
                    className="inline-flex items-center gap-1.5 rounded-full bg-[#E9432E] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#FF6333]"
                  >
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    আবার চেষ্টা করুন
                  </button>
                )}
              </div>
            )}

            {searchComplete && hospitals.length === 0 && (
              <div className="rounded-2xl bg-[#F8F7F4] p-5 text-sm leading-relaxed text-[#666666]">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <span>
                    {searchedRadiusKm} কিমি-এর মধ্যে ওপেনস্ট্রিটম্যাপে কোনো হাসপাতাল পাওয়া যায়নি।
                  </span>
                  {searchedRadiusKm < 20 && (
                    <button
                      type="button"
                      onClick={() => handleRadiusChange(searchedRadiusKm === 5 ? 10 : 20)}
                      className="rounded-full bg-[#111111] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#E9432E]"
                    >
                      {searchedRadiusKm === 5 ? "১০ কিমি" : "২০ কিমি"} পর্যন্ত বাড়িয়ে খুঁজুন
                    </button>
                  )}
                </div>
              </div>
            )}

            {hospitals.length > 0 && (
              <div className="max-h-[680px] space-y-4 overflow-y-auto pr-1">
                {hospitals.map((hospital, idx) => {
                  const distanceText =
                    hospital.distance_meters < 1000
                      ? `${Math.round(hospital.distance_meters)} মিটার`
                      : `${(hospital.distance_meters / 1000).toFixed(2)} কিমি`;
                  const isDetailsOpen = expandedDetailsId === hospital.id;
                  const isDoctorsOpen = expandedDoctorsId === hospital.id;
                  const matchedDoctors = isDoctorsOpen
                    ? matchDoctorsToHospital(hospital.name, allDoctors)
                    : [];

                  return (
                    <article
                      key={hospital.id}
                      className="rounded-2xl border border-black/10 bg-[#F8F7F4] p-4 sm:p-5 text-sm"
                    >
                      <div className="space-y-1.5 text-[#333333]">
                        <p className="text-base font-bold text-[#111111]">
                          {idx + 1}. হাসপাতালের নাম: {hospital.name}
                        </p>
                        <p className="text-xs sm:text-sm">
                          <strong className="text-[#111111]">ঠিকানা:</strong>{" "}
                          {hospital.address || "তথ্য পাওয়া যায়নি"}
                        </p>
                        <p className="text-xs sm:text-sm">
                          <strong className="text-[#111111]">দূরত্ব:</strong>{" "}
                          <span className="font-semibold text-[#E9432E]">{distanceText}</span>{" "}
                          <span className="text-xs text-[#666666]">
                            (সরাসরি দূরত্ব, গাড়ি চালানোর দূরত্ব নয়)
                          </span>
                        </p>
                        <p className="text-xs sm:text-sm">
                          <strong className="text-[#111111]">ফোন:</strong>{" "}
                          {hospital.phone ? (
                            <a
                              href={`tel:${hospital.phone}`}
                              className="inline-flex items-center gap-1 font-semibold text-[#111111] underline decoration-black/20 hover:text-[#E9432E]"
                            >
                              <Phone className="h-3.5 w-3.5" aria-hidden="true" />
                              {hospital.phone}
                            </a>
                          ) : (
                            "তথ্য পাওয়া যায়নি"
                          )}
                        </p>
                        <p className="text-xs sm:text-sm">
                          <strong className="text-[#111111]">ওয়েবসাইট:</strong>{" "}
                          {hospital.website ? (
                            <a
                              href={hospital.website}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 font-semibold text-[#111111] underline decoration-black/20 hover:text-[#E9432E] break-all"
                            >
                              <Globe className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                              {hospital.website}
                            </a>
                          ) : (
                            "তথ্য পাওয়া যায়নি"
                          )}
                        </p>
                        {hospital.hospital_type && (
                          <p className="text-xs sm:text-sm">
                            <strong className="text-[#111111]">হাসপাতালের ধরন:</strong>{" "}
                            {hospital.hospital_type}
                          </p>
                        )}
                        <p className="text-xs text-[#666666]">
                          <strong className="text-[#111111]">তথ্যের উৎস:</strong>{" "}
                          {hospital.source || "OpenStreetMap"} ·{" "}
                          <strong className="text-[#111111]">সর্বশেষ যাচাই:</strong>{" "}
                          {hospital.last_updated || "তথ্য পাওয়া যায়নি"}
                        </p>
                      </div>

                      {/* Actions */}
                      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-black/10 pt-3">
                        <button
                          type="button"
                          onClick={() =>
                            setExpandedDetailsId(isDetailsOpen ? null : hospital.id)
                          }
                          className="inline-flex items-center gap-1 rounded-full border border-black/15 bg-white px-3.5 py-1.5 text-xs font-semibold text-[#111111] hover:border-[#E9432E] hover:text-[#E9432E]"
                        >
                          বিস্তারিত দেখুন
                          {isDetailsOpen ? (
                            <ChevronUp className="h-3.5 w-3.5" />
                          ) : (
                            <ChevronDown className="h-3.5 w-3.5" />
                          )}
                        </button>

                        <button
                          type="button"
                          onClick={() =>
                            setExpandedDoctorsId(isDoctorsOpen ? null : hospital.id)
                          }
                          className={`inline-flex items-center gap-1 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                            isDoctorsOpen
                              ? "bg-[#111111] text-white"
                              : "border border-black/15 bg-white text-[#111111] hover:border-[#E9432E] hover:text-[#E9432E]"
                          }`}
                        >
                          <Stethoscope className="h-3.5 w-3.5" aria-hidden="true" />
                          ডাক্তার দেখুন
                        </button>

                        <button
                          type="button"
                          onClick={() => handleFocusMap(hospital.id)}
                          className="inline-flex items-center gap-1 rounded-full border border-black/15 bg-white px-3.5 py-1.5 text-xs font-semibold text-[#555555] hover:border-[#E9432E] hover:text-[#E9432E]"
                        >
                          <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                          ম্যাপে দেখুন
                        </button>

                        <a
                          href={hospital.google_directions_url}
                          target="_blank"
                          rel="noreferrer"
                          className="ml-auto inline-flex items-center gap-1 rounded-full bg-[#E9432E] px-4 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-[#FF6333]"
                        >
                          দিকনির্দেশনা
                          <Navigation className="h-3.5 w-3.5" aria-hidden="true" />
                        </a>
                      </div>

                      {/* Expandable Details */}
                      {isDetailsOpen && (
                        <div className="mt-3 rounded-xl border border-black/10 bg-white p-3.5 text-xs text-[#555555] space-y-1">
                          <p>
                            <strong className="text-[#111111]">তথ্যের উৎস:</strong>{" "}
                            {hospital.source || "OpenStreetMap"}
                          </p>
                          <p>
                            <strong className="text-[#111111]">স্থানাঙ্ক:</strong>{" "}
                            {hospital.latitude}, {hospital.longitude}
                          </p>
                          {hospital.departments && hospital.departments.length > 0 && (
                            <p>
                              <strong className="text-[#111111]">বিভাগসমূহ:</strong>{" "}
                              {hospital.departments.join(", ")}
                            </p>
                          )}
                          <p>
                            <a
                              href={hospital.osm_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 font-semibold text-[#E9432E] hover:underline"
                            >
                              ওপেনস্ট্রিটম্যাপে বিস্তারিত দেখুন
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          </p>
                        </div>
                      )}

                      {/* Expandable Doctors for This Hospital */}
                      {isDoctorsOpen && (
                        <div className="mt-3 space-y-2.5 rounded-xl border border-[#E9432E]/25 bg-white p-4">
                          <p className="text-xs font-bold text-[#111111]">
                            {hospital.name} — সংশ্লিষ্ট ডাক্তারদের তালিকা:
                          </p>
                          {loadingDoctors ? (
                            <p className="text-xs text-[#666666]">ডাক্তারদের তথ্য লোড হচ্ছে...</p>
                          ) : matchedDoctors.length === 0 ? (
                            <p className="text-xs leading-relaxed text-[#666666]">
                              এই হাসপাতালের যাচাইকৃত ডাক্তারদের তথ্য পাওয়া যায়নি। অফিসিয়াল
                              ওয়েবসাইট দেখুন।{" "}
                              {hospital.website && (
                                <a
                                  href={hospital.website}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="font-semibold text-[#E9432E] underline"
                                >
                                  ({hospital.website})
                                </a>
                              )}
                            </p>
                          ) : (
                            <div className="space-y-2.5">
                              {matchedDoctors.map((doc) => (
                                <DoctorTextRow key={doc.id} doc={doc} />
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </article>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* 2. Dedicated Text-Based Doctor List & Filters */}
      <section className="rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-5 sm:p-7 shadow-sm ring-1 ring-black/5">
        <div className="border-b border-black/5 pb-4">
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-[#E9432E]">
            ডাক্তার ডিরেক্টরি
          </p>
          <h3 className="font-editorial mt-1 flex items-center gap-2 text-2xl font-bold text-[#111111]">
            <Stethoscope className="h-5 w-5 text-[#E9432E]" aria-hidden="true" />
            ডাক্তারদের তালিকা ও ফিল্টার
          </h3>
          <p className="mt-1 text-xs text-[#666666]">
            ডাটাবেসে সংরক্ষিত প্রকৃত ডাক্তারদের তথ্য। ডাটাবেসে ফোন নম্বর ও সময়সূচি না থাকায় সেগুলো
            &ldquo;তথ্য পাওয়া যায়নি&rdquo; হিসেবে দেখানো হয়েছে।
          </p>
        </div>

        <div className="mt-4 grid gap-3 rounded-2xl bg-[#F8F7F4] p-4 sm:grid-cols-2 lg:grid-cols-4">
          <select
            value={filterHospital}
            onChange={(e) => setFilterHospital(e.target.value)}
            aria-label="হাসপাতাল নির্বাচন"
            className="rounded-full border border-black/10 bg-white px-4 py-2.5 text-xs font-medium text-[#111111] focus:border-[#E9432E] focus:outline-none"
          >
            <option value="">হাসপাতাল নির্বাচন (সকল)</option>
            {datasetHospitals.map((h) => (
              <option key={h} value={h}>
                {h}
              </option>
            ))}
          </select>

          <select
            value={filterSpec}
            onChange={(e) => setFilterSpec(e.target.value)}
            aria-label="বিশেষজ্ঞতা নির্বাচন"
            className="rounded-full border border-black/10 bg-white px-4 py-2.5 text-xs font-medium text-[#111111] focus:border-[#E9432E] focus:outline-none"
          >
            <option value="">বিশেষজ্ঞতা নির্বাচন (সকল)</option>
            {datasetSpecs.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>

          <input
            type="text"
            value={filterDoctorQuery}
            onChange={(e) => setFilterDoctorQuery(e.target.value)}
            placeholder="ডাক্তার খোঁজার search box..."
            aria-label="ডাক্তার খুঁজুন"
            className="rounded-full border border-black/10 bg-white px-4 py-2.5 text-xs text-[#111111] focus:border-[#E9432E] focus:outline-none"
          />

          <input
            type="text"
            value={filterAreaQuery}
            onChange={(e) => setFilterAreaQuery(e.target.value)}
            placeholder="এলাকা অনুযায়ী search (যেমন: Dhaka)..."
            aria-label="এলাকা অনুযায়ী খুঁজুন"
            className="rounded-full border border-black/10 bg-white px-4 py-2.5 text-xs text-[#111111] focus:border-[#E9432E] focus:outline-none"
          />
        </div>

        <div className="mt-4">
          {loadingDoctors ? (
            <div className="flex items-center gap-2 rounded-2xl bg-[#F8F7F4] p-4 text-xs text-[#666666]">
              <Loader2 className="h-4 w-4 animate-spin text-[#E9432E]" />
              ডাক্তারদের তালিকা লোড হচ্ছে...
            </div>
          ) : doctorsError ? (
            <div className="rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 p-4 text-xs text-[#A52A1C]">
              {doctorsError}
            </div>
          ) : filteredDoctors.length === 0 ? (
            <div className="rounded-2xl bg-[#F8F7F4] p-4 text-xs text-[#666666]">
              নির্বাচিত শর্ত অনুযায়ী কোনো ডাক্তার পাওয়া যায়নি।
            </div>
          ) : (
            <div className="max-h-[460px] space-y-3 overflow-y-auto pr-1">
              {filteredDoctors.map((doc) => (
                <DoctorTextRow key={doc.id} doc={doc} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* 3. Secondary Map Panel */}
      {coords && (
        <section
          ref={mapSectionRef}
          className="rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-5 sm:p-7 shadow-sm ring-1 ring-black/5"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <MapIcon className="h-5 w-5 text-[#E9432E]" aria-hidden="true" />
              <h3 className="font-editorial text-xl font-bold text-[#111111]">
                ইন্টারঅ্যাক্টিভ ম্যাপ (সহায়ক ভিউ)
              </h3>
            </div>
            <button
              type="button"
              onClick={() => setShowMap((prev) => !prev)}
              className="rounded-full border border-black/15 bg-[#F8F7F4] px-4 py-1.5 text-xs font-semibold text-[#111111] hover:border-[#E9432E] hover:text-[#E9432E]"
            >
              {showMap ? "ম্যাপ লুকান" : "ম্যাপ দেখুন"}
            </button>
          </div>

          {showMap && (
            <div className="mt-4">
              <HospitalMap
                center={coords}
                hospitals={hospitals}
                selectedHospitalId={selectedHospitalId}
                onSelectHospital={setSelectedHospitalId}
              />
            </div>
          )}
        </section>
      )}

      {/* 4. Saved Care Profile */}
      <section className="rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-5 sm:p-7 shadow-sm ring-1 ring-black/5">
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#E9432E]">
          প্রোফাইল অবস্থান
        </p>
        <h2 className="font-editorial mt-2 text-2xl font-bold text-[#111111]">
          আপনার স্থায়ী এলাকা সংরক্ষণ করুন
        </h2>

        {profileError && (
          <div
            role="alert"
            className="mt-4 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 px-4 py-3 text-xs font-medium text-[#E9432E]"
          >
            {profileError}
          </div>
        )}

        {saveMessage && (
          <div
            role="status"
            className="mt-4 flex items-center gap-2 rounded-2xl border border-emerald-600/20 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {saveMessage}
          </div>
        )}

        <form onSubmit={handleSaveLocation} className="mt-5 grid gap-4 sm:grid-cols-3">
          <div>
            <label className="block text-xs font-bold text-[#111111]">বিভাগ (Division)</label>
            <input
              type="text"
              value={division}
              onChange={(e) => setDivision(e.target.value)}
              placeholder="যেমন: Dhaka"
              className="mt-2 w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-[#111111]">জেলা (District)</label>
            <input
              type="text"
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
              placeholder="যেমন: Dhaka"
              className="mt-2 w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-[#111111]">এলাকা (Area)</label>
            <input
              type="text"
              value={area}
              onChange={(e) => setArea(e.target.value)}
              placeholder="যেমন: Dhanmondi"
              className="mt-2 w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>

          <div className="sm:col-span-3 pt-1">
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 rounded-full bg-[#111111] px-6 py-3 text-xs font-semibold text-white transition-colors hover:bg-[#E9432E] disabled:opacity-60"
            >
              {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              প্রোফাইলে অবস্থান সংরক্ষণ করুন
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
