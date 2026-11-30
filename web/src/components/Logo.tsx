/** The soma-OCR logo (app/static), switching to the light-stroke version on dark backgrounds. */
export function Logo({ className }: { className?: string }) {
  return (
    <picture className={className}>
      <source srcSet="/static/logo-dark.svg" media="(prefers-color-scheme: dark)" />
      <img src="/static/logo.svg" alt="soma-OCR" width={131} height={24} className="h-6 w-auto" />
    </picture>
  );
}
