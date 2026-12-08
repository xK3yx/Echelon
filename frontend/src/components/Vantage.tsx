"use client";

/**
 * Vantage — floating career-counsellor chatbot.
 *
 * Mounts on the results page. Holds a persistent conversation tied to a
 * recommendation_id. Supports text messages plus PDF / DOCX / TXT / image
 * attachments. Conversation is server-persisted so refresh/reload restores
 * full history.
 */

import * as React from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  MessageCircle,
  Send,
  Paperclip,
  X,
  Loader2,
  FileText,
  Image as ImageIcon,
  AlertCircle,
} from "lucide-react";

import { api, ApiError } from "@/lib/api";
import type { ChatMessage, AttachmentKind } from "@/lib/types";
import { cn } from "@/lib/utils";
import ReactMarkdown from "react-markdown";

const MAX_FILE_SIZE_MB = 10;
const ALLOWED_MIME_PREFIXES = ["application/pdf", "application/vnd.", "text/plain", "image/"];

interface VantageProps {
  recommendationId: string;
  /** Controlled open state (the phone bar's "Ask Vantage" opens it). */
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  /** Show the floating launcher while closed. Off where another control opens Vantage. */
  launcher?: boolean;
  /** Scopes Vantage to one career (R4): its code goes with each message, so that career's
   * Routes are in Vantage's context. Set on the career detail page. */
  careerCode?: string;
  careerTitle?: string;
}

