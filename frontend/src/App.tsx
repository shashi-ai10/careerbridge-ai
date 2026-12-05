import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { AuthProvider, useAuth } from "./lib/auth";
import { AuthPage } from "./pages/AuthPage";
import { DashboardPage } from "./pages/DashboardPage";
import { EvidencePage } from "./pages/EvidencePage";
import { InterviewPage } from "./pages/InterviewPage";
import { JobsPage } from "./pages/JobsPage";
import { LearningPage } from "./pages/LearningPage";
import { PerformancePage } from "./pages/PerformancePage";
import { TrustPage } from "./pages/TrustPage";

function ProtectedRoute({
  children,
  roles,
}: {
  children: React.ReactNode;
  roles?: Array<"student" | "mentor" | "admin">;
}) {
  const { user, loading } = useAuth();
  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-[#5A6270]">Loading…</div>;
  }
  if (!user) {
    return <Navigate to="/" replace />;
  }
  if (roles && !roles.includes(user.role)) {
    return <Navigate to={user.role === "mentor" ? "/mentor" : "/dashboard"} replace />;
  }
  return <AppShell>{children}</AppShell>;
}

function AppRoutes() {
  const { user, loading } = useAuth();
  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-[#5A6270]">Loading…</div>;
  }
  return (
    <Routes>
      <Route
        path="/"
        element={
          user ? <Navigate to={user.role === "mentor" ? "/mentor" : "/dashboard"} replace /> : <AuthPage />
        }
      />
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute roles={["student"]}>
            <DashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/evidence"
        element={
          <ProtectedRoute roles={["student"]}>
            <EvidencePage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/jobs"
        element={
          <ProtectedRoute roles={["student"]}>
            <JobsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/learning"
        element={
          <ProtectedRoute roles={["student"]}>
            <LearningPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/interview"
        element={
          <ProtectedRoute roles={["student"]}>
            <InterviewPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/performance"
        element={
          <ProtectedRoute roles={["student"]}>
            <PerformancePage />
          </ProtectedRoute>
        }
      />
      <Route path="/mentor" element={<Navigate to="/dashboard" replace />} />
      <Route
        path="/trust"
        element={
          <ProtectedRoute>
            <TrustPage />
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}
