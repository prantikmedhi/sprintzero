type Props = {
  size?: number;
  ring?: string;
  route?: string;
  className?: string;
  title?: string;
};

/** The SprintZero mark: a zero that opens where the route passes through it. */
export function Mark({ size = 32, ring = '#07080B', route = '#1766C4', className, title }: Props) {
  return (
    <svg
      viewBox="0 0 120 120"
      width={size}
      height={size}
      className={className}
      role={title ? 'img' : undefined}
      aria-hidden={title ? undefined : true}
      aria-label={title}
    >
      <g fill="none" strokeWidth="12" strokeLinecap="round" strokeLinejoin="round">
        <path d="M92.8 56 A33 33 0 0 1 45.3 89.5" stroke={ring} />
        <path d="M27.7 66.5 A33 33 0 0 1 77 31.7" stroke={ring} />
        <path d="M10 80 H36 L62 42 H110" stroke={route} />
      </g>
    </svg>
  );
}

export function Wordmark({ size = 30 }: { size?: number }) {
  return (
    <span className="brand">
      <Mark size={size} />
      <span>
        sprint<span className="z">zero</span>
      </span>
    </span>
  );
}
