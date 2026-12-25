"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import {
  AlertCircle,
  Building2,
  Clock,
  ExternalLink,
  Loader2,
  Map as MapIcon,
  MapPin,
  Phone,
  RotateCcw,
  Search,
  Stethoscope,
  UserRound,
  X,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { T, useI18n } from "@/i18n/I18nProvider";
import { useSiteOptions } from "@/lib/options";

const HospitalMap = dynamic(
  () => import("@/components/dashboard/HospitalMap"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[300px] items-center justify-center rounded-2xl border border-black/10 bg-[#F8F7F4] text-xs font-medium text-[#666666]">
        <Loader2 className="mr-2 h-4 w-4 animate-spin text-[#E9432E]" /><T>{"Loading the Dhaka hospital map..."}</T></div>
    ),
  }
);

const DHAKA_MAP_CENTER = {
  latitude: 23.755,
  longitude: 90.39,
  label: "Dhaka city",
};

export default function DoctorSearchPage() {
  const { t, te } = useI18n();
  const listingsClosed = useSiteOptions()?.doctor_listings === false;
  const [hospitalId, setHospitalId] = useState("");
  const [area, setArea] = useState("");
  const [hospitalType, setHospitalType] = useState("");
  const [specialization, setSpecialization] = useState("");
  const [queryText, setQueryText] = useState("");
  const [page, setPage] = useState(1);
  const [doctorPage, setDoctorPage] = useState(1);

  const [hospitals, setHospitals] = useState([]);
  const [totalHospitals, setTotalHospitals] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [doctors, setDoctors] = useState([]);
  const [totalDoctors, setTotalDoctors] = useState(0);
  const [doctorTotalPages, setDoctorTotalPages] = useState(1);
  const [hospitalOptions, setHospitalOptions] = useState([]);
  const [areas, setAreas] = useState([]);
  const [categories, setCategories] = useState([]);
  const [specializations, setSpecializations] = useState([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedDoctor, setSelectedDoctor] = useState(null);
  const [selectedHospitalDetail, setSelectedHospitalDetail] = useState(null);
  const [loadingHospitalDetail, setLoadingHospitalDetail] = useState(false);
  const [selectedMapHospitalId, setSelectedMapHospitalId] = useState(null);
  const [showMap, setShowMap] = useState(false);

  const doctorSectionRef = useRef(null);
  const mapSectionRef = useRef(null);

  useEffect(() => {
    let active = true;
    const sp = new URLSearchParams();
    if (hospitalId) sp.set("hospital_id", hospitalId);
    if (area) sp.set("area", area);
    if (hospitalType) sp.set("hospital_type", hospitalType);
    if (specialization) sp.set("specialization", specialization);
    if (queryText.trim()) sp.set("q", queryText.trim());
    sp.set("page", String(page));
    sp.set("page_size", "6");
    sp.set("doctor_page", String(doctorPage));
    sp.set("doctor_page_size", "9");

    apiFetch(`/api/dhaka-directory?${sp.toString()}`)
      .then((data) => {
        if (!active) return;
        setHospitals(data.hospitals || []);
        setTotalHospitals(data.total_hospitals || 0);
        setTotalPages(data.total_pages || 1);
        setDoctors(data.doctors || []);
        setTotalDoctors(data.total_doctors || 0);
        setDoctorTotalPages(data.doctor_total_pages || 1);
        setHospitalOptions(data.hospital_options || []);
        setAreas(data.areas || []);
        setCategories(data.categories || []);
        setSpecializations(data.specializations || []);
        setError("");
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message || "Could not load Dhaka hospitals and doctors.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [hospitalId, area, hospitalType, specialization, queryText, page, doctorPage]);

  function handleReset() {
    setLoading(true);
    setHospitalId("");
    setArea("");
    setHospitalType("");
    setSpecialization("");
    setQueryText("");
    setPage(1);
    setDoctorPage(1);
    setSelectedMapHospitalId(null);
  }

  function handleViewHospitalDoctors(hid) {
    setLoading(true);
    setHospitalId(hid);
    setPage(1);
    setDoctorPage(1);
    setTimeout(() => {
      doctorSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 100);
  }

  async function handleOpenHospitalDetail(hid) {
    setLoadingHospitalDetail(true);
    try {
      const detail = await apiFetch(`/api/hospitals/${encodeURIComponent(hid)}`);
      setSelectedHospitalDetail(detail);
    } catch (err) {
      setError(err.message || "Could not load the hospital details.");
    } finally {
      setLoadingHospitalDetail(false);
    }
  }

  function handleViewOnMap(hid) {
    setSelectedMapHospitalId(hid);
    setShowMap(true);
    setTimeout(() => {
      mapSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }, 100);
  }

  const mappableHospitals = useMemo(
    () =>
      hospitals
        .filter((h) => Number.isFinite(h.latitude) && Number.isFinite(h.longitude))
        .map((h) => ({
          ...h,
          distance_meters: 0,
          google_directions_url: `https://www.google.com/maps/dir/?api=1&destination=${h.latitude},${h.longitude}`,
          osm_url: h.source_url || "https://www.openstreetmap.org/",
        })),
    [hospitals]
  );

  const selectedHospitalObj = useMemo(
    () => hospitalOptions.find((h) => h.id === hospitalId) || null,
    [hospitalOptions, hospitalId]
  );

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Header & Filters */}
      <section className="rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-5 sm:p-8 shadow-sm ring-1 ring-black/5">
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#E9432E]">{t("Dhaka only")}</p>
        <h2 className="font-editorial mt-1 text-2xl sm:text-4xl font-bold text-[#111111]">{t("All hospitals and doctors in Dhaka")}</h2>
        <p className="mt-1.5 text-sm text-[#666666]">{t("Find hospitals and specialist doctors, and see their listed chamber addresses.")}</p>
        {listingsClosed && (
          <p role="status" className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm font-semibold text-amber-950">{t("The doctor list is not open right now. You can still find hospitals near you.")}</p>
        )}

        <div className="mt-6 grid gap-3 md:grid-cols-12">
          <div className="md:col-span-3">
            <label htmlFor="dhaka-hospital-select" className="sr-only">{t("Select a Dhaka hospital")}</label>
            <select
              id="dhaka-hospital-select"
              value={hospitalId}
              onChange={(e) => {
                setLoading(true);
                setHospitalId(e.target.value);
                setPage(1);
                setDoctorPage(1);
              }}
              className="w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-2.5 text-xs sm:text-sm text-[#111111] focus:border-[#E9432E] focus:bg-white focus:outline-none"
            >
              <option value="">{t("All Dhaka hospitals ({0})", hospitalOptions.length)}</option>
              {hospitalOptions.map((h) => (
                <option key={h.id} value={h.id}>{t("{0}{1} ({2} doctors listed)", h.name, h.area ? ` — ${t(h.area)}` : "", h.doctor_count)}</option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="dhaka-area-select" className="sr-only">{t("Select an area")}</label>
            <select
              id="dhaka-area-select"
              value={area}
              onChange={(e) => {
                setLoading(true);
                setArea(e.target.value);
                setPage(1);
                setDoctorPage(1);
              }}
              className="w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-2.5 text-xs sm:text-sm text-[#111111] focus:border-[#E9432E] focus:bg-white focus:outline-none"
            >
              <option value="">{t("All areas")}</option>
              {areas.map((a) => (
                <option key={a} value={a}>
                  {t(a)}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="dhaka-category-select" className="sr-only">{t("Select a hospital type")}</label>
            <select
              id="dhaka-category-select"
              value={hospitalType}
              onChange={(e) => {
                setLoading(true);
                setHospitalType(e.target.value);
                setPage(1);
                setDoctorPage(1);
              }}
              className="w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-2.5 text-xs sm:text-sm text-[#111111] focus:border-[#E9432E] focus:bg-white focus:outline-none"
            >
              <option value="">{t("All types")}</option>
              {categories.map((c) => (
                <option key={c} value={c}>
                  {t(c)}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="dhaka-spec-select" className="sr-only">{t("Select a specialty")}</label>
            <select
              id="dhaka-spec-select"
              value={specialization}
              onChange={(e) => {
                setLoading(true);
                setSpecialization(e.target.value);
                setPage(1);
                setDoctorPage(1);
              }}
              className="w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-2.5 text-xs sm:text-sm text-[#111111] focus:border-[#E9432E] focus:bg-white focus:outline-none"
            >
              <option value="">{t("All specialties")}</option>
              {specializations.map((s) => (
                <option key={s} value={s}>
                  {t(s)}
                </option>
              ))}
            </select>
          </div>

          <div className="relative md:col-span-2">
            <Search
              className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#666666]"
              aria-hidden="true"
            />
            <input
              type="text"
              value={queryText}
              onChange={(e) => {
                setLoading(true);
                setQueryText(e.target.value);
                setPage(1);
                setDoctorPage(1);
              }}
              placeholder={t("Doctor, hospital, area...")}
              aria-label={t("Search by hospital, area or doctor name")}
              className="w-full rounded-full border border-black/10 bg-[#F8F7F4] py-2.5 pl-9 pr-4 text-xs sm:text-sm text-[#111111] placeholder:text-[#666666]/70 focus:border-[#E9432E] focus:bg-white focus:outline-none"
            />
          </div>

          <div className="md:col-span-1">
            <button
              type="button"
              onClick={handleReset}
              disabled={loading}
              title={t("Reset filters")}
              aria-label={t("Reset filters")}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-full border border-black/15 bg-white px-3 py-2.5 text-xs font-semibold text-[#111111] transition-colors hover:border-[#E9432E] hover:text-[#E9432E]"
            >
              <RotateCcw className="h-4 w-4" />
              <span className="md:hidden">{t("Reset")}</span>
            </button>
          </div>
        </div>
      </section>

      {/* Dhaka Hospitals Grid */}
      <section className="rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-5 sm:p-8 shadow-sm ring-1 ring-black/5">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-black/5 pb-4">
          <div>
            <h3 className="font-editorial text-xl sm:text-2xl font-bold text-[#111111]">{t("Hospitals in Dhaka")}</h3>
            <p className="mt-0.5 text-[11px] text-[#666666]">{t("Doctor counts only reflect the records imported into our directory.")}</p>
          </div>
          <span className="text-xs font-semibold text-[#666666]">{t("{0} hospitals in total (page {1} of {2})", totalHospitals, page, totalPages)}</span>
        </div>

        {loading ? (
          <div className="mt-4 flex items-center gap-2.5 text-sm text-[#666666]">
            <Loader2 className="h-4 w-4 animate-spin text-[#E9432E]" />{t("Loading Dhaka hospitals and doctors...")}</div>
        ) : error ? (
          <div
            role="alert"
            className="mt-4 flex items-start gap-3 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 p-4 text-sm text-[#A52A1C]"
          >
            <AlertCircle className="h-5 w-5 shrink-0" />
            <span>{te(error)}</span>
          </div>
        ) : hospitals.length === 0 ? (
          <div className="mt-4 rounded-2xl bg-[#F8F7F4] p-6 text-center text-sm text-[#666666]">{t("No Dhaka hospital matched your filters. Please reset the filters.")}</div>
        ) : (
          <>
            <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {hospitals.map((h) => {
                const hasCoords = Number.isFinite(h.latitude) && Number.isFinite(h.longitude);
                const isSelected = hospitalId === h.id;
                const importedCount = h.imported_doctor_count ?? h.doctor_count ?? 0;

                return (
                  <article
                    key={h.id}
                    className={`flex flex-col justify-between rounded-2xl border p-5 transition-all ${
                      isSelected
                        ? "border-[#E9432E] bg-white shadow-md ring-2 ring-[#E9432E]/15"
                        : "border-black/10 bg-[#F8F7F4] hover:border-[#E9432E]/40 hover:shadow-sm"
                    }`}
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <span className="inline-block rounded-full bg-white px-2.5 py-0.5 text-[10px] font-bold text-[#E9432E]">
                          {t(h.area || "Dhaka")}
                        </span>
                        <span className="inline-block rounded-full bg-[#111111] px-2.5 py-0.5 text-[10px] font-semibold text-white">{t("Doctors listed: {0}", importedCount)}</span>
                      </div>

                      <h4 className="mt-3 text-base font-bold leading-snug text-[#111111]">
                        {h.name}
                      </h4>

                      <dl className="mt-3 space-y-1 text-xs text-[#666666]">
                        <div>
                          <dt className="inline font-semibold text-[#111111]">{t("Address:")}{" "}</dt>
                          <dd className="inline">{h.address || t("Not available")}</dd>
                        </div>
                        <div>
                          <dt className="inline font-semibold text-[#111111]">{t("Type:")}{" "}</dt>
                          <dd className="inline">{t(h.hospital_type || "Not available")}</dd>
                        </div>
                        <div>
                          <dt className="inline font-semibold text-[#111111]">{t("Phone:")}{" "}</dt>
                          <dd className="inline">{h.phone || t("Not available")}</dd>
                        </div>
                        <div>
                          <dt className="inline font-semibold text-[#111111]">{t("Website:")}{" "}</dt>
                          <dd className="inline">
                            {h.website ? (
                              <a
                                href={h.website}
                                target="_blank"
                                rel="noreferrer"
                                className="font-medium text-[#E9432E] underline"
                              >{t("Visit site")}</a>
                            ) : (
                              t("Not available")
                            )}
                          </dd>
                        </div>
                        {hasCoords && (
                          <div>
                            <dt className="inline font-semibold text-[#111111]">{t("Coordinates:")}{" "}</dt>
                            <dd className="inline">
                              {h.latitude.toFixed(4)}, {h.longitude.toFixed(4)}
                            </dd>
                          </div>
                        )}
                      </dl>
                    </div>

                    <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-black/10 pt-3">
                      <button
                        type="button"
                        onClick={() => handleViewHospitalDoctors(h.id)}
                        className="flex-1 rounded-full bg-[#E9432E] px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#FF6333]"
                      >{t("Doctors ({0})", importedCount)}</button>
                      <button
                        type="button"
                        onClick={() => handleOpenHospitalDetail(h.id)}
                        disabled={loadingHospitalDetail}
                        className="rounded-full border border-black/15 bg-white px-3 py-2 text-xs font-semibold text-[#111111] hover:border-[#E9432E] hover:text-[#E9432E]"
                      >{t("Details")}</button>
                      {hasCoords && (
                        <button
                          type="button"
                          onClick={() => handleViewOnMap(h.id)}
                          className="inline-flex items-center gap-1 rounded-full border border-black/15 bg-white px-3 py-2 text-xs font-semibold text-[#111111] hover:border-[#E9432E] hover:text-[#E9432E]"
                        >
                          <MapPin className="h-3.5 w-3.5" aria-hidden="true" />{t("Map")}</button>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>

            {/* Hospital Pagination */}
            {totalPages > 1 && (
              <div className="mt-6 flex items-center justify-center gap-3">
                <button
                  type="button"
                  disabled={page <= 1 || loading}
                  onClick={() => {
                    setLoading(true);
                    setPage((p) => Math.max(1, p - 1));
                  }}
                  className="rounded-full border border-black/15 bg-white px-4 py-2 text-xs font-semibold text-[#111111] hover:border-[#E9432E] disabled:opacity-40"
                >{t("Previous")}</button>
                <span className="text-xs font-semibold text-[#666666]">{t("Page {0} of {1}", page, totalPages)}</span>
                <button
                  type="button"
                  disabled={page >= totalPages || loading}
                  onClick={() => {
                    setLoading(true);
                    setPage((p) => Math.min(totalPages, p + 1));
                  }}
                  className="rounded-full border border-black/15 bg-white px-4 py-2 text-xs font-semibold text-[#111111] hover:border-[#E9432E] disabled:opacity-40"
                >{t("Next")}</button>
              </div>
            )}
          </>
        )}
      </section>

      {/* Doctor Directory Section */}
      <section
        ref={doctorSectionRef}
        className="rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-5 sm:p-8 shadow-sm ring-1 ring-black/5"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-black/5 pb-4">
          <div>
            <h3 className="font-editorial text-xl sm:text-2xl font-bold text-[#111111]">
              {selectedHospitalObj
                ? t("{0}: doctors", selectedHospitalObj.name)
                : t("Specialist doctors in Dhaka")}
            </h3>
            <p className="mt-1 text-xs text-[#666666]">{t("{0} doctors found in our directory (page {1} of {2}).", totalDoctors, doctorPage, doctorTotalPages)}</p>
          </div>
          {hospitalId && (
            <button
              type="button"
              onClick={() => {
                setLoading(true);
                setHospitalId("");
                setDoctorPage(1);
              }}
              className="rounded-full border border-black/15 bg-[#F8F7F4] px-4 py-1.5 text-xs font-semibold text-[#111111] hover:border-[#E9432E]"
            >{t("Show doctors from all hospitals")}</button>
          )}
        </div>

        {doctors.length === 0 ? (
          <div className="mt-4 rounded-2xl bg-[#F8F7F4] p-6 text-sm text-[#666666]">
            {selectedHospitalObj
              ? t("No doctor records were found for {0} in our directory.", selectedHospitalObj.name)
              : t("No doctor matched your filters.")}
          </div>
        ) : (
          <>
            <div className="mt-5 grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
              {doctors.map((doc) => (
                <article
                  key={doc.id}
                  className="flex flex-col justify-between rounded-2xl border border-black/10 bg-[#F8F7F4] p-5 transition-shadow hover:shadow-md"
                >
                  <div>
                    <div className="flex items-start gap-3.5">
                      {doc.image_url ? (
                        <img
                          src={doc.image_url}
                          alt={doc.name}
                          className="h-12 w-12 shrink-0 rounded-full object-cover ring-1 ring-black/10"
                        />
                      ) : (
                        <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-[#F4D8CC] text-[#E9432E]">
                          <UserRound className="h-6 w-6" aria-hidden="true" />
                        </div>
                      )}
                      <div className="min-w-0">
                        <h4 className="text-base font-bold leading-snug text-[#111111]">
                          {doc.name}
                        </h4>
                        <p className="mt-0.5 inline-flex items-center gap-1 text-xs font-semibold text-[#E9432E]">
                          <Stethoscope className="h-3.5 w-3.5 shrink-0" />
                          {t(doc.specialization || "Not available")}
                        </p>
                      </div>
                    </div>

                    <dl className="mt-3 space-y-1.5 text-xs text-[#666666]">
                      <div>
                        <dt className="inline font-semibold text-[#111111]">{t("Qualifications:")}{" "}</dt>
                        <dd className="inline">{doc.qualifications || t("Not available")}</dd>
                      </div>
                      {doc.designation && (
                        <div>
                          <dt className="inline font-semibold text-[#111111]">{t("Designation:")}{" "}</dt>
                          <dd className="inline">{doc.designation}</dd>
                        </div>
                      )}
                      <div>
                        <dt className="inline font-semibold text-[#111111]">{t("Hospital/Chamber:")}{" "}</dt>
                        <dd className="inline">
                          {doc.chamber || doc.hospital || t("Not available")}
                        </dd>
                      </div>
                      <div>
                        <dt className="inline font-semibold text-[#111111]">{t("Address and area:")}{" "}</dt>
                        <dd className="inline">
                          {doc.address || t(doc.location || "Not available")}
                        </dd>
                      </div>
                      <div>
                        <dt className="inline font-semibold text-[#111111]">{t("Visiting hours:")}{" "}</dt>
                        <dd className="inline">{doc.visiting_hours || t("Not available")}</dd>
                      </div>
                      <div>
                        <dt className="inline font-semibold text-[#111111]">{t("Serial number:")}{" "}</dt>
                        <dd className="inline">{doc.phone || t("Not available")}</dd>
                      </div>
                    </dl>
                  </div>

                  <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-black/10 pt-3">
                    <button
                      type="button"
                      onClick={() => setSelectedDoctor(doc)}
                      className="flex-1 rounded-full bg-[#111111] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#E9432E]"
                    >{t("View details")}</button>
                    {doc.hospital_ids?.length > 0 && (
                      <button
                        type="button"
                        onClick={() => handleOpenHospitalDetail(doc.hospital_ids[0])}
                        className="inline-flex items-center gap-1 rounded-full border border-black/15 bg-white px-3 py-2 text-xs font-semibold text-[#111111] hover:border-[#E9432E] hover:text-[#E9432E]"
                      >
                        <Building2 className="h-3.5 w-3.5" />{t("Hospital")}</button>
                    )}
                    {doc.profile_url && (
                      <a
                        href={doc.profile_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 rounded-full border border-black/15 bg-white px-3 py-2 text-xs font-semibold text-[#111111] hover:border-[#E9432E] hover:text-[#E9432E]"
                      >{t("Source")}<ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </article>
              ))}
            </div>

            {/* Doctor Pagination */}
            {doctorTotalPages > 1 && (
              <div className="mt-6 flex items-center justify-center gap-3">
                <button
                  type="button"
                  disabled={doctorPage <= 1 || loading}
                  onClick={() => {
                    setLoading(true);
                    setDoctorPage((p) => Math.max(1, p - 1));
                  }}
                  className="rounded-full border border-black/15 bg-white px-4 py-2 text-xs font-semibold text-[#111111] hover:border-[#E9432E] disabled:opacity-40"
                >{t("Previous")}</button>
                <span className="text-xs font-semibold text-[#666666]">{t("Page {0} of {1}", doctorPage, doctorTotalPages)}</span>
                <button
                  type="button"
                  disabled={doctorPage >= doctorTotalPages || loading}
                  onClick={() => {
                    setLoading(true);
                    setDoctorPage((p) => Math.min(doctorTotalPages, p + 1));
                  }}
                  className="rounded-full border border-black/15 bg-white px-4 py-2 text-xs font-semibold text-[#111111] hover:border-[#E9432E] disabled:opacity-40"
                >{t("Next")}</button>
              </div>
            )}
          </>
        )}
      </section>

      {/* Secondary Dhaka Map */}
      {mappableHospitals.length > 0 && (
        <section
          ref={mapSectionRef}
          className="rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-5 sm:p-7 shadow-sm ring-1 ring-black/5"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <MapIcon className="h-5 w-5 text-[#E9432E]" aria-hidden="true" />
              <h3 className="font-editorial text-xl font-bold text-[#111111]">{t("Map of Dhaka hospitals (supporting view)")}</h3>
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
                center={DHAKA_MAP_CENTER}
                hospitals={mappableHospitals}
                selectedHospitalId={selectedMapHospitalId}
                onSelectHospital={setSelectedMapHospitalId}
              />
            </div>
          )}
        </section>
      )}

      {/* Doctor Details Modal */}
      {selectedDoctor && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="doctor-modal-title"
        >
          <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-3xl bg-white p-6 sm:p-8 shadow-2xl">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-[#E9432E]">
                  {t(selectedDoctor.specialization || "Specialist")}
                </p>
                <h3 id="doctor-modal-title" className="mt-1 text-xl font-bold text-[#111111]">
                  {selectedDoctor.name}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedDoctor(null)}
                aria-label={t("Close")}
                className="rounded-full p-1.5 text-[#666666] hover:bg-[#F8F7F4]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <dl className="mt-5 space-y-3 text-sm">
              <div>
                <dt className="text-xs font-bold text-[#666666]">{t("Qualifications")}</dt>
                <dd className="text-[#111111]">
                  {selectedDoctor.qualifications || t("Not available")}
                </dd>
              </div>
              {selectedDoctor.designation && (
                <div>
                  <dt className="text-xs font-bold text-[#666666]">{t("Designation and workplace")}</dt>
                  <dd className="text-[#111111]">
                    {selectedDoctor.designation}
                    {selectedDoctor.hospital ? ` · ${selectedDoctor.hospital}` : ""}
                  </dd>
                </div>
              )}
              <div>
                <dt className="text-xs font-bold text-[#666666]">{t("Chamber and visiting hours")}</dt>
                <dd className="mt-1 space-y-2">
                  {(selectedDoctor.chambers && selectedDoctor.chambers.length > 0
                    ? selectedDoctor.chambers
                    : [
                        {
                          chamber: selectedDoctor.chamber || selectedDoctor.hospital,
                          address: selectedDoctor.address || selectedDoctor.location,
                          visiting_hours: selectedDoctor.visiting_hours,
                          phone: selectedDoctor.phone,
                        },
                      ]
                  ).map((ch, idx) => (
                    <div
                      key={idx}
                      className="rounded-2xl border border-black/10 bg-[#F8F7F4] p-3 text-xs space-y-1"
                    >
                      <p className="font-bold text-[#111111]">
                        {ch.chamber || t("Not available")}
                      </p>
                      <p className="text-[#666666]">{t("Address: {0}", ch.address || t("Not available"))}</p>
                      <p className="flex items-center gap-1 text-[#666666]">
                        <Clock className="h-3.5 w-3.5 text-[#E9432E]" />
                        {ch.visiting_hours || t("Not available")}
                      </p>
                      <p className="flex items-center gap-1 text-[#111111] font-medium">
                        <Phone className="h-3.5 w-3.5 text-[#E9432E]" />
                        {ch.phone || t("Not available")}
                      </p>
                    </div>
                  ))}
                </dd>
              </div>
            </dl>

            <div className="mt-6 flex flex-wrap items-center justify-end gap-3 border-t border-black/10 pt-4">
              {selectedDoctor.hospital_ids?.length > 0 && (
                <button
                  type="button"
                  onClick={() => {
                    const hid = selectedDoctor.hospital_ids[0];
                    setSelectedDoctor(null);
                    void handleOpenHospitalDetail(hid);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-full border border-black/15 bg-white px-4 py-2 text-xs font-semibold text-[#111111] hover:border-[#E9432E] hover:text-[#E9432E]"
                >
                  <Building2 className="h-3.5 w-3.5" />{t("View this hospital")}</button>
              )}
              {selectedDoctor.profile_url && (
                <a
                  href={selectedDoctor.profile_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-full bg-[#111111] px-4 py-2 text-xs font-semibold text-white hover:bg-[#E9432E]"
                >{t("Official profile / source")}<ExternalLink className="h-3.5 w-3.5" />
                </a>
              )}
              <button
                type="button"
                onClick={() => setSelectedDoctor(null)}
                className="rounded-full border border-black/15 px-4 py-2 text-xs font-semibold text-[#111111] hover:bg-[#F8F7F4]"
              >{t("Close")}</button>
            </div>
          </div>
        </div>
      )}

      {/* Hospital Details Modal */}
      {selectedHospitalDetail && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="hospital-modal-title"
        >
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl bg-white p-6 sm:p-8 shadow-2xl">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-[#E9432E]">
                  {t(selectedHospitalDetail.hospital.hospital_type || "Hospital")}
                </p>
                <h3 id="hospital-modal-title" className="mt-1 text-xl font-bold text-[#111111]">
                  {selectedHospitalDetail.hospital.name}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedHospitalDetail(null)}
                aria-label={t("Close")}
                className="rounded-full p-1.5 text-[#666666] hover:bg-[#F8F7F4]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <dl className="mt-4 grid gap-3 rounded-2xl bg-[#F8F7F4] p-4 text-xs sm:grid-cols-2">
              <div>
                <dt className="font-bold text-[#111111]">{t("Address")}</dt>
                <dd className="mt-0.5 text-[#666666]">
                  {selectedHospitalDetail.hospital.address || t("Not available")}
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#111111]">{t("Area and district")}</dt>
                <dd className="mt-0.5 text-[#666666]">
                  {t(selectedHospitalDetail.hospital.area || "Not available")},{" "}
                  {t(selectedHospitalDetail.hospital.district || "Dhaka")}
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#111111]">{t("Phone and website")}</dt>
                <dd className="mt-0.5 text-[#666666]">
                  {selectedHospitalDetail.hospital.phone || t("Phone: Not available")}
                  {selectedHospitalDetail.hospital.website && (
                    <>
                      {" · "}
                      <a
                        href={selectedHospitalDetail.hospital.website}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[#E9432E] underline"
                      >{t("Website")}</a>
                    </>
                  )}
                </dd>
              </div>
              <div>
                <dt className="font-bold text-[#111111]">{t("Doctors in our directory")}</dt>
                <dd className="mt-0.5 text-[#666666]">{t("{0} (from imported records)", selectedHospitalDetail.imported_doctor_count)}</dd>
              </div>
            </dl>

            <div className="mt-5">
              <h4 className="text-sm font-bold text-[#111111]">{t("Listed doctors ({0})", selectedHospitalDetail.doctors.length)}</h4>
              {selectedHospitalDetail.doctors.length === 0 ? (
                <p className="mt-2 rounded-2xl bg-[#F8F7F4] p-4 text-xs text-[#666666]">{t("No doctor in our imported records is linked to this hospital.")}</p>
              ) : (
                <div className="mt-3 space-y-2.5">
                  {selectedHospitalDetail.doctors.map((doc) => (
                    <div
                      key={doc.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-black/10 bg-[#F8F7F4] p-3 text-xs"
                    >
                      <div>
                        <p className="font-bold text-[#111111]">{doc.name}</p>
                        <p className="text-[#E9432E] font-medium">
                          {t(doc.specialization || "Not available")}
                        </p>
                        <p className="text-[#666666]">
                          {doc.visiting_hours || t("Visiting hours: Not available")}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedHospitalDetail(null);
                          setSelectedDoctor(doc);
                        }}
                        className="rounded-full bg-[#111111] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#E9432E]"
                      >{t("View profile")}</button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="mt-6 flex justify-end gap-3 border-t border-black/10 pt-4">
              {Number.isFinite(selectedHospitalDetail.hospital.latitude) &&
                Number.isFinite(selectedHospitalDetail.hospital.longitude) && (
                  <button
                    type="button"
                    onClick={() => {
                      const hid = selectedHospitalDetail.hospital.id;
                      setSelectedHospitalDetail(null);
                      handleViewOnMap(hid);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-full bg-[#E9432E] px-4 py-2 text-xs font-semibold text-white hover:bg-[#FF6333]"
                  >
                    <MapPin className="h-3.5 w-3.5" />{t("View on Map")}</button>
                )}
              <button
                type="button"
                onClick={() => setSelectedHospitalDetail(null)}
                className="rounded-full border border-black/15 px-4 py-2 text-xs font-semibold text-[#111111] hover:bg-[#F8F7F4]"
              >{t("Close")}</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