export function Vantage({
  recommendationId,
  open: openProp,
  onOpenChange,
  launcher = true,
  careerCode,
  careerTitle,
}: VantageProps) {
  const [ownOpen, setOwnOpen] = React.useState(false);
  const open = openProp ?? ownOpen;
  const setOpen = (next: boolean) => {
    if (openProp === undefined) setOwnOpen(next);
    onOpenChange?.(next);
  };
  const [draft, setDraft] = React.useState("");
  const [attachment, setAttachment] = React.useState<File | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const fileInputRef = React.useRef<HTMLInputElement>(null);
  const scrollRef = React.useRef<HTMLDivElement>(null);
  const qc = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ["chat", recommendationId],
    queryFn: () => api.getChatHistory(recommendationId),
    enabled: open,
  });

  const messages = data?.messages ?? [];

  const sendMutation = useMutation({
    mutationFn: () =>
      api.sendChatMessage(recommendationId, draft.trim(), attachment, careerCode),
    onSuccess: () => {
      setDraft("");
      setAttachment(null);
      setError(null);
      qc.invalidateQueries({ queryKey: ["chat", recommendationId] });
    },
    onError: (err) => {
      setError(
        err instanceof ApiError
          ? err.message
          : "Couldn't send message — please try again.",
      );
    },
  });

  // Auto-scroll the message list to the bottom whenever it grows
  React.useEffect(() => {
    if (!scrollRef.current) return;
    scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages.length, sendMutation.isPending]);

  const handleFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    if (f.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
      setError(`File exceeds ${MAX_FILE_SIZE_MB} MB limit.`);
      e.target.value = "";
      return;
    }
    if (!ALLOWED_MIME_PREFIXES.some((p) => f.type.startsWith(p))) {
      setError("Unsupported file type. Use PDF, DOCX, TXT, or an image.");
      e.target.value = "";
      return;
    }
    setAttachment(f);
    setError(null);
    e.target.value = "";
  };

  const handleSend = () => {
    if (!draft.trim() && !attachment) return;
    if (sendMutation.isPending) return;
    setError(null);
    sendMutation.mutate();
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  // ── Closed state — floating action button ────────────────────────────────
  if (!open) {
    if (!launcher) return null;
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Open Vantage career assistant"
        className="fixed bottom-[calc(1.5rem+env(safe-area-inset-bottom))] right-[calc(1.5rem+env(safe-area-inset-right))] z-40 flex h-12 items-center gap-2 border border-edge bg-panel px-4 text-white hover:border-white"
      >
        <MessageCircle className="h-4 w-4" aria-hidden="true" />
        <span className="text-[14px] font-bold">Ask Vantage</span>
      </button>
    );
  }

  // ── Open state — chat panel ──────────────────────────────────────────────
  return (
    <div
      className={cn(
        "fixed bottom-[calc(1rem+env(safe-area-inset-bottom))] right-[calc(1rem+env(safe-area-inset-right))] z-40 sm:bottom-[calc(1.5rem+env(safe-area-inset-bottom))] sm:right-[calc(1.5rem+env(safe-area-inset-right))]",
        "flex flex-col w-[min(420px,calc(100vw-2rem-env(safe-area-inset-left)-env(safe-area-inset-right)))] h-[560px] max-h-[80vh]",
        "border border-edge bg-panel text-ink",
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between border-b border-rule py-2 pl-4 pr-1">
        <div>
          <p className="font-serif text-[22px] font-semibold leading-tight text-white">Vantage</p>
          <p className="text-[13px] text-ink-2">
            {careerTitle ? `Career assistant · ${careerTitle}` : "Career assistant"}
          </p>
        </div>
        <button
          type="button"
          onClick={() => setOpen(false)}
          className="inline-flex h-11 w-11 shrink-0 items-center justify-center text-ink-2 hover:text-white"
          aria-label="Close Vantage"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {/* Messages */}
      <div ref={scrollRef} className="flex-1 space-y-4 overflow-y-auto px-4 py-4">
        {isLoading && messages.length === 0 && (
          <p role="status" className="py-10 text-center text-[15px] text-ink-2">
            Loading…
          </p>
        )}

        {!isLoading && messages.length === 0 && (
          <div className="py-2">
            <p className="font-serif text-[20px] font-semibold text-white">Hi, I&apos;m Vantage.</p>
            <p className="mt-1 text-[15px] leading-normal text-ink-2">
              Ask me anything about your career matches — why you got them, what to learn first,
              or attach your CV / a screenshot for deeper feedback.
            </p>
            <div className="mt-4 space-y-2">
              {(careerTitle
                ? [
                    `Why does ${careerTitle} fit me?`,
                    "How do people usually get into this career?",
                    "What should I learn first to close the gap?",
                  ]
                : [
                    "Why was my top match ranked first?",
                    "What should I learn first to close the gaps?",
                    "Compare my top 3 careers.",
                  ]
              ).map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setDraft(s)}
                  className="flex min-h-11 w-full items-center border border-edge px-3 py-2 text-left text-[14px] text-ink hover:border-white hover:text-white"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m) => (
          <Bubble key={m.id} message={m} />
        ))}

        {sendMutation.isPending && (
          <div className="flex items-start gap-2">
            <p role="status" className="flex items-center gap-2 text-[15px] text-ink-2">
              <Loader2 className="h-3.5 w-3.5 motion-safe:animate-spin" aria-hidden="true" />
              Thinking…
            </p>
          </div>
        )}
      </div>

      {/* Input area */}
      <div className="border-t border-rule p-3">
        {error && (
          <p role="alert" className="mb-2 flex items-start gap-2 text-[14px] text-white">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </p>
        )}

        {attachment && (
          <div className="mb-2 flex items-center justify-between gap-2 border border-edge pl-2.5 text-[13px]">
            <div className="flex items-center gap-1.5 min-w-0">
              {attachment.type.startsWith("image/") ? (
                <ImageIcon className="h-3.5 w-3.5 shrink-0 text-ink-2" aria-hidden="true" />
              ) : (
                <FileText className="h-3.5 w-3.5 shrink-0 text-ink-2" aria-hidden="true" />
              )}
              <span className="truncate text-ink">{attachment.name}</span>
              <span className="shrink-0 text-ink-2">
                ({(attachment.size / 1024).toFixed(0)} KB)
              </span>
            </div>
            <button
              type="button"
              onClick={() => setAttachment(null)}
              className="inline-flex h-11 w-11 shrink-0 items-center justify-center text-ink-2 hover:text-white"
              aria-label="Remove attachment"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        )}

        <div className="flex items-end gap-1.5">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.txt,.png,.jpg,.jpeg,.webp,.gif,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain,image/*"
            className="sr-only"
            onChange={handleFile}
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex h-11 w-11 shrink-0 items-center justify-center text-ink-2 hover:text-white disabled:opacity-50"
            aria-label="Attach a file"
            disabled={sendMutation.isPending}
          >
            <Paperclip className="h-4 w-4" aria-hidden="true" />
          </button>
          <textarea
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={careerTitle ? `Ask about ${careerTitle}…` : "Ask about your matches…"}
            rows={1}
            className={cn(
              "flex-1 resize-none border border-edge bg-transparent px-3 py-2.5",
              "text-[15px] text-ink placeholder:text-ink-2",
              "max-h-32 min-h-11",
            )}
            disabled={sendMutation.isPending}
          />
          <button
            type="button"
            onClick={handleSend}
            disabled={sendMutation.isPending || (!draft.trim() && !attachment)}
            className={cn(
              "inline-flex h-11 w-11 shrink-0 items-center justify-center",
              "bg-white text-ground hover:bg-ink",
              "disabled:cursor-not-allowed disabled:opacity-50",
            )}
            aria-label="Send message"
          >
            {sendMutation.isPending ? (
              <Loader2 className="h-4 w-4 motion-safe:animate-spin" aria-hidden="true" />
            ) : (
              <Send className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>
        <p className="mt-2 text-[13px] text-ink-2">
          Vantage uses AI — replies are estimates, not career advice.
        </p>
      </div>
    </div>
  );
}

// ── Bubble ────────────────────────────────────────────────────────────────────

function Bubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";
  const kind = message.attachment_kind as AttachmentKind | null;

  return (
    <div className={cn("flex", isUser ? "justify-end" : "justify-start")}>
      <div
        className={cn(
          "max-w-[85%] break-words text-[15px] leading-normal",
          isUser && "whitespace-pre-wrap",
          isUser ? "border border-edge bg-ground px-3 py-2 text-white" : "text-ink",
        )}
      >
        {kind && message.attachment_name && (
          <div
            className={cn(
              "mb-1.5 flex items-center gap-1.5 border-b border-rule pb-1.5 text-[13px] font-medium text-ink-2",
            )}
          >
            {kind === "image" ? (
              <ImageIcon className="h-3 w-3" aria-hidden="true" />
            ) : (
              <FileText className="h-3 w-3" aria-hidden="true" />
            )}
            <span className="truncate">{message.attachment_name}</span>
          </div>
        )}
        {isUser ? message.content : <AssistantMarkdown text={message.content} />}
      </div>
    </div>
  );
}

// Assistant replies often use markdown (bold, lists). react-markdown renders
// it without allowing raw HTML, so model output can't inject markup.
function AssistantMarkdown({ text }: { text: string }) {
  return (
    <ReactMarkdown
      components={{
        p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
        ul: ({ children }) => <ul className="list-disc pl-4 mb-2 last:mb-0 space-y-1">{children}</ul>,
        ol: ({ children }) => <ol className="list-decimal pl-4 mb-2 last:mb-0 space-y-1">{children}</ol>,
        strong: ({ children }) => <strong className="font-bold text-white">{children}</strong>,
        h1: ({ children }) => <p className="mb-1 font-bold text-white">{children}</p>,
        h2: ({ children }) => <p className="mb-1 font-bold text-white">{children}</p>,
        h3: ({ children }) => <p className="mb-1 font-bold text-white">{children}</p>,
        a: ({ children, href }) => (
          <a href={href} target="_blank" rel="noopener noreferrer" className="text-ink underline underline-offset-4 hover:text-white">
            {children}
          </a>
        ),
        code: ({ children }) => <code className="bg-ground px-1 text-[13px]">{children}</code>,
      }}
    >
      {text}
    </ReactMarkdown>
  );
}
