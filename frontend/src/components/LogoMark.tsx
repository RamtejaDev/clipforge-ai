export function LogoMark({ className = "size-9" }: { className?: string }) {
  return (
    <span
      className={`flex items-center justify-center rounded-[11px] bg-[#ccff55] text-[#080a0c] shadow-[0_0_28px_-8px_rgba(204,255,85,0.8)] ${className}`}
    >
      <svg
        aria-hidden="true"
        className="size-5"
        fill="none"
        viewBox="0 0 24 24"
      >
        <path
          d="M5 5.25h14A1.75 1.75 0 0 1 20.75 7v10A1.75 1.75 0 0 1 19 18.75H5A1.75 1.75 0 0 1 3.25 17V7A1.75 1.75 0 0 1 5 5.25Z"
          stroke="currentColor"
          strokeWidth="1.7"
        />
        <path d="m10 9.1 5 2.9-5 2.9V9.1Z" fill="currentColor" />
      </svg>
    </span>
  );
}
