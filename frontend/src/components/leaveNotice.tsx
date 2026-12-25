/** Stays on the page after the first time, because the warning can be closed. */
export function LeaveNotice({ count, kind }: { count: number; kind: 'test' | 'interview' }) {
  if (count === 0) return null;
  return (
    <p role="status" className="basis-full rounded-lg bg-warning px-4 py-2 font-bold text-warning-foreground">
      Times you left the {kind}: {count}. If you leave again, it is submitted and you cannot come back.
    </p>
  );
}
