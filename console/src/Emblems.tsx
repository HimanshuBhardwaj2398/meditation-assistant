interface MarkProps {
  size?: number;
}

export function Meditation({ size = 28 }: MarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.55"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <circle className="aureole" cx="16" cy="10" r="9" fill="currentColor" fillOpacity=".1" />
      <path d="M14 6a2 2 0 1 1 4 0M12 9a4 4 0 0 1 8 0c0 7-8 7-8 0ZM5 22c5-1 3-8 8-8m6 0c5 0 3 7 8 8M12 18c0 4 8 4 8 0M21 15l-9 7M16 24C2 16-2 28 9 28h14c11 0 7-12-7-4l-6 2" />
    </svg>
  );
}

export function Manuscript({ size = 28 }: MarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinejoin="round"
      strokeLinecap="round"
      aria-hidden="true"
    >
      <path d="M3 8H1v18q8-2 15 2 7-4 15-2V8h-2M16 8Q11 4 4 5v17q7-1 12 3 5-4 12-3V5q-7-1-12 3v17" />
      <text
        x="6"
        y="17"
        fill="currentColor"
        stroke="none"
        fontFamily="Georgia,serif"
        fontStyle="italic"
        fontSize="11"
      >
        A
      </text>
      <path className="script-lines" d="M19 11l6-2m-6 6 6-2m-6 6 5-2" />
    </svg>
  );
}
