import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  CheckCircle2,
  Compass,
  FileCheck2,
  GraduationCap,
  MessageSquareCode,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import { apiFetch, ApiError } from "../lib/api";
import { useAuth } from "../lib/auth";
import { BrandMark, Button } from "../components/ui";

export function AuthPage() {
  const { setSession } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("register");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const role = "student" as const;
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const endpoint = mode === "login" ? "/auth/login" : "/auth/register";
      const body =
        mode === "login"
          ? { email, password }
          : { email, full_name: fullName, password, role, consent_given: consent, consent_version: "2026.1" };
      const res = await apiFetch<{ access_token: string; user: any }>(endpoint, {
        method: "POST",
        body: JSON.stringify(body),
      });
      await setSession(res.access_token, res.user);
      navigate(res.user.role === "mentor" ? "/mentor" : "/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#0B1120] text-[#F8FAFC] flex flex-col relative overflow-hidden">
      {/* Subtle ambient indigo lighting */}
      <div
        className="pointer-events-none absolute -top-40 left-1/4 h-[520px] w-[520px] rounded-full bg-[#4338CA]/20 blur-[140px]"
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute bottom-0 right-1/6 h-[420px] w-[420px] rounded-full bg-[#0EA5E9]/10 blur-[140px]"
        aria-hidden="true"
      />

      <header className="relative z-10 border-b border-white/10 bg-[#0B1120]/80 backdrop-blur-md px-6 py-4">
        <div className="mx-auto max-w-6xl flex items-center justify-between">
          <div className="flex items-center gap-3">
            <BrandMark className="h-9 w-9" />
            <div>
              <span className="font-extrabold tracking-tight text-sm text-white block leading-none">
                CAREERBRIDGE
              </span>
              <span className="text-[11px] font-medium text-slate-400">Career & Interview Intelligence</span>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError("");
              }}
              className="rounded-xl px-3.5 py-1.5 text-xs font-semibold text-slate-300 hover:text-white transition-colors cursor-pointer"
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError("");
              }}
              className="rounded-xl bg-[#4F46E5] px-4 py-2 text-xs font-semibold text-white hover:bg-[#4338CA] transition-colors cursor-pointer"
            >
              Get Started
            </button>
          </div>
        </div>
      </header>

      <main className="relative z-10 mx-auto max-w-6xl w-full flex-1 grid gap-12 px-6 py-12 lg:py-16 lg:grid-cols-12 items-center">
        {/* Left: Benefit-driven Hero */}
        <div className="lg:col-span-7 space-y-8">
          <div className="inline-flex items-center gap-2 rounded-full border border-indigo-400/30 bg-indigo-500/10 px-3.5 py-1 text-xs font-semibold text-indigo-300">
            <Sparkles className="h-3.5 w-3.5 text-indigo-400" aria-hidden="true" />
            AI-Powered Career Readiness & Interview Studio
          </div>

          <div className="space-y-4">
            <h1 className="font-editorial text-4xl sm:text-5xl lg:text-[56px] leading-[1.06] tracking-tight text-white">
              Understand your career readiness, prove your skills, and prepare for real interviews.
            </h1>
            <p className="text-base leading-relaxed text-slate-300 max-w-xl">
              CareerBridge turns your resume, projects, and target roles into personalized interview coaching,
              clear skill-gap insights, and structured practice—built for students and placement teams.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-3 pt-2">
            <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-4 space-y-2">
              <FileCheck2 className="h-5 w-5 text-indigo-400" aria-hidden="true" />
              <div className="text-sm font-semibold text-white">Prove Your Skills</div>
              <p className="text-xs text-slate-400 leading-relaxed">
                Connect resume claims to real projects and repositories.
              </p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-4 space-y-2">
              <Compass className="h-5 w-5 text-sky-400" aria-hidden="true" />
              <div className="text-sm font-semibold text-white">Close Skill Gaps</div>
              <p className="text-xs text-slate-400 leading-relaxed">
                Compare your profile against real job requirements and practice weak topics.
              </p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-4 space-y-2">
              <MessageSquareCode className="h-5 w-5 text-emerald-400" aria-hidden="true" />
              <div className="text-sm font-semibold text-white">Adaptive Interviews</div>
              <p className="text-xs text-slate-400 leading-relaxed">
                Practice with an AI interviewer that adapts to your answers and projects.
              </p>
            </div>
          </div>
        </div>

        {/* Right: Clean Auth Card */}
        <div className="lg:col-span-5 rounded-2xl border border-white/15 bg-[#111827]/90 backdrop-blur-xl p-6 sm:p-8 shadow-2xl">
          <div className="mb-5">
            <h2 className="text-lg font-bold tracking-tight text-white">
              {mode === "register" ? "Create your account" : "Welcome back"}
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              {mode === "register"
                ? "Start your personalized career readiness workspace."
                : "Sign in to continue your preparation."}
            </p>
          </div>

          <div className="flex rounded-xl bg-white/5 p-1 mb-6">
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError("");
              }}
              className={`flex-1 rounded-lg py-2 text-xs font-semibold transition-all cursor-pointer ${
                mode === "register" ? "bg-[#4F46E5] text-white shadow-xs" : "text-slate-400 hover:text-white"
              }`}
            >
              Get Started
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError("");
              }}
              className={`flex-1 rounded-lg py-2 text-xs font-semibold transition-all cursor-pointer ${
                mode === "login" ? "bg-[#4F46E5] text-white shadow-xs" : "text-slate-400 hover:text-white"
              }`}
            >
              Sign In
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <>
                <div>
                  <label htmlFor="fullName" className="block text-xs font-semibold text-slate-200 mb-1.5">
                    Full Name
                  </label>
                  <input
                    id="fullName"
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Enter your full name"
                    className="w-full rounded-xl border border-white/15 bg-[#0B1120] px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-indigo-400 focus:outline-none"
                  />
                </div>
              </>
            )}

            <div>
              <label htmlFor="email" className="block text-xs font-semibold text-slate-200 mb-1.5">
                Email Address
              </label>
              <input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@university.edu"
                className="w-full rounded-xl border border-white/15 bg-[#0B1120] px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-indigo-400 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="password" className="block text-xs font-semibold text-slate-200 mb-1.5">
                Password <span className="font-normal text-slate-400">(min 8 characters)</span>
              </label>
              <input
                id="password"
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-xl border border-white/15 bg-[#0B1120] px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-indigo-400 focus:outline-none"
              />
            </div>

            {mode === "register" && (
              <label className="flex items-start gap-2.5 rounded-xl border border-white/10 bg-[#0B1120]/70 p-3 text-xs text-slate-400 cursor-pointer">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  className="mt-0.5 h-4 w-4 rounded accent-indigo-500"
                />
                <span className="leading-relaxed">
                  I agree to CareerBridge processing my uploaded documents and practice responses for career
                  readiness coaching. You can export or delete your data anytime.
                </span>
              </label>
            )}

            {error && (
              <div
                role="alert"
                className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-xs font-medium text-rose-300"
              >
                {error}
              </div>
            )}

            <Button type="submit" size="lg" className="w-full bg-[#4F46E5] hover:bg-[#4338CA]" loading={loading}>
              {mode === "login" ? "Sign In" : "Create Account"}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          </form>

          <div className="mt-5 flex items-center gap-2 text-[11px] text-slate-400">
            <ShieldCheck className="h-4 w-4 text-emerald-400 shrink-0" aria-hidden="true" />
            <span>Private by design · Zero fabricated profiles or synthetic job listings</span>
          </div>
        </div>
      </main>
    </div>
  );
}
