import { useEffect, useState } from "react";
import { Facts } from "../components/Facts";
import { SimilarCompanies } from "../components/SimilarCompanies";
import type { CompanyDetails } from "../interfaces/CompanyDetails";
import { getCompany, NotFoundError } from "../service";

export function CompanyPage({ registrationNumber }: { registrationNumber: string }) {
  // While neither is set, the company is still loading.
  const [company, setCompany] = useState<CompanyDetails>();
  const [error, setError] = useState<Error>();

  useEffect(() => {
    getCompany(registrationNumber).then(setCompany, setError);
  }, [registrationNumber]);

  if (error instanceof NotFoundError) {
    return (
      <>
        <title>Company not found · OneCredit Portal</title>
        <h1>Company not found</h1>
        <p>There is no company with the number {registrationNumber}. Try searching for its name.</p>
      </>
    );
  }

  // The panel loads by itself, so if it fails the company's details are still shown, and the other way round.
  return (
    <>
      {!company && !error && <div className="company placeholder" role="status" aria-label="Loading company" />}
      {error && (
        <p className="notice" role="alert">
          This company's details are unavailable right now. Please refresh the page.
        </p>
      )}
      {company && <Details company={company} />}
      <SimilarCompanies registrationNumber={registrationNumber} />
    </>
  );
}

function Details({ company }: { company: CompanyDetails }) {
  const name = company.company_name ?? company.registration_number;
  return (
    <article className="company">
      <title>{`${name} · OneCredit Portal`}</title>
      <div className="company-title">
        <h1>{name}</h1>
        {company.company_name && <span className="number">{company.registration_number}</span>}
      </div>
      <Facts industry={company.industry} state={company.state} struckOff={company.struck_off} />
      {company.nature_of_business ? (
        <p className="description">{company.nature_of_business}</p>
      ) : (
        <p className="description missing">No business description available.</p>
      )}
    </article>
  );
}
