import type { LucideIcon } from "lucide-react";

interface KpiCardProps {
  label: string;
  value: string;
  icon: LucideIcon;
  accent?: "primary" | "success" | "accent" | "warning";
  hint?: string;
}

const ACCENT_STYLES: Record<NonNullable<KpiCardProps["accent"]>, string> = {
  primary: "bg-primary/15 text-primary-light",
  success: "bg-success/15 text-success",
  accent: "bg-accent/15 text-accent",
  warning: "bg-warning/15 text-warning",
};

export function KpiCard({ label, value, icon: Icon, accent = "primary", hint }: KpiCardProps) {
  return (
    <div className="card card-hover flex flex-col gap-4 p-6">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-muted">{label}</span>
        <span className={`rounded-xl p-2.5 ${ACCENT_STYLES[accent]}`}>
          <Icon className="h-5 w-5" strokeWidth={2} />
        </span>
      </div>
      <div className="flex items-baseline gap-2">
        <span className="text-3xl font-semibold tracking-tight text-foreground">{value}</span>
      </div>
      {hint && <span className="text-xs text-muted">{hint}</span>}
    </div>
  );
}
