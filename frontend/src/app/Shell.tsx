import { NavLink, Outlet, useMatch } from "react-router-dom";

import { useAuth } from "../features/auth/useAuth";
import { HostingNotice } from "../features/system/HostingNotice";

const linkClass = ({ isActive }: { isActive: boolean }): string =>
  `text-secondary underline-offset-4 ${isActive ? "font-semibold underline" : "text-ink-secondary hover:underline"}`;

export function Shell() {
  const { status } = useAuth();
  // The workspace holds a tree beside a file, so it gets more room than a page of text.
  const width = useMatch("/analyses/*") === null ? "max-w-4xl" : "max-w-7xl";
  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:bg-surface focus:p-2"
      >
        Skip to content
      </a>
      <header className="border-b border-border">
        <div
          className={`mx-auto flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 px-4 py-3 ${width}`}
        >
          <span className="font-semibold">Codebase Archaeology Engine</span>
          <nav aria-label="Primary" className="flex flex-wrap gap-x-4">
            <NavLink to="/" end className={linkClass}>
              Home
            </NavLink>
            <NavLink to="/status" className={linkClass}>
              System status
            </NavLink>
            {status === "signed_in" && (
              <NavLink to="/repositories" className={linkClass}>
                Repositories
              </NavLink>
            )}
            {status === "signed_in" && (
              <NavLink to="/account" className={linkClass}>
                Account
              </NavLink>
            )}
            {status === "signed_out" && (
              <NavLink to="/signin" className={linkClass}>
                Sign in
              </NavLink>
            )}
          </nav>
        </div>
      </header>
      <HostingNotice width={width} />
      <main id="main" className={`mx-auto px-4 py-6 ${width}`}>
        <Outlet />
      </main>
      <footer className={`mx-auto px-4 pb-6 ${width}`}>
        <NavLink to="/privacy" className={linkClass}>
          What is stored
        </NavLink>
      </footer>
    </>
  );
}
