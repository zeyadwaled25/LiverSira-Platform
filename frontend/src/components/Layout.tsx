import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";
import { WarningIcon } from "./Icons";
import Logo from "./Logo";

export function Disclaimer() {
  return (
    <div className="disclaimer" role="note">
      <WarningIcon />
      <span>
        <strong>Research model — not a diagnosis.</strong> Do not use it to confirm or rule out HCC.
      </span>
    </div>
  );
}

export default function Layout() {
  const { user, signOut } = useAuth();
  return (
    <div className="shell">
      <header className="topbar">
        <NavLink to="/" className="brand">
          <Logo />
          <span>LiverSira AI</span>
        </NavLink>
        <span className="badge">Research prototype</span>
        <nav className="nav" aria-label="Main">
          <NavLink to="/" end>
            New case
          </NavLink>
          <NavLink to="/history">History</NavLink>
          <NavLink to="/about">About the model</NavLink>
        </nav>
        <div className="account">
          <span className="muted small hide-sm">{user?.full_name}</span>
          <button type="button" className="btn ghost small" onClick={signOut}>
            Sign out
          </button>
        </div>
      </header>
      <Disclaimer />
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
