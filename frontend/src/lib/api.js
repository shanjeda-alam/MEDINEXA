export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function apiFetch(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        "Accept-Language": document.documentElement.lang || "en",
        ...(options.headers || {}),
      },
    });
  } catch {
    throw new Error("Could not reach the server. Please check your internet connection.");
  }

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    const detail =
      typeof data?.detail === "string"
        ? data.detail
        : Array.isArray(data?.detail)
          ? data.detail.map((err) => err.msg).join("\n\n")
          : "Request failed. Please try again.";
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }

  return data;
}

/** For private files. The answer stays in this tab and is never cached. */
export async function apiBlob(path) {
  const response = await fetch(`${API_BASE_URL}${path}`, { credentials: "include", cache: "no-store" }).catch(() => {
    throw new Error("Could not reach the server. Please check your internet connection.");
  });
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(typeof data?.detail === "string" ? data.detail : "Request failed. Please try again.");
  }
  return response.blob();
}

export function uploadWithProgress(path, formData, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}${path}`);
    xhr.withCredentials = true;

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && typeof onProgress === "function") {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };

    xhr.onload = () => {
      let data = null;
      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        data = null;
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data);
        return;
      }
      const detail =
        typeof data?.detail === "string"
          ? data.detail
          : Array.isArray(data?.detail)
            ? data.detail.map((err) => err.msg).join("\n\n")
            : "Upload failed. Please try again.";
      const error = new Error(detail);
      error.status = xhr.status;
      reject(error);
    };

    xhr.onerror = () => {
      reject(new Error("Network error while uploading image. Please try again."));
    };

    xhr.send(formData);
  });
}
