/**
 * A bar that slides along the top of its parent while something loads and the length of the wait is unknown.
 * The parent needs `relative`. With reduced motion it stays still and full width.
 */
export function LinearProgress({ label }: { label: string }) {
  return (
    <div role="status" className="absolute inset-x-0 top-0 z-10 h-1 overflow-hidden bg-secondary">
      <span className="sr-only">{label}</span>
      <div
        aria-hidden
        className="h-full w-2/5 animate-progress bg-primary motion-reduce:w-full motion-reduce:animate-none"
      />
    </div>
  );
}
