/**
 * Host of the Cloudflare R2 bucket that holds event pictures (the sample ones and
 * the ones hosts upload). Next is allowed to resize pictures from it, so a card gets
 * a small copy cached by Vercel instead of the full file straight from R2.
 */
export const R2_IMAGE_HOST = "pub-e0b2bcebe8fc44cfb37623306f130216.r2.dev";

/** True when Next may resize the picture: it ships with the site or is in the bucket. */
export function canOptimize(src: string): boolean {
  if (src.startsWith("/") && !src.startsWith("//")) return true;
  try {
    const url = new URL(src);
    return url.protocol === "https:" && url.hostname === R2_IMAGE_HOST;
  } catch {
    return false;
  }
}
