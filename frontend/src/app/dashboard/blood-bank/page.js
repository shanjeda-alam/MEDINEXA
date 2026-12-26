"use client";

import { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Droplet,
  Loader2,
  Lock,
  MapPin,
  Phone,
  RotateCcw,
  Search,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

export default function BloodBankPage() {
  const [bloodGroup, setBloodGroup] = useState("");
  const [division, setDivision] = useState("");
  const [district, setDistrict] = useState("");
  const [nameQuery, setNameQuery] = useState("");
  const [donors, setDonors] = useState([]);
  const [totalDonors, setTotalDonors] = useState(0);
  const [divisionsMap, setDivisionsMap] = useState({});
  const [datasetNote, setDatasetNote] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Request Blood Form
  const [reqGroup, setReqGroup] = useState("O+");
  const [reqUnits, setReqUnits] = useState(1);
  const [reqHospital, setReqHospital] = useState("");
  const [reqDivision, setReqDivision] = useState("");
  const [reqDistrict, setReqDistrict] = useState("");
  const [reqArea, setReqArea] = useState("");
  const [submittingReq, setSubmittingReq] = useState(false);
  const [reqSuccess, setReqSuccess] = useState("");
  const [reqError, setReqError] = useState("");
  const [myRequests, setMyRequests] = useState([]);

  async function runDonorSearch(filters = {}) {
    setLoading(true);
    setError("");
    try {
      const sp = new URLSearchParams();
      if (filters.blood_group) sp.set("blood_group", filters.blood_group);
      if (filters.division) sp.set("division", filters.division);
      if (filters.district) sp.set("district", filters.district);
      if (filters.q) sp.set("q", filters.q);

      const qs = sp.toString();
      const data = await apiFetch(`/api/blood-bank${qs ? `?${qs}` : ""}`);
      setDonors(data.items || []);
      setTotalDonors(data.total || 0);
      if (data.divisions) setDivisionsMap(data.divisions);
      if (data.note) setDatasetNote(data.note);
    } catch (err) {
      setDonors([]);
      setError(err.message || "Unable to load blood donor records.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    async function loadInitial() {
      try {
        const [bankData, reqData] = await Promise.all([
          apiFetch("/api/blood-bank"),
          apiFetch("/api/blood-requests").catch(() => []),
        ]);
        if (!active) return;
        setDonors(bankData.items || []);
        setTotalDonors(bankData.total || 0);
        setDivisionsMap(bankData.divisions || {});
        setDatasetNote(bankData.note || "");
        setMyRequests(Array.isArray(reqData) ? reqData : []);
      } catch (err) {
        if (active) setError(err.message || "Unable to load blood donor records.");
      } finally {
        if (active) setLoading(false);
      }
    }
    loadInitial();
    return () => {
      active = false;
    };
  }, []);

  function handleSearch(e) {
    e.preventDefault();
    runDonorSearch({
      blood_group: bloodGroup,
      division,
      district,
      q: nameQuery.trim(),
    });
  }

  function handleReset() {
    setBloodGroup("");
    setDivision("");
    setDistrict("");
    setNameQuery("");
    runDonorSearch({});
  }

  async function handleRequestBlood(e) {
    e.preventDefault();
    setReqSuccess("");
    setReqError("");

    if (!reqHospital.trim() || !reqDivision.trim() || !reqDistrict.trim()) {
      setReqError("Please fill in hospital, division, and district.");
      return;
    }

    setSubmittingReq(true);
    try {
      const created = await apiFetch("/api/blood-requests", {
        method: "POST",
        body: JSON.stringify({
          blood_group: reqGroup,
          units_needed: Number(reqUnits),
          hospital: reqHospital.trim(),
          division: reqDivision.trim(),
          district: reqDistrict.trim(),
          area: reqArea.trim() || null,
        }),
      });
      setMyRequests((prev) => [created, ...prev]);
      setReqSuccess("Blood request submitted and saved to MySQL.");
      setReqHospital("");
      setReqDivision("");
      setReqDistrict("");
      setReqArea("");
    } catch (err) {
      setReqError(err.message || "Could not submit blood request.");
    } finally {
      setSubmittingReq(false);
    }
  }

  const divisionNames = Object.keys(divisionsMap);
  const districtOptions = division ? divisionsMap[division] || [] : [];

  return (
    <div className="space-y-6">
      {/* FIND BLOOD DONORS */}
      <section className="rounded-3xl border border-slate-200 bg-white p-6 sm:p-8 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-editorial text-3xl font-extrabold uppercase tracking-tight text-teal-700 sm:text-4xl">
              FIND BLOOD DONORS.
            </h2>
            {datasetNote && (
              <p className="mt-1.5 text-xs font-medium text-amber-700 bg-amber-50 border border-amber-200 rounded-lg px-3 py-1.5 inline-block">
                {datasetNote}
              </p>
            )}
          </div>
        </div>

        <form onSubmit={handleSearch} className="mt-6 grid gap-3 md:grid-cols-12">
          <div className="md:col-span-2">
            <select
              value={bloodGroup}
              onChange={(e) => setBloodGroup(e.target.value)}
              aria-label="Select Blood Group"
              className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800 focus:border-blue-600 focus:outline-none"
            >
              <option value="">Blood Group</option>
              {BLOOD_GROUPS.map((g) => (
                <option key={g} value={g}>
                  {g}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-3">
            <select
              value={division}
              onChange={(e) => {
                setDivision(e.target.value);
                setDistrict("");
              }}
              aria-label="Select Division"
              className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800 focus:border-blue-600 focus:outline-none"
            >
              <option value="">All Divisions</option>
              {divisionNames.map((div) => (
                <option key={div} value={div}>
                  {div}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-3">
            <select
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
              aria-label="Select District"
              disabled={!division}
              className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800 focus:border-blue-600 focus:outline-none disabled:bg-slate-50"
            >
              <option value="">{division ? "All Districts" : "Select Division First"}</option>
              {districtOptions.map((dist) => (
                <option key={dist} value={dist}>
                  {dist}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <input
              type="text"
              value={nameQuery}
              onChange={(e) => setNameQuery(e.target.value)}
              placeholder="Donor name..."
              className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800 focus:border-blue-600 focus:outline-none"
            />
          </div>

          <div className="flex gap-2 md:col-span-2">
            <button
              type="submit"
              disabled={loading}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              <Search className="h-4 w-4" />
              Search
            </button>
            <button
              type="button"
              onClick={handleReset}
              disabled={loading}
              title="Reset filters"
              aria-label="Reset filters"
              className="inline-flex items-center justify-center rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-slate-700 hover:bg-slate-50"
            >
              <RotateCcw className="h-4 w-4" />
            </button>
          </div>
        </form>

        {/* Donor Cards */}
        <div className="mt-6">
          {loading ? (
            <div className="flex items-center gap-2.5 text-sm text-slate-600">
              <Loader2 className="h-4 w-4 animate-spin text-blue-600" />
              Loading donor records...
            </div>
          ) : error ? (
            <div
              role="alert"
              className="flex items-start gap-3 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800"
            >
              <AlertCircle className="h-5 w-5 shrink-0" />
              <span>{error}</span>
            </div>
          ) : donors.length === 0 ? (
            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-600">
              No donor records matched your selected filters.
            </div>
          ) : (
            <>
              <p className="mb-4 text-xs font-semibold uppercase tracking-wider text-slate-500">
                Showing {donors.length} of {totalDonors} matching record(s)
              </p>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
                {donors.map((donor) => (
                  <article
                    key={donor.id}
                    className="rounded-2xl border border-slate-200 bg-white p-5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-[#E9432E] px-3 py-1 text-xs font-bold text-white">
                        <Droplet className="h-3.5 w-3.5" />
                        {donor.blood_group}
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                          donor.is_demo
                            ? "bg-slate-100 text-slate-600"
                            : "bg-emerald-50 text-emerald-700"
                        }`}
                      >
                        {donor.is_demo ? "Sample / Demo" : "Verified"}
                      </span>
                    </div>

                    <h3 className="mt-3 text-base font-bold text-slate-900">
                      {donor.name}
                    </h3>

                    <p className="mt-1.5 flex items-center gap-1.5 text-xs text-slate-600">
                      <MapPin className="h-3.5 w-3.5 text-teal-700" />
                      {[donor.area, donor.district, donor.division]
                        .filter(Boolean)
                        .join(", ")}
                    </p>

                    <div className="mt-2 flex items-center justify-between text-xs">
                      <span
                        className={`font-semibold ${
                          donor.available ? "text-emerald-700" : "text-slate-500"
                        }`}
                      >
                        {donor.available ? "Available" : "Currently Unavailable"}
                      </span>
                      {donor.last_donation_date && (
                        <span className="text-slate-500">
                          Last: {donor.last_donation_date}
                        </span>
                      )}
                    </div>

                    <div className="mt-4 border-t border-slate-100 pt-3">
                      {donor.contact_authorized && donor.contact ? (
                        <a
                          href={`tel:${donor.contact}`}
                          className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
                        >
                          <Phone className="h-3.5 w-3.5" />
                          Contact Donor
                        </a>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                          <Lock className="h-3.5 w-3.5 text-slate-400" />
                          Contact protected (not authorized)
                        </span>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            </>
          )}
        </div>
      </section>

      {/* Request Blood Form & My Requests */}
      <section className="grid gap-6 lg:grid-cols-12">
        <div className="rounded-3xl border border-slate-200 bg-white p-6 sm:p-8 shadow-sm lg:col-span-7">
          <h3 className="font-editorial text-2xl font-bold uppercase text-teal-700">
            Request Blood
          </h3>
          <p className="mt-1 text-xs text-slate-600">
            Submit a blood request to your account records in MySQL.
          </p>

          {reqSuccess && (
            <div
              role="status"
              className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800"
            >
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              {reqSuccess}
            </div>
          )}

          {reqError && (
            <div
              role="alert"
              className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs font-semibold text-red-800"
            >
              {reqError}
            </div>
          )}

          <form onSubmit={handleRequestBlood} className="mt-5 space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-bold uppercase text-slate-700">
                  Blood Group
                </label>
                <select
                  value={reqGroup}
                  onChange={(e) => setReqGroup(e.target.value)}
                  className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800"
                >
                  {BLOOD_GROUPS.map((g) => (
                    <option key={g} value={g}>
                      {g}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-bold uppercase text-slate-700">
                  Units Needed
                </label>
                <input
                  type="number"
                  min={1}
                  max={20}
                  value={reqUnits}
                  onChange={(e) => setReqUnits(e.target.value)}
                  required
                  className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800"
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-bold uppercase text-slate-700">
                  Hospital
                </label>
                <input
                  type="text"
                  value={reqHospital}
                  onChange={(e) => setReqHospital(e.target.value)}
                  placeholder="Hospital name"
                  required
                  className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase text-slate-700">
                  Division
                </label>
                <input
                  type="text"
                  value={reqDivision}
                  onChange={(e) => setReqDivision(e.target.value)}
                  placeholder="e.g. Dhaka"
                  required
                  className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800"
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-bold uppercase text-slate-700">
                  District
                </label>
                <input
                  type="text"
                  value={reqDistrict}
                  onChange={(e) => setReqDistrict(e.target.value)}
                  placeholder="e.g. Dhaka"
                  required
                  className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase text-slate-700">
                  Area (Optional)
                </label>
                <input
                  type="text"
                  value={reqArea}
                  onChange={(e) => setReqArea(e.target.value)}
                  placeholder="e.g. Dhanmondi"
                  className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submittingReq}
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {submittingReq && <Loader2 className="h-4 w-4 animate-spin" />}
              Submit Blood Request
            </button>
          </form>
        </div>

        <div className="rounded-3xl border border-slate-200 bg-white p-6 sm:p-8 shadow-sm lg:col-span-5">
          <h3 className="font-editorial text-2xl font-bold uppercase text-slate-900">
            Your Blood Requests
          </h3>
          <div className="mt-4 space-y-3">
            {myRequests.length === 0 ? (
              <p className="text-sm text-slate-500">No blood requests submitted yet.</p>
            ) : (
              myRequests.map((r) => (
                <div
                  key={r.id}
                  className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-xs"
                >
                  <div className="flex items-center justify-between font-bold">
                    <span className="text-[#E9432E]">
                      {r.blood_group} · {r.units_needed} unit(s)
                    </span>
                    <span className="uppercase text-slate-500">{r.status}</span>
                  </div>
                  <p className="mt-1 font-semibold text-slate-800">{r.hospital}</p>
                  <p className="text-slate-600">
                    {[r.area, r.district, r.division].filter(Boolean).join(", ")}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
