"use client";

import { useCallback, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import {
  Compass,
  ExternalLink,
  Filter,
  Globe,
  Loader2,
  MapPin,
  Navigation,
  Phone,
  RefreshCw,
  Search,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

const HospitalMap = dynamic(
  () => import("@/components/dashboard/HospitalMap"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[300px] sm:h-[360px] lg:h-[420px] items-center justify-center rounded-2xl border border-black/10 bg-[#F8F7F4] text-xs font-medium text-[#666666]">
        <Loader2 className="mr-2 h-4 w-4 animate-spin text-[#E9432E]" />
        Loading interactive map...
      </div>
    ),
  }
);

const RADII_KM = [5, 10, 20];

export default function NearbyHospitalsSection({
  title = "Nearby Hospitals",
  subtitle = "Around your location",
  compact = false,
  lang = "en",
}) {
  const bn = lang === "bn";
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
  const [selectedHospitalId, setSelectedHospitalId] = useState(null);

  const [typeFilter, setTypeFilter] = useState("all");
  const [keywordFilter, setKeywordFilter] = useState("");

  const mapWrapperRef = useRef(null);

  const loadNearbyHospitals = useCallback(
    async (latitude, longitude, searchRadius = radiusKm) => {
      setLoadingHospitals(true);
      setSearchComplete(false);
      setHospitalError("");
      setHospitals([]);
      setSelectedHospitalId(null);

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
        if (list.length > 0) {
          setSelectedHospitalId(list[0].id);
        }
      } catch (err) {
        setHospitalError(
          err.message || "Could not load nearby hospitals. Please try again."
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
        "Browser geolocation is not supported on this device. Please enter your area or address manually below."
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
            "Location permission was denied. You can enter your area, address, or city manually below to find nearby hospitals."
          );
        } else {
          setGeoError(
            "Unable to retrieve your GPS coordinates. Please enter your area or address manually below."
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
          "No matching locations were found. Try a city, district, or neighborhood name."
        );
      } else if (results.length === 1) {
        selectManualPlace(results[0]);
      } else {
        setPlaceSuggestions(results);
      }
    } catch (err) {
      setPlaceSearchError(err.message || "Could not search that location.");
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

  function handleViewOnMap(hospitalId) {
    setSelectedHospitalId(hospitalId);
    mapWrapperRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  const hasTypeData = useMemo(
    () =>
      hospitals.some(
        (h) => h.hospital_type === "government" || h.hospital_type === "private"
      ),
    [hospitals]
  );

  const filteredHospitals = useMemo(() => {
    const q = keywordFilter.trim().toLowerCase();
    return hospitals.filter((hospital) => {
      if (typeFilter !== "all" && hospital.hospital_type !== typeFilter) {
        return false;
      }
      if (!q) return true;
      const haystack = [
        hospital.name,
        hospital.address,
        hospital.facility_type,
        ...(hospital.departments || []),
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return haystack.includes(q);
    });
  }, [hospitals, typeFilter, keywordFilter]);

  return (
    <section
      className={`rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] shadow-sm ring-1 ring-black/5 ${
        compact ? "p-5 sm:p-6" : "p-5 sm:p-7"
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-black/5 pb-4">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-[#E9432E]">
            {subtitle}
          </p>
          <h3 className="font-editorial mt-1 flex items-center gap-2 text-2xl font-bold uppercase text-[#111111]">
            <MapPin className="h-5 w-5 text-[#E9432E]" aria-hidden="true" />
            {title}
          </h3>
        </div>

        <button
          type="button"
          onClick={handleRequestLocation}
          disabled={locating || loadingHospitals}
          className="inline-flex w-full sm:w-auto items-center justify-center gap-2 rounded-full bg-[#E9432E] px-5 py-2.5 text-xs font-semibold text-white transition-all hover:bg-[#FF6333] active:scale-[0.98] disabled:opacity-60"
        >
          {locating ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Navigation className="h-4 w-4" />
          )}
          {locating
            ? bn
              ? "অবস্থান নির্ণয় হচ্ছে..."
              : "Detecting Location..."
            : loadingHospitals
              ? bn
                ? "খোঁজা হচ্ছে..."
                : "Searching..."
              : bn
                ? "আমার বর্তমান অবস্থান ব্যবহার করুন"
                : "Use My Current Location"}
        </button>
      </div>

      {/* Manual area/address search fallback */}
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
            placeholder={
              bn
                ? "অথবা আপনার এলাকা বা শহরের নাম লিখুন (যেমন: Dhanmondi, Dhaka)"
                : "Or enter your area, address, or city (e.g., Dhanmondi, Dhaka)"
            }
            aria-label={bn ? "এলাকা বা ঠিকানা লিখুন" : "Enter area or address manually"}
            className="w-full rounded-full border border-black/10 bg-white py-2.5 pl-10 pr-4 text-sm text-[#111111] placeholder:text-[#666666]/70 focus:border-[#E9432E] focus:outline-none"
          />
        </div>
        <button
          type="submit"
          disabled={searchingPlace || manualQuery.trim().length < 2}
          className="inline-flex items-center justify-center gap-2 rounded-full bg-[#111111] px-5 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-[#E9432E] disabled:opacity-50"
        >
          {searchingPlace && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          {bn ? "এলাকা খুঁজুন" : "Search Area"}
        </button>
      </form>

      {placeSearchError && (
        <p role="alert" className="mt-2 text-xs font-medium text-[#E9432E]">
          {placeSearchError}
        </p>
      )}

      {placeSuggestions.length > 0 && (
        <div className="mt-3 rounded-2xl border border-black/10 bg-[#FFFFFF] p-2 shadow-sm">
          <p className="px-2 py-1 text-[11px] font-bold uppercase tracking-wider text-[#666666]">
            Select a matching location:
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
                Coordinates: {coords.latitude}, {coords.longitude}
              </p>
              <p className="text-[#666666] break-words">
                {coords.accuracy
                  ? `GPS accuracy: ±${coords.accuracy} m`
                  : coords.label}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-[#666666]">
              Radius:
            </span>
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
                {r} km
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Interactive Leaflet Map */}
      {coords && (
        <div ref={mapWrapperRef} className="mt-4">
          <HospitalMap
            center={coords}
            hospitals={filteredHospitals}
            selectedHospitalId={selectedHospitalId}
            onSelectHospital={setSelectedHospitalId}
          />
        </div>
      )}

      {/* Filters */}
      {hospitals.length > 0 && (
        <div className="mt-4 flex flex-col gap-3 rounded-2xl border border-black/5 bg-[#F8F7F4] p-3.5 sm:flex-row sm:items-center">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#111111]">
            <Filter className="h-4 w-4 text-[#E9432E]" aria-hidden="true" />
            <span>Filter</span>
          </div>
          <input
            type="text"
            value={keywordFilter}
            onChange={(e) => setKeywordFilter(e.target.value)}
            placeholder="Filter by hospital name, area, or department..."
            aria-label="Filter nearby hospitals"
            className="flex-1 rounded-full border border-black/10 bg-white px-4 py-2 text-xs text-[#111111] focus:border-[#E9432E] focus:outline-none"
          />
          {hasTypeData && (
            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              aria-label="Filter by hospital ownership type"
              className="rounded-full border border-black/10 bg-white px-3.5 py-2 text-xs font-semibold text-[#111111] focus:border-[#E9432E] focus:outline-none"
            >
              <option value="all">All Types</option>
              <option value="government">Government</option>
              <option value="private">Private</option>
            </select>
          )}
        </div>
      )}

      {/* Results / Loading / Empty / Error */}
      <div aria-live="polite" className="mt-4 space-y-3">
        {!coords && !loadingHospitals && !searchComplete && (
          <div className="rounded-2xl bg-[#F8F7F4] p-5 text-sm leading-relaxed text-[#666666]">
            {bn
              ? "কাছাকাছি হাসপাতাল দেখতে উপরে 'আমার বর্তমান অবস্থান ব্যবহার করুন' বাটনে ক্লিক করুন অথবা আপনার এলাকার নাম লিখে খুঁজুন।"
              : 'Click "Use My Current Location" or enter your area manually above to view real nearby hospitals from OpenStreetMap.'}
          </div>
        )}

        {loadingHospitals && (
          <div className="flex items-center gap-3 rounded-2xl bg-[#F8F7F4] p-5 text-sm text-[#666666]">
            <Loader2 className="h-5 w-5 animate-spin text-[#E9432E]" />
            {bn
              ? `${radiusKm} কিমি-এর মধ্যে কাছাকাছি হাসপাতাল খোঁজা হচ্ছে...`
              : `Searching OpenStreetMap for hospitals within ${radiusKm} km...`}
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
                Retry
              </button>
            )}
          </div>
        )}

        {searchComplete && filteredHospitals.length === 0 && (
          <div className="rounded-2xl bg-[#F8F7F4] p-5 text-sm leading-relaxed text-[#666666]">
            {hospitals.length === 0 ? (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <span>
                  No hospitals were found in OpenStreetMap within {searchedRadiusKm} km of this
                  location.
                </span>
                {searchedRadiusKm < 20 && (
                  <button
                    type="button"
                    onClick={() =>
                      handleRadiusChange(searchedRadiusKm === 5 ? 10 : 20)
                    }
                    className="rounded-full bg-[#111111] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#E9432E]"
                  >
                    Expand to {searchedRadiusKm === 5 ? 10 : 20} km
                  </button>
                )}
              </div>
            ) : (
              "No hospitals matched your active filter."
            )}
          </div>
        )}

        {filteredHospitals.length > 0 && (
          <>
            <p className="text-xs text-[#666666]">
              Showing <strong className="text-[#111111]">{filteredHospitals.length}</strong>{" "}
              hospital(s) within {searchedRadiusKm} km, sorted by{" "}
              <strong className="text-[#111111]">straight-line distance</strong> (not driving
              distance).
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              {filteredHospitals.map((hospital, idx) => {
                const distanceText =
                  hospital.distance_meters < 1000
                    ? `${Math.round(hospital.distance_meters)} m`
                    : `${(hospital.distance_meters / 1000).toFixed(1)} km`;
                const isSelected = hospital.id === selectedHospitalId;

                return (
                  <article
                    key={hospital.id}
                    className={`flex flex-col justify-between rounded-2xl border p-4 transition-all duration-200 ${
                      isSelected
                        ? "border-[#E9432E] bg-white shadow-md ring-2 ring-[#E9432E]/15"
                        : "border-black/5 bg-[#F8F7F4] hover:border-[#E9432E]/40 hover:shadow-sm"
                    }`}
                  >
                    <div>
                      <div className="flex items-start gap-3">
                        <span
                          className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                            isSelected
                              ? "bg-[#111111] text-white"
                              : "bg-[#F4D8CC] text-[#E9432E]"
                          }`}
                        >
                          {idx + 1}
                        </span>
                        <div className="min-w-0 flex-1">
                          <h4 className="font-semibold leading-5 text-[#111111]">
                            {hospital.name}
                          </h4>
                          <p className="mt-1 text-xs font-semibold text-[#E9432E]">
                            {distanceText} {bn ? "সরাসরি দূরত্ব" : "straight-line distance"}
                          </p>
                          <div className="mt-1.5 flex flex-wrap gap-1.5">
                            <span className="inline-block rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold capitalize text-[#666666]">
                              {(hospital.facility_type || "hospital").replace(/_/g, " ")}
                            </span>
                            {hospital.hospital_type && (
                              <span className="inline-block rounded-full bg-[#F4D8CC]/70 px-2 py-0.5 text-[10px] font-semibold capitalize text-[#A52A1C]">
                                {hospital.hospital_type}
                              </span>
                            )}
                          </div>
                        </div>
                      </div>

                      <dl className="mt-3 space-y-1.5 text-xs text-[#666666]">
                        <div>
                          <dt className="inline font-semibold text-[#111111]">
                            {bn ? "ঠিকানা: " : "Address: "}
                          </dt>
                          <dd className="inline">
                            {hospital.address || (bn ? "তথ্য পাওয়া যায়নি" : "Not available")}
                          </dd>
                        </div>
                        <div>
                          <dt className="inline font-semibold text-[#111111]">
                            {bn ? "ফোন: " : "Phone: "}
                          </dt>
                          <dd className="inline">
                            {hospital.phone ? (
                              <a
                                href={`tel:${hospital.phone}`}
                                className="inline-flex items-center gap-1 font-medium text-[#111111] underline decoration-black/20 hover:text-[#E9432E]"
                              >
                                <Phone className="h-3 w-3" aria-hidden="true" />
                                {hospital.phone}
                              </a>
                            ) : bn ? (
                              "তথ্য পাওয়া যায়নি"
                            ) : (
                              "Not available"
                            )}
                          </dd>
                        </div>
                        <div>
                          <dt className="inline font-semibold text-[#111111]">
                            {bn ? "ওয়েবসাইট: " : "Website: "}
                          </dt>
                          <dd className="inline">
                            {hospital.website ? (
                              <a
                                href={hospital.website}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1 font-medium text-[#111111] underline decoration-black/20 hover:text-[#E9432E]"
                              >
                                <Globe className="h-3 w-3" aria-hidden="true" />
                                {bn ? "ভিজিট করুন" : "Visit site"}
                              </a>
                            ) : bn ? (
                              "তথ্য পাওয়া যায়নি"
                            ) : (
                              "Not available"
                            )}
                          </dd>
                        </div>
                      </dl>
                    </div>

                    <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-black/5 pt-3">
                      <button
                        type="button"
                        onClick={() => handleViewOnMap(hospital.id)}
                        className="inline-flex items-center gap-1 rounded-full border border-black/10 bg-white px-3 py-1.5 text-xs font-semibold text-[#111111] transition-colors hover:border-[#E9432E] hover:text-[#E9432E]"
                      >
                        <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                        {bn ? "ম্যাপে দেখুন" : "View on Map"}
                      </button>
                      <a
                        href={hospital.osm_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 rounded-full border border-black/10 bg-white px-3 py-1.5 text-xs font-semibold text-[#555555] transition-colors hover:border-[#E9432E] hover:text-[#E9432E]"
                      >
                        {bn ? "ম্যাপ খুলুন" : "Open in Map"}
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                      <a
                        href={hospital.google_directions_url}
                        target="_blank"
                        rel="noreferrer"
                        className="ml-auto inline-flex items-center gap-1 rounded-full bg-[#E9432E] px-3.5 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-[#FF6333]"
                      >
                        {bn ? "দিকনির্দেশনা" : "Get Directions"}
                        <Navigation className="h-3 w-3" aria-hidden="true" />
                      </a>
                    </div>
                  </article>
                );
              })}
            </div>
          </>
        )}
      </div>

      <p className="mt-4 text-xs text-[#5E5E5E]">
        Map tiles and hospital data from{" "}
        <a
          href="https://www.openstreetmap.org/copyright"
          target="_blank"
          rel="noreferrer"
          className="underline underline-offset-2 hover:text-[#E9432E]"
        >
          OpenStreetMap
        </a>
        . Listings may be incomplete; missing details are shown as &ldquo;Not available&rdquo;.
      </p>
    </section>
  );
}
