/** Holds the page's place while it loads, so nothing jumps when the numbers arrive. */
export function Skeleton({ title, rows = 6 }: { title: string; rows?: number }) {
  return (
    <div className="skeleton" role="status">
      <span className="sr-only">{title}</span>
      <i className="skeleton__head" aria-hidden="true" />
      {Array.from({ length: rows }, (_, index) => <i key={index} aria-hidden="true" />)}
    </div>
  );
}
