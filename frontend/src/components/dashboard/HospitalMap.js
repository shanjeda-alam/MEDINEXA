"use client";

import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

function escapeHtml(value) {
  return String(value || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export default function HospitalMap({
  center,
  hospitals,
  selectedHospitalId,
  onSelectHospital,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const markersLayerRef = useRef(null);
  const markerByIdRef = useRef(new Map());

  const hasValidCenter =
    Number.isFinite(center?.latitude) && Number.isFinite(center?.longitude);

  useEffect(() => {
    if (!containerRef.current || mapRef.current || !hasValidCenter) return;

    const map = L.map(containerRef.current, {
      center: [center.latitude, center.longitude],
      zoom: 13,
      zoomControl: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors',
      maxZoom: 19,
    }).addTo(map);

    const layer = L.layerGroup().addTo(map);
    mapRef.current = map;
    markersLayerRef.current = layer;

    return () => {
      map.remove();
      mapRef.current = null;
      markersLayerRef.current = null;
    };
  }, [hasValidCenter, center?.latitude, center?.longitude]);

  useEffect(() => {
    const map = mapRef.current;
    const layer = markersLayerRef.current;
    if (!map || !layer || !hasValidCenter) return;

    layer.clearLayers();
    markerByIdRef.current.clear();

    const bounds = [];

    const userIcon = L.divIcon({
      className: "medinexa-user-marker",
      html: `<div style="position:relative;width:20px;height:20px;display:flex;align-items:center;justify-content:center;">
        <span style="position:absolute;inset:0;border-radius:9999px;background:rgba(233,67,46,0.28);"></span>
        <span style="position:relative;width:12px;height:12px;border-radius:9999px;background:#E9432E;border:2.5px solid #FFFFFF;box-shadow:0 2px 6px rgba(0,0,0,0.35);"></span>
      </div>`,
      iconSize: [20, 20],
      iconAnchor: [10, 10],
    });

    const userMarker = L.marker([center.latitude, center.longitude], {
      icon: userIcon,
      zIndexOffset: 500,
    }).addTo(layer);
    userMarker.bindPopup(
      `<div style="font-family:sans-serif;font-size:12px;"><strong>${escapeHtml(
        center.label || "Your Location"
      )}</strong></div>`
    );
    bounds.push([center.latitude, center.longitude]);

    hospitals.forEach((hospital, index) => {
      if (!Number.isFinite(hospital.latitude) || !Number.isFinite(hospital.longitude)) {
        return;
      }

      const isSelected = hospital.id === selectedHospitalId;
      const bg = isSelected ? "#111111" : "#E9432E";
      const ring = isSelected ? "0 0 0 4px rgba(233,67,46,0.35)" : "0 2px 6px rgba(0,0,0,0.25)";
      const size = isSelected ? 34 : 28;

      const hospitalIcon = L.divIcon({
        className: "medinexa-hospital-marker",
        html: `<div style="width:${size}px;height:${size}px;border-radius:9999px;background:${bg};color:#FFFFFF;border:2px solid #FFFFFF;box-shadow:${ring};display:flex;align-items:center;justify-content:center;font-weight:700;font-size:11px;transition:transform 0.2s ease;">${
          index + 1
        }</div>`,
        iconSize: [size, size],
        iconAnchor: [size / 2, size / 2],
      });

      const distanceText =
        hospital.distance_meters < 1000
          ? `${Math.round(hospital.distance_meters)} m (straight-line)`
          : `${(hospital.distance_meters / 1000).toFixed(1)} km (straight-line)`;

      const directionsUrl = hospital.google_directions_url || hospital.directions_url || "#";
      const openMapUrl = hospital.osm_url || hospital.viewUrl || "#";

      const marker = L.marker([hospital.latitude, hospital.longitude], {
        icon: hospitalIcon,
        zIndexOffset: isSelected ? 400 : 100,
      }).addTo(layer);

      marker.bindPopup(
        `<div style="font-family:sans-serif;min-width:185px;font-size:12px;line-height:1.45;">
          <strong style="color:#111111;">${escapeHtml(hospital.name)}</strong><br/>
          <span style="color:#E9432E;font-weight:600;">${escapeHtml(distanceText)}</span><br/>
          <span style="color:#555555;">${escapeHtml(hospital.address || "Address: Not available")}</span><br/>
          <div style="margin-top:6px;display:flex;gap:10px;">
            <a href="${escapeHtml(openMapUrl)}" target="_blank" rel="noreferrer" style="color:#111111;font-weight:600;">Open in Map</a>
            <a href="${escapeHtml(directionsUrl)}" target="_blank" rel="noreferrer" style="color:#E9432E;font-weight:600;">Get Directions &rarr;</a>
          </div>
        </div>`
      );

      marker.on("click", () => {
        if (typeof onSelectHospital === "function") {
          onSelectHospital(hospital.id);
        }
      });

      markerByIdRef.current.set(hospital.id, marker);
      bounds.push([hospital.latitude, hospital.longitude]);
    });

    if (bounds.length > 1) {
      map.fitBounds(bounds, { padding: [36, 36], maxZoom: 15 });
    } else if (bounds.length === 1) {
      map.setView(bounds[0], 14);
    }
  }, [hasValidCenter, center, hospitals, selectedHospitalId, onSelectHospital]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedHospitalId) return;
    const marker = markerByIdRef.current.get(selectedHospitalId);
    if (!marker) return;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;

    const latLng = marker.getLatLng();
    if (prefersReduced) {
      map.setView(latLng, Math.max(map.getZoom(), 14), { animate: false });
    } else {
      map.panTo(latLng, { animate: true, duration: 0.4 });
    }
    marker.openPopup();
  }, [selectedHospitalId]);

  if (!hasValidCenter) return null;

  return (
    <div className="relative overflow-hidden rounded-2xl border border-black/10 bg-[#F8F7F4]">
      <div
        ref={containerRef}
        className="h-[300px] w-full sm:h-[360px] lg:h-[420px]"
        aria-label="Interactive map of nearby hospitals"
      />
    </div>
  );
}
