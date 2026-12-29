import { type FocusEvent, type KeyboardEvent, useEffect, useState } from "react";
import { Link } from "react-router";
import type { Company } from "../interfaces/Company";
import { searchCompanies } from "../service";
import { Facts } from "./Facts";

const TYPING_PAUSE_MS = 250;

export function SearchBox() {
  const [text, setText] = useState("");
  const [searchFor, setSearchFor] = useState("");
  const [open, setOpen] = useState(false);

  // Wait for a pause in typing, so we don't send a request for every letter.
  useEffect(() => {
    const timer = setTimeout(() => setSearchFor(text.trim()), TYPING_PAUSE_MS);
    return () => clearTimeout(timer);
  }, [text]);

  function closeOnEscape(event: KeyboardEvent) {
    if (event.key === "Escape") setOpen(false);
  }

  function closeWhenFocusLeaves(event: FocusEvent<HTMLElement>) {
    if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
  }

  function clear() {
    setText("");
    setSearchFor("");
    setOpen(false);
  }

  return (
    <search className="search" onKeyDown={closeOnEscape} onBlur={closeWhenFocusLeaves}>
      <input
        type="search"
        aria-label="Search companies"
        placeholder="Search companies…"
        autoComplete="off"
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
      />
      {/* The key starts fresh results for each search, so a slow answer to the previous one is ignored. */}
      {open && text.trim() && searchFor && <SearchResults key={searchFor} text={searchFor} onChoose={clear} />}
    </search>
  );
}

function SearchResults({ text, onChoose }: { text: string; onChoose: () => void }) {
  // While neither is set, the search is still running.
  const [companies, setCompanies] = useState<Company[]>();
  const [error, setError] = useState<Error>();

  useEffect(() => {
    searchCompanies(text).then(setCompanies, setError);
  }, [text]);

  // tabIndex lets a click on the box itself keep the focus inside, so the box stays open.
  return (
    <div className="search-results" tabIndex={-1}>
      {!companies && !error && <p role="status">Searching…</p>}
      {error && <p role="alert">Search is unavailable right now. Please try again later.</p>}
      {companies?.length === 0 && <p role="status">No companies found</p>}
      {companies && companies.length > 0 && (
        <ul>
          {companies.map((company) => (
            <li key={company.registration_number}>
              <Link to={`/companies/${company.registration_number}`} onClick={onChoose}>
                <span className="search-result-title">
                  <strong>{company.company_name}</strong>
                  <span className="number">{company.registration_number}</span>
                </span>
                <Facts industry={company.industry} state={company.state} />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
