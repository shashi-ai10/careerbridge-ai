import React, { useEffect, useRef, useState } from "react";
import { CheckCircle2, GitCompare, Mic, Send, Sparkles, Square, Volume2, VolumeX } from "lucide-react";
import { apiFetch, ApiError } from "../lib/api";
import { AIInterviewerPresence, type InterviewerState } from "../components/AIInterviewerPresence";
import { Button, Card, EmptyState, PageHeader, PolicyCallout } from "../components/ui";

export function InterviewPage() {
  const [jobs, setJobs] = useState<any[]>([]);
  const [questions, setQuestions] = useState<any[]>([]);
  const [attempts, setAttempts] = useState<any[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [category, setCategory] = useState("technical_depth");
  const [selectedQuestion, setSelectedQuestion] = useState<any | null>(null);
  const [answerText, setAnswerText] = useState("");
  const [comparison, setComparison] = useState<any | null>(null);

  // Audio recording via browser MediaRecorder
  const [recording, setRecording] = useState(false);
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null);
  const [recordedUrl, setRecordedUrl] = useState<string>("");
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  // Conversational Interview Room state
  const [interviewType, setInterviewType] = useState("mixed");
  const [difficulty, setDifficulty] = useState("intermediate");
  const [durationMinutes, setDurationMinutes] = useState(15);
  const [liveSession, setLiveSession] = useState<any | null>(null);
  const [sessionReply, setSessionReply] = useState("");
  const [sessionReport, setSessionReport] = useState<any | null>(null);
  const [sessionHistory, setSessionHistory] = useState<any[]>([]);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [micListening, setMicListening] = useState(false);
  const ttsAudioRef = useRef<HTMLAudioElement | null>(null);
  const recognitionRef = useRef<any>(null);

  const toggleBrowserMic = () => {
    if (micListening && recognitionRef.current) {
      recognitionRef.current.stop();
      setMicListening(false);
      return;
    }
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setError("Browser speech recognition is not supported here. Please use the text input below.");
      return;
    }
    stopAiSpeech();
    const rec = new SpeechRec();
    rec.lang = "en-US";
    rec.interimResults = true;
    rec.continuous = true;
    rec.onresult = (event: any) => {
      const text = Array.from(event.results)
        .map((r: any) => r[0].transcript)
        .join(" ");
      setSessionReply(text);
    };
    rec.onerror = () => {
      setMicListening(false);
      setError("Microphone permission denied or speech recognition error. You can type your answer below.");
    };
    rec.onend = () => setMicListening(false);
    recognitionRef.current = rec;
    rec.start();
    setMicListening(true);
  };

  const stopAiSpeech = () => {
    if (ttsAudioRef.current) {
      ttsAudioRef.current.pause();
      ttsAudioRef.current.currentTime = 0;
      ttsAudioRef.current = null;
    }
    setIsSpeaking(false);
  };

  const playAiQuestion = async (sessionId: number, text: string) => {
    if (isMuted || !text.trim()) return;
    stopAiSpeech();
    try {
      const token = localStorage.getItem("cb_token");
      const resp = await fetch(`/api/v1/interviews/sessions/${sessionId}/speak`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ text }),
      });
      if (!resp.ok) return;
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      ttsAudioRef.current = audio;
      audio.onplay = () => setIsSpeaking(true);
      audio.onended = () => {
        setIsSpeaking(false);
        URL.revokeObjectURL(url);
      };
      audio.onerror = () => {
        setIsSpeaking(false);
        URL.revokeObjectURL(url);
      };
      await audio.play();
    } catch {
      setIsSpeaking(false);
    }
  };

  const loadAll = async () => {
    const [jRes, qRes, aRes, sRes] = await Promise.all([
      apiFetch("/jobs"),
      apiFetch("/interviews/questions"),
      apiFetch("/interviews/attempts"),
      apiFetch("/interviews/sessions").catch(() => ({ sessions: [] })),
    ]);
    setJobs(jRes.jobs || []);
    const qList = qRes.questions || [];
    setQuestions(qList);
    setAttempts(aRes.attempts || []);
    setSessionHistory(sRes.sessions || []);
    if (qList.length > 0 && !selectedQuestion) {
      setSelectedQuestion(qList[0]);
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  useEffect(() => {
    if (selectedQuestion) {
      apiFetch(`/interviews/compare/${selectedQuestion.id}`)
        .then(setComparison)
        .catch(() => setComparison(null));
    }
  }, [selectedQuestion, attempts.length]);

  const handleStartLiveSession = async () => {
    setError("");
    setSessionReport(null);
    setBusy("Starting personalized AI interview session via Nexus AI…");
    try {
      const res = await apiFetch("/interviews/sessions/start", {
        method: "POST",
        body: JSON.stringify({
          job_target_id: selectedJobId ? Number(selectedJobId) : null,
          interview_type: interviewType,
          difficulty,
          duration_minutes: durationMinutes,
        }),
      });
      setLiveSession(res);
      // TTS deferred: keep question displayed as text
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to start interview session.");
    } finally {
      setBusy("");
    }
  };

  const handleRespondLiveSession = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!liveSession || !sessionReply.trim()) return;
    setError("");
    setBusy("AI Interviewer is evaluating your response and preparing the next question…");
    try {
      const res = await apiFetch(`/interviews/sessions/${liveSession.session_id}/respond`, {
        method: "POST",
        body: JSON.stringify({ transcript: sessionReply }),
      });
      setLiveSession(res);
      // TTS deferred: keep question displayed as text
      setSessionReply("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to submit response.");
    } finally {
      setBusy("");
    }
  };

  const handleEndLiveSession = async () => {
    if (!liveSession) return;
    setError("");
    try {
      const res = await apiFetch(`/interviews/sessions/${liveSession.session_id}/end`, { method: "POST" });
      setSessionReport(res.evaluation_report);
      setLiveSession(null);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to end interview.");
    }
  };

  const handleGenerateQuestions = async () => {
    setError("");
    setBusy("Generating job- and evidence-grounded practice questions via Nexus AI…");
    try {
      const res = await apiFetch("/interviews/questions/generate", {
        method: "POST",
        body: JSON.stringify({
          job_target_id: selectedJobId ? Number(selectedJobId) : null,
          category,
          count: 3,
        }),
      });
      await loadAll();
      if (res.questions?.length) {
        setSelectedQuestion(res.questions[0]);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to generate questions.");
    } finally {
      setBusy("");
    }
  };

  const handleGenerateFollowUp = async (attemptId: number) => {
    setError("");
    setBusy("Generating adaptive follow-up question via Nexus AI…");
    try {
      const res = await apiFetch<{ question: any }>(`/interviews/attempts/${attemptId}/follow-up`, {
        method: "POST",
      });
      await loadAll();
      if (res.question) {
        setSelectedQuestion(res.question);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to generate follow-up.");
    } finally {
      setBusy("");
    }
  };

  const handleSubmitText = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedQuestion) return;
    setError("");
    setBusy("Evaluating transcript against 5-dimension rubric via Nexus AI…");
    try {
      await apiFetch("/interviews/attempts/text", {
        method: "POST",
        body: JSON.stringify({
          question_id: selectedQuestion.id,
          transcript: answerText,
        }),
      });
      setAnswerText("");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Evaluation failed.");
    } finally {
      setBusy("");
    }
  };

  const startRecording = async () => {
    setError("");
    setRecordedBlob(null);
    setRecordedUrl("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      chunksRef.current = [];
      mr.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      mr.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        setRecordedBlob(blob);
        setRecordedUrl(URL.createObjectURL(blob));
        stream.getTracks().forEach((t) => t.stop());
      };
      mr.start();
      mediaRecorderRef.current = mr;
      setRecording(true);
    } catch {
      setError("Microphone access was denied or unavailable in this browser. You can submit a text response below.");
    }
  };

  const stopRecording = () => {
    mediaRecorderRef.current?.stop();
    setRecording(false);
  };

  const handleSubmitAudio = async () => {
    if (!selectedQuestion || !recordedBlob) return;
    setError("");
    setBusy("Transcribing audio via Nexus whisper-1 and scoring transcript substance…");
    try {
      const fd = new FormData();
      fd.append("question_id", String(selectedQuestion.id));
      fd.append("audio_file", recordedBlob, "interview_answer.webm");
      await apiFetch("/interviews/attempts/audio", { method: "POST", body: fd });
      setRecordedBlob(null);
      setRecordedUrl("");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Audio submission failed.");
    } finally {
      setBusy("");
    }
  };

  const interviewerState: InterviewerState = recording || micListening
    ? "listening"
    : isSpeaking
    ? "speaking"
    : busy
    ? "thinking"
    : sessionReport
    ? "completed"
    : "idle";

  const questionAttempts = selectedQuestion
    ? attempts.filter((a) => a.question_id === selectedQuestion.id)
    : [];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Interview Studio"
        title="AI Interview Studio"
        description="Practice role-specific questions with transparent rubric evaluation, transcript citations, and attempt comparison."
      />

      <PolicyCallout title="Evaluation Transparency">
        Scores are formative coaching indicators only — never hiring rankings or employability decisions. Accent, vocal tone, pronunciation, gender, and identity are strictly excluded from scoring.
      </PolicyCallout>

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

      {/* Dark-Theme Conversational AI Interview Room */}
      <section className="rounded-2xl border border-slate-800 bg-[#0B1120] text-slate-100 p-6 space-y-5 shadow-xl">
        <div className="flex flex-col items-center justify-center py-2">
          <AIInterviewerPresence state={interviewerState} />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-white/10 pb-4">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/15 border border-indigo-400/30 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-300 mb-1">
              <Sparkles className="h-3 w-3" /> Adaptive AI Interview Room (nova-micro)
            </div>
            <h2 className="text-lg font-bold text-white">Live Conversational Interview</h2>
          </div>
          {!liveSession ? (
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={interviewType}
                onChange={(e) => setInterviewType(e.target.value)}
                className="rounded-xl border border-white/15 bg-[#111827] px-3 py-1.5 text-xs text-white"
              >
                <option value="mixed">Mixed</option>
                <option value="technical">Technical</option>
                <option value="project_based">Project-Based</option>
                <option value="behavioral">Behavioral</option>
                <option value="hr">HR</option>
              </select>
              <select
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
                className="rounded-xl border border-white/15 bg-[#111827] px-3 py-1.5 text-xs text-white"
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
              <Button size="sm" onClick={() => void handleStartLiveSession()}>
                Start Live Interview
              </Button>
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  if (!isMuted) stopAiSpeech();
                  setIsMuted(!isMuted);
                }}
                className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-[#111827] px-3 py-1.5 text-xs font-semibold text-slate-200 hover:text-white cursor-pointer"
              >
                {isMuted ? <VolumeX className="h-3.5 w-3.5 text-rose-400" /> : <Volume2 className="h-3.5 w-3.5 text-emerald-400" />}
                {isMuted ? "Muted" : "Voice On"}
              </button>
              {liveSession.current_question?.question_text && (
                <button
                  type="button"
                  onClick={() => void playAiQuestion(liveSession.session_id, liveSession.current_question.question_text)}
                  className="rounded-xl border border-white/15 bg-[#111827] px-3 py-1.5 text-xs font-semibold text-slate-200 hover:text-white cursor-pointer"
                >
                  Replay
                </button>
              )}
              {isSpeaking && (
                <button
                  type="button"
                  onClick={stopAiSpeech}
                  className="rounded-xl border border-amber-400/40 bg-amber-500/15 px-3 py-1.5 text-xs font-semibold text-amber-200 cursor-pointer"
                >
                  Interrupt
                </button>
              )}
              <Button size="sm" variant="danger" onClick={() => { stopAiSpeech(); void handleEndLiveSession(); }}>
                End Interview
              </Button>
            </div>
          )}
        </div>

        {liveSession && (
          <div className="space-y-4">
            <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
              {(liveSession.transcript_history || []).map((turn: any, idx: number) => (
                <div
                  key={idx}
                  className={`rounded-xl p-3.5 text-xs leading-relaxed ${
                    turn.role === "interviewer"
                      ? "bg-[#111827] border border-indigo-500/30 text-slate-100"
                      : "bg-indigo-600/20 border border-indigo-400/30 text-indigo-100 ml-8"
                  }`}
                >
                  <div className="text-[10px] font-bold uppercase tracking-wider text-indigo-300 mb-1">
                    {turn.role === "interviewer" ? "AI Interviewer" : "You"}
                  </div>
                  {typeof turn.content === "string" ? turn.content : JSON.stringify(turn.content)}
                </div>
              ))}
            </div>
            <form onSubmit={handleRespondLiveSession} className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={toggleBrowserMic}
                className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2.5 text-xs font-semibold cursor-pointer ${
                  micListening
                    ? "border-emerald-400 bg-emerald-500/20 text-emerald-200"
                    : "border-white/15 bg-[#111827] text-slate-200 hover:text-white"
                }`}
              >
                <Mic className="h-4 w-4" />
                {micListening ? "Stop Mic" : "Speak"}
              </button>
              <input
                type="text"
                value={sessionReply}
                onChange={(e) => setSessionReply(e.target.value)}
                placeholder="Speak or type your response to the AI interviewer…"
                className="flex-1 min-w-[200px] rounded-xl border border-white/15 bg-[#111827] px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-indigo-400 focus:outline-none"
              />
              <Button type="submit" size="sm">
                <Send className="h-3.5 w-3.5" /> Send
              </Button>
            </form>
          </div>
        )}

        {sessionReport && (
          <div className="rounded-xl border border-emerald-500/30 bg-[#111827] p-5 text-xs text-slate-200 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
              <div>
                <div className="text-sm font-bold text-emerald-300">
                  Post-Interview Evaluation Report ({sessionReport.turns_completed} turns)
                </div>
                <div className="text-slate-400 mt-0.5">{sessionReport.summary}</div>
              </div>
              {sessionReport.overall_score != null && (
                <div className="rounded-xl bg-emerald-500/20 border border-emerald-400/40 px-3 py-1.5 text-sm font-bold text-emerald-200">
                  Overall: {sessionReport.overall_score}/100
                </div>
              )}
            </div>

            {(sessionReport.question_evaluations || []).map((qe: any, idx: number) => (
              <div key={idx} className="rounded-xl border border-white/10 bg-[#0B1120] p-4 space-y-2">
                <div className="font-bold text-white">Question {idx + 1}: {qe.question}</div>
                <div><span className="text-slate-400 font-semibold">Your Answer: </span>{qe.candidate_answer}</div>
                <div><span className="text-indigo-300 font-semibold">Evaluation: </span>{qe.evaluation}</div>
                <div><span className="text-amber-300 font-semibold">What could be improved: </span>{qe.what_could_be_improved}</div>
                <div className="rounded-lg bg-white/5 p-2.5">
                  <span className="text-emerald-300 font-semibold">Suggested Improved Answer: </span>
                  {qe.suggested_improved_answer}
                </div>
                <div><span className="text-sky-300 font-semibold">Why this answer is better: </span>{qe.why_better}</div>
              </div>
            ))}

            {(sessionReport.improvement_plan || []).length > 0 && (
              <div className="space-y-1">
                <div className="font-bold text-white">Personalized Improvement Plan</div>
                <ul className="list-disc pl-5 text-slate-300 space-y-1">
                  {sessionReport.improvement_plan.map((item: string, i: number) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        {sessionHistory.length > 0 && (
          <div className="border-t border-white/10 pt-4 space-y-2">
            <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Interview History ({sessionHistory.length})
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              {sessionHistory.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => s.evaluation_report && setSessionReport(s.evaluation_report)}
                  className="text-left rounded-xl border border-white/10 bg-[#111827] px-3.5 py-2.5 text-xs hover:border-indigo-400/50 transition-colors cursor-pointer flex items-center justify-between gap-2"
                >
                  <div>
                    <div className="font-semibold text-white capitalize">
                      {s.interview_type.replace("_", " ")} · {s.difficulty}
                    </div>
                    <div className="text-[11px] text-slate-400">{new Date(s.started_at).toLocaleString()}</div>
                  </div>
                  <span className="font-bold text-indigo-300">
                    {s.evaluation_report?.overall_score != null ? `${s.evaluation_report.overall_score}/100` : s.status}
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* Question Generator Bar */}
      <Card className="p-4">
        <div className="grid gap-3 sm:grid-cols-4 items-end">
          <div>
            <label htmlFor="ivJob" className="block text-xs font-medium text-[#475569] mb-1">
              Target Job Posting
            </label>
            <select
              id="ivJob"
              value={selectedJobId}
              onChange={(e) => setSelectedJobId(e.target.value)}
              className="w-full rounded-lg border border-[#D4D2C9] bg-white px-3 py-2 text-sm"
            >
              <option value="">General Role Practice</option>
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.job_title} ({j.employer_name})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="ivCat" className="block text-xs font-medium text-[#475569] mb-1">
              Interview Category
            </label>
            <select
              id="ivCat"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full rounded-lg border border-[#D4D2C9] bg-white px-3 py-2 text-sm"
            >
              <option value="technical_depth">Technical Depth</option>
              <option value="project_walkthrough">Project Walkthrough</option>
              <option value="behavioral">Behavioral / Ownership</option>
              <option value="gap_coaching">Skill-Gap Coaching</option>
            </select>
          </div>
          <div className="sm:col-span-2 flex justify-end">
            <Button onClick={handleGenerateQuestions} disabled={!!busy}>
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              Generate Grounded Practice Questions
            </Button>
          </div>
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Question Bank */}
        <Card className="lg:col-span-4 p-4 space-y-2.5 max-h-[640px] overflow-y-auto">
          <div className="text-xs font-semibold uppercase tracking-wider text-[#5A6270]">
            Practice Questions ({questions.length})
          </div>
          {questions.length === 0 ? (
            <EmptyState
              icon={Mic}
              title="No questions generated"
              description="Click 'Generate Grounded Practice Questions' above to create prompts tailored to your job gaps and evidence."
            />
          ) : (
            questions.map((q) => (
              <button
                key={q.id}
                type="button"
                onClick={() => setSelectedQuestion(q)}
                className={`w-full rounded-lg border p-3 text-left text-xs transition-colors cursor-pointer ${
                  selectedQuestion?.id === q.id
                    ? "border-[#1D4ED8] bg-[#EFF6FF]"
                    : "border-[#E4E3DD] bg-[#FAF9F6] hover:bg-white"
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="font-mono-ref text-[10px] uppercase text-[#1D4ED8]">
                    {q.category.replace("_", " ")}
                  </span>
                  <span className="text-[10px] text-[#5A6270]">{q.attempts_count} attempt(s)</span>
                </div>
                <div className="font-medium text-[#14181F] leading-snug">{q.question_text}</div>
              </button>
            ))
          )}
        </Card>

        {/* Answer & Evaluation Workspace */}
        <div className="lg:col-span-8 space-y-6">
          {selectedQuestion ? (
            <>
              <Card className="p-5 space-y-4">
                <div>
                  <span className="font-mono-ref text-[11px] uppercase text-[#1D4ED8]">
                    {selectedQuestion.category.replace("_", " ")}
                  </span>
                  <h2 className="mt-1 text-base font-semibold text-[#14181F]">{selectedQuestion.question_text}</h2>
                  {selectedQuestion.grounding_context?.grounding_reason && (
                    <p className="mt-1 text-xs text-[#5A6270]">
                      Grounding: {selectedQuestion.grounding_context.grounding_reason}
                    </p>
                  )}
                </div>

                {/* Voice Recorder */}
                <div className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-3.5 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-[#14181F]">
                      Option A — Browser Audio Answer (Transcribed via Nexus Whisper)
                    </span>
                    <div className="flex items-center gap-2">
                      {!recording ? (
                        <Button type="button" variant="secondary" size="sm" onClick={startRecording} disabled={!!busy}>
                          <Mic className="h-3.5 w-3.5 text-[#DC2626]" /> Record Audio
                        </Button>
                      ) : (
                        <Button type="button" variant="danger" size="sm" onClick={stopRecording}>
                          <Square className="h-3.5 w-3.5" /> Stop Recording
                        </Button>
                      )}
                      {recordedBlob && (
                        <Button type="button" size="sm" onClick={handleSubmitAudio} disabled={!!busy}>
                          Submit Audio for Evaluation
                        </Button>
                      )}
                    </div>
                  </div>
                  {recordedUrl && <audio controls src={recordedUrl} className="w-full h-9" />}
                </div>

                {/* Text Answer */}
                <form onSubmit={handleSubmitText} className="space-y-3">
                  <label htmlFor="answerTxt" className="block text-xs font-semibold text-[#14181F]">
                    Option B — Written Response
                  </label>
                  <textarea
                    id="answerTxt"
                    rows={5}
                    value={answerText}
                    onChange={(e) => setAnswerText(e.target.value)}
                    placeholder="Structure your answer clearly: situation, your individual technical decisions, concrete tools/metrics, and outcome…"
                    className="w-full rounded-lg border border-[#D4D2C9] px-3 py-2 text-sm"
                  />
                  <div className="flex justify-end">
                    <Button type="submit" disabled={answerText.trim().length < 10 || !!busy}>
                      <Send className="h-3.5 w-3.5" /> Submit Response & Score Rubric
                    </Button>
                  </div>
                </form>
              </Card>

              {/* Attempt Comparison Banner */}
              {comparison?.comparison?.comparable && (
                <Card className="p-4 border-[#BFDBFE] bg-[#EFF6FF]/40">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 text-sm font-semibold text-[#1E3A8A]">
                      <GitCompare className="h-4 w-4" />
                      Attempt Comparison ({comparison.comparison.attempts_count} attempts)
                    </div>
                    <span className="font-mono-ref text-xs font-bold text-[#047857]">
                      Delta (Attempt 1 → Latest): {comparison.comparison.composite_delta_pct >= 0 ? "+" : ""}
                      {comparison.comparison.composite_delta_pct}%
                    </span>
                  </div>
                </Card>
              )}

              {/* Scored Attempts List */}
              {questionAttempts.map((att) => (
                <Card key={att.id} className="p-5 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E4E3DD] pb-3">
                    <div>
                      <span className="font-semibold text-sm text-[#14181F]">Attempt #{att.attempt_number}</span>
                      <span className="ml-2 font-mono-ref text-xs text-[#5A6270]">
                        {att.answer_mode} · {att.ai_model_used || "nexus"}
                      </span>
                    </div>
                    <div className="rounded-full bg-[#EFF6FF] px-3 py-1 text-sm font-bold text-[#1D4ED8]">
                      Coaching Score: {att.composite_coaching_score}%
                    </div>
                  </div>

                  {/* 5-Dimension Transparent Rubric */}
                  <div className="grid gap-2.5 sm:grid-cols-5 text-center">
                    {[
                      ["Structure", att.scores.structure],
                      ["Specificity", att.scores.specificity],
                      ["Relevance", att.scores.relevance],
                      ["Individual Role", att.scores.individual_contribution],
                      ["Technical Depth", att.scores.technical_explanation ?? "N/A"],
                    ].map(([label, val]) => (
                      <div key={String(label)} className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-2.5">
                        <div className="text-[11px] text-[#5A6270]">{label}</div>
                        <div className="mt-0.5 text-base font-bold text-[#14181F]">
                          {typeof val === "number" ? `${val}/5` : val}
                        </div>
                      </div>
                    ))}
                  </div>

                  <div>
                    <div className="text-xs font-semibold text-[#14181F] mb-1">Evaluated Transcript</div>
                    <p className="rounded-lg border border-[#E4E3DD] bg-[#FAF9F6] p-3 text-xs text-[#475569] leading-relaxed">
                      {att.transcript}
                    </p>
                  </div>

                  {att.transcript_evidence?.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="text-xs font-semibold text-[#14181F]">Transcript-Grounded Evidence</div>
                      {att.transcript_evidence.map((ev: any, idx: number) => (
                        <div key={idx} className="rounded border border-[#E4E3DD] p-2.5 text-xs">
                          <div className="flex items-center justify-between">
                            <span className="font-semibold capitalize text-[#1D4ED8]">
                              {ev.dimension.replace("_", " ")}
                            </span>
                            {ev.verified_in_transcript && (
                              <span className="inline-flex items-center gap-1 text-[11px] text-[#047857]">
                                <CheckCircle2 className="h-3 w-3" /> Verified verbatim in transcript
                              </span>
                            )}
                          </div>
                          <blockquote className="mt-1 italic text-[#475569]">"{ev.quote}"</blockquote>
                          <div className="mt-0.5 text-[#5A6270]">{ev.observation}</div>
                        </div>
                      ))}
                    </div>
                  )}

                  {att.actionable_feedback?.length > 0 && (
                    <div>
                      <div className="text-xs font-semibold text-[#14181F] mb-1">Actionable Coaching Next Steps</div>
                      <ul className="list-disc pl-5 space-y-1 text-xs text-[#475569]">
                        {att.actionable_feedback.map((f: string, idx: number) => (
                          <li key={idx}>{f}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div className="text-[11px] text-[#5A6270]">Uncertainty note: {att.uncertainty_notes}</div>
                </Card>
              ))}
            </>
          ) : (
            <EmptyState
              icon={Mic}
              title="Select or generate a question to practice"
              description="Generate job-grounded questions on the left, then submit a text or voice answer."
            />
          )}
        </div>
      </div>
    </div>
  );
}
