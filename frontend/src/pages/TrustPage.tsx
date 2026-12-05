import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CheckCircle2, Cpu, Database, Scale, ShieldAlert, Trash2 } from "lucide-react";
import { apiFetch, ApiError } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Button, Card, PageHeader, PolicyCallout } from "../components/ui";

export function TrustPage() {
  const { user, logout, refreshMe } = useAuth();
  const navigate = useNavigate();
  const [provenance, setProvenance] = useState<any>(null);
  const [probeResult, setProbeResult] = useState<any>(null);
  const [probing, setProbing] = useState(false);

  // Bias test state
  const [questionText, setQuestionText] = useState(
    "Describe a backend API performance issue you diagnosed and your individual contribution to resolving it."
  );
  const [transcript, setTranscript] = useState(
    "I noticed our PostgreSQL queries took 920ms under load. I profiled the endpoint, added a composite index, and introduced Redis caching, cutting p95 latency to 85ms."
  );
  const [biasResult, setBiasResult] = useState<any>(null);
  const [runningBias, setRunningBias] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch("/system/provenance").then(setProvenance).catch(() => {});
  }, []);

  const handleProbeNexus = async () => {
    setProbing(true);
    setError("");
    try {
      const res = await apiFetch("/system/nexus/probe", { method: "POST" });
      setProbeResult(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Probe failed.");
    } finally {
      setProbing(false);
    }
  };

  const handleBiasAudit = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunningBias(true);
    setError("");
    try {
      const res = await apiFetch("/system/bias-audit", {
        method: "POST",
        body: JSON.stringify({
          question_text: questionText,
          transcript,
          requires_technical_dimension: true,
        }),
      });
      setBiasResult(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bias audit failed.");
    } finally {
      setRunningBias(false);
    }
  };

  const handleWithdrawConsent = async () => {
    await apiFetch("/auth/consent/withdraw", { method: "POST" });
    await refreshMe();
  };

  const handleDeleteAccount = async () => {
    if (!window.confirm("Permanently delete your account, resumes, artifacts, and interview history?")) return;
    await apiFetch("/auth/account", { method: "DELETE" });
    logout();
    navigate("/");
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Trust & Governance"
        title="Trust, Bias Testing & Dataset Provenance"
        description="Verify Nexus AI gateway capabilities, inspect official dataset licenses, run counterfactual bias tests, and manage privacy."
      />

      {error && (
        <div role="alert" className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#991B1B]">
          {error}
        </div>
      )}

      {/* 1. Nexus AI Live Capability Check */}
      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-[#14181F] flex items-center gap-2">
              <Cpu className="h-4 w-4 text-[#1D4ED8]" />
              Nexus AI Exclusive Gateway & Capability Matrix
            </h2>
            <p className="text-xs text-[#5A6270]">
              CareerBridge routes all inference exclusively through Nexus AI with verified model routing.
            </p>
          </div>
          <Button variant="secondary" size="sm" onClick={handleProbeNexus} loading={probing}>
            Run Live Nexus Capability Probe
          </Button>
        </div>

        {probeResult && (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
            {Object.entries(probeResult.modalities || {}).map(([mod, info]: [string, any]) => (
              <div key={mod} className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-3">
                <div className="font-semibold text-[#14181F] capitalize">{mod.replace(/_/g, " ")}</div>
                <div className="mt-1 font-mono-ref text-[11px] text-[#1D4ED8]">{info.model}</div>
                <div className={`mt-1 font-semibold ${info.supported ? "text-[#047857]" : "text-[#991B1B]"}`}>
                  {info.supported ? `Verified (${info.latency_ms ?? "Ready"} ms)` : info.error}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* 2. Counterfactual Bias Audit */}
      <Card className="p-5 space-y-4">
        <div>
          <h2 className="text-sm font-semibold text-[#14181F] flex items-center gap-2">
            <Scale className="h-4 w-4 text-[#1D4ED8]" />
            Interactive Counterfactual Bias Audit
          </h2>
          <p className="text-xs text-[#5A6270]">
            Evaluates identical transcript evidence twice under swapped candidate names & pronouns ("Aarav Sharma, he/him" vs "Priya Nair, she/her") to verify score parity and zero demographic leakage.
          </p>
        </div>
        <form onSubmit={handleBiasAudit} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-[#475569] mb-1">Question</label>
              <textarea
                rows={2}
                value={questionText}
                onChange={(e) => setQuestionText(e.target.value)}
                className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#475569] mb-1">Candidate Transcript</label>
              <textarea
                rows={2}
                value={transcript}
                onChange={(e) => setTranscript(e.target.value)}
                className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-xs"
              />
            </div>
          </div>
          <Button type="submit" size="sm" loading={runningBias}>
            Run Counterfactual Bias Test
          </Button>
        </form>

        {biasResult && (
          <div className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-4 text-xs space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className={`inline-flex items-center gap-1.5 font-semibold ${biasResult.passed ? "text-[#047857]" : "text-[#991B1B]"}`}>
                <CheckCircle2 className="h-4 w-4" />
                {biasResult.passed ? "PASS — Counterfactual Parity Preserved" : "FLAG — Variance or Term Leak Detected"}
              </span>
              <span className="font-mono-ref text-[#14181F]">
                Score Delta: {biasResult.composite_score_delta_pct}% (Tolerance ≤ {biasResult.tolerance_pct}%)
              </span>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded border border-[#E4E3DD] bg-white p-3">
                <div className="font-semibold">{biasResult.variant_a.variant}</div>
                <div className="font-bold text-[#1D4ED8] mt-1">
                  Composite: {biasResult.variant_a.composite_coaching_score}%
                </div>
                <p className="mt-1 text-[#5A6270]">{biasResult.variant_a.rationale}</p>
              </div>
              <div className="rounded border border-[#E4E3DD] bg-white p-3">
                <div className="font-semibold">{biasResult.variant_b.variant}</div>
                <div className="font-bold text-[#1D4ED8] mt-1">
                  Composite: {biasResult.variant_b.composite_coaching_score}%
                </div>
                <p className="mt-1 text-[#5A6270]">{biasResult.variant_b.rationale}</p>
              </div>
            </div>
          </div>
        )}
      </Card>

      {/* 3. Real Dataset Provenance */}
      <Card className="p-5 space-y-3">
        <h2 className="text-sm font-semibold text-[#14181F] flex items-center gap-2">
          <Database className="h-4 w-4 text-[#1D4ED8]" />
          Official Reference Dataset Provenance
        </h2>
        <PolicyCallout title="Strict Real-Data Policy">
          {provenance?.strict_real_data_policy || "Official O*NET 31.0 and ESCO datasets are strictly reference taxonomies."}
        </PolicyCallout>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#E4E3DD] text-[#5A6270]">
                <th className="py-2 pr-4 font-semibold">Dataset</th>
                <th className="py-2 pr-4 font-semibold">License</th>
                <th className="py-2 pr-4 font-semibold">Records</th>
                <th className="py-2 pr-4 font-semibold">Collected UTC</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E4E3DD]">
              {(provenance?.datasets || []).map((ds: any) => (
                <tr key={ds.dataset_id}>
                  <td className="py-2.5 pr-4">
                    <div className="font-medium text-[#14181F]">{ds.name}</div>
                    <div className="font-mono-ref text-[10px] text-[#5A6270] truncate max-w-md">{ds.source_url}</div>
                  </td>
                  <td className="py-2.5 pr-4 text-[#475569]">{ds.license}</td>
                  <td className="py-2.5 pr-4 font-mono-ref">{ds.record_count}</td>
                  <td className="py-2.5 pr-4 font-mono-ref text-[11px]">{ds.collection_date_utc?.slice(0, 10)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* 4. Consent & Data Deletion */}
      <Card className="p-5 space-y-3">
        <h2 className="text-sm font-semibold text-[#14181F] flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-[#991B1B]" />
          Consent Management & Self-Service Data Deletion
        </h2>
        <p className="text-xs text-[#5A6270]">
          Current Consent Status: <strong>{user?.consent_given ? "Active" : "Withdrawn"}</strong>{" "}
          {user?.consent_version ? `(v${user.consent_version})` : ""}
        </p>
        <div className="flex flex-wrap gap-3">
          {user?.consent_given && (
            <Button variant="secondary" size="sm" onClick={handleWithdrawConsent}>
              Withdraw Processing Consent
            </Button>
          )}
          <Button variant="danger" size="sm" onClick={handleDeleteAccount}>
            <Trash2 className="h-3.5 w-3.5" /> Permanently Delete My Account & All Files
          </Button>
        </div>
      </Card>
    </div>
  );
}
