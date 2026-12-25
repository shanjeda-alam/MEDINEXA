"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { useSearchParams } from "next/navigation";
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
import { T, useI18n } from "@/i18n/I18nProvider";

const HospitalMap = dynamic(
  () => import("@/components/dashboard/HospitalMap"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[280px] sm:h-[340px] items-center justify-center rounded-2xl border border-black/10 bg-[#F8F7F4] text-xs font-medium text-[#666666]">
        <Loader2 className="mr-2 h-4 w-4 animate-spin text-[#E9432E]" /><T>{"Loading map..."}</T></div>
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
    .filter((t) => t.length >= 4 && !["hospital", "medical", "clinic", "college", "general", "limited", "dhaka", "bangladesh", "national", "institute", "center", "centre", "care", "health", "healthcare", "diagnostic", "specialized", "specialised", "university", "road"].includes(t));

  return allDoctors.filter((doc) => {
    const docHosp = (doc.hospital || "").toLowerCase();
    if (!docHosp) return false;
    if (docHosp.includes(normHospital) || normHospital.includes(docHosp)) return true;
    return tokens.some((tok) => docHosp.includes(tok));
  });
}

function DoctorTextRow({ doc }) {
  const { t } = useI18n();
  return (
    <div className="rounded-2xl border border-black/10 bg-white p-4 text-xs leading-relaxed text-[#333333]">
      <p className="text-sm font-bold text-[#111111]">{doc.name}</p>
      <dl className="mt-2 grid gap-1 sm:grid-cols-2">
        <div>
          <dt className="inline font-semibold text-[#111111]">{t("Specialty:")}{" "}</dt>
          <dd className="inline text-[#E9432E] font-medium">
            {t(doc.specialization || "Not available")}
          </dd>
        </div>
        <div>
          <dt className="inline font-semibold text-[#111111]">{t("Hospital or chamber:")}{" "}</dt>
          <dd className="inline">{doc.hospital || t("Not available")}</dd>
        </div>
        <div>
          <dt className="inline font-semibold text-[#111111]">{t("Qualifications:")}{" "}</dt>
          <dd className="inline">{doc.qualifications || t("Not available")}</dd>
        </div>
        <div>
          <dt className="inline font-semibold text-[#111111]">{t("Chamber address:")}{" "}</dt>
          <dd className="inline">
            {doc.location
              ? t("{0} (no detailed street address in our directory)", t(doc.location))
              : t("Not available")}
          </dd>
        </div>
        <div>
          <dt className="inline font-semibold text-[#111111]">{t("Phone number:")}{" "}</dt>
          <dd className="inline">{t("Not available")}</dd>
        </div>
        <div>
          <dt className="inline font-semibold text-[#111111]">{t("Chamber hours:")}{" "}</dt>
          <dd className="inline">{t("Not available")}</dd>
        </div>
        <div className="sm:col-span-2">
          <dt className="inline font-semibold text-[#111111]">{t("Current status:")}{" "}</dt>
          <dd className="inline font-medium text-[#666666]">{t("Current availability has not been verified")}</dd>
        </div>
      </dl>
      {doc.profile_url && (
        <div className="mt-2.5 border-t border-black/5 pt-2">
          <a
            href={doc.profile_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 font-semibold text-[#E9432E] hover:underline"
          >{t("Official profile link")}<ExternalLink className="h-3 w-3" aria-hidden="true" />
          </a>
        </div>
      )}
    </div>
  );
}

export default function LocationPage() {
  const { t, te } = useI18n();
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
  const searchParams = useSearchParams();
  const [filterSpec, setFilterSpec] = useState(() => searchParams.get("specialty") || "");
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
        setDoctorsError(err.message || "Could not load the doctor list.");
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
            "Could not find nearby hospitals. Please try again."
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
        "Your browser does not support GPS location. Please type your area or city below to search."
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
          label: "Your current GPS location",
        });
        setPlaceSuggestions([]);
        setLocating(false);
        void loadNearbyHospitals(latitude, longitude, radiusKm);
      },
      (err) => {
        setLocating(false);
        if (err.code === err.PERMISSION_DENIED) {
          setGeoError(
            "Location permission was denied. You can type your area, address or city below to find hospitals."
          );
        } else {
          setGeoError(
            "Your current GPS location could not be found. Please type your area below to search."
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
          "No place was found with that name. Please type a city or area name (for example: Dhanmondi, Dhaka)."
        );
      } else if (results.length === 1) {
        selectManualPlace(results[0]);
      } else {
        setPlaceSuggestions(results);
      }
    } catch (err) {
      setPlaceSearchError(err.message || "Could not search for that place.");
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
      setSaveMessage("The location has been saved to your profile.");
    } catch (err) {
      setProfileError(err.message || "Could not save the location.");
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
      if (filterSpec && doc.specialization !== filterSpec) {
        // Links from image results send a general specialty such as "Medicine".
        if (datasetSpecs.includes(filterSpec)) return false;
        const wanted = filterSpec.toLowerCase();
        const specialties = [doc.specialization, ...(doc.categories || [])];
        if (!specialties.some((s) => (s || "").toLowerCase().includes(wanted))) return false;
      }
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
  }, [allDoctors, datasetSpecs, filterHospital, filterSpec, filterDoctorQuery, filterAreaQuery]);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {/* 1. Location Controls & Text-First Nearby Hospitals */}
      <section className="rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-5 sm:p-7 shadow-sm ring-1 ring-black/5">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-black/5 pb-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-[#E9432E]">{t("Location and nearby care")}</p>
            <h2 className="font-editorial mt-1 text-2xl sm:text-3xl font-bold text-[#111111]">{t("Find nearby hospitals and doctors")}</h2>
            <p className="mt-1 text-xs text-[#666666]">{t("Share your current GPS location or type an area name to see real hospitals around you.")}</p>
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
              ? t("Detecting Location...")
              : loadingHospitals
                ? t("Searching...")
                : t("Use My Current Location")}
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
              placeholder={t("Or type your area, address or city (for example: Dhanmondi, Dhaka)")}
              aria-label={t("Type an area or address")}
              className="w-full rounded-full border border-black/10 bg-white py-2.5 pl-10 pr-4 text-sm text-[#111111] placeholder:text-[#666666]/70 focus:border-[#E9432E] focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={searchingPlace || manualQuery.trim().length < 2}
            className="inline-flex items-center justify-center gap-2 rounded-full bg-[#111111] px-5 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-[#E9432E] disabled:opacity-50"
          >
            {searchingPlace && <Loader2 className="h-3.5 w-3.5 animate-spin" />}{t("Search Area")}</button>
        </form>

        {placeSearchError && (
          <p role="alert" className="mt-2 text-xs font-medium text-[#E9432E]">
            {te(placeSearchError)}
          </p>
        )}

        {placeSuggestions.length > 0 && (
          <div className="mt-3 rounded-2xl border border-black/10 bg-[#FFFFFF] p-2 shadow-sm">
            <p className="px-2 py-1 text-[11px] font-bold text-[#666666]">{t("Select the right location:")}</p>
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
            {te(geoError)}
          </div>
        )}

        {coords && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#F8F7F4] p-3.5 text-xs">
            <div className="flex items-center gap-3 min-w-0">
              <Compass className="h-5 w-5 shrink-0 text-[#E9432E]" aria-hidden="true" />
              <div className="min-w-0">
                <p className="font-bold text-[#111111] break-words">{t("Active coordinates: {0}, {1}", coords.latitude, coords.longitude)}</p>
                <p className="text-[#666666] break-words">
                  {coords.accuracy ? t("GPS accuracy: ±{0} m", coords.accuracy) : t(coords.label)}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-[11px] font-bold text-[#666666]">{t("Distance limit:")}</span>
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
                >{t("{0} km", r)}</button>
              ))}
            </div>
          </div>
        )}

        {/* Heading & Scrollable Text List of Hospitals */}
        <div className="mt-6">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-black/5 pb-3">
            <h3 className="font-editorial text-xl sm:text-2xl font-bold text-[#111111]">{t("Hospitals near you")}</h3>
            {searchComplete && (
              <span className="text-xs font-semibold text-[#666666]">{t("{0} hospitals found (within {1} km)", hospitals.length, searchedRadiusKm)}</span>
            )}
          </div>

          <div aria-live="polite" className="mt-4">
            {!coords && !loadingHospitals && !searchComplete && (
              <div className="rounded-2xl bg-[#F8F7F4] p-5 text-sm leading-relaxed text-[#666666]">{t("To see hospitals near you, press")}{" "}<strong className="text-[#111111]">{t("Use My Current Location")}</strong>{" "}{t("above, or type the name of your area.")}</div>
            )}

            {loadingHospitals && (
              <div className="flex items-center gap-3 rounded-2xl bg-[#F8F7F4] p-5 text-sm text-[#666666]">
                <Loader2 className="h-5 w-5 animate-spin text-[#E9432E]" />{t("Searching OpenStreetMap for real hospitals within {0} km...", radiusKm)}</div>
            )}

            {hospitalError && (
              <div
                role="alert"
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E9432E]/25 bg-[#E9432E]/5 p-4 text-sm text-[#A52A1C]"
              >
                <span>{te(hospitalError)}</span>
                {coords && (
                  <button
                    type="button"
                    onClick={() =>
                      loadNearbyHospitals(coords.latitude, coords.longitude, radiusKm)
                    }
                    className="inline-flex items-center gap-1.5 rounded-full bg-[#E9432E] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#FF6333]"
                  >
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />{t("Try again")}</button>
                )}
              </div>
            )}

            {searchComplete && hospitals.length === 0 && (
              <div className="rounded-2xl bg-[#F8F7F4] p-5 text-sm leading-relaxed text-[#666666]">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <span>{t("OpenStreetMap has no hospitals within {0} km.", searchedRadiusKm)}</span>
                  {searchedRadiusKm < 20 && (
                    <button
                      type="button"
                      onClick={() => handleRadiusChange(searchedRadiusKm === 5 ? 10 : 20)}
                      className="rounded-full bg-[#111111] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#E9432E]"
                    >{t("Search up to {0}", searchedRadiusKm === 5 ? t("10 km") : t("20 km"))}</button>
                  )}
                </div>
              </div>
            )}

            {hospitals.length > 0 && (
              <div className="max-h-[680px] space-y-4 overflow-y-auto pr-1">
                {hospitals.map((hospital, idx) => {
                  const distanceText =
                    hospital.distance_meters < 1000
                      ? t("{0} m", Math.round(hospital.distance_meters))
                      : t("{0} km", Number((hospital.distance_meters / 1000).toFixed(2)));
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
                        <p className="text-base font-bold text-[#111111]">{t("{0}. Hospital: {1}", idx + 1, hospital.name)}</p>
                        <p className="text-xs sm:text-sm">
                          <strong className="text-[#111111]">{t("Address:")}</strong>{" "}
                          {hospital.address || t("Not available")}
                        </p>
                        <p className="text-xs sm:text-sm">
                          <strong className="text-[#111111]">{t("Distance:")}</strong>{" "}
                          <span className="font-semibold text-[#E9432E]">{distanceText}</span>{" "}
                          <span className="text-xs text-[#666666]">{t("(straight line, not driving distance)")}</span>
                        </p>
                        <p className="text-xs sm:text-sm">
                          <strong className="text-[#111111]">{t("Phone:")}</strong>{" "}
                          {hospital.phone ? (
                            <a
                              href={`tel:${hospital.phone}`}
                              className="inline-flex items-center gap-1 font-semibold text-[#111111] underline decoration-black/20 hover:text-[#E9432E]"
                            >
                              <Phone className="h-3.5 w-3.5" aria-hidden="true" />
                              {hospital.phone}
                            </a>
                          ) : (
                            t("Not available")
                          )}
                        </p>
                        <p className="text-xs sm:text-sm">
                          <strong className="text-[#111111]">{t("Website:")}</strong>{" "}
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
                            t("Not available")
                          )}
                        </p>
                        {hospital.hospital_type && (
                          <p className="text-xs sm:text-sm">
                            <strong className="text-[#111111]">{t("Hospital type:")}</strong>{" "}
                            {t(hospital.hospital_type)}
                          </p>
                        )}
                        <p className="text-xs text-[#666666]">
                          <strong className="text-[#111111]">{t("Source of information:")}</strong>{" "}
                          {hospital.source || "OpenStreetMap"} ·{" "}
                          <strong className="text-[#111111]">{t("Last checked:")}</strong>{" "}
                          {hospital.last_updated || t("Not available")}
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
                        >{t("View details")}{isDetailsOpen ? (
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
                          <Stethoscope className="h-3.5 w-3.5" aria-hidden="true" />{t("View doctors")}</button>

                        <button
                          type="button"
                          onClick={() => handleFocusMap(hospital.id)}
                          className="inline-flex items-center gap-1 rounded-full border border-black/15 bg-white px-3.5 py-1.5 text-xs font-semibold text-[#555555] hover:border-[#E9432E] hover:text-[#E9432E]"
                        >
                          <MapPin className="h-3.5 w-3.5" aria-hidden="true" />{t("View on Map")}</button>

                        <a
                          href={hospital.google_directions_url}
                          target="_blank"
                          rel="noreferrer"
                          className="ml-auto inline-flex items-center gap-1 rounded-full bg-[#E9432E] px-4 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-[#FF6333]"
                        >{t("Get Directions")}<Navigation className="h-3.5 w-3.5" aria-hidden="true" />
                        </a>
                      </div>

                      {/* Expandable Details */}
                      {isDetailsOpen && (
                        <div className="mt-3 rounded-xl border border-black/10 bg-white p-3.5 text-xs text-[#555555] space-y-1">
                          <p>
                            <strong className="text-[#111111]">{t("Source of information:")}</strong>{" "}
                            {hospital.source || "OpenStreetMap"}
                          </p>
                          <p>
                            <strong className="text-[#111111]">{t("Coordinates:")}</strong>{" "}
                            {hospital.latitude}, {hospital.longitude}
                          </p>
                          {hospital.departments && hospital.departments.length > 0 && (
                            <p>
                              <strong className="text-[#111111]">{t("Departments:")}</strong>{" "}
                              {hospital.departments.join(", ")}
                            </p>
                          )}
                          <p>
                            <a
                              href={hospital.osm_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 font-semibold text-[#E9432E] hover:underline"
                            >{t("View details on OpenStreetMap")}<ExternalLink className="h-3 w-3" />
                            </a>
                          </p>
                        </div>
                      )}

                      {/* Expandable Doctors for This Hospital */}
                      {isDoctorsOpen && (
                        <div className="mt-3 space-y-2.5 rounded-xl border border-[#E9432E]/25 bg-white p-4">
                          <p className="text-xs font-bold text-[#111111]">{t("{0}: related doctors", hospital.name)}</p>
                          {loadingDoctors ? (
                            <p className="text-xs text-[#666666]">{t("Loading doctors...")}</p>
                          ) : matchedDoctors.length === 0 ? (
                            <p className="text-xs leading-relaxed text-[#666666]">{t("No verified doctor information was found for this hospital. Please check its official website.")}{" "}{hospital.website && (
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
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-[#E9432E]">{t("Doctor directory")}</p>
          <h3 className="font-editorial mt-1 flex items-center gap-2 text-2xl font-bold text-[#111111]">
            <Stethoscope className="h-5 w-5 text-[#E9432E]" aria-hidden="true" />{t("Doctor list and filters")}</h3>
          <p className="mt-1 text-xs text-[#666666]">{t("Doctors from our imported directory. Phone numbers and visiting hours are not shown because we have not verified them.")}</p>
        </div>

        <div className="mt-4 grid gap-3 rounded-2xl bg-[#F8F7F4] p-4 max-sm:grid-cols-1 max-sm:*:w-full max-sm:*:min-w-0 sm:grid-cols-2 lg:grid-cols-4">
          <select
            value={filterHospital}
            onChange={(e) => setFilterHospital(e.target.value)}
            aria-label={t("Select hospital")}
            className="rounded-full border border-black/10 bg-white px-4 py-2.5 text-xs font-medium text-[#111111] focus:border-[#E9432E] focus:outline-none"
          >
            <option value="">{t("Hospital (all)")}</option>
            {datasetHospitals.map((h) => (
              <option key={h} value={h}>
                {t(h)}
              </option>
            ))}
          </select>

          <select
            value={filterSpec}
            onChange={(e) => setFilterSpec(e.target.value)}
            aria-label={t("Select specialty")}
            className="rounded-full border border-black/10 bg-white px-4 py-2.5 text-xs font-medium text-[#111111] focus:border-[#E9432E] focus:outline-none"
          >
            <option value="">{t("Specialty (all)")}</option>
            {filterSpec && !datasetSpecs.includes(filterSpec) && (
              <option value={filterSpec}>{filterSpec}</option>
            )}
            {datasetSpecs.map((s) => (
              <option key={s} value={s}>
                {t(s)}
              </option>
            ))}
          </select>

          <input
            type="text"
            value={filterDoctorQuery}
            onChange={(e) => setFilterDoctorQuery(e.target.value)}
            placeholder={t("Search for a doctor...")}
            aria-label={t("Search doctors")}
            className="rounded-full border border-black/10 bg-white px-4 py-2.5 text-xs text-[#111111] focus:border-[#E9432E] focus:outline-none"
          />

          <input
            type="text"
            value={filterAreaQuery}
            onChange={(e) => setFilterAreaQuery(e.target.value)}
            placeholder={t("Search by area (for example: Dhaka)...")}
            aria-label={t("Search by area")}
            className="rounded-full border border-black/10 bg-white px-4 py-2.5 text-xs text-[#111111] focus:border-[#E9432E] focus:outline-none"
          />
        </div>

        <div className="mt-4">
          {loadingDoctors ? (
            <div className="flex items-center gap-2 rounded-2xl bg-[#F8F7F4] p-4 text-xs text-[#666666]">
              <Loader2 className="h-4 w-4 animate-spin text-[#E9432E]" />{t("Loading the doctor list...")}</div>
          ) : doctorsError ? (
            <div className="rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 p-4 text-xs text-[#A52A1C]">
              {te(doctorsError)}
            </div>
          ) : filteredDoctors.length === 0 ? (
            <div className="rounded-2xl bg-[#F8F7F4] p-4 text-xs text-[#666666]">{t("No doctor matched your filters.")}</div>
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
              <h3 className="font-editorial text-xl font-bold text-[#111111]">{t("Interactive map (supporting view)")}</h3>
            </div>
            <button
              type="button"
              onClick={() => setShowMap((prev) => !prev)}
              className="rounded-full border border-black/15 bg-[#F8F7F4] px-4 py-1.5 text-xs font-semibold text-[#111111] hover:border-[#E9432E] hover:text-[#E9432E]"
            >
              {showMap ? t("Hide map") : t("Show map")}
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
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#E9432E]">{t("Profile location")}</p>
        <h2 className="font-editorial mt-2 text-2xl font-bold text-[#111111]">{t("Save your home area")}</h2>

        {profileError && (
          <div
            role="alert"
            className="mt-4 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 px-4 py-3 text-xs font-medium text-[#E9432E]"
          >
            {te(profileError)}
          </div>
        )}

        {saveMessage && (
          <div
            role="status"
            className="mt-4 flex items-center gap-2 rounded-2xl border border-emerald-600/20 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {te(saveMessage)}
          </div>
        )}

        <form onSubmit={handleSaveLocation} className="mt-5 grid gap-4 sm:grid-cols-3">
          <div>
            <label className="block text-xs font-bold text-[#111111]">{t("Division")}</label>
            <input
              type="text"
              value={division}
              onChange={(e) => setDivision(e.target.value)}
              placeholder={t("e.g. Dhaka")}
              className="mt-2 w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-[#111111]">{t("District")}</label>
            <input
              type="text"
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
              placeholder={t("e.g. Dhaka")}
              className="mt-2 w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-[#111111]">{t("Area")}</label>
            <input
              type="text"
              value={area}
              onChange={(e) => setArea(e.target.value)}
              placeholder={t("e.g. Dhanmondi")}
              className="mt-2 w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-3 text-sm text-[#111111] focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>

          <div className="sm:col-span-3 pt-1">
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 rounded-full bg-[#111111] px-6 py-3 text-xs font-semibold text-white transition-colors hover:bg-[#E9432E] disabled:opacity-60"
            >
              {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}{t("Save location to profile")}</button>
          </div>
        </form>
      </section>
    </div>
  );
}
