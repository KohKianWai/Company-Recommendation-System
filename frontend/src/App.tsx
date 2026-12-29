import { Route, Routes, useParams } from "react-router";
import { Header } from "./components/Header";
import { CompanyPage } from "./pages/CompanyPage";
import { HomePage } from "./pages/HomePage";

export function App() {
  return (
    <>
      <Header />
      <main>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/companies/:registrationNumber" element={<CompanyRoute />} />
          <Route path="*" element={<h1>Page not found</h1>} />
        </Routes>
      </main>
    </>
  );
}

function CompanyRoute() {
  const { registrationNumber = "" } = useParams();
  // The key starts a fresh page for each company, so a slow answer about the previous one is ignored.
  return <CompanyPage key={registrationNumber} registrationNumber={registrationNumber} />;
}
