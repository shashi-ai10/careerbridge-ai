import React from "react";
import { cn } from "./ui";

export type InterviewerState = "idle" | "listening" | "thinking" | "speaking" | "processing" | "completed";

export function AIInterviewerPresence({
  state,
  className,
}: {
  state: InterviewerState;
  className?: string;
}) {
  const labels: Record<InterviewerState, { text: string; dot: string }> = {
    idle: { text: "Ready", dot: "bg-sky-400" },
    listening: { text: "Listening", dot: "bg-emerald-400 animate-ping" },
    thinking: { text: "Thinking", dot: "bg-indigo-400 animate-pulse" },
    speaking: { text: "Speaking", dot: "bg-amber-400 animate-pulse" },
    processing: { text: "Processing", dot: "bg-sky-400 animate-pulse" },
    completed: { text: "Interview Completed", dot: "bg-emerald-400" },
  };

  const current = labels[state];

  return (
    <div className={cn("flex flex-col items-center justify-center gap-3 select-none [perspective:900px]", className)}>
      <div
        className="relative flex items-center justify-center h-32 w-32 sm:h-36 sm:w-36"
        style={{ transformStyle: "preserve-3d" }}
      >
        {/* Ambient / State-driven outer ring */}
        <div
          className={cn(
            "absolute inset-0 rounded-full transition-all duration-500 motion-reduce:animate-none",
            state === "idle" && "bg-blue-500/20 blur-lg",
            state === "listening" && "ring-2 ring-emerald-400/70 bg-emerald-500/15 animate-pulse",
            state === "thinking" && "border-2 border-dashed border-indigo-400/80 animate-spin",
            state === "speaking" && "ring-4 ring-amber-400/50 bg-blue-500/25 animate-pulse",
            state === "processing" && "border-2 border-sky-400/70 animate-spin",
            state === "completed" && "ring-2 ring-emerald-400/85 bg-emerald-500/15"
          )}
          style={state === "thinking" || state === "processing" ? { animationDuration: "5s" } : undefined}
          aria-hidden="true"
        />

        {/* 3D Layered Symbol: Base Disc + Elevated Triangles */}
        <div
          className={cn(
            "relative h-24 w-24 sm:h-28 sm:w-28 transition-transform duration-500 motion-reduce:transform-none",
            state === "idle" && "hover:[transform:rotateY(10deg)_rotateX(6deg)]",
            state === "speaking" && "[transform:scale(1.06)_rotateX(4deg)]",
            state === "listening" && "[transform:scale(1.03)]"
          )}
          style={{ transformStyle: "preserve-3d" }}
          role="img"
          aria-label={`CareerBridge AI Interviewer (${current.text})`}
        >
          {/* Layer 1: Radial Blue Disc */}
          <svg
            viewBox="0 0 200 200"
            className="absolute inset-0 h-full w-full drop-shadow-[0_14px_28px_rgba(0,102,255,0.4)]"
            style={{ transform: "translateZ(0px)" }}
          >
            <defs>
              <radialGradient id="cbSymbolBg3D" cx="68%" cy="32%" r="72%">
                <stop offset="0%" stopColor="#0066FF" />
                <stop offset="65%" stopColor="#0039C6" />
                <stop offset="100%" stopColor="#001D8E" />
              </radialGradient>
            </defs>
            <circle cx="100" cy="100" r="98" fill="url(#cbSymbolBg3D)" />
          </svg>

          {/* Layer 2: Elevated Amber & Crimson Triangles */}
          <svg
            viewBox="0 0 200 200"
            className="absolute inset-0 h-full w-full drop-shadow-[0_6px_12px_rgba(0,0,0,0.35)]"
            style={{ transform: "translateZ(18px)" }}
          >
            <polygon points="24,126 66,52 126,87" fill="#FFB800" />
            <polygon points="69,113 177,74 135,149" fill="#FF0000" />
          </svg>
        </div>
      </div>

      {/* Reactive waveform only when TTS audio is actually playing */}
      {state === "speaking" && (
        <div className="flex items-center justify-center gap-1 h-4 motion-reduce:hidden" aria-hidden="true">
          {[0, 1, 2, 3, 4].map((i) => (
            <span
              key={i}
              className="w-1 h-3.5 rounded-full bg-amber-400 animate-waveform-bar"
              style={{ animationDelay: `${i * 0.12}s` }}
            />
          ))}
        </div>
      )}

      {/* Clear Status Label */}
      <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-semibold text-slate-200">
        <span className={cn("h-2 w-2 rounded-full motion-reduce:animate-none", current.dot)} aria-hidden="true" />
        <span>{current.text}</span>
      </div>
    </div>
  );
}
