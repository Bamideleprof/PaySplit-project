import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { NavLink, Link } from "react-router-dom";
import { listNotifications } from "../../api/notifications";
import { NotificationsPanel } from "../../features/notifications/NotificationsPanel";
import { ProfileMenu } from "./ProfileMenu";

export const Logo = () => (
  <Link to="/" className="flex items-center gap-2 font-display text-sm font-semibold">
    <span className="grid h-6 w-6 place-items-center rounded-full bg-brand text-xs text-white" aria-hidden>⁄</span> Paysplit
  </Link>
);

const link = ({ isActive }: { isActive: boolean }) => `relative px-1 py-4 text-sm ${isActive ? "font-medium text-ink after:absolute after:inset-x-0 after:bottom-0 after:h-0.5 after:bg-brand" : "text-ink-soft hover:text-ink"}`;

export function TopNav({ admin }: { admin?: boolean }) {
  const [bell, setBell] = useState(false);
  const notes = useQuery({ queryKey: ["notifications"], queryFn: listNotifications, refetchInterval: 20000 });
  const items = admin
    ? [["/admin", "Overview"], ["/admin/users", "Manage Users"], ["/admin/settings", "Settings"]]
    : [["/dashboard", "Dashboard"], ["/transactions", "Transactions"], ["/destinations", "Destination"], ["/rules", "Split Rules"]];
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/70 bg-white/90 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4">
        <Logo />
        <nav aria-label="Main" className="flex gap-4 overflow-x-auto sm:gap-8">
          {items.map(([to, label]) => <NavLink key={to} to={to} end={to === "/admin"} className={link}>{label}</NavLink>)}
        </nav>
        <div className="relative flex items-center gap-2">
          <button onClick={() => setBell((b) => !b)} aria-label={`Notifications${notes.data?.unread ? `, ${notes.data.unread} unread` : ""}`} className="relative grid h-9 w-9 place-items-center rounded-full border border-slate-200 bg-white">
            🔔{!!notes.data?.unread && <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-red-500" />}
          </button>
          {bell && <NotificationsPanel onClose={() => setBell(false)} />}
          <ProfileMenu admin={admin} />
        </div>
      </div>
    </header>
  );
}
