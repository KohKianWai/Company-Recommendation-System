/** Calls to the Python service in ../service. */

import type { Company } from "./interfaces/Company";
import type { CompanyDetails } from "./interfaces/CompanyDetails";

export class NotFoundError extends Error {}

async function get<T>(path: string): Promise<T> {
  const response = await fetch(`/api${path}`);
  if (response.status === 404) throw new NotFoundError("Company not found");
  if (!response.ok) throw new Error(`The service answered ${response.status}`);
  return response.json();
}

export function getCompany(registrationNumber: string) {
  return get<CompanyDetails>(`/companies/${encodeURIComponent(registrationNumber)}`);
}

export function getSimilarCompanies(registrationNumber: string) {
  return get<Company[]>(`/companies/${encodeURIComponent(registrationNumber)}/similar`);
}

export function searchCompanies(text: string) {
  return get<Company[]>(`/companies?search=${encodeURIComponent(text)}`);
}
