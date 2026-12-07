/*
  Pictures for events.

  A picture is made smaller and converted to WebP in the browser, then sent to the API.
  The API converts it again as a safeguard, stores it (Cloudflare R2 in production)
  and returns the address to save on the event as `image_url`.
*/
import { apiFetch } from "./apiClient";

/** Longest side of the picture that is uploaded, in pixels. The API uses the same limit. */
const MAX_SIDE = 1600;
const WEBP_QUALITY = 0.82;
/** Largest file a host may pick. Phone photos are well under this. */
const MAX_SOURCE_MB = 25;

export interface PreparedImage {
  /** What gets uploaded: WebP, or the original file in a browser that cannot write WebP. */
  blob: Blob;
  width: number;
  height: number;
  /** Address for showing the picture in the page before it is uploaded. */
  previewUrl: string;
}

/** Resize a chosen file and convert it to WebP. Throws an Error with a message for the host. */
export async function prepareImage(file: File): Promise<PreparedImage> {
  if (!file.type.startsWith("image/")) throw new Error("Choose a picture: a JPEG, PNG or WebP file.");
  if (file.size > MAX_SOURCE_MB * 1024 * 1024) throw new Error(`Choose a picture smaller than ${MAX_SOURCE_MB} MB.`);

  let bitmap: ImageBitmap;
  try {
    // "from-image" turns photos the right way up when the camera stored them rotated.
    bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  } catch {
    throw new Error("This file could not be opened as a picture. Try a JPEG or PNG.");
  }

  const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  const width = Math.round(bitmap.width * scale);
  const height = Math.round(bitmap.height * scale);
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  canvas.getContext("2d")?.drawImage(bitmap, 0, 0, width, height);
  bitmap.close();

  const webp = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/webp", WEBP_QUALITY));
  // A browser that cannot write WebP hands back a PNG. The API converts whatever it gets, so send the original then.
  const blob = webp && webp.type === "image/webp" ? webp : file;
  return { blob, width, height, previewUrl: URL.createObjectURL(blob) };
}

/** Upload a prepared picture and return the address to store on the event. Hosts only. */
export async function uploadEventImage(image: PreparedImage): Promise<string> {
  const body = new FormData();
  body.append("file", image.blob, "event.webp");
  const stored = await apiFetch<{ url: string }>("/uploads/images", { method: "POST", body });
  return stored.url;
}

/** "143 KB" or "1.2 MB" */
export function fileSizeLabel(bytes: number): string {
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
