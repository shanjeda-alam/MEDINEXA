const GOOGLE_PLACES_URL =
  "https://places.googleapis.com/v1/places:searchNearby";
const OVERPASS_URL = "https://overpass-api.de/api/interpreter";
const NOMINATIM_URL = "https://nominatim.openstreetmap.org/search";

const FIELD_MASK = [
  "places.id",
  "places.displayName",
  "places.formattedAddress",
  "places.location",
  "places.primaryType",
  "places.nationalPhoneNumber",
  "places.websiteUri",
  "places.businessStatus",
  "places.googleMapsUri",
].join(",");
const ALLOWED_RADII_KM = new Set([2, 5, 10, 20]);

function distanceInMeters(latitude, longitude, otherLatitude, otherLongitude) {
  const radians = (degrees) => (degrees * Math.PI) / 180;
  const latitudeDelta = radians(otherLatitude - latitude);
  const longitudeDelta = radians(otherLongitude - longitude);
  const value =
    Math.sin(latitudeDelta / 2) ** 2 +
    Math.cos(radians(latitude)) *
      Math.cos(radians(otherLatitude)) *
      Math.sin(longitudeDelta / 2) ** 2;
  return 6_371_000 * 2 * Math.asin(Math.min(1, Math.sqrt(value)));
}

function normalizeHospitalType(tags = {}) {
  const opType = (tags["operator:type"] || "").toLowerCase();
  if (opType === "government" || opType === "public") return "government";
  if (opType === "private" || opType === "ngo") return "private";
  return null;
}

function formatOsmAddress(tags = {}) {
  const parts = [
    tags["addr:housenumber"],
    tags["addr:street"],
    tags["addr:suburb"] || tags["addr:neighbourhood"],
    tags["addr:city"] || tags["addr:district"],
  ].filter(Boolean);
  if (parts.length > 0) return parts.join(", ");
  return tags["addr:full"] || null;
}

async function searchWithGooglePlaces(latitude, longitude, radiusKm, apiKey) {
  const response = await fetch(GOOGLE_PLACES_URL, {
    method: "POST",
    cache: "no-store",
    signal: AbortSignal.timeout(15_000),
    headers: {
      "Content-Type": "application/json",
      "X-Goog-Api-Key": apiKey,
      "X-Goog-FieldMask": FIELD_MASK,
    },
    body: JSON.stringify({
      includedTypes: ["hospital"],
      maxResultCount: 20,
      rankPreference: "DISTANCE",
      locationRestriction: {
        circle: {
          center: { latitude, longitude },
          radius: radiusKm * 1000,
        },
      },
    }),
  });

  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    throw new Error(`Google Places HTTP ${response.status}`);
  }

  const hospitals = (Array.isArray(data.places) ? data.places : [])
    .map((place) => {
      const name = place.displayName?.text;
      const placeId = place.id;
      const placeLatitude = place.location?.latitude;
      const placeLongitude = place.location?.longitude;
      if (
        !name ||
        !placeId ||
        !Number.isFinite(placeLatitude) ||
        !Number.isFinite(placeLongitude)
      ) {
        return null;
      }

      const distanceMeters = distanceInMeters(
        latitude,
        longitude,
        placeLatitude,
        placeLongitude
      );
      if (distanceMeters > radiusKm * 1000) return null;

      return {
        id: placeId,
        name,
        latitude: placeLatitude,
        longitude: placeLongitude,
        address: place.formattedAddress || null,
        phone: place.nationalPhoneNumber || null,
        website: place.websiteUri || null,
        facilityType: place.primaryType || "hospital",
        hospitalType: null,
        departments: null,
        businessStatus: place.businessStatus || null,
        distance_meters: distanceMeters,
        source: "Google Places",
        lastUpdated: null,
        viewUrl:
          place.googleMapsUri ||
          `https://www.google.com/maps/search/?api=1&query_place_id=${encodeURIComponent(placeId)}`,
        mapsUrl: `https://www.google.com/maps/dir/?api=1&origin=${latitude},${longitude}&destination=${encodeURIComponent(name)}&destination_place_id=${encodeURIComponent(placeId)}`,
      };
    })
    .filter(Boolean)
    .sort((left, right) => left.distance_meters - right.distance_meters);

  return { hospitals, provider: "Google Places" };
}

