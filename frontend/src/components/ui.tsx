import React from "react";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import { AlertCircle, CheckCircle2, HelpCircle, Info, Loader2 } from "lucide-react";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function BrandMark({ className = "h-8 w-8" }: { className?: string }) {
  return (
    <div
      className={cn(
        "relative flex items-center justify-center rounded-xl bg-gradient-to-br from-[#3730A3] via-[#4338CA] to-[#6366F1] text-white shadow-sm shadow-indigo-900/15",
        className
      )}
    >
      <svg viewBox="0 0 24 24" fill="none" className="h-[58%] w-[58%]" aria-hidden="true">
        <path
          d="M3.5 16.5C3.5 11.2533 7.30558 7 12 7C16.6944 7 20.5 11.2533 20.5 16.5"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
        <path
          d="M7 16.5C7 13.4624 9.23858 11 12 11C14.7614 11 17 13.4624 17 16.5"
          stroke="currentColor"
          strokeOpacity="0.65"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
        <circle cx="12" cy="4.2" r="1.4" fill="currentColor" />
      </svg>
    </div>
  );
}

export function Card({
  className,
  interactive = false,
  children,
}: {
  className?: string;
  interactive?: boolean;
  children: React.ReactNode;
}) {
  return (
    <section
      className={cn(
        "rounded-2xl border border-[#E2E8F0] bg-white shadow-[0_1px_3px_rgba(15,23,42,0.04),0_1px_2px_rgba(15,23,42,0.02)]",
        interactive &&
          "transition-all duration-200 hover:border-[#CBD5E1] hover:shadow-[0_8px_24px_-6px_rgba(15,23,42,0.08)]",
        className
      )}
    >
      {children}
    </section>
  );
}

export function Button({
  variant = "primary",
  size = "md",
  className,
  disabled,
  loading,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
  loading?: boolean;
}) {
  const variants = {
    primary:
      "bg-[#4338CA] text-white hover:bg-[#3730A3] active:scale-[0.99] border border-transparent shadow-sm shadow-indigo-900/10",
    secondary:
      "bg-white text-[#0F172A] border border-[#CBD5E1] hover:bg-[#F8FAFC] hover:border-[#94A3B8] active:scale-[0.99] shadow-[0_1px_2px_rgba(15,23,42,0.03)]",
    ghost: "bg-transparent text-[#475569] hover:bg-[#F1F5F9] hover:text-[#0F172A] border border-transparent",
    danger: "bg-[#BE123C] text-white hover:bg-[#9F1239] active:scale-[0.99] border border-transparent shadow-sm",
  };
  const sizes = {
    sm: "px-3 py-1.5 text-xs font-semibold",
    md: "px-4 py-2 text-sm font-semibold",
    lg: "px-5 py-2.5 text-sm font-semibold",
  };
  return (
    <button
      disabled={disabled || loading}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-xl transition-all duration-150 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
      {children}
    </button>
  );
}

export function VerificationBadge({ status }: { status: string }) {
  if (status === "supported" || status === "evidence_verified") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-[#A7F3D0] bg-[#ECFDF5] px-2.5 py-0.5 text-xs font-semibold text-[#047857]">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        Supported
      </span>
    );
  }
  if (status === "weakly_supported") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-[#FDE68A] bg-[#FFFBEB] px-2.5 py-0.5 text-xs font-semibold text-[#B45309]">
        <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
        Weakly Supported
      </span>
    );
  }
  if (status === "missing") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-[#FECDD3] bg-[#FFF1F2] px-2.5 py-0.5 text-xs font-semibold text-[#BE123C]">
        <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
        Missing
      </span>
    );
  }
  return (
    <span
      title="No corroborating artifact submitted yet — does not imply lack of skill."
      className="inline-flex items-center gap-1.5 rounded-full border border-[#CBD5E1] bg-[#F1F5F9] px-2.5 py-0.5 text-xs font-semibold text-[#475569]"
    >
      <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
      Unverified (No Evidence Yet)
    </span>
  );
}

export function PolicyCallout({
  title,
  children,
  tone = "info",
}: {
  title: string;
  children: React.ReactNode;
  tone?: "info" | "warning";
}) {
  const styles =
    tone === "warning"
      ? "border-[#FDE68A] bg-[#FFFBEB] text-[#78350F]"
      : "border-[#C7D2FE] bg-[#EEF2FF]/70 text-[#312E81]";
  return (
    <div className={cn("flex items-start gap-3 rounded-xl border px-4 py-3 text-xs leading-relaxed", styles)}>
      <Info className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
      <div>
        <span className="font-semibold">{title}: </span>
        {children}
      </div>
    </div>
  );
}

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  actions?: React.ReactNode;
}) {
  return (
    <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between border-b border-[#E2E8F0] pb-5">
      <div className="space-y-1.5">
        {eyebrow && (
          <div className="inline-flex items-center gap-1.5 rounded-full bg-[#EEF2FF] px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wider text-[#4338CA]">
            {eyebrow}
          </div>
        )}
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#0F172A]">{title}</h1>
        {description && <p className="text-sm text-[#475569] max-w-2xl leading-relaxed">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>}
    </header>
  );
}

export function StatTile({
  label,
  value,
  subtext,
  icon: Icon,
  tone = "default",
}: {
  label: string;
  value: string | number;
  subtext?: string;
  icon?: React.ComponentType<{ className?: string }>;
  tone?: "default" | "indigo" | "emerald" | "amber";
}) {
  const iconTones = {
    default: "bg-[#F1F5F9] text-[#475569]",
    indigo: "bg-[#EEF2FF] text-[#4338CA]",
    emerald: "bg-[#ECFDF5] text-[#047857]",
    amber: "bg-[#FFFBEB] text-[#B45309]",
  };
  return (
    <Card className="p-4 sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="text-xs font-medium text-[#64748B]">{label}</div>
          <div className="text-2xl font-bold tracking-tight text-[#0F172A]">{value}</div>
          {subtext && <div className="text-xs text-[#64748B]">{subtext}</div>}
        </div>
        {Icon && (
          <div className={cn("flex h-9 w-9 shrink-0 items-center justify-center rounded-xl", iconTones[tone])}>
            <Icon className="h-4 w-4" aria-hidden="true" />
          </div>
        )}
      </div>
    </Card>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-lg bg-[#E2E8F0]/75", className)} />;
}

export function PageSkeleton() {
  return (
    <div className="space-y-6">
      <div className="space-y-2 border-b border-[#E2E8F0] pb-5">
        <Skeleton className="h-4 w-28" />
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-4 w-96 max-w-full" />
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Skeleton className="h-28 rounded-2xl" />
        <Skeleton className="h-28 rounded-2xl" />
        <Skeleton className="h-28 rounded-2xl" />
        <Skeleton className="h-28 rounded-2xl" />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Skeleton className="h-72 rounded-2xl" />
        <Skeleton className="h-72 rounded-2xl" />
      </div>
    </div>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] px-6 py-12 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white border border-[#E2E8F0] text-[#4338CA] shadow-xs mb-4">
        <Icon className="h-5 w-5" aria-hidden="true" />
      </div>
      <h3 className="text-sm font-semibold text-[#0F172A]">{title}</h3>
      <p className="mt-1.5 max-w-md text-xs text-[#64748B] leading-relaxed">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}
