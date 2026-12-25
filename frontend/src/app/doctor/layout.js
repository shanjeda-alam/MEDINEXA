import DashboardShell from "@/components/dashboard/DashboardShell";

export const metadata = { robots: { index: false, follow: false } };

export default function DoctorLayout({ children }) {
  return <DashboardShell area="doctor">{children}</DashboardShell>;
}
