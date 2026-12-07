import Image from "next/image";
import { canOptimize } from "../../lib/images";

interface PhotoProps {
  src: string;
  alt: string;
  /** How wide the picture is shown, for example "(min-width: 1024px) 33vw, 100vw". */
  sizes: string;
  /** Load straight away. Use it for the one picture at the top of a page. */
  eager?: boolean;
  className?: string;
}

/**
 * A picture that fills its parent and is cropped to it.
 * The parent sets the shape and needs `relative overflow-hidden`.
 *
 * Pictures that ship with the site and pictures in the R2 bucket are resized by Next
 * and cached by Vercel, so a card loads a small copy. Any other address is shown as it is.
 */
export default function Photo({ src, alt, sizes, eager = false, className = "" }: PhotoProps) {
  return (
    <Image
      src={src}
      alt={alt}
      fill
      sizes={sizes}
      unoptimized={!canOptimize(src)}
      loading={eager ? "eager" : "lazy"}
      className={`object-cover ${className}`}
    />
  );
}
