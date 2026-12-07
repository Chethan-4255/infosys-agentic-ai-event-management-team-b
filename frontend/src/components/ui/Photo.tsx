import Image from "next/image";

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
 * Pictures that ship with the site (paths starting with "/") are resized by Next.
 * Uploaded pictures are already WebP at a sensible size, so they are shown as they are.
 */
export default function Photo({ src, alt, sizes, eager = false, className = "" }: PhotoProps) {
  return (
    <Image
      src={src}
      alt={alt}
      fill
      sizes={sizes}
      unoptimized={!src.startsWith("/")}
      loading={eager ? "eager" : "lazy"}
      className={`object-cover ${className}`}
    />
  );
}
