import { Link } from "react-router";
import type { Company } from "../interfaces/Company";
import { Facts } from "./Facts";

export function CompanyCard({ company }: { company: Company }) {
  return (
    <Link className="card" to={`/companies/${company.registration_number}`}>
      <strong>{company.company_name}</strong>
      <Facts industry={company.industry} state={company.state} />
    </Link>
  );
}
