import { Link } from "react-router";

export function HomePage() {
  return (
    <>
      <title>OneCredit Portal</title>
      <h1>Find a company</h1>
      <p>Search by company name to see a company's details and similar companies.</p>
      <p>
        Or start with an example: <Link to="/companies/SYN-001550">Sinar Teguh Bakery Sdn. Bhd.</Link>
      </p>
    </>
  );
}
