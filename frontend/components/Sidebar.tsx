"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

interface SidebarProps {
  isOpen: boolean;
  onNavigate: () => void;
}

const links = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/verify", label: "New verification" },
  { href: "/history", label: "History" },
  { href: "/profile", label: "Profile" },
] as const;

function isActiveRoute(pathname: string, href: (typeof links)[number]["href"]): boolean {
  if (href === "/verify") {
    return pathname === "/verify" || pathname.startsWith("/verify/") || pathname.startsWith("/results/");
  }
  return pathname === href || pathname.startsWith(`${href}/`);
}

export default function Sidebar({ isOpen, onNavigate }: SidebarProps) {
  const pathname = usePathname();

  return (
    <aside
      className={`z-40 w-full shrink-0 border-b border-slate-200 bg-white p-3 md:sticky md:top-16 md:h-[calc(100vh-4rem)] md:w-60 md:border-b-0 md:border-r md:p-5 ${
        isOpen
          ? "fixed inset-x-0 top-16 block md:static md:block"
          : "hidden md:block"
      }`}
      id="primary-sidebar"
    >
      <nav aria-label="Sidebar navigation">
        <ul className="space-y-1">
          {links.map(({ href, label }) => {
            const active = isActiveRoute(pathname, href);
            return (
              <li key={href}>
                <Link
                  aria-current={active ? "page" : undefined}
                  className={`block rounded-lg px-3 py-2.5 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-700 ${
                    active
                      ? "bg-indigo-50 text-indigo-800"
                      : "text-slate-700 hover:bg-slate-100 hover:text-slate-950"
                  }`}
                  href={href}
                  onClick={onNavigate}
                >
                  {label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </aside>
  );
}
