import React, { useEffect, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Award, CheckCircle2, Plus, Target, TrendingUp } from "lucide-react";
import { apiFetch } from "../lib/api";
import { Button, Card, EmptyState, PageHeader, PageSkeleton, PolicyCallout, StatTile } from "../components/ui";

export function PerformancePage() {
  const [perf, setPerf] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [planTitle, setPlanTitle] = useState("");
  const [planSteps, setPlanSteps] = useState("");
  const [saving, setSaving] = useState(false);

  const loadPerf = async () => {
    setLoading(true);
    try {
      const res = await apiFetch("/interviews/performance");
      setPerf(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadPerf();
  }, []);

  const handleCreatePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!planTitle.trim()) return;
    setSaving(true);
    try {
      const actions = planSteps
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean)
        .map((task) => ({ task, status: "pending" }));
      await apiFetch("/mentor/improvement-plans", {
        method: "POST",
        body: JSON.stringify({
          title: planTitle.trim(),
          focus_gaps: (perf?.gap_recommended_questions || []).map((g: any) => g.skill),
          action_items: actions,
        }),
      });
      setPlanTitle("");
      setPlanSteps("");
      await loadPerf();
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <PageSkeleton />;
  }

  const obs = perf?.observed_metrics || {};
  const dimAvgs = obs.dimension_averages || {};
  const radarData = [
    { dim: "Structure", score: dimAvgs.structure || 0 },
    { dim: "Specificity", score: dimAvgs.specificity || 0 },
    { dim: "Relevance", score: dimAvgs.relevance || 0 },
    { dim: "Individual", score: dimAvgs.individual_contribution || 0 },
    { dim: "Technical", score: dimAvgs.technical_explanation || 0 },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Career Roadmap"
        title="Performance & Improvement Centre"
        description="Observed rubric trajectory across interview attempts, recurring gaps, and your structured action plan."
      />

      <div className="grid gap-4 sm:grid-cols-2">
        <PolicyCallout title="Observed Metrics (Deterministic)">
          All averages, deltas, and dimension scores are computed deterministically from recorded rubric evaluations.
        </PolicyCallout>
        <PolicyCallout title="Model Coaching Estimates" tone="warning">
          AI-suggested next focus areas are formative coaching estimates — not guaranteed hiring outcomes.
        </PolicyCallout>
      </div>

      {perf?.attempts_count === 0 ? (
        <EmptyState
          icon={TrendingUp}
          title="No interview attempts recorded yet"
          description="Complete practice attempts in the AI Interview Studio to visualize rubric progress and recurring weaknesses."
        />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <StatTile
              label="Observed Average Coaching Score"
              value={`${obs.average_composite_score}%`}
              icon={Award}
              tone="default"
            />
            <StatTile
              label="Latest Attempt Score"
              value={`${obs.latest_composite_score}%`}
              icon={Target}
              tone="indigo"
            />
            <StatTile
              label="Observed First → Latest Delta"
              value={
                obs.score_delta_first_to_latest != null
                  ? `${obs.score_delta_first_to_latest >= 0 ? "+" : ""}${obs.score_delta_first_to_latest}%`
                  : "1 attempt only"
              }
              icon={TrendingUp}
              tone="emerald"
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-[#14181F] mb-3">Observed Coaching Score Trajectory</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={obs.timeline || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E4E3DD" />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#5A6270" }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#5A6270" }} />
                    <Tooltip />
                    <Line
                      type="monotone"
                      dataKey="composite_coaching_score"
                      name="Coaching Score %"
                      stroke="#1D4ED8"
                      strokeWidth={2.5}
                      dot={{ r: 4 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-5">
              <h2 className="text-sm font-semibold text-[#14181F] mb-3">5-Dimension Rubric Profile (Out of 5.0)</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <RadarChart data={radarData}>
                    <PolarGrid stroke="#E4E3DD" />
                    <PolarAngleAxis dataKey="dim" tick={{ fontSize: 11, fill: "#14181F" }} />
                    <Radar
                      name="Observed Mean"
                      dataKey="score"
                      stroke="#1D4ED8"
                      fill="#1D4ED8"
                      fillOpacity={0.22}
                    />
                    <Tooltip />
                  </RadarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>
        </>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Gap-Recommended Questions */}
        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold text-[#14181F]">Recommended Practice Based on Real Job Gaps</h2>
          {(perf?.gap_recommended_questions || []).length === 0 ? (
            <p className="text-xs text-[#5A6270]">Analyze a target job description to populate gap-based recommendations.</p>
          ) : (
            perf.gap_recommended_questions.map((g: any, idx: number) => (
              <div key={idx} className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-3 text-xs space-y-1">
                <div className="font-semibold text-[#1D4ED8]">
                  Gap: {g.skill} ({g.status.replace("_", " ")})
                </div>
                <p className="text-[#475569]">{g.suggested_prompt}</p>
              </div>
            ))
          )}
        </Card>

        {/* Action Plans */}
        <Card className="p-5 space-y-4">
          <h2 className="text-sm font-semibold text-[#14181F]">Personal & Mentor Improvement Plans</h2>
          <form onSubmit={handleCreatePlan} className="space-y-2.5 border-b border-[#E4E3DD] pb-4">
            <input
              type="text"
              value={planTitle}
              onChange={(e) => setPlanTitle(e.target.value)}
              placeholder="Action Plan Title (e.g., Close FastAPI & Testing Gaps)"
              className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
            />
            <textarea
              rows={3}
              value={planSteps}
              onChange={(e) => setPlanSteps(e.target.value)}
              placeholder="One concrete action step per line…"
              className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-xs"
            />
            <Button type="submit" size="sm" loading={saving}>
              <Plus className="h-3.5 w-3.5" /> Save Improvement Plan
            </Button>
          </form>

          <div className="space-y-2.5">
            {(perf?.improvement_plans || []).map((p: any) => (
              <div key={p.id} className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-3 text-xs space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#14181F]">{p.title}</span>
                  <span className="font-mono-ref text-[10px] uppercase text-[#5A6270]">By {p.author_role}</span>
                </div>
                <ul className="list-disc pl-4 text-[#475569] space-y-0.5">
                  {(p.action_items || []).map((it: any, idx: number) => (
                    <li key={idx}>{it.task || JSON.stringify(it)}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
