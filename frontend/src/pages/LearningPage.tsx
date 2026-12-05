import React, { useEffect, useState } from "react";
import { BookOpen, CheckCircle2, Clock, HelpCircle, Sparkles, XCircle } from "lucide-react";
import { apiFetch, ApiError } from "../lib/api";
import { Button, Card, EmptyState, PageHeader, PageSkeleton } from "../components/ui";

export function LearningPage() {
  const [viewMode, setViewMode] = useState<"learn" | "assessment" | "revision">("learn");
  const [subjects, setSubjects] = useState<any[]>([]);
  const [selectedTopicId, setSelectedTopicId] = useState<number | null>(null);
  const [topicDetail, setTopicDetail] = useState<any | null>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [selectedAnswers, setSelectedAnswers] = useState<Record<number, string>>({});
  const [feedback, setFeedback] = useState<Record<number, any>>({});
  const [submittingId, setSubmittingId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // P1.2 Assessment & Revision states
  const [assessment, setAssessment] = useState<any | null>(null);
  const [assessAnswers, setAssessAnswers] = useState<Record<string, string>>({});
  const [assessResult, setAssessResult] = useState<any | null>(null);
  const [weakTopics, setWeakTopics] = useState<any[]>([]);
  const [aiPrompt, setAiPrompt] = useState("Explain the key concepts and common mistakes.");
  const [aiExplanation, setAiExplanation] = useState("");
  const [aiLoading, setAiLoading] = useState(false);

  const loadSubjects = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiFetch<{ subjects: any[] }>("/learning/subjects");
      const list = res.subjects || [];
      setSubjects(list);
      if (!selectedTopicId && list.length > 0 && list[0].topics?.length > 0) {
        setSelectedTopicId(list[0].topics[0].id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load learning subjects.");
    } finally {
      setLoading(false);
    }
  };

  const loadTopic = async (topicId: number) => {
    try {
      const [res, histRes] = await Promise.all([
        apiFetch(`/learning/topics/${topicId}`),
        apiFetch<{ attempts: any[] }>(`/learning/topics/${topicId}/history`),
      ]);
      setTopicDetail(res);
      setHistory(histRes.attempts || []);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load topic.");
    }
  };

  useEffect(() => {
    void loadSubjects();
  }, []);

  useEffect(() => {
    if (selectedTopicId) {
      void loadTopic(selectedTopicId);
    }
  }, [selectedTopicId]);

  const handleSubmitAnswer = async (questionId: number) => {
    const answer = selectedAnswers[questionId];
    if (!answer) return;
    setSubmittingId(questionId);
    setError("");
    try {
      const res = await apiFetch("/learning/practice/submit", {
        method: "POST",
        body: JSON.stringify({
          question_id: questionId,
          selected_answer: answer,
          time_spent_sec: 15,
        }),
      });
      setFeedback((prev) => ({ ...prev, [questionId]: res }));
      await loadSubjects();
      if (selectedTopicId) await loadTopic(selectedTopicId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Submission failed.");
    } finally {
      setSubmittingId(null);
    }
  };

  useEffect(() => {
    if (viewMode === "revision") {
      apiFetch<{ weak_topics: any[] }>("/learning/weak-topics")
        .then((r) => setWeakTopics(r.weak_topics || []))
        .catch(() => {});
    }
  }, [viewMode]);

  const handleStartAssessment = async (mode: "topic" | "placement") => {
    setError("");
    setAssessResult(null);
    setAssessAnswers({});
    try {
      const res = await apiFetch("/learning/assessments/start", {
        method: "POST",
        body: JSON.stringify({
          mode,
          topic_id: mode === "topic" ? selectedTopicId : null,
          question_count: 5,
          duration_minutes: mode === "topic" ? 10 : 15,
        }),
      });
      setAssessment(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to start assessment.");
    }
  };

  const handleSubmitAssessment = async () => {
    if (!assessment) return;
    setError("");
    try {
      const res = await apiFetch(`/learning/assessments/${assessment.assessment_id}/submit`, {
        method: "POST",
        body: JSON.stringify({ answers: assessAnswers }),
      });
      setAssessResult(res);
      setAssessment(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to submit assessment.");
    }
  };

  const handleAiExplain = async (topicId: number) => {
    setAiLoading(true);
    setError("");
    try {
      const res = await apiFetch<{ explanation: string }>("/learning/ai/explain", {
        method: "POST",
        body: JSON.stringify({ topic_id: topicId, user_question: aiPrompt }),
      });
      setAiExplanation(res.explanation);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Nexus AI explanation failed.");
    } finally {
      setAiLoading(false);
    }
  };

  if (loading) {
    return <PageSkeleton />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Learning & Practice"
        title="Structured Learning & Concept Practice"
        description="Master core technical and aptitude topics, then verify understanding with deterministic MCQ practice."
        actions={
          <div className="flex rounded-xl bg-[#F1F5F9] p-1">
            {(["learn", "assessment", "revision"] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setViewMode(m)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold capitalize cursor-pointer transition-all ${
                  viewMode === m ? "bg-white text-[#0F172A] shadow-xs" : "text-[#64748B] hover:text-[#0F172A]"
                }`}
              >
                {m === "learn" ? "Learn & Practice" : m === "assessment" ? "Timed Assessments" : "Revision Centre"}
              </button>
            ))}
          </div>
        }
      />

      {error && (
        <div role="alert" className="rounded-xl border border-[#FECDD3] bg-[#FFF1F2] px-4 py-3 text-xs text-[#BE123C]">
          {error}
        </div>
      )}

      {viewMode === "assessment" && (
        <Card className="p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-[#0F172A]">Timed Topic & Placement Assessments</h2>
              <p className="text-xs text-[#64748B]">Server-side timer and deterministic grading. Answers are hidden until submission.</p>
            </div>
            <div className="flex gap-2">
              <Button size="sm" variant="secondary" onClick={() => void handleStartAssessment("topic")} disabled={!selectedTopicId}>
                <Clock className="h-3.5 w-3.5" /> Start Topic Assessment (10m)
              </Button>
              <Button size="sm" onClick={() => void handleStartAssessment("placement")}>
                <Clock className="h-3.5 w-3.5" /> Start Placement Mock (15m)
              </Button>
            </div>
          </div>

          {assessment && (
            <div className="space-y-4 border-t border-[#E2E8F0] pt-4">
              <div className="text-xs font-semibold text-[#4338CA]">
                Assessment #{assessment.assessment_id} · Expires at {new Date(assessment.expires_at).toLocaleTimeString()}
              </div>
              {assessment.questions.map((q: any, idx: number) => (
                <div key={q.id} className="rounded-xl border border-[#E2E8F0] p-4 space-y-2">
                  <div className="text-sm font-semibold text-[#0F172A]">{idx + 1}. {q.prompt}</div>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {q.options.map((opt: string) => (
                      <label key={opt} className="flex items-center gap-2 rounded-xl border border-[#E2E8F0] px-3 py-2 text-xs cursor-pointer">
                        <input
                          type="radio"
                          name={`assess-${q.id}`}
                          checked={assessAnswers[String(q.id)] === opt}
                          onChange={() => setAssessAnswers((prev) => ({ ...prev, [String(q.id)]: opt }))}
                          className="accent-[#4338CA]"
                        />
                        <span>{opt}</span>
                      </label>
                    ))}
                  </div>
                </div>
              ))}
              <Button onClick={() => void handleSubmitAssessment()}>Submit Assessment</Button>
            </div>
          )}

          {assessResult && (
            <div className="rounded-xl border border-[#C7D2FE] bg-[#EEF2FF]/60 p-4 space-y-2">
              <div className="text-sm font-bold text-[#0F172A]">
                Score: {assessResult.score_pct}% ({assessResult.correct_count}/{assessResult.total_questions})
              </div>
              <div className="space-y-2 pt-2">
                {assessResult.review.map((r: any) => (
                  <div key={r.question_id} className="rounded-lg bg-white border border-[#E2E8F0] p-3 text-xs">
                    <div className="font-semibold">{r.prompt}</div>
                    <div className={r.is_correct ? "text-[#047857]" : "text-[#BE123C]"}>
                      Your answer: {r.selected_answer || "—"} · Correct: {r.correct_answer}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </Card>
      )}

      {viewMode === "revision" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-6 p-6 space-y-4">
            <h2 className="text-sm font-bold text-[#0F172A]">Weak Topics & Evidence Thresholds</h2>
            {weakTopics.length === 0 ? (
              <p className="text-xs text-[#64748B]">All topics meet the 70% accuracy and 5-question evidence threshold.</p>
            ) : (
              <div className="space-y-2.5">
                {weakTopics.map((wt) => (
                  <div key={wt.topic_id} className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 text-xs flex items-center justify-between gap-2">
                    <div>
                      <div className="font-semibold text-[#0F172A]">{wt.title}</div>
                      <div className="text-[#64748B]">{wt.reason}</div>
                    </div>
                    <Button size="sm" variant="secondary" onClick={() => { setSelectedTopicId(wt.topic_id); setViewMode("learn"); }}>
                      Practice
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </Card>
          <Card className="lg:col-span-6 p-6 space-y-4">
            <div className="flex items-center gap-2 text-sm font-bold text-[#0F172A]">
              <Sparkles className="h-4 w-4 text-[#4338CA]" />
              Nexus AI Study Tutor (nova-micro)
            </div>
            <textarea
              rows={2}
              value={aiPrompt}
              onChange={(e) => setAiPrompt(e.target.value)}
              className="w-full rounded-xl border border-[#CBD5E1] px-3 py-2 text-xs"
            />
            <Button size="sm" loading={aiLoading} disabled={!selectedTopicId} onClick={() => selectedTopicId && void handleAiExplain(selectedTopicId)}>
              Ask Nexus AI for Explanation
            </Button>
            {aiExplanation && (
              <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-xs text-[#334155] whitespace-pre-line">
                {aiExplanation}
              </div>
            )}
          </Card>
        </div>
      )}

      {viewMode === "learn" && (
      <div className="grid gap-6 lg:grid-cols-12 items-start">
        {/* Subject & Topic Explorer */}
        <Card className="lg:col-span-4 p-4 space-y-4">
          <h2 className="text-sm font-bold text-[#0F172A]">Subjects & Topics</h2>
          {subjects.length === 0 ? (
            <EmptyState
              icon={BookOpen}
              title="No subjects available"
              description="Learning subjects will appear here once seeded."
            />
          ) : (
            <div className="space-y-4">
              {subjects.map((subj) => (
                <div key={subj.id} className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs font-bold text-[#475569] px-1">
                    <span>{subj.title}</span>
                    <span className="uppercase text-[10px] text-[#64748B]">{subj.category}</span>
                  </div>
                  <div className="space-y-1">
                    {(subj.topics || []).map((t: any) => {
                      const active = selectedTopicId === t.id;
                      const m = t.mastery || {};
                      return (
                        <button
                          key={t.id}
                          type="button"
                          onClick={() => setSelectedTopicId(t.id)}
                          className={`w-full text-left rounded-xl border px-3 py-2.5 text-xs transition-all cursor-pointer flex items-center justify-between gap-2 ${
                            active
                              ? "border-[#4338CA] bg-[#EEF2FF] text-[#3730A3] font-semibold"
                              : "border-[#E2E8F0] bg-white text-[#0F172A] hover:bg-[#F8FAFC]"
                          }`}
                        >
                          <span className="truncate">{t.title}</span>
                          <span className="shrink-0 font-mono-ref text-[11px] text-[#4338CA]">
                            {m.mastery_pct ?? 0}%
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Lesson & MCQ Practice Workspace */}
        <div className="lg:col-span-8 space-y-6">
          {!topicDetail ? (
            <Card className="p-6">
              <EmptyState
                icon={BookOpen}
                title="Select a topic"
                description="Choose a subject and topic on the left to study the lesson and practice MCQs."
              />
            </Card>
          ) : (
            <>
              <Card className="p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <span className="text-[11px] font-bold uppercase tracking-wider text-[#4338CA]">
                      {topicDetail.topic.difficulty}
                    </span>
                    <h2 className="text-xl font-bold text-[#0F172A] mt-0.5">{topicDetail.topic.title}</h2>
                  </div>
                  <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2 text-xs space-y-0.5">
                    <div>
                      <span className="text-[#64748B]">Latest Accuracy: </span>
                      <strong className="text-[#4338CA]">{topicDetail.mastery.latest_attempt_accuracy_pct ?? topicDetail.mastery.mastery_pct}%</strong>
                      <span className="text-[#64748B] ml-2">
                        (First-Attempt: <strong>{topicDetail.mastery.first_attempt_accuracy_pct ?? 0}%</strong>)
                      </span>
                    </div>
                    <div className="text-[11px] text-[#64748B]">
                      Unique Questions: <strong>{topicDetail.mastery.unique_questions_attempted}</strong> / 5 min · Total Attempts:{" "}
                      <strong>{topicDetail.mastery.attempts_count}</strong>
                    </div>
                  </div>
                </div>

                {topicDetail.topic.learning_objectives?.length > 0 && (
                  <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-1.5">
                    <div className="text-xs font-bold text-[#0F172A]">Learning Objectives</div>
                    <ul className="list-disc pl-5 text-xs text-[#475569] space-y-1">
                      {topicDetail.topic.learning_objectives.map((obj: string, i: number) => (
                        <li key={i}>{obj}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="text-sm text-[#334155] whitespace-pre-line leading-relaxed border-t border-[#E2E8F0] pt-4">
                  {topicDetail.topic.lesson_markdown}
                </div>
              </Card>

              <Card className="p-6 space-y-5">
                <h3 className="text-sm font-bold text-[#0F172A]">
                  Concept Practice ({topicDetail.questions?.length || 0} Approved Questions)
                </h3>
                {(topicDetail.questions || []).map((q: any, idx: number) => {
                  const fb = feedback[q.id];
                  return (
                    <div key={q.id} className="rounded-xl border border-[#E2E8F0] p-4 space-y-3">
                      <div className="flex items-start justify-between gap-2">
                        <div className="text-sm font-semibold text-[#0F172A]">
                          {idx + 1}. {q.prompt}
                        </div>
                        <span className="shrink-0 text-[10px] font-bold uppercase text-[#64748B] bg-[#F1F5F9] px-2 py-0.5 rounded">
                          {q.difficulty}
                        </span>
                      </div>
                      <div className="grid gap-2 sm:grid-cols-2">
                        {(q.options || []).map((opt: string) => (
                          <label
                            key={opt}
                            className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-xs cursor-pointer transition-colors ${
                              selectedAnswers[q.id] === opt
                                ? "border-[#4338CA] bg-[#EEF2FF] text-[#3730A3] font-semibold"
                                : "border-[#E2E8F0] bg-white text-[#475569] hover:bg-[#F8FAFC]"
                            }`}
                          >
                            <input
                              type="radio"
                              name={`q-${q.id}`}
                              value={opt}
                              checked={selectedAnswers[q.id] === opt}
                              onChange={() => setSelectedAnswers((prev) => ({ ...prev, [q.id]: opt }))}
                              className="accent-[#4338CA]"
                            />
                            <span>{opt}</span>
                          </label>
                        ))}
                      </div>
                      <div className="flex items-center gap-3">
                        <Button
                          size="sm"
                          disabled={!selectedAnswers[q.id]}
                          loading={submittingId === q.id}
                          onClick={() => void handleSubmitAnswer(q.id)}
                        >
                          Check Answer
                        </Button>
                        {fb && (
                          <span
                            className={`inline-flex items-center gap-1.5 text-xs font-semibold ${
                              fb.is_correct ? "text-[#047857]" : "text-[#BE123C]"
                            }`}
                          >
                            {fb.is_correct ? (
                              <CheckCircle2 className="h-4 w-4" />
                            ) : (
                              <XCircle className="h-4 w-4" />
                            )}
                            {fb.is_correct ? "Correct" : `Incorrect (Correct: ${fb.correct_answer})`}
                          </span>
                        )}
                      </div>
                      {fb?.explanation && (
                        <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3 text-xs text-[#475569] flex items-start gap-2">
                          <HelpCircle className="h-4 w-4 text-[#4338CA] shrink-0 mt-0.5" />
                          <span>{fb.explanation}</span>
                        </div>
                      )}
                    </div>
                  );
                })}
              </Card>

              <Card className="p-6 space-y-3">
                <h3 className="text-sm font-bold text-[#0F172A]">Practice History ({history.length} Attempts)</h3>
                {history.length === 0 ? (
                  <p className="text-xs text-[#64748B]">No practice attempts recorded for this topic yet.</p>
                ) : (
                  <div className="space-y-2 max-h-56 overflow-y-auto">
                    {history.map((h) => (
                      <div
                        key={h.id}
                        className="flex items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-xs"
                      >
                        <span className="text-[#0F172A] truncate">
                          Question #{h.question_id} · Selected: <strong>{h.selected_answer}</strong>
                        </span>
                        <span className={`shrink-0 font-semibold ${h.is_correct ? "text-[#047857]" : "text-[#BE123C]"}`}>
                          {h.is_correct ? "Correct" : "Incorrect"}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </>
          )}
        </div>
      </div>
      )}
    </div>
  );
}
