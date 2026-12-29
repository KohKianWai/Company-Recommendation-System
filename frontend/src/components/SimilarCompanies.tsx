import { useEffect, useState } from "react";
import type { Company } from "../interfaces/Company";
import { getSimilarCompanies, NotFoundError } from "../service";
import { CompanyCard } from "./CompanyCard";

export function SimilarCompanies({ registrationNumber }: { registrationNumber: string }) {
  // While neither is set, the companies are still loading.
  const [companies, setCompanies] = useState<Company[]>();
  const [error, setError] = useState<Error>();
  const loading = !companies && !error;

  useEffect(() => {
    getSimilarCompanies(registrationNumber).then(setCompanies, setError);
  }, [registrationNumber]);

  // The page itself already says that the company was not found.
  if (error instanceof NotFoundError) return null;

  return (
    <section aria-labelledby="similar-heading" aria-busy={loading}>
      <h2 id="similar-heading">Similar companies</h2>
      {loading && (
        <div className="cards" aria-hidden="true">
          {[1, 2, 3, 4].map((card) => (
            <div key={card} className="card placeholder" />
          ))}
        </div>
      )}
      {error && (
        <p className="notice" role="alert">
          Similar companies are unavailable right now. Please refresh the page.
        </p>
      )}
      {companies?.length === 0 && <p className="notice">No similar companies to show yet.</p>}
      {companies && companies.length > 0 && (
        <ul className="cards">
          {companies.map((company) => (
            <li key={company.registration_number}>
              <CompanyCard company={company} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