async function searchWithOverpass(latitude, longitude, radiusKm) {
  const radiusMeters = Math.round(radiusKm * 1000);
  const overpassQuery = `
[out:json][timeout:15];
(
  node["amenity"="hospital"](around:${radiusMeters},${latitude},${longitude});
  way["amenity"="hospital"](around:${radiusMeters},${latitude},${longitude});
  relation["amenity"="hospital"](around:${radiusMeters},${latitude},${longitude});
);
out center tags 40;
`.trim();

  const response = await fetch(OVERPASS_URL, {
    method: "POST",
    cache: "no-store",
    signal: AbortSignal.timeout(18_000),
    headers: {
      "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
      "User-Agent": "MedinexaAI/1.0 (healthcare-hospital-discovery)",
    },
    body: new URLSearchParams({ data: overpassQuery }).toString(),
  });

  if (!response.ok) {
    throw new Error(`OpenStreetMap Overpass returned HTTP ${response.status}`);
  }

  const data = await response.json();
  const elements = Array.isArray(data?.elements) ? data.elements : [];

  const hospitals = elements
    .map((el) => {
      const tags = el.tags || {};
      const name = tags.name || tags["name:en"];
      const placeLatitude = el.lat ?? el.center?.lat;
      const placeLongitude = el.lon ?? el.center?.lon;
      if (
        !name ||
        !Number.isFinite(placeLatitude) ||
        !Number.isFinite(placeLongitude)
      ) {
        return null;
      }

      const distanceMeters = distanceInMeters(
        latitude,
        longitude,
        placeLatitude,
        placeLongitude
      );
      if (distanceMeters > radiusMeters) return null;

      const rawSpeciality = tags["healthcare:speciality"] || tags.speciality || "";
      const departments = rawSpeciality
        ? rawSpeciality
            .split(/[;,]/)
            .map((s) => s.trim())
            .filter(Boolean)
        : null;

      return {
        id: `osm-${el.type}-${el.id}`,
        name,
        latitude: placeLatitude,
        longitude: placeLongitude,
        address: formatOsmAddress(tags),
        phone: tags.phone || tags["contact:phone"] || null,
        website: tags.website || tags["contact:website"] || null,
        facilityType: tags.healthcare || "hospital",
        hospitalType: normalizeHospitalType(tags),
        departments: departments && departments.length > 0 ? departments : null,
        businessStatus: null,
        distance_meters: distanceMeters,
        source: "OpenStreetMap",
        lastUpdated: tags.check_date || null,
        viewUrl: `https://www.openstreetmap.org/${el.type}/${el.id}`,
        mapsUrl: `https://www.google.com/maps/dir/?api=1&origin=${latitude},${longitude}&destination=${placeLatitude},${placeLongitude}`,
      };
    })
    .filter(Boolean)
    .sort((left, right) => left.distance_meters - right.distance_meters)
    .slice(0, 25);

  return { hospitals, provider: "OpenStreetMap" };
}

export async function GET(request) {
  const { searchParams } = new URL(request.url);
  const query = (searchParams.get("q") || "").trim();
  if (query.length < 2) {
    return Response.json(
      { error: "Please enter at least 2 characters to search a location." },
      { status: 400 }
    );
  }

  try {
    const url = new URL(NOMINATIM_URL);
    url.searchParams.set("q", query);
    url.searchParams.set("format", "jsonv2");
    url.searchParams.set("limit", "5");

    const response = await fetch(url.toString(), {
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
      headers: {
        "User-Agent": "MedinexaAI/1.0 (healthcare-location-search)",
        Accept: "application/json",
      },
    });
    if (!response.ok) {
      return Response.json(
        { error: "Location search service is temporarily unavailable." },
        { status: 502 }
      );
    }
    const items = await response.json();
    const results = (Array.isArray(items) ? items : []).map((item) => ({
      label: item.display_name,
      latitude: Number(item.lat),
      longitude: Number(item.lon),
    }));
    return Response.json({ results });
  } catch {
    return Response.json(
      { error: "Could not complete location search. Please try again." },
      { status: 502 }
    );
  }
}

export async function POST(request) {
  let payload;
  try {
    payload = await request.json();
  } catch {
    return Response.json({ error: "Request body must be valid JSON." }, { status: 400 });
  }

  const { latitude, longitude, radiusKm = 5 } = payload || {};
  if (
    !Number.isFinite(latitude) ||
    !Number.isFinite(longitude) ||
    latitude < -90 ||
    latitude > 90 ||
    longitude < -180 ||
    longitude > 180
  ) {
    return Response.json({ error: "A valid current location is required." }, { status: 400 });
  }

  if (!ALLOWED_RADII_KM.has(radiusKm)) {
    return Response.json(
      { error: "Search radius must be 2, 5, 10, or 20 km." },
      { status: 400 }
    );
  }

  const apiKey = process.env.GOOGLE_MAPS_API_KEY;
  if (apiKey) {
    try {
      const result = await searchWithGooglePlaces(latitude, longitude, radiusKm, apiKey);
      return Response.json(result);
    } catch {
      // Fall back to OpenStreetMap Overpass if Google Places is unavailable or restricted
    }
  }

  try {
    const result = await searchWithOverpass(latitude, longitude, radiusKm);
    return Response.json(result);
  } catch (error) {
    return Response.json(
      {
        error:
          error?.name === "TimeoutError"
            ? "Nearby hospital search timed out. Please try again."
            : "Could not retrieve nearby hospitals right now. Please try again.",
      },
      { status: error?.name === "TimeoutError" ? 504 : 502 }
    );
  }
}
