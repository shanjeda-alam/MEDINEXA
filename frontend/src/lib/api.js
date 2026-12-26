const RAW_API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").trim();
export const API_BASE_URL = (
  RAW_API_URL.startsWith("http://") || RAW_API_URL.startsWith("https://")
    ? RAW_API_URL
    : `https://${RAW_API_URL}`
).replace(/\/+$/, "");

export async function apiFetch(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });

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
          ? data.detail.map((err) => err.msg).join(" ")
          : "Request failed. Please try again.";
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }

  return data;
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
            ? data.detail.map((err) => err.msg).join(" ")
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
