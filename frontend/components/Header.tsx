import { LayoutDashboard } from "lucide-react";

export function Header() {
  return (
    <header className="border-b border-border/60">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-5 sm:px-10">
        <div className="flex items-center gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-primary to-accent">
            <LayoutDashboard className="h-5 w-5 text-white" strokeWidth={2.2} />
          </span>
          <div>
            <h1 className="text-lg leading-none font-semibold tracking-tight">
              Retail<span className="gradient-text">IQ</span>
            </h1>
            <p className="text-xs text-muted">Enterprise Retail Intelligence</p>
          </div>
        </div>
        <div className="flex items-center gap-2 rounded-full border border-border px-3 py-1.5 text-xs text-muted">
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-success" />
          Live data
        </div>
      </div>
    </header>
  );
}
