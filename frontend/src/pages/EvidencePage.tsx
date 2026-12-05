import React, { useEffect, useState } from "react";
import {
  Check,
  Edit3,
  FileText,
  GitBranch,
  Image as ImageIcon,
  Link2,
  RefreshCw,
  Trash2,
  Upload,
} from "lucide-react";
import { apiFetch, ApiError } from "../lib/api";
import { EvidenceGraphCanvas } from "../components/EvidenceGraphCanvas";
import { Button, Card, EmptyState, PageHeader, PageSkeleton, PolicyCallout, VerificationBadge } from "../components/ui";

export function EvidencePage() {
  const [items, setItems] = useState<any[]>([]);
  const [claims, setClaims] = useState<any[]>([]);
  const [graph, setGraph] = useState<{ nodes: any[]; edges: any[] }>({ nodes: [], edges: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyLabel, setBusyLabel] = useState("");

  // Upload states
  const [uploadKind, setUploadKind] = useState<"resume" | "project_doc" | "screenshot">("resume");
  const [uploadTitle, setUploadTitle] = useState("");
  const [uploadFile, setUploadFile] = useState<File | null>(null);

  // GitHub state
  const [repoUrl, setRepoUrl] = useState("");
  const [repoTitle, setRepoTitle] = useState("");

  // Edit / Link modal state
  const [editingClaim, setEditingClaim] = useState<any | null>(null);
  const [editClaimText, setEditClaimText] = useState("");
  const [editSkill, setEditSkill] = useState("");
  const [editNote, setEditNote] = useState("");
  const [attachEvidenceId, setAttachEvidenceId] = useState<string>("");
  const [attachRationale, setAttachRationale] = useState("");

  const loadAll = async () => {
    setLoading(true);
    try {
      const [itRes, clRes, grRes] = await Promise.all([
        apiFetch("/evidence/items"),
        apiFetch("/evidence/claims"),
        apiFetch("/evidence/graph"),
      ]);
      setItems(itRes.items || []);
      setClaims(clRes.claims || []);
      setGraph(grRes || { nodes: [], edges: [] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load evidence.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile) return;
    setError("");
    setBusyLabel(`Uploading & analyzing ${uploadKind.replace("_", " ")} via Nexus AI…`);
    try {
      const fd = new FormData();
      fd.append("kind", uploadKind);
      fd.append("title", uploadTitle || uploadFile.name);
      fd.append("file", uploadFile);
      await apiFetch("/evidence/upload", { method: "POST", body: fd });
      setUploadFile(null);
      setUploadTitle("");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed.");
    } finally {
      setBusyLabel("");
    }
  };

  const handleGitHub = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!repoUrl.trim()) return;
    setError("");
    setBusyLabel("Inspecting public GitHub repository tree, README, and commits…");
    try {
      await apiFetch("/evidence/github", {
        method: "POST",
        body: JSON.stringify({ repo_url: repoUrl.trim(), title: repoTitle.trim() || null }),
      });
      setRepoUrl("");
      setRepoTitle("");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "GitHub inspection failed.");
    } finally {
      setBusyLabel("");
    }
  };

  const handleReverify = async () => {
    setBusyLabel("Re-computing deterministic claim-to-evidence verification…");
    try {
      await apiFetch("/evidence/reverify", { method: "POST" });
      await loadAll();
    } finally {
      setBusyLabel("");
    }
  };

  const handleDeleteItem = async (id: number) => {
    await apiFetch(`/evidence/items/${id}`, { method: "DELETE" });
    await loadAll();
  };

  const openEditClaim = (c: any) => {
    setEditingClaim(c);
    setEditClaimText(c.claim_text);
    setEditSkill(c.normalized_skill || "");
    setEditNote(c.student_note || "");
    setAttachEvidenceId("");
    setAttachRationale("");
  };

  const saveClaimEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingClaim) return;
    setBusyLabel("Saving claim correction…");
    try {
      await apiFetch(`/evidence/claims/${editingClaim.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          claim_text: editClaimText,
          normalized_skill: editSkill,
          student_note: editNote,
          attach_evidence_id: attachEvidenceId ? Number(attachEvidenceId) : null,
          attach_rationale: attachRationale || null,
        }),
      });
      setEditingClaim(null);
      await loadAll();
    } finally {
      setBusyLabel("");
    }
  };

  const supportingArtifacts = items.filter((i) => i.kind !== "resume");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-editorial text-3xl text-[#14181F]">Resume & Evidence Intelligence</h1>
          <p className="mt-1 text-sm text-[#5A6270]">
            Upload your resume, project documentation, screenshots, and public GitHub repositories to verify claims.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={handleReverify} disabled={!!busyLabel}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Re-run Verification
        </Button>
      </div>

      <PolicyCallout title="Fairness Safeguard">
        An "Unverified" claim strictly indicates no supporting artifact has been linked yet — it never implies you lack that skill. You can correct extraction errors or attach evidence below.
      </PolicyCallout>

      {error && (
        <div role="alert" className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-xs text-[#991B1B]">
          {error}
        </div>
      )}
      {busyLabel && (
        <div className="rounded-lg border border-[#BFDBFE] bg-[#EFF6FF] px-4 py-3 text-xs font-medium text-[#1E40AF]">
          {busyLabel}
        </div>
      )}

      {/* Upload & GitHub Controls */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-[#14181F] mb-3 flex items-center gap-2">
            <Upload className="h-4 w-4 text-[#1D4ED8]" aria-hidden="true" />
            Upload Resume, Project Doc, or Screenshot
          </h2>
          <form onSubmit={handleUpload} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="evKind" className="block text-xs font-medium text-[#475569] mb-1">
                  Artifact Type
                </label>
                <select
                  id="evKind"
                  value={uploadKind}
                  onChange={(e) => setUploadKind(e.target.value as any)}
                  className="w-full rounded-lg border border-[#D4D2C9] bg-white px-3 py-2 text-sm"
                >
                  <option value="resume">Resume (PDF / DOCX)</option>
                  <option value="project_doc">Project Doc (PDF / DOCX / MD / TXT)</option>
                  <option value="screenshot">Project Screenshot / Diagram (PNG / JPG / WEBP)</option>
                </select>
              </div>
              <div>
                <label htmlFor="evTitle" className="block text-xs font-medium text-[#475569] mb-1">
                  Artifact Label
                </label>
                <input
                  id="evTitle"
                  type="text"
                  value={uploadTitle}
                  onChange={(e) => setUploadTitle(e.target.value)}
                  placeholder="e.g., Fall 2026 Resume"
                  className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div>
              <label htmlFor="evFile" className="block text-xs font-medium text-[#475569] mb-1">
                Select File
              </label>
              <input
                id="evFile"
                type="file"
                required
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                className="block w-full text-xs text-[#475569] file:mr-3 file:rounded-lg file:border file:border-[#D4D2C9] file:bg-[#FAF9F6] file:px-3 file:py-2 file:text-xs file:font-semibold file:text-[#14181F] hover:file:bg-[#F3F1EC]"
              />
            </div>

            <Button type="submit" size="sm" disabled={!uploadFile || !!busyLabel}>
              Upload & Process Artifact
            </Button>
          </form>
        </Card>

        <Card className="p-5">
          <h2 className="text-sm font-semibold text-[#14181F] mb-3 flex items-center gap-2">
            <GitBranch className="h-4 w-4 text-[#1D4ED8]" aria-hidden="true" />
            Inspect Public GitHub Repository
          </h2>
          <form onSubmit={handleGitHub} className="space-y-3">
            <div>
              <label htmlFor="ghUrl" className="block text-xs font-medium text-[#475569] mb-1">
                Public GitHub Repository URL
              </label>
              <input
                id="ghUrl"
                type="url"
                required
                value={repoUrl}
                onChange={(e) => setRepoUrl(e.target.value)}
                placeholder="https://github.com/owner/repository"
                className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="ghTitle" className="block text-xs font-medium text-[#475569] mb-1">
                Project Title (Optional)
              </label>
              <input
                id="ghTitle"
                type="text"
                value={repoTitle}
                onChange={(e) => setRepoTitle(e.target.value)}
                placeholder="e.g., Distributed Task Queue"
                className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
              />
            </div>
            <Button type="submit" size="sm" variant="secondary" disabled={!repoUrl || !!busyLabel}>
              Inspect Repository Evidence
            </Button>
          </form>
        </Card>
      </div>

      {/* Interactive Evidence Graph */}
      <EvidenceGraphCanvas nodes={graph.nodes} edges={graph.edges} />

      {/* Claims Verification Matrix */}
      <Card className="p-5">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-[#14181F]">Extracted Resume Claims & Evidence Mapping</h2>
            <p className="text-xs text-[#5A6270]">
              Each claim links to exact resume source lines and corroborating project evidence.
            </p>
          </div>
          <span className="font-mono-ref text-xs text-[#5A6270]">{claims.length} claim(s)</span>
        </div>

        {loading ? (
          <div className="text-xs text-[#5A6270] py-6">Loading claims…</div>
        ) : claims.length === 0 ? (
          <EmptyState
            icon={FileText}
            title="No resume claims extracted yet"
            description="Upload a real PDF or DOCX resume above to extract skills, projects, and experience claims with exact line citations."
          />
        ) : (
          <div className="space-y-3">
            {claims.map((c) => (
              <div key={c.id} className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-4 space-y-2.5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <VerificationBadge status={c.verification_status} />
                      <span className="rounded bg-white border border-[#E4E3DD] px-2 py-0.5 font-mono-ref text-[11px] text-[#475569]">
                        {c.claim_type}
                      </span>
                      {c.normalized_skill && (
                        <span className="rounded bg-[#EFF6FF] px-2 py-0.5 text-[11px] font-semibold text-[#1E40AF]">
                          {c.normalized_skill}
                        </span>
                      )}
                      {c.student_corrected && (
                        <span className="text-[11px] font-medium text-[#047857]">(Edited by candidate)</span>
                      )}
                    </div>
                    <p className="text-sm font-medium text-[#14181F]">{c.claim_text}</p>
                  </div>

                  <Button variant="ghost" size="sm" onClick={() => openEditClaim(c)}>
                    <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                    Correct / Link Evidence
                  </Button>
                </div>

                <div className="grid gap-2 sm:grid-cols-2 text-xs">
                  <div className="rounded border border-[#E4E3DD] bg-white p-2.5">
                    <div className="font-mono-ref text-[11px] font-semibold text-[#1D4ED8]">
                      Source: {c.source_section} · {c.source_reference}
                    </div>
                    <div className="mt-1 italic text-[#475569]">"{c.source_snippet}"</div>
                  </div>
                  <div className="rounded border border-[#E4E3DD] bg-white p-2.5">
                    <div className="font-semibold text-[#14181F]">Verification Rationale</div>
                    <div className="mt-1 text-[#475569]">{c.verification_rationale}</div>
                    <div className="mt-1 text-[11px] text-[#5A6270]">Limitation: {c.evidence_limitations}</div>
                  </div>
                </div>

                {c.links?.length > 0 && (
                  <div className="pt-1 space-y-1.5">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[#5A6270]">
                      Corroborating Citations
                    </div>
                    {c.links.map((lnk: any) => (
                      <div
                        key={lnk.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#D1FAE5] bg-white px-3 py-2 text-xs"
                      >
                        <div>
                          <span className="font-semibold text-[#047857]">{lnk.evidence_title}</span>{" "}
                          <span className="font-mono-ref text-[11px] text-[#5A6270]">({lnk.source_location})</span>
                          <div className="text-[11px] italic text-[#475569]">"{lnk.matched_snippet}"</div>
                        </div>
                        <span className="rounded bg-[#ECFDF5] px-2 py-0.5 text-[10px] font-semibold text-[#047857]">
                          {lnk.support_strength}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Submitted Evidence Artifacts List */}
      <Card className="p-5">
        <h2 className="text-sm font-semibold text-[#14181F] mb-3">Submitted Artifacts ({items.length})</h2>
        {items.length === 0 ? (
          <p className="text-xs text-[#5A6270]">No artifacts uploaded yet.</p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {items.map((it) => (
              <div key={it.id} className="rounded-lg border border-[#E4E3DD] p-3.5 text-xs space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 font-semibold text-[#14181F]">
                    {it.kind === "github_repo" && <GitBranch className="h-4 w-4 text-[#1D4ED8]" />}
                    {it.kind === "screenshot" && <ImageIcon className="h-4 w-4 text-[#1D4ED8]" />}
                    {(it.kind === "resume" || it.kind === "project_doc") && (
                      <FileText className="h-4 w-4 text-[#1D4ED8]" />
                    )}
                    <span>{it.title}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleDeleteItem(it.id)}
                    aria-label={`Delete ${it.title}`}
                    className="rounded p-1 text-[#5A6270] hover:bg-[#FEF2F2] hover:text-[#991B1B] cursor-pointer"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
                <div className="font-mono-ref text-[11px] text-[#5A6270]">
                  {it.kind} · {it.processing_status}
                  {it.ai_model_used ? ` · ${it.ai_model_used}` : ""}
                </div>
                {it.extracted_text_preview && (
                  <p className="line-clamp-3 text-[#475569] leading-relaxed">{it.extracted_text_preview}</p>
                )}
                {it.limitations && (
                  <div className="text-[11px] text-[#5A6270]">Note: {it.limitations}</div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Claim Edit / Link Modal */}
      {editingClaim && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
        >
          <Card className="w-full max-w-lg p-6 space-y-4">
            <h3 className="text-base font-semibold text-[#14181F]">Correct Claim or Attach Supporting Evidence</h3>
            <form onSubmit={saveClaimEdit} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-[#475569] mb-1">Claim Text</label>
                <textarea
                  rows={2}
                  value={editClaimText}
                  onChange={(e) => setEditClaimText(e.target.value)}
                  className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#475569] mb-1">Normalized Skill</label>
                <input
                  type="text"
                  value={editSkill}
                  onChange={(e) => setEditSkill(e.target.value)}
                  className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#475569] mb-1">
                  Link Existing Artifact (Optional)
                </label>
                <select
                  value={attachEvidenceId}
                  onChange={(e) => setAttachEvidenceId(e.target.value)}
                  className="w-full rounded-lg border border-[#D4D2C9] bg-white px-3 py-2 text-sm"
                >
                  <option value="">— Select artifact to link —</option>
                  {supportingArtifacts.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.title} ({a.kind})
                    </option>
                  ))}
                </select>
              </div>
              {attachEvidenceId && (
                <div>
                  <label className="block text-xs font-medium text-[#475569] mb-1">
                    Explanation of how artifact supports claim
                  </label>
                  <input
                    type="text"
                    value={attachRationale}
                    onChange={(e) => setAttachRationale(e.target.value)}
                    placeholder="e.g., Implemented in src/api/routes.py"
                    className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
                  />
                </div>
              )}
              <div>
                <label className="block text-xs font-medium text-[#475569] mb-1">Candidate Note</label>
                <input
                  type="text"
                  value={editNote}
                  onChange={(e) => setEditNote(e.target.value)}
                  placeholder="Clarify scope or extraction correction…"
                  className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="ghost" onClick={() => setEditingClaim(null)}>
                  Cancel
                </Button>
                <Button type="submit">
                  <Check className="h-4 w-4" /> Save Changes
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
