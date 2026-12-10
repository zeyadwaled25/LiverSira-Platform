export default function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="8" fill="var(--action)" />
      <path
        d="M8 17.5c0-5.5 5.5-9 12-8.3 3.7.4 5.6 2.8 4.7 5.6-1 3.7-5.6 6.5-10.2 7.4-3.8.7-6.5-.9-6.5-4.7z"
        fill="#fff"
      />
    </svg>
  );
}
