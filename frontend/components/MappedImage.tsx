type MappedImageProps = {
  src: string;
  fallbackSrc: string;
  alt: string;
  className?: string;
};

export default function MappedImage({
  src,
  fallbackSrc,
  alt,
  className = "",
}: MappedImageProps) {
  return (
    <div
      role="img"
      aria-label={alt}
      className={`bg-[#1c1b1b] bg-cover bg-center ${className}`}
      style={{
        backgroundImage: `url("${src}"), url("${fallbackSrc}")`,
      }}
    />
  );
}
