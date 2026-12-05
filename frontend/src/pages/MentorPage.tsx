import React, { useEffect, useState } from "react";
import { CheckCircle2, Sparkles, Users, Volume2 } from "lucide-react";
import { apiDownloadBlob, apiFetch, ApiError } from "../lib/api";
import { EvidenceGraphCanvas } from "../components/EvidenceGraphCanvas";
import { Button, Card, EmptyState, PageHeader, PolicyCallout, VerificationBadge } from "../components/ui";

export function MentorPage() {
  const [students, setStudents] = useState<any[]>([]);
  const [selectedStudentId, setSelectedStudentId] = useState<number | null>(null);
  const [dossier, setDossier] = useState<any | null>(null);
  const [selectedAttemptId, setSelectedAttemptId] = useState<string>("");
  const [approvalStatus, setApprovalStatus] = useState("coaching_in_progress");
  const [challengeAi, setChallengeAi] = useState(false);
  const [overrideStruct, setOverrideStruct] = useState("");
  const [overrideSpec, setOverrideSpec] = useState("");
  const [mentorComment, setMentorComment] = useState("");
  const [generateAudio, setGenerateAudio] = useState(true);
  const [generatedQuestions, setGeneratedQuestions] = useState<any[]>([]);
  const [planTitle, setPlanTitle] = useState("");
  const [planSteps, setPlanSteps] = useState("");
  const [audioUrls, setAudioUrls] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const loadStudents = async () => {
    const res = await apiFetch("/auth/students");
    const list = res.students || [];
    setStudents(list);
    if (list.length > 0 && !selectedStudentId) {
      setSelectedStudentId(list[0].id);
    }
  };

  const loadDossier = async (sid: number) => {
    const res = await apiFetch(`/mentor/students/${sid}/dossier`);
    setDossier(res);
    if (res.attempts?.length > 0 && !selectedAttemptId) {
      setSelectedAttemptId(String(res.attempts[0].id));
    }
  };

  useEffect(() => {
    void loadStudents();
  }, []);

  useEffect(() => {
    if (selectedStudentId) {
      void loadDossier(selectedStudentId);
    }
  }, [selectedStudentId]);

  const handleSubmitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedStudentId) return;
    setError("");
    setBusy(generateAudio ? "Saving mentor review & synthesizing Nexus TTS spoken feedback…" : "Saving mentor review…");
    try {
      const overrides: Record<string, number> = {};
      if (overrideStruct) overrides.structure = Number(overrideStruct);
      if (overrideSpec) overrides.specificity = Number(overrideSpec);

      await apiFetch("/mentor/reviews", {
        method: "POST",
        body: JSON.stringify({
          student_id: selectedStudentId,
          attempt_id: selectedAttemptId ? Number(selectedAttemptId) : null,
          approval_status: approvalStatus,
          challenge_ai_feedback: challengeAi,
          override_scores: Object.keys(overrides).length ? overrides : null,
          mentor_comment: mentorComment,
          generate_spoken_feedback: generateAudio,
        }),
      });
      setMentorComment("");
      setChallengeAi(false);
      setOverrideStruct("");
      setOverrideSpec("");
      await loadDossier(selectedStudentId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save mentor review.");
    } finally {
      setBusy("");
    }
  };

  const handlePlaySpoken = async (reviewId: number) => {
    if (audioUrls[reviewId]) return;
    const blob = await apiDownloadBlob(`/mentor/reviews/${reviewId}/audio`);
    const url = URL.createObjectURL(blob);
    setAudioUrls((prev) => ({ ...prev, [reviewId]: url }));
  };

  const handleGenerateFiveQuestions = async () => {
    if (!selectedStudentId) return;
    setBusy("Generating 5 role-specific mentor practice questions via Nexus AI…");
    try {
      const res = await apiFetch("/mentor/practice-questions", {
        method: "POST",
        body: JSON.stringify({ student_id: selectedStudentId }),
      });
      setGeneratedQuestions(res.questions || []);
    } finally {
      setBusy("");
    }
  };

  const handleCreatePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedStudentId || !planTitle.trim()) return;
    setBusy("Creating student improvement plan…");
    try {
      await apiFetch("/mentor/improvement-plans", {
        method: "POST",
        body: JSON.stringify({
          student_id: selectedStudentId,
          title: planTitle.trim(),
          focus_gaps: dossier?.jobs?.[0]?.missing_or_weak || [],
          action_items: planSteps
            .split("\n")
            .map((s) => s.trim())
            .filter(Boolean)
            .map((task) => ({ task, status: "pending" })),
        }),
      });
      setPlanTitle("");
      setPlanSteps("");
      await loadDossier(selectedStudentId);
    } finally {
      setBusy("");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Mentor Workspace"
        title="Student Readiness & Evidence Review"
        description="Inspect student evidence dossiers, review AI rubric evaluations, and provide human-in-the-loop coaching."
      />
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-editorial text-3xl text-[#14181F]">Mentor Review & Coaching Workspace</h1>
          <p className="mt-1 text-sm text-[#5A6270]">
            Inspect student evidence citations, override AI feedback, assign 5 targeted questions, and deliver spoken feedback.
          </p>
        </div>
        {students.length > 0 && (
          <div className="min-w-[260px]">
            <label htmlFor="stuSelect" className="block text-xs font-medium text-[#5A6270] mb-1">
              Select Consented Student
            </label>
            <select
              id="stuSelect"
              value={selectedStudentId || ""}
              onChange={(e) => setSelectedStudentId(Number(e.target.value))}
              className="w-full rounded-lg border border-[#D4D2C9] bg-white px-3 py-2 text-sm"
            >
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.full_name} ({s.claims_count} claims · {s.attempts_count} attempts)
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#991B1B]">
          {error}
        </div>
      )}
      {busy && (
        <div className="rounded-lg border border-[#BFDBFE] bg-[#EFF6FF] p-3 text-xs font-medium text-[#1E40AF]">
          {busy}
        </div>
      )}

      {students.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No consented students registered yet"
          description="When a student creates an account and consents to review, their evidence dossier will appear here."
        />
      ) : dossier ? (
        <>
          <PolicyCallout title="Auditable Human Oversight">
            Every mentor dossier inspection, AI challenge, score override, and spoken feedback generation is recorded in the immutable audit log.
          </PolicyCallout>

          {/* Claims & Evidence Summary */}
          <Card className="p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[#14181F]">
                Candidate Claims & Source Evidence — {dossier.student.full_name}
              </h2>
              <Button variant="secondary" size="sm" onClick={handleGenerateFiveQuestions} disabled={!!busy}>
                <Sparkles className="h-3.5 w-3.5" /> Generate 5 Role-Specific Questions
              </Button>
            </div>
            <div className="grid gap-2.5 sm:grid-cols-2">
              {dossier.claims.slice(0, 8).map((c: any) => (
                <div key={c.id} className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-3 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono-ref text-[11px] text-[#1D4ED8]">{c.source_reference}</span>
                    <VerificationBadge status={c.verification_status} />
                  </div>
                  <div className="font-medium text-[#14181F]">{c.claim_text}</div>
                  <div className="text-[#5A6270]">{c.verification_rationale}</div>
                </div>
              ))}
            </div>
          </Card>

          {generatedQuestions.length > 0 && (
            <Card className="p-5 border-[#BFDBFE] bg-[#EFF6FF]/40 space-y-2">
              <h3 className="text-sm font-semibold text-[#1E3A8A]">
                5 Assigned Role-Specific Practice Questions
              </h3>
              <ol className="list-decimal pl-5 space-y-1.5 text-xs text-[#14181F]">
                {generatedQuestions.map((q) => (
                  <li key={q.id}>{q.question_text}</li>
                ))}
              </ol>
            </Card>
          )}

          {/* Evidence Graph */}
          {dossier.evidence_graph && (
            <EvidenceGraphCanvas
              nodes={dossier.evidence_graph.nodes || []}
              edges={dossier.evidence_graph.edges || []}
            />
          )}

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Mentor Feedback & AI Challenge Form */}
            <Card className="lg:col-span-6 p-5">
              <h2 className="text-sm font-semibold text-[#14181F] mb-3">
                Review Transcript, Challenge AI & Add Spoken Feedback
              </h2>
              <form onSubmit={handleSubmitReview} className="space-y-3">
                <div>
                  <label className="block text-xs font-medium text-[#475569] mb-1">
                    Interview Attempt to Review (Optional)
                  </label>
                  <select
                    value={selectedAttemptId}
                    onChange={(e) => setSelectedAttemptId(e.target.value)}
                    className="w-full rounded-lg border border-[#D4D2C9] bg-white px-3 py-2 text-xs"
                  >
                    <option value="">General Portfolio Review</option>
                    {(dossier.attempts || []).map((a: any) => (
                      <option key={a.id} value={a.id}>
                        Attempt #{a.attempt_number} ({a.composite_coaching_score}%) — {a.question_text.slice(0, 50)}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="block text-xs font-medium text-[#475569] mb-1">Approval Status</label>
                    <select
                      value={approvalStatus}
                      onChange={(e) => setApprovalStatus(e.target.value)}
                      className="w-full rounded-lg border border-[#D4D2C9] bg-white px-3 py-2 text-xs"
                    >
                      <option value="coaching_in_progress">Coaching in Progress</option>
                      <option value="needs_revision">Needs Evidence Revision</option>
                      <option value="readiness_verified">Readiness Verified</option>
                      <option value="ai_feedback_challenged">AI Feedback Challenged</option>
                    </select>
                  </div>
                  <label className="flex items-center gap-2 pt-5 text-xs font-medium text-[#14181F] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={challengeAi}
                      onChange={(e) => setChallengeAi(e.target.checked)}
                      className="h-4 w-4 accent-[#1D4ED8]"
                    />
                    Challenge / Correct AI Score
                  </label>
                </div>

                {challengeAi && (
                  <div className="grid gap-3 sm:grid-cols-2 rounded-lg border border-[#FDE68A] bg-[#FFFBEB] p-3">
                    <div>
                      <label className="block text-[11px] font-medium text-[#78350F] mb-1">
                        Override Structure (1–5)
                      </label>
                      <input
                        type="number"
                        step="0.5"
                        min="1"
                        max="5"
                        value={overrideStruct}
                        onChange={(e) => setOverrideStruct(e.target.value)}
                        className="w-full rounded border border-[#D4D2C9] bg-white px-2 py-1 text-xs"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-medium text-[#78350F] mb-1">
                        Override Specificity (1–5)
                      </label>
                      <input
                        type="number"
                        step="0.5"
                        min="1"
                        max="5"
                        value={overrideSpec}
                        onChange={(e) => setOverrideSpec(e.target.value)}
                        className="w-full rounded border border-[#D4D2C9] bg-white px-2 py-1 text-xs"
                      />
                    </div>
                  </div>
                )}

                <div>
                  <label className="block text-xs font-medium text-[#475569] mb-1">Mentor Feedback Comment</label>
                  <textarea
                    required
                    rows={4}
                    value={mentorComment}
                    onChange={(e) => setMentorComment(e.target.value)}
                    placeholder="Provide concrete guidance referencing the student's code, snippets, or interview transcript…"
                    className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
                  />
                </div>

                <label className="flex items-center gap-2 text-xs text-[#475569] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={generateAudio}
                    onChange={(e) => setGenerateAudio(e.target.checked)}
                    className="h-4 w-4 accent-[#1D4ED8]"
                  />
                  Also generate spoken audio feedback via Nexus TTS (polly-standard)
                </label>

                <Button type="submit" disabled={!!busy}>
                  <CheckCircle2 className="h-4 w-4" /> Record Mentor Review
                </Button>
              </form>
            </Card>

            {/* Review History & Improvement Plan */}
            <div className="lg:col-span-6 space-y-6">
              <Card className="p-5 space-y-3">
                <h2 className="text-sm font-semibold text-[#14181F]">
                  Auditable Review History ({dossier.reviews?.length || 0})
                </h2>
                {(dossier.reviews || []).length === 0 ? (
                  <p className="text-xs text-[#5A6270]">No mentor reviews recorded for this student yet.</p>
                ) : (
                  dossier.reviews.map((r: any) => (
                    <div key={r.id} className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-3 text-xs space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="rounded bg-[#EFF6FF] px-2 py-0.5 font-mono-ref text-[11px] font-semibold text-[#1D4ED8]">
                          {r.approval_status}
                        </span>
                        <span className="text-[#5A6270]">{new Date(r.created_at).toLocaleString()}</span>
                      </div>
                      <p className="text-[#14181F]">{r.mentor_comment}</p>
                      {r.has_spoken_feedback && (
                        <div>
                          {audioUrls[r.id] ? (
                            <audio controls src={audioUrls[r.id]} className="w-full h-9" />
                          ) : (
                            <Button
                              type="button"
                              variant="secondary"
                              size="sm"
                              onClick={() => void handlePlaySpoken(r.id)}
                            >
                              <Volume2 className="h-3.5 w-3.5" /> Play Spoken Mentor Feedback ({r.tts_model_used})
                            </Button>
                          )}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </Card>

              <Card className="p-5 space-y-3">
                <h2 className="text-sm font-semibold text-[#14181F]">Create Mentor Improvement Plan</h2>
                <form onSubmit={handleCreatePlan} className="space-y-2.5">
                  <input
                    type="text"
                    value={planTitle}
                    onChange={(e) => setPlanTitle(e.target.value)}
                    placeholder="Mentor Plan Title"
                    className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
                  />
                  <textarea
                    rows={3}
                    value={planSteps}
                    onChange={(e) => setPlanSteps(e.target.value)}
                    placeholder="One milestone per line…"
                    className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-xs"
                  />
                  <Button type="submit" variant="secondary" size="sm" disabled={!!busy}>
                    Assign Plan to Student
                  </Button>
                </form>
              </Card>
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
}
