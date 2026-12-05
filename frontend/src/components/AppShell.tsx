import React, { useEffect, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Briefcase,
  BookOpen,
  Cpu,
  Download,
  FileSearch,
  LayoutDashboard,
  LogOut,
  Menu,
  Mic,
  ShieldCheck,
  TrendingUp,
  Users,
  X,
} from "lucide-react";
import { apiDownloadBlob, apiFetch } from "../lib/api";
import { useAuth } from "../lib/auth";
import { BrandMark, Button, cn } from "./ui";

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [nexusStatus, setNexusStatus] = useState<{ active_provider: string; models?: { text_json: string } } | null>(null);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    apiFetch("/system/nexus/status")
      .then(setNexusStatus)
      .catch(() => setNexusStatus(null));
  }, []);

  const navItems = [
    ...(user?.role === "student"
      ? [
          { to: "/dashboard", label: "Student Dashboard", icon: LayoutDashboard },
          { to: "/evidence", label: "Resume & Evidence", icon: FileSearch },
          { to: "/jobs", label: "Job Intelligence", icon: Briefcase },
          { to: "/learning", label: "Learning & Practice", icon: BookOpen },
          { to: "/interview", label: "Interview Studio", icon: Mic },
          { to: "/performance", label: "Career Roadmap", icon: TrendingUp },
        ]
      : []),
    { to: "/trust", label: "Trust, Bias & Data", icon: ShieldCheck },
  ];

  const handleExportPdf = async () => {
    if (!user || user.role !== "student") return;
    setExporting(true);
    try {
      const blob = await apiDownloadBlob("/system/report/pdf");
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `CareerBridge_Readiness_${user.full_name.replace(/\s+/g, "_")}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-[#F8FAFC] text-[#0F172A]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-xl focus:bg-[#4338CA] focus:px-4 focus:py-2 focus:text-white focus:shadow-lg"
      >
        Skip to main content
      </a>

      {/* Mobile Header */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-[#E2E8F0] bg-white/95 backdrop-blur-sm px-4 py-3 lg:hidden">
        <div className="flex items-center gap-2.5">
          <BrandMark className="h-8 w-8" />
          <div>
            <span className="font-bold tracking-tight text-sm text-[#0F172A] block leading-none">CAREERBRIDGE</span>
            <span className="text-[10px] font-medium text-[#64748B]">Evidence Intelligence</span>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(!mobileOpen)}
          aria-label="Toggle navigation menu"
          aria-expanded={mobileOpen}
          className="rounded-xl border border-[#E2E8F0] bg-white p-2 text-[#0F172A] hover:bg-[#F8FAFC] transition-colors cursor-pointer"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </header>

      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-[#0F172A]/30 backdrop-blur-[1px] lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 w-68 shrink-0 border-r border-[#E2E8F0] bg-white flex flex-col transition-transform duration-200 ease-out lg:static lg:translate-x-0",
          mobileOpen ? "translate-x-0 shadow-2xl" : "-translate-x-full"
        )}
      >
        <div className="hidden lg:flex items-center gap-3 border-b border-[#E2E8F0] px-5 py-4.5">
          <BrandMark className="h-9 w-9" />
          <div>
            <div className="text-sm font-extrabold tracking-tight text-[#0F172A]">CAREERBRIDGE</div>
            <div className="text-[11px] font-medium text-[#64748B]">Evidence Intelligence</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3.5 overflow-y-auto" aria-label="Primary Navigation">
          <div className="px-3 pb-1.5 pt-1 text-[10px] font-bold uppercase tracking-wider text-[#94A3B8]">
            Workspace
          </div>
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  cn(
                    "group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-150",
                    isActive
                      ? "bg-[#EEF2FF] text-[#3730A3] font-semibold shadow-[inset_0_0_0_1px_#C7D2FE]"
                      : "text-[#475569] hover:bg-[#F8FAFC] hover:text-[#0F172A]"
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      className={cn(
                        "h-4 w-4 shrink-0 transition-colors",
                        isActive ? "text-[#4338CA]" : "text-[#64748B] group-hover:text-[#0F172A]"
                      )}
                      aria-hidden="true"
                    />
                    <span className="truncate">{item.label}</span>
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-[#E2E8F0] p-4 space-y-3 bg-[#F8FAFC]/60">
          {user?.role === "student" && (
            <Button
              variant="secondary"
              size="sm"
              className="w-full justify-center"
              loading={exporting}
              onClick={handleExportPdf}
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              Export Readiness PDF
            </Button>
          )}

          {nexusStatus && (
            <div className="flex items-center gap-2 rounded-xl border border-[#E2E8F0] bg-white px-3 py-2 text-[11px] text-[#475569]">
              <span className="relative flex h-2 w-2 shrink-0">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
              </span>
              <Cpu className="h-3.5 w-3.5 text-[#4338CA] shrink-0" aria-hidden="true" />
              <span className="truncate font-medium">Nexus: {nexusStatus.active_provider}</span>
            </div>
          )}

          {user && (
            <div className="flex items-center justify-between gap-2 pt-1">
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#EEF2FF] text-xs font-bold text-[#4338CA] border border-[#C7D2FE]">
                  {user.full_name
                    .split(" ")
                    .map((n) => n[0])
                    .slice(0, 2)
                    .join("")
                    .toUpperCase()}
                </div>
                <div className="min-w-0">
                  <div className="truncate text-xs font-semibold text-[#0F172A]">{user.full_name}</div>
                  <div className="truncate text-[11px] capitalize text-[#64748B]">{user.role}</div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => {
                  logout();
                  navigate("/");
                }}
                aria-label="Sign out"
                title="Sign out"
                className="rounded-xl p-2 text-[#64748B] hover:bg-white hover:text-[#BE123C] hover:shadow-xs transition-all cursor-pointer"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <main id="main-content" className="flex-1 min-w-0 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
        <div className="mx-auto max-w-6xl">{children}</div>
      </main>
    </div>
  );
}
