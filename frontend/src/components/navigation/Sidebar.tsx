"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

type Destination = {
  key: string;
  label: string;
  icon: string;
  href: string;
};

type NavigationGroup = {
  label: string;
  destinations: Destination[];
};

const navigationGroups: NavigationGroup[] = [
  {
    label: "BUSINESS",
    destinations: [
      { key: "home", label: "Home", icon: "⌂", href: "/" },
      { key: "alerts", label: "Alerts", icon: "◉", href: "/alerts" },
      { key: "receivables", label: "Receivables", icon: "◫", href: "/receivables" },
      { key: "insights", label: "Insights & suggestions", icon: "✦", href: "/insights" },
    ],
  },
  {
    label: "OPERATIONS",
    destinations: [
      { key: "payables", label: "Payables", icon: "↗", href: "/payables" },
      { key: "inventory", label: "Inventory", icon: "▦", href: "/stock" },
      { key: "tally", label: "Tally connection", icon: "⇄", href: "/tally" },
    ],
  },
  {
    label: "FINANCIAL STATEMENTS",
    destinations: [
      { key: "balance-sheet", label: "Balance Sheet", icon: "▤", href: "/balance-sheet" },
      { key: "profit-loss", label: "Profit & Loss", icon: "₹", href: "/profit-loss" },
    ],
  },
];

export default function Sidebar({ activeKey, status, statusNote }: {
  activeKey: string;
  status?: string;
  statusNote?: string;
}) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  async function signOut() {
    await fetch("/auth/session", { method: "DELETE" });
    window.location.assign("/login");
  }

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  return (
    <>
      <aside className={`sidebar${mobileOpen ? " mobile-open" : ""}`}>
        <button
          className="mobile-nav-toggle"
          type="button"
          aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
          aria-expanded={mobileOpen}
          aria-controls="primary-navigation"
          onClick={() => setMobileOpen((open) => !open)}
        >
          <span aria-hidden="true">{mobileOpen ? "×" : "☰"}</span>
        </button>
        <Link className="brand" href="/" aria-label="LedgerSense home">
          <span className="brand-mark">L$</span>
          <span>Ledger<span className="brand-light">Sense</span></span>
        </Link>
        <div className="workspace-label">WORKSPACE</div>
        <nav id="primary-navigation" aria-label="Main navigation">
          {navigationGroups.map((group) => (
            <div className="nav-group" key={group.label}>
              <div className="nav-group-label">{group.label}</div>
              {group.destinations.map((destination) => {
                const active = activeKey === destination.key;
                return (
                  <Link
                    key={destination.key}
                    className={`nav-item${active ? " active" : ""}`}
                    href={destination.href}
                    aria-current={active ? "page" : undefined}
                    aria-label={destination.label}
                    title={destination.label}
                    prefetch={pathname !== destination.href}
                    onClick={() => setMobileOpen(false)}
                  >
                    <span aria-hidden="true">{destination.icon}</span>
                    {destination.label}
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>
        <button className="nav-item signout-button" type="button" onClick={() => void signOut()}>
          <span aria-hidden="true">↪</span>
          Sign out
        </button>
        {status && (
          <div className="sidebar-bottom">
            <div className="connection-dot" />
            <div><b>{status}</b><small>{statusNote}</small></div>
          </div>
        )}
      </aside>
      {mobileOpen && (
        <button
          className="mobile-nav-backdrop"
          type="button"
          aria-label="Close navigation menu"
          onClick={() => setMobileOpen(false)}
        />
      )}
    </>
  );
}
