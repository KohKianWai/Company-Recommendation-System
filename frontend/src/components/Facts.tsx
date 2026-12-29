import type { FactsProps } from "../interfaces/FactsProps";

/** The "Food & Beverage · Selangor" line. Either part can be missing. */
export function Facts({ industry, state, struckOff = false }: FactsProps) {
  const facts = [industry, state].filter(Boolean).join(" · ");
  if (!facts && !struckOff) return null;
  return (
    <span className="facts">
      {facts}
      {struckOff && <span className="badge">Struck off</span>}
    </span>
  );
}
