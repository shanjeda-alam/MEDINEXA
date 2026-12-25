import DashboardShell from "@/components/dashboard/DashboardShell";

export const metadata = { robots: { index: false, follow: false } };

export default function AdminLayout({ children }) {
  return <DashboardShell area="admin">{children}</DashboardShell>;
}
