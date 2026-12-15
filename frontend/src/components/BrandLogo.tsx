export function BrandLogo({ size = 'md' }: { size?: 'md' | 'lg' }) {
  return (
    <svg aria-hidden="true" className={size === 'lg' ? 'h-12 w-12' : 'h-9 w-9'} viewBox="0 0 36 36">
      <rect width="36" height="36" rx="10" fill="currentColor" className="text-brand" />
      <path d="M9 10h13v17H9z" fill="#c4b5fd" transform="rotate(-12 15 18)" />
      <path d="M13 7h10l5 5v13H13z" fill="white" />
      <path d="M22 7v6h6" fill="#ddd6fe" />
      <path d="M16.5 16h8m-8 4h5" stroke="currentColor" className="text-brand" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}
