import { Link } from "react-router";
import { SearchBox } from "./SearchBox";

export function Header() {
  return (
    <header className="header">
      <div className="header-content">
        <Link className="brand" to="/">
          OneCredit Portal
        </Link>
        <SearchBox />
      </div>
    </header>
  );
}
