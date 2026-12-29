/** One card or search result. Matches Company in service/main.py. */
export interface Company {
  registration_number: string;
  company_name: string;
  industry: string | null;
  state: string | null;
}
