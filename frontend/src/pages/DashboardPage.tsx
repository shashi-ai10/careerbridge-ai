import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Briefcase,
  CheckCircle2,
  Circle,
  Download,
  FileCheck2,
  FileSearch,
  FolderGit2,
  Mic,
  Save,
  Sparkles,
  Target,
} from "lucide-react";
import { apiDownloadBlob, apiFetch } from "../lib/api";
import { useAuth } from "../lib/auth";
import {
  Button,
  Card,
  EmptyState,
  PageHeader,
  PageSkeleton,
  PolicyCallout,
  StatTile,
} from "../components/ui";

export function DashboardPage() {
  const { refreshMe } = useAuth();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [savingProfile, setSavingProfile] = useState(false);
  const [saveMsg, setSaveMsg] = useState("");
  const [refQuery, setRefQuery] = useState("");
  const [refResults, setRefResults] = useState<any[]>([]);
  const [exporting, setExporting] = useState(false);

  const [headline, setHeadline] = useState("");
  const [careerGoals, setCareerGoals] = useState("");
  const [targetRole, setTargetRole] = useState("");
  const [targetOnet, setTargetOnet] = useState("");
  const [targetEsco, setTargetEsco] = useState("");

  const loadDashboard = async () => {
    setLoading(true);
    try {
      const res = await apiFetch("/system/dashboard");
      setData(res);
      setHeadline(res.student.headline || "");
      setCareerGoals(res.student.career_goals || "");
      setTargetRole(res.student.target_role_title || "");
      setTargetOnet(res.student.target_onet_soc || "");
      setTargetEsco(res.student.target_esco_uri || "");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadDashboard();
  }, []);

  const searchRefRoles = async (q: string) => {
    setRefQuery(q);
    if (q.trim().length < 2) {
      setRefResults([]);
      return;
    }
    const res = await apiFetch(`/jobs/reference/search?q=${encodeURIComponent(q)}&limit=6`);
    setRefResults(res.results || []);
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    setSaveMsg("");
    try {
      await apiFetch("/auth/profile", {
        method: "PUT",
        body: JSON.stringify({
          headline,
          career_goals: careerGoals,
          target_role_title: targetRole,
          target_onet_soc: targetOnet || null,
          target_esco_uri: targetEsco || null,
        }),
      });
      await refreshMe();
      await loadDashboard();
      setSaveMsg("Profile and target occupational role saved.");
    } finally {
      setSavingProfile(false);
    }
  };

  const handleExportPdf = async () => {
    setExporting(true);
    try {
      const blob = await apiDownloadBlob("/system/report/pdf");
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "CareerBridge_Readiness_Report.pdf";
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setExporting(false);
    }
  };

  if (loading) {
    return <PageSkeleton />;
  }

  const firstName = data?.student?.full_name?.split(" ")[0] || "Student";
  const counts = data?.claim_counts || { total: 0, supported: 0, weakly_supported: 0, unsupported: 0 };
  const steps = data?.onboarding_steps || [];
  const completedSteps = steps.filter((s: any) => s.done).length;
  const progressPct = steps.length > 0 ? Math.round((completedSteps / steps.length) * 100) : 0;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Student Readiness"
        title={`Welcome back, ${firstName}`}
        description="Track verified evidence, job-specific skill gaps, and interview coaching progress."
        actions={
          <Button variant="secondary" loading={exporting} onClick={handleExportPdf}>
            <Download className="h-4 w-4" aria-hidden="true" />
            Download Evidence Report (PDF)
          </Button>
        }
      />

      {/* KPI Summary Strip (Strictly Real User Metrics) */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile
          label="Evidence Completion"
          value={`${data?.evidence_completion_pct ?? 0}%`}
          subtext={`${counts.supported} supported · ${counts.weakly_supported} weak · ${counts.unsupported} unverified`}
          icon={FileCheck2}
          tone="emerald"
        />
        <StatTile
          label="Submitted Artifacts"
          value={data?.evidence_counts?.total ?? 0}
          subtext={`${data?.evidence_counts?.github_repos ?? 0} GitHub · ${data?.evidence_counts?.project_docs ?? 0} docs · ${data?.evidence_counts?.screenshots ?? 0} visuals`}
          icon={FolderGit2}
          tone="indigo"
        />
        <StatTile
          label="Target Job Coverage"
          value={data?.active_job ? `${data.active_job.coverage_pct}%` : "—"}
          subtext={data?.active_job ? data.active_job.job_title : "No target job analyzed yet"}
          icon={Target}
          tone="amber"
        />
        <StatTile
          label="Latest Interview Coaching"
          value={data?.interview_summary?.latest_score != null ? `${data.interview_summary.latest_score}%` : "—"}
          subtext={`${data?.interview_summary?.attempts_count ?? 0} practice attempt(s) recorded`}
          icon={Mic}
          tone="indigo"
        />
      </div>

      {/* 8-Step Guided Career Readiness Journey */}
      <Card className="p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
          <div>
            <h2 className="text-sm font-bold text-[#0F172A]">
              Career Readiness Journey ({completedSteps}/{steps.length || 8} completed)
            </h2>
            <p className="text-xs text-[#64748B] mt-0.5">
              Follow these steps to build a verified evidence portfolio for your target role.
            </p>
          </div>
          <div className="flex items-center gap-3 min-w-[160px]">
            <div className="h-2 flex-1 rounded-full bg-[#F1F5F9] overflow-hidden">
              <div
                className="h-full rounded-full bg-gradient-to-r from-[#4338CA] to-[#6366F1] transition-all duration-500"
                style={{ width: `${progressPct}%` }}
              />
            </div>
            <span className="text-xs font-bold text-[#4338CA] tabular-nums">{progressPct}%</span>
          </div>
        </div>

        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          {steps.map((st: any) => (
            <Link
              key={st.step}
              to={st.route}
              className={`group flex items-start gap-2.5 rounded-xl border p-3.5 text-xs transition-all duration-150 ${
                st.done
                  ? "border-[#A7F3D0] bg-[#ECFDF5]/60 text-[#065F46] hover:bg-[#ECFDF5]"
                  : "border-[#E2E8F0] bg-[#F8FAFC] text-[#0F172A] hover:border-[#4338CA] hover:bg-white hover:shadow-xs"
              }`}
            >
              {st.done ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-[#047857] mt-0.5" aria-hidden="true" />
              ) : (
                <Circle
                  className="h-4 w-4 shrink-0 text-[#94A3B8] group-hover:text-[#4338CA] mt-0.5 transition-colors"
                  aria-hidden="true"
                />
              )}
              <div>
                <div className="font-mono-ref text-[10px] font-semibold opacity-70">Step {st.step}</div>
                <div className="font-semibold leading-snug mt-0.5">{st.title}</div>
              </div>
            </Link>
          ))}
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Profile & Target Role Setup */}
        <Card className="lg:col-span-6 p-5 sm:p-6">
          <h2 className="text-sm font-bold text-[#0F172A] mb-1">Profile & Target Role</h2>
          <p className="text-xs text-[#64748B] mb-4">
            Ground your career goals in official O*NET 31.0 or ESCO occupational standards.
          </p>
          <form onSubmit={handleSaveProfile} className="space-y-4">
            <div>
              <label htmlFor="targetRole" className="block text-xs font-semibold text-[#0F172A] mb-1.5">
                Target Job Role Title
              </label>
              <input
                id="targetRole"
                type="text"
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                placeholder="e.g., Backend Software Developer"
                className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3.5 py-2 text-sm text-[#0F172A] placeholder:text-[#94A3B8] focus:border-[#4338CA] focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="refSearch" className="block text-xs font-semibold text-[#0F172A] mb-1.5">
                Link Official O*NET 31.0 / ESCO Standard Occupation{" "}
                <span className="font-normal text-[#64748B]">(Optional)</span>
              </label>
              <input
                id="refSearch"
                type="text"
                value={refQuery}
                onChange={(e) => void searchRefRoles(e.target.value)}
                placeholder="Search official O*NET / ESCO occupations (e.g., Software Developer)…"
                className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3.5 py-2 text-xs text-[#0F172A] placeholder:text-[#94A3B8] focus:border-[#4338CA] focus:outline-none"
              />
              {refResults.length > 0 && (
                <div className="mt-1.5 max-h-44 overflow-y-auto rounded-xl border border-[#E2E8F0] bg-white shadow-md divide-y divide-[#F1F5F9]">
                  {refResults.map((r) => (
                    <button
                      key={r.code}
                      type="button"
                      onClick={() => {
                        setTargetRole(r.title);
                        if (r.source === "ONET_31_0") setTargetOnet(r.code);
                        else setTargetEsco(r.code);
                        setRefResults([]);
                        setRefQuery("");
                      }}
                      className="w-full text-left px-3.5 py-2.5 text-xs hover:bg-[#F8FAFC] transition-colors cursor-pointer flex items-center justify-between gap-2"
                    >
                      <span className="font-semibold text-[#0F172A]">{r.title}</span>
                      <span className="font-mono-ref text-[10px] font-semibold text-[#4338CA] bg-[#EEF2FF] px-2 py-0.5 rounded-full">
                        {r.source} · {r.code}
                      </span>
                    </button>
                  ))}
                </div>
              )}
              {(targetOnet || targetEsco) && (
                <div className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-[#ECFDF5] border border-[#A7F3D0] px-2.5 py-0.5 font-mono-ref text-[11px] font-medium text-[#047857]">
                  <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                  Linked Taxonomy: {targetOnet || targetEsco}
                </div>
              )}
            </div>

            <div>
              <label htmlFor="headline" className="block text-xs font-semibold text-[#0F172A] mb-1.5">
                Academic / Technical Headline
              </label>
              <input
                id="headline"
                type="text"
                value={headline}
                onChange={(e) => setHeadline(e.target.value)}
                placeholder="e.g., Final-year CS Undergraduate focused on distributed systems"
                className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3.5 py-2 text-sm text-[#0F172A] placeholder:text-[#94A3B8] focus:border-[#4338CA] focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="careerGoals" className="block text-xs font-semibold text-[#0F172A] mb-1.5">
                Career Goals
              </label>
              <textarea
                id="careerGoals"
                rows={3}
                value={careerGoals}
                onChange={(e) => setCareerGoals(e.target.value)}
                placeholder="Describe target industries, technical focus, or internship/full-time goals…"
                className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3.5 py-2 text-sm text-[#0F172A] placeholder:text-[#94A3B8] focus:border-[#4338CA] focus:outline-none"
              />
            </div>

            {saveMsg && (
              <div className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] px-3 py-2 text-xs font-medium text-[#047857]">
                {saveMsg}
              </div>
            )}
            <Button type="submit" size="sm" loading={savingProfile}>
              <Save className="h-3.5 w-3.5" aria-hidden="true" />
              Save Profile
            </Button>
          </form>
        </Card>

        {/* Personalized Next Steps & Recent Activity */}
        <div className="lg:col-span-6 space-y-6">
          <Card className="p-5 sm:p-6">
            <h2 className="text-sm font-bold text-[#0F172A] mb-3">Personalized Next Steps</h2>
            {data?.next_steps?.length ? (
              <ul className="space-y-2.5 text-xs text-[#475569]">
                {data.next_steps.map((step: string, i: number) => (
                  <li
                    key={i}
                    className="flex items-start gap-2.5 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 leading-relaxed"
                  >
                    <Sparkles className="h-4 w-4 text-[#4338CA] shrink-0 mt-0.5" aria-hidden="true" />
                    <span>{step}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <PolicyCallout title="Portfolio Ready for Review">
                You have completed core evidence, job gap analysis, and interview practice. Continue iterating or
                request mentor review.
              </PolicyCallout>
            )}

            <div className="mt-4 flex flex-wrap gap-2">
              <Link to="/evidence">
                <Button variant="secondary" size="sm">
                  <FileSearch className="h-3.5 w-3.5" aria-hidden="true" /> Add Evidence{" "}
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </Link>
              <Link to="/jobs">
                <Button variant="secondary" size="sm">
                  <Briefcase className="h-3.5 w-3.5" aria-hidden="true" /> Analyze Job{" "}
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </Link>
              <Link to="/interview">
                <Button variant="secondary" size="sm">
                  <Mic className="h-3.5 w-3.5" aria-hidden="true" /> Practice Interview{" "}
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </Link>
            </div>
          </Card>

          <Card className="p-5 sm:p-6">
            <h2 className="text-sm font-bold text-[#0F172A] mb-3">Recent Interview Coaching Attempts</h2>
            {data?.interview_summary?.recent_attempts?.length ? (
              <div className="space-y-2.5">
                {data.interview_summary.recent_attempts.map((a: any) => (
                  <div
                    key={a.id}
                    className="flex items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-white p-3.5 text-xs hover:border-[#CBD5E1] transition-colors"
                  >
                    <div className="min-w-0">
                      <div className="font-semibold text-[#0F172A] truncate">{a.question_text}</div>
                      <div className="text-[#64748B] mt-0.5">Attempt #{a.attempt_number}</div>
                    </div>
                    <span className="shrink-0 rounded-full bg-[#EEF2FF] border border-[#C7D2FE] px-2.5 py-1 font-bold text-[#4338CA] tabular-nums">
                      {a.composite_coaching_score}%
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState
                icon={Mic}
                title="No interview attempts yet"
                description="Generate job-grounded questions and submit a text or voice answer in the AI Interview Studio."
                action={
                  <Link to="/interview">
                    <Button size="sm">Open Interview Studio</Button>
                  </Link>
                }
              />
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
