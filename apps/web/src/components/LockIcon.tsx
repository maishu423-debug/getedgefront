export function LockIcon({ size = 10, open = false }: { size?: number; open?: boolean }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      aria-hidden
      fill="none"
      stroke="currentColor"
      strokeWidth="2.6"
    >
      <rect x="5" y="11" width="14" height="10" rx="2" />
      {/* open: the shackle swung up and off to the left (same box, so badges keep their width) */}
      <path d={open ? "M8 11V7a4 4 0 0 1 7.6-1.7" : "M8 11V7a4 4 0 0 1 8 0v4"} />
    </svg>
  );
}
