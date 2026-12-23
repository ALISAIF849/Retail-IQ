"use client";

import { useState } from "react";
import { Loader2, Send, Sparkles, X } from "lucide-react";
import { askAssistant } from "@/lib/api";
import type { AssistantAskResponse } from "@/lib/types";

const SUGGESTIONS = [
  "What are the top 3 product categories by revenue?",
  "Which store had the highest sales last month?",
  "What is our average order value?",
];

export function AskAI() {
  const [open, setOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [answer, setAnswer] = useState<AssistantAskResponse | null>(null);

  async function ask(q: string) {
    if (!q.trim() || loading) return;
    setLoading(true);
    setError(null);
    try {
      setAnswer(await askAssistant(q));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
      setAnswer(null);
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="fixed bottom-6 right-6 z-40 flex items-center gap-2 rounded-full bg-gradient-to-br from-primary to-accent px-5 py-3 text-sm font-medium text-white shadow-lg shadow-primary/30 transition-transform hover:scale-105"
      >
        <Sparkles className="h-4 w-4" />
        Ask AI
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/50 backdrop-blur-sm">
          <div className="card flex h-full w-full max-w-lg flex-col rounded-none border-l border-border sm:rounded-l-2xl">
            <div className="flex items-center justify-between border-b border-border px-5 py-4">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-primary-light" />
                <h2 className="text-sm font-semibold">Ask RetailIQ</h2>
              </div>
              <button
                onClick={() => setOpen(false)}
                className="rounded-lg p-1.5 text-muted hover:bg-surface-hover hover:text-foreground"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto px-5 py-4">
              {!answer && !loading && !error && (
                <div className="flex flex-col gap-3">
                  <p className="text-sm text-muted">
                    Ask a question about sales, products, or stores in plain English — it&apos;s
                    answered by generating and running real SQL against the warehouse.
                  </p>
                  <div className="flex flex-col gap-2">
                    {SUGGESTIONS.map((s) => (
                      <button
                        key={s}
                        onClick={() => {
                          setQuestion(s);
                          ask(s);
                        }}
                        className="card-hover card rounded-xl px-3 py-2 text-left text-sm text-foreground"
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {loading && (
                <div className="flex items-center gap-2 text-sm text-muted">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Thinking...
                </div>
              )}

              {error && (
                <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
                  {error}
                </div>
              )}

              {answer && !loading && (
                <div className="flex flex-col gap-4">
                  <p className="text-sm font-medium text-foreground">{answer.question}</p>
                  <p className="rounded-xl border border-border bg-surface-hover px-4 py-3 text-sm text-foreground">
                    {answer.insight}
                  </p>
                  <details className="text-xs text-muted">
                    <summary className="cursor-pointer select-none text-primary-light">
                      View generated SQL &amp; raw result
                    </summary>
                    <pre className="mt-2 overflow-x-auto rounded-lg border border-border bg-background p-3 font-mono text-[11px] text-muted">
                      {answer.sql}
                    </pre>
                    <pre className="mt-2 overflow-x-auto rounded-lg border border-border bg-background p-3 font-mono text-[11px] text-muted">
                      {JSON.stringify(answer.result, null, 2)}
                    </pre>
                  </details>
                </div>
              )}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                ask(question);
              }}
              className="flex items-center gap-2 border-t border-border px-4 py-3"
            >
              <input
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="e.g. What were our top products last quarter?"
                className="flex-1 rounded-lg border border-border bg-surface-hover px-3 py-2 text-sm text-foreground outline-none focus:border-primary"
              />
              <button
                type="submit"
                disabled={loading || !question.trim()}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary text-white disabled:opacity-40"
              >
                <Send className="h-4 w-4" />
              </button>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
