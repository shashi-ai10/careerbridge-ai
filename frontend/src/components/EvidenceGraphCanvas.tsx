import React, { useMemo, useState } from "react";
import { GitBranch, FileText, Image, MessageSquare, CheckCircle2, HelpCircle, AlertCircle } from "lucide-react";
import { Card } from "./ui";

export interface GraphNode {
  id: string;
  entity_id: number;
  kind: "claim" | "evidence" | "interview";
  subkind: string;
  label: string;
  full_text: string;
  status: string;
  source_reference?: string;
  source_snippet?: string;
  source_url?: string;
  limitations?: string;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relationship: string;
  strength: string;
  snippet?: string;
  location?: string;
  rationale?: string;
}

export function EvidenceGraphCanvas({
  nodes,
  edges,
}: {
  nodes: GraphNode[];
  edges: GraphEdge[];
}) {
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null);

  const layout = useMemo(() => {
    const claims = nodes.filter((n) => n.kind === "claim").slice(0, 14);
    const artifacts = nodes.filter((n) => n.kind === "evidence").slice(0, 10);
    const interviews = nodes.filter((n) => n.kind === "interview").slice(0, 8);

    const maxRows = Math.max(claims.length, artifacts.length, interviews.length, 1);
    const rowH = 54;
    const height = Math.max(320, maxRows * rowH + 80);
    const width = 880;

    const coords: Record<string, { x: number; y: number; node: GraphNode }> = {};

    const placeCol = (colNodes: GraphNode[], x: number) => {
      const startY = 56;
      colNodes.forEach((n, idx) => {
        coords[n.id] = { x, y: startY + idx * rowH, node: n };
      });
    };

    placeCol(claims, 150);
    placeCol(artifacts, 450);
    placeCol(interviews, 740);

    return { width, height, coords };
  }, [nodes]);

  if (nodes.length === 0) {
    return (
      <Card className="p-6 text-center text-sm text-[#5A6270]">
        Upload a resume and at least one supporting artifact to render your interactive Evidence Graph.
      </Card>
    );
  }

  const getNodeColor = (n: GraphNode) => {
    if (n.kind === "claim") {
      if (n.status === "supported") return { fill: "#ECFDF5", stroke: "#047857", text: "#065F46" };
      if (n.status === "weakly_supported") return { fill: "#FFFBEB", stroke: "#B45309", text: "#92400E" };
      return { fill: "#F1F5F9", stroke: "#64748B", text: "#334155" };
    }
    if (n.kind === "evidence") {
      return { fill: "#EFF6FF", stroke: "#1D4ED8", text: "#1E3A8A" };
    }
    return { fill: "#F5F3FF", stroke: "#6D28D9", text: "#4C1D95" };
  };

  const getEdgeColor = (e: GraphEdge) => {
    if (e.strength === "direct") return "#047857";
    if (e.strength === "partial") return "#B45309";
    if (e.strength === "verbal") return "#7C3AED";
    if (e.strength === "conflicting") return "#DC2626";
    return "#94A3B8";
  };

  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Card className="lg:col-span-2 p-4 overflow-x-auto">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="text-xs font-semibold uppercase tracking-wider text-[#5A6270]">
            Interactive Evidence Graph (Click any node or link to inspect citation)
          </div>
          <div className="flex flex-wrap items-center gap-3 text-[11px] text-[#5A6270]">
            <span className="inline-flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-full bg-[#047857]" /> Direct Support
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-full bg-[#B45309]" /> Partial
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-full bg-[#7C3AED]" /> Interview Statement
            </span>
          </div>
        </div>

        <svg
          viewBox={`0 0 ${layout.width} ${layout.height}`}
          className="w-full min-w-[680px] h-auto rounded-lg border border-[#E4E3DD] bg-[#FAF9F6]"
          role="img"
          aria-label="Evidence graph connecting resume claims, artifacts, and interview statements"
        >
          {/* Column headers */}
          <text x="150" y="28" textAnchor="middle" className="fill-[#5A6270] text-[11px] font-semibold">
            RESUME CLAIMS
          </text>
          <text x="450" y="28" textAnchor="middle" className="fill-[#5A6270] text-[11px] font-semibold">
            SUBMITTED ARTIFACTS
          </text>
          <text x="740" y="28" textAnchor="middle" className="fill-[#5A6270] text-[11px] font-semibold">
            INTERVIEW STATEMENTS
          </text>

          {/* Edges */}
          {edges.map((e) => {
            const p1 = layout.coords[e.source];
            const p2 = layout.coords[e.target];
            if (!p1 || !p2) return null;
            const stroke = getEdgeColor(e);
            const midX = (p1.x + p2.x) / 2;
            const d = `M ${p1.x} ${p1.y} C ${midX} ${p1.y}, ${midX} ${p2.y}, ${p2.x} ${p2.y}`;
            return (
              <path
                key={e.id}
                d={d}
                fill="none"
                stroke={stroke}
                strokeWidth={selectedEdge?.id === e.id ? 3.5 : 2}
                strokeDasharray={e.relationship === "extracted_from" ? "4 3" : undefined}
                opacity={0.78}
                className="cursor-pointer hover:opacity-100"
                onClick={() => {
                  setSelectedEdge(e);
                  setSelectedNode(null);
                }}
              />
            );
          })}

          {/* Nodes */}
          {Object.values(layout.coords).map(({ x, y, node }) => {
            const c = getNodeColor(node);
            const isSel = selectedNode?.id === node.id;
            return (
              <g
                key={node.id}
                transform={`translate(${x - 108}, ${y - 18})`}
                className="cursor-pointer"
                onClick={() => {
                  setSelectedNode(node);
                  setSelectedEdge(null);
                }}
              >
                <rect
                  width="216"
                  height="36"
                  rx="8"
                  fill={c.fill}
                  stroke={isSel ? "#14181F" : c.stroke}
                  strokeWidth={isSel ? 2.5 : 1.2}
                />
                <text
                  x="10"
                  y="22"
                  fill={c.text}
                  className="text-[11px] font-medium"
                >
                  {node.label.length > 26 ? `${node.label.slice(0, 25)}…` : node.label}
                </text>
              </g>
            );
          })}
        </svg>
      </Card>

      {/* Inspector Panel */}
      <Card className="p-5 flex flex-col justify-between">
        <div>
          <h3 className="text-sm font-semibold text-[#14181F]">Evidence Inspector</h3>
          {!selectedNode && !selectedEdge && (
            <p className="mt-2 text-xs leading-relaxed text-[#5A6270]">
              Click any claim, artifact, or connecting line in the graph to inspect the exact source
              reference, verbatim snippet, and limitations.
            </p>
          )}

          {selectedNode && (
            <div className="mt-3 space-y-3 text-xs">
              <div className="inline-flex items-center gap-1.5 rounded-full bg-[#F3F1EC] px-2.5 py-1 font-medium text-[#14181F]">
                {selectedNode.kind === "evidence" && selectedNode.subkind === "github_repo" && <GitBranch className="h-3.5 w-3.5" />}
                {selectedNode.kind === "evidence" && selectedNode.subkind === "screenshot" && <Image className="h-3.5 w-3.5" />}
                {selectedNode.kind === "evidence" && selectedNode.subkind !== "github_repo" && selectedNode.subkind !== "screenshot" && <FileText className="h-3.5 w-3.5" />}
                {selectedNode.kind === "interview" && <MessageSquare className="h-3.5 w-3.5" />}
                {selectedNode.kind === "claim" && selectedNode.status === "supported" && <CheckCircle2 className="h-3.5 w-3.5 text-[#047857]" />}
                {selectedNode.kind === "claim" && selectedNode.status === "weakly_supported" && <AlertCircle className="h-3.5 w-3.5 text-[#B45309]" />}
                {selectedNode.kind === "claim" && selectedNode.status === "unsupported" && <HelpCircle className="h-3.5 w-3.5 text-[#475569]" />}
                <span className="capitalize">{selectedNode.subkind.replace("_", " ")}</span>
              </div>

              <div>
                <div className="font-semibold text-[#14181F]">{selectedNode.label}</div>
                <p className="mt-1 whitespace-pre-wrap text-[#475569] leading-relaxed">
                  {selectedNode.full_text}
                </p>
              </div>

              {selectedNode.source_reference && (
                <div className="rounded-lg bg-[#FAF9F6] border border-[#E4E3DD] p-2.5">
                  <div className="font-mono-ref text-[11px] font-semibold text-[#1D4ED8]">
                    {selectedNode.source_reference}
                  </div>
                  {selectedNode.source_snippet && (
                    <div className="mt-1 italic text-[#475569]">"{selectedNode.source_snippet}"</div>
                  )}
                </div>
              )}

              {selectedNode.source_url && (
                <a
                  href={selectedNode.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="block truncate font-mono-ref text-[11px] text-[#1D4ED8] underline"
                >
                  {selectedNode.source_url}
                </a>
              )}

              {selectedNode.limitations && (
                <div className="text-[11px] text-[#5A6270]">
                  <span className="font-semibold">Limitations: </span>
                  {selectedNode.limitations}
                </div>
              )}
            </div>
          )}

          {selectedEdge && (
            <div className="mt-3 space-y-2.5 text-xs">
              <div className="font-semibold text-[#14181F] capitalize">
                {selectedEdge.relationship.replace("_", " ")} ({selectedEdge.strength})
              </div>
              {selectedEdge.location && (
                <div className="font-mono-ref text-[11px] text-[#1D4ED8]">{selectedEdge.location}</div>
              )}
              {selectedEdge.snippet && (
                <blockquote className="rounded-lg border-l-2 border-[#1D4ED8] bg-[#FAF9F6] p-2.5 italic text-[#475569]">
                  "{selectedEdge.snippet}"
                </blockquote>
              )}
              {selectedEdge.rationale && <p className="text-[#5A6270]">{selectedEdge.rationale}</p>}
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}
