import { NavLink, Outlet } from "react-router-dom";

export default function AdminLayout() {
  return <div className="mx-auto max-w-7xl px-4 py-8">
    <h1 className="text-3xl font-bold">Admin workspace</h1>
    <nav aria-label="Admin sections" className="my-6 flex gap-3">
      {[["/admin/announcements", "Notifications"], ["/admin/feedback", "Feedback"]].map(([to, label]) =>
        <NavLink key={to} to={to} className={({ isActive }) => `rounded-xl px-4 py-2 ${isActive ? "bg-accent text-bg" : "border border-border text-text-muted"}`}>{label}</NavLink>
      )}
    </nav>
    <Outlet />
  </div>;
}
