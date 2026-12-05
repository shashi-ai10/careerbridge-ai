import React, { useEffect, useState } from "react";
import { BookOpen, Briefcase, ExternalLink, Search, Trash2 } from "lucide-react";
import { apiFetch, ApiError } from "../lib/api";
import { Button, Card, EmptyState, PageHeader, PolicyCallout, VerificationBadge } from "../components/ui";

export function JobsPage() {
  const [jobs, setJobs] = useState<any[]>([]);
  const [selectedJob, setSelectedJob] = useState<any | null>(null);
  const [jobTitle, setJobTitle] = useState("");
  const [employerName, setEmployerName] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [descriptionText, setDescriptionText] = useState("");
  const [analyzing, setAnalyzing] = useState(false);
  const [studyPlanMsg, setStudyPlanMsg] = useState("");
  const [error, setError] = useState("");

  // Official O*NET & ESCO Reference Explorer
  const [refQuery, setRefQuery] = useState("Software Developer");
  const [refResults, setRefResults] = useState<any[]>([]);
  const [refDetail, setRefDetail] = useState<any | null>(null);

  const loadJobs = async () => {
    const res = await apiFetch("/jobs");
    const list = res.jobs || [];
    setJobs(list);
    if (list.length > 0 && !selectedJob) {
      setSelectedJob(list[0]);
    }
  };

  const searchReference = async (q: string) => {
    const res = await apiFetch(`/jobs/reference/search?q=${encodeURIComponent(q)}&limit=8`);
    setRefResults(res.results || []);
  };

  const loadRefDetail = async (code: string) => {
    const res = await apiFetch(`/jobs/reference/detail?code=${encodeURIComponent(code)}`);
    setRefDetail(res.occupation);
  };

  useEffect(() => {
    void loadJobs();
    void searchReference("Software Developer");
  }, []);

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setAnalyzing(true);
    try {
      const res = await apiFetch("/jobs/analyze", {
        method: "POST",
        body: JSON.stringify({
          job_title: jobTitle.trim() || null,
          employer_name: employerName.trim() || null,
          source_url: sourceUrl.trim() || null,
          description_text: descriptionText.trim() || null,
        }),
      });
      setSelectedJob(res.job);
      setJobTitle("");
      setEmployerName("");
      setSourceUrl("");
      setDescriptionText("");
      await loadJobs();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Job analysis failed.");
    } finally {
      setAnalyzing(false);
    }
  };

  const handleCreateStudyPlan = async (jobId: number) => {
    setError("");
    setStudyPlanMsg("");
    try {
      const res = await apiFetch<{ plan: { title: string } }>(`/jobs/${jobId}/create-study-plan`, {
        method: "POST",
      });
      setStudyPlanMsg(`Created "${res.plan.title}" in Performance Centre.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create study plan.");
    }
  };

  const handleDeleteJob = async (id: number) => {
    await apiFetch(`/jobs/${id}`, { method: "DELETE" });
    if (selectedJob?.id === id) setSelectedJob(null);
    await loadJobs();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Job Intelligence"
        title="Job Intelligence & Skill Gap Analysis"
        description="Analyze a real employer job description or career URL against your evidence-verified skills and official O*NET / ESCO standards."
      />

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Submit Real Job Description */}
        <Card className="lg:col-span-5 p-5">
          <h2 className="text-sm font-semibold text-[#14181F] mb-3">Analyze Real Job Posting</h2>
          <form onSubmit={handleAnalyze} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="jdTitle" className="block text-xs font-medium text-[#475569] mb-1">
                  Job Title (Optional hint)
                </label>
                <input
                  id="jdTitle"
                  type="text"
                  value={jobTitle}
                  onChange={(e) => setJobTitle(e.target.value)}
                  placeholder="e.g., Backend Engineer"
                  className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="jdEmp" className="block text-xs font-medium text-[#475569] mb-1">
                  Employer Name
                </label>
                <input
                  id="jdEmp"
                  type="text"
                  value={employerName}
                  onChange={(e) => setEmployerName(e.target.value)}
                  placeholder="e.g., Employer Name"
                  className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div>
              <label htmlFor="jdUrl" className="block text-xs font-medium text-[#475569] mb-1">
                Original Employer Career URL (Optional)
              </label>
              <input
                id="jdUrl"
                type="url"
                value={sourceUrl}
                onChange={(e) => setSourceUrl(e.target.value)}
                placeholder="https://careers.company.com/jobs/..."
                className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="jdText" className="block text-xs font-medium text-[#475569] mb-1">
                Real Job Description Text (Paste if portal blocks scraping)
              </label>
              <textarea
                id="jdText"
                rows={6}
                value={descriptionText}
                onChange={(e) => setDescriptionText(e.target.value)}
                placeholder="Paste actual responsibilities, required skills, and preferred qualifications…"
                className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
              />
            </div>

            {error && (
              <div role="alert" className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#991B1B]">
                {error}
              </div>
            )}

            <Button type="submit" loading={analyzing} className="w-full">
              Extract Requirements & Map Skill Gaps
            </Button>
          </form>

          {jobs.length > 0 && (
            <div className="mt-6 border-t border-[#E4E3DD] pt-4 space-y-2">
              <div className="text-xs font-semibold uppercase tracking-wider text-[#5A6270]">
                Saved Job Analyses ({jobs.length})
              </div>
              {jobs.map((j) => (
                <div
                  key={j.id}
                  onClick={() => setSelectedJob(j)}
                  className={`flex items-center justify-between rounded-lg border p-3 text-xs cursor-pointer transition-colors ${
                    selectedJob?.id === j.id
                      ? "border-[#1D4ED8] bg-[#EFF6FF]"
                      : "border-[#E4E3DD] bg-[#FAF9F6] hover:bg-white"
                  }`}
                >
                  <div className="min-w-0">
                    <div className="font-semibold text-[#14181F] truncate">{j.job_title}</div>
                    <div className="text-[#5A6270] truncate">
                      {j.employer_name} · Coverage {j.gap_analysis?.required_evidence_coverage_pct ?? 0}%
                    </div>
                  </div>
                  <button
                    type="button"
                    aria-label={`Delete ${j.job_title}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      void handleDeleteJob(j.id);
                    }}
                    className="rounded p-1 text-[#5A6270] hover:text-[#991B1B]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Gap Analysis Detail */}
        <div className="lg:col-span-7 space-y-6">
          {selectedJob ? (
            <Card className="p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#E4E3DD] pb-4">
                <div>
                  <h2 className="text-lg font-bold text-[#14181F]">{selectedJob.job_title}</h2>
                  <div className="text-xs text-[#5A6270]">
                    {selectedJob.employer_name} · Retrieved{" "}
                    {new Date(selectedJob.retrieved_at).toLocaleString()}
                  </div>
                  {selectedJob.source_url && (
                    <a
                      href={selectedJob.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1 inline-flex items-center gap-1 font-mono-ref text-[11px] text-[#1D4ED8] underline"
                    >
                      Source Posting <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
                <div className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] px-4 py-2 text-right">
                  <div className="text-[11px] text-[#5A6270]">Verified Evidence Coverage</div>
                  <div className="text-xl font-bold text-[#1D4ED8]">
                    {selectedJob.gap_analysis?.required_evidence_coverage_pct ?? 0}%
                  </div>
                </div>
              </div>

              {(selectedJob.matched_onet_soc || selectedJob.matched_esco_uri) && (
                <div className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-3 text-xs">
                  <span className="font-semibold text-[#14181F]">Official Occupational Reference Alignment: </span>
                  {selectedJob.matched_onet_soc && (
                    <span className="font-mono-ref text-[#1D4ED8]">
                      O*NET {selectedJob.matched_onet_soc} ({selectedJob.matched_onet_title})
                    </span>
                  )}
                  {selectedJob.matched_esco_title && (
                    <span className="ml-2 font-mono-ref text-[#047857]">
                      · ESCO: {selectedJob.matched_esco_title}
                    </span>
                  )}
                </div>
              )}

              {/* Skill Mapping Breakdown */}
              <div className="space-y-2.5">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#5A6270]">
                  Evidence-Backed Skill Gap Matrix
                </h3>
                <div className="flex flex-wrap items-center gap-2">
                  <Button size="sm" variant="secondary" onClick={() => void handleCreateStudyPlan(selectedJob.id)}>
                    Create Skill-Gap Study Plan
                  </Button>
                  {studyPlanMsg && <span className="text-xs font-medium text-[#047857]">{studyPlanMsg}</span>}
                </div>
                {[
                  ...(selectedJob.gap_analysis?.evidence_verified_skills || []),
                  ...(selectedJob.gap_analysis?.weakly_supported_skills || []),
                  ...(selectedJob.gap_analysis?.claimed_unverified_skills || []),
                  ...(selectedJob.gap_analysis?.missing_skills || []),
                ].map((item: any, idx: number) => (
                  <div
                    key={idx}
                    className="flex flex-wrap items-start justify-between gap-2 rounded-lg border border-[#E4E3DD] p-3 text-xs"
                  >
                    <div className="space-y-0.5 max-w-lg">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-[#14181F]">{item.skill}</span>
                        <span className="rounded bg-[#F3F1EC] px-1.5 py-0.5 text-[10px] uppercase text-[#5A6270]">
                          {item.priority}
                        </span>
                      </div>
                      <p className="text-[#5A6270]">{item.explanation}</p>
                    </div>
                    <VerificationBadge status={item.status} />
                  </div>
                ))}
              </div>

              {/* Actionable Gap Recommendations */}
              {selectedJob.gap_analysis?.recommendations && (
                <div className="grid gap-3 sm:grid-cols-3 pt-2">
                  <div className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-3 text-xs">
                    <div className="font-semibold text-[#14181F] mb-1.5">Recommended Projects</div>
                    <ul className="space-y-1.5 text-[#475569] list-disc pl-4">
                      {(selectedJob.gap_analysis.recommendations.projects || []).map((p: string, i: number) => (
                        <li key={i}>{p}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-3 text-xs">
                    <div className="font-semibold text-[#14181F] mb-1.5">Learning Activities</div>
                    <ul className="space-y-1.5 text-[#475569] list-disc pl-4">
                      {(selectedJob.gap_analysis.recommendations.learning_activities || []).map(
                        (p: string, i: number) => (
                          <li key={i}>{p}</li>
                        )
                      )}
                    </ul>
                  </div>
                  <div className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-3 text-xs">
                    <div className="font-semibold text-[#14181F] mb-1.5">Interview Prep</div>
                    <ul className="space-y-1.5 text-[#475569] list-disc pl-4">
                      {(selectedJob.gap_analysis.recommendations.interview_prep || []).map((p: string, i: number) => (
                        <li key={i}>{p}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}
            </Card>
          ) : (
            <EmptyState
              icon={Briefcase}
              title="No job descriptions analyzed yet"
              description="Paste a real job posting or provide an employer career URL on the left to map required skills against your verified evidence."
            />
          )}

          {/* Official O*NET 31.0 & ESCO Reference Explorer */}
          <Card className="p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-[#14181F] flex items-center gap-2">
                  <BookOpen className="h-4 w-4 text-[#1D4ED8]" aria-hidden="true" />
                  Official O*NET 31.0 & ESCO Occupational Reference Explorer
                </h2>
                <p className="text-xs text-[#5A6270]">
                  Browse official occupational standards and technology skills. Reference taxonomies only — never live job ads.
                </p>
              </div>
            </div>

            <PolicyCallout title="Reference Data Separation">
              O*NET 31.0 (CC BY 4.0) and European Commission ESCO data below are official occupational standards, strictly separated from real candidate evidence and employer postings.
            </PolicyCallout>

            <div className="flex gap-2">
              <input
                type="text"
                value={refQuery}
                onChange={(e) => setRefQuery(e.target.value)}
                placeholder="Search O*NET / ESCO occupations…"
                className="flex-1 rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
              />
              <Button variant="secondary" size="sm" onClick={() => void searchReference(refQuery)}>
                <Search className="h-3.5 w-3.5" /> Search
              </Button>
            </div>

            <div className="grid gap-2 sm:grid-cols-2">
              {refResults.map((r) => (
                <button
                  key={r.code}
                  type="button"
                  onClick={() => void loadRefDetail(r.code)}
                  className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-3 text-left text-xs hover:border-[#1D4ED8] cursor-pointer"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[#14181F]">{r.title}</span>
                    <span className="font-mono-ref text-[10px] text-[#1D4ED8]">{r.source}</span>
                  </div>
                  <div className="mt-1 truncate text-[#5A6270]">{(r.top_skills || []).slice(0, 4).join(", ")}</div>
                </button>
              ))}
            </div>

            {refDetail && (
              <div className="rounded-lg border border-[#BFDBFE] bg-[#EFF6FF]/50 p-4 text-xs space-y-2">
                <div className="font-semibold text-[#14181F]">
                  {refDetail.title || refDetail.preferredLabel}{" "}
                  <span className="font-mono-ref text-[11px] text-[#1D4ED8]">
                    ({refDetail.code || refDetail.uri})
                  </span>
                </div>
                <p className="text-[#475569]">{refDetail.description}</p>
                {refDetail.software_skills?.length > 0 && (
                  <div>
                    <span className="font-semibold">O*NET Software Tools: </span>
                    {refDetail.software_skills.slice(0, 12).map((s: any) => s.name).join(", ")}
                  </div>
                )}
                {refDetail.essential_skills?.length > 0 && (
                  <div>
                    <span className="font-semibold">Essential Skills: </span>
                    {refDetail.essential_skills
                      .slice(0, 10)
                      .map((s: any) => (typeof s === "string" ? s : s.name))
                      .join(", ")}
                  </div>
                )}
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
