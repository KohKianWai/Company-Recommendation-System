/** The top of a company's page. Matches CompanyDetails in service/main.py. */
export interface CompanyDetails {
  registration_number: string;
  /** Null if all the service has received about the company is a strike-off. */
  company_name: string | null;
  nature_of_business: string | null;
  industry: string | null;
  state: string | null;
  struck_off: boolean;
}
