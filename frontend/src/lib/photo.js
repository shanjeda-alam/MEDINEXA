const LARGEST = 2048;
export const MAX_UPLOAD = 5 * 1024 * 1024;
const MAX_CHOSEN = 30 * 1024 * 1024;
const KINDS = { jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", webp: "image/webp" };

/** Phone photos are often larger than 5 MB. They are made smaller here, before anything is sent. */
export async function preparePhoto(file) {
  const type = file.type || KINDS[file.name.split(".").pop().toLowerCase()] || "";
  if (!Object.values(KINDS).includes(type)) throw new Error("This image format is not supported. Please upload a JPEG, PNG or WebP image.");
  if (file.size === 0) throw new Error("This file is empty. Please choose another photo.");
  if (file.size > MAX_CHOSEN) throw new Error("This image is too large. Please choose a smaller one.");
  if (file.size <= MAX_UPLOAD) return file.type ? file : new File([file], file.name, { type });
  let picture;
  try {
    picture = await createImageBitmap(file, { imageOrientation: "from-image" });
  } catch {
    throw new Error("This image could not be read. Please choose a valid JPEG, PNG, or WebP file.");
  }
  const scale = Math.min(1, LARGEST / Math.max(picture.width, picture.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(picture.width * scale));
  canvas.height = Math.max(1, Math.round(picture.height * scale));
  const pen = canvas.getContext("2d");
  pen.fillStyle = "#ffffff"; // clear areas would become black in a JPEG
  pen.fillRect(0, 0, canvas.width, canvas.height);
  pen.drawImage(picture, 0, 0, canvas.width, canvas.height);
  picture.close();
  const small = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
  if (!small || small.size > MAX_UPLOAD) throw new Error("This image is too large. Please choose a smaller one.");
  return new File([small], `${file.name.replace(/\.\w+$/, "")}.jpg`, { type: "image/jpeg" });
}
