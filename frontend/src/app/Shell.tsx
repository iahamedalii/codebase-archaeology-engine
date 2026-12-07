import { NavLink, Outlet } from "react-router-dom";

import { HostingNotice } from "../features/system/HostingNotice";

const linkClass = ({ isActive }: { isActive: boolean }): string =>
  `text-secondary underline-offset-4 ${isActive ? "font-semibold underline" : "text-ink-secondary hover:underline"}`;

export function Shell() {
  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:bg-surface focus:p-2"
      >
        Skip to content
      </a>
      <header className="border-b border-border">
        <div className="mx-auto flex max-w-4xl items-baseline justify-between px-4 py-3">
          <span className="font-semibold">Codebase Archaeology Engine</span>
          <nav aria-label="Primary" className="flex gap-4">
            <NavLink to="/" end className={linkClass}>
              Home
            </NavLink>
            <NavLink to="/status" className={linkClass}>
              System status
            </NavLink>
          </nav>
        </div>
      </header>
      <HostingNotice />
      <main id="main" className="mx-auto max-w-4xl px-4 py-8">
        <Outlet />
      </main>
    </>
  );
}
