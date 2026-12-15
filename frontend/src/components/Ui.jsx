import { useEffect } from "react";
import { BRAND_NAME, BRAND_SHORT } from "../brand";

export function Splash() {
  return (
    <div className="splash">
      <div className="brand-mark">{BRAND_SHORT}</div>
      <p>{BRAND_NAME}</p>
    </div>
  );
}

export function PageHeader({ eyebrow, title, lede, actions }) {
  useEffect(() => {
    document.title = title ? `${title} · ${BRAND_NAME}` : BRAND_NAME;
  }, [title]);
  return (
    <header className="page-head">
      <div>
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1>{title}</h1>
        {lede && <p className="lede">{lede}</p>}
      </div>
      {actions && <div className="page-actions no-print">{actions}</div>}
    </header>
  );
}

export function Bone({ width = "100%", height = "0.75rem" }) {
  return <span className="bone" style={{ width, height }} />;
}

export function TableSkeleton({ columns = 5, rows = 7 }) {
  return (
    <div className="table-card skeleton-card" aria-hidden="true">
      <table>
        <tbody>
          {Array.from({ length: rows }, (_, row) => (
            <tr key={row}>
              {Array.from({ length: columns }, (_, column) => (
                <td key={column}>
                  <Bone width={column === 0 ? "72%" : "48%"} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function OverviewSkeleton() {
  return (
    <div className="skeleton-stack" aria-busy="true" aria-label="Loading overview">
      <div className="stats">
        {Array.from({ length: 6 }, (_, index) => (
          <article className="stat" key={index}>
            <Bone width="58%" />
            <Bone width="42%" height="1.2rem" />
          </article>
        ))}
      </div>
      <div className="charts">
        <article className="card"><Bone height="8.5rem" /></article>
        <article className="card"><Bone height="8.5rem" /></article>
      </div>
    </div>
  );
}

export function BillSkeleton() {
  return (
    <article className="bill skeleton-card" aria-hidden="true">
      <Bone width="28%" height="1.15rem" />
      <Bone width="40%" />
      <div className="skeleton-lines">
        {Array.from({ length: 4 }, (_, index) => (
          <Bone key={index} />
        ))}
      </div>
    </article>
  );
}

export function FormSkeleton() {
  return (
    <div className="skeleton-stack" aria-hidden="true">
      <article className="card skeleton-lines">
        <Bone width="36%" />
        <Bone />
        <Bone width="70%" />
      </article>
      <article className="card skeleton-lines">
        {Array.from({ length: 4 }, (_, index) => (
          <Bone key={index} />
        ))}
      </article>
    </div>
  );
}

export function Banner({ tone = "bad", children }) {
  if (!children) return null;
  return <div className={`banner ${tone}`}>{children}</div>;
}

export function EmptyState({ title, body, action }) {
  return (
    <div className="empty">
      <div className="empty-mark" aria-hidden="true" />
      <h2>{title}</h2>
      {body && <p>{body}</p>}
      {action}
    </div>
  );
}

export function StatusPill({ status }) {
  return <span className={`pill pill-${status}`}>{status}</span>;
}

export function Pager({ page, count, pageSize, onPage }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (pages <= 1) return null;
  return (
    <div className="pager">
      <button className="btn ghost small" type="button" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        Previous
      </button>
      <span>
        {page} / {pages}
      </span>
      <button className="btn ghost small" type="button" disabled={page >= pages} onClick={() => onPage(page + 1)}>
        Next
      </button>
    </div>
  );
}

export function Modal({ title, onClose, children }) {
  useEffect(() => {
    function onKey(event) {
      if (event.key === "Escape") onClose();
    }
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previous;
      window.removeEventListener("keydown", onKey);
    };
  }, [onClose]);

  return (
    <div className="modal-back" onMouseDown={onClose}>
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="modal-head">
          <h2>{title}</h2>
          <button className="icon-btn" type="button" onClick={onClose} aria-label="Close">
            ×
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
