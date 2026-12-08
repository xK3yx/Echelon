"use client";

import * as React from "react";
import { Upload, CheckCircle, XCircle, Loader2 } from "lucide-react";

import { api, ApiError } from "@/lib/api";
import type { ExtractedProfile } from "@/lib/types";
import { cn } from "@/lib/utils";

// ── Error reason → human-readable message ───────────────────────────────────

const REASON_MESSAGES: Record<string, string> = {
  file_too_large:
    "File is too large (max 5 MB). Please compress or trim your resume and try again.",
  unsupported_type:
    "Unsupported file type. Please upload a PDF, DOCX, or plain-text (.txt) file.",
  scanned_pdf:
    "This PDF appears to be scanned with no readable text. " +
    "Upload a text-based PDF or paste your resume as a .txt file.",
  extraction_failed:
    "Couldn't parse your resume after two attempts. You can fill in the form manually.",
  no_resume_keywords:
    "This file doesn't look like a resume. Please check the file or fill in the form manually.",
  low_confidence:
    "Couldn't reliably extract your resume. Please fill in the form manually.",
};

function mapError(err: unknown): string {
  if (err instanceof ApiError) {
    // The backend embeds the reason in the message — just surface it
    return err.message;
  }
  return "Upload failed. Please try again or fill in the form manually.";
}

// ── Types ───────────────────────────────────────────────────────────────────

export interface ResumeUploadWidgetProps {
  /** Called when parsing succeeds — use to prefill form fields. */
  onParsed: (extracted: ExtractedProfile, warnings: string[]) => void;
}

type UploadState = "idle" | "uploading" | "success" | "error";

// ── Component ────────────────────────────────────────────────────────────────

export function ResumeUploadWidget({ onParsed }: ResumeUploadWidgetProps) {
  const [uploadState, setUploadState] = React.useState<UploadState>("idle");
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);
  const [isDragOver, setIsDragOver] = React.useState(false);
  const inputRef = React.useRef<HTMLInputElement>(null);

  const handleFile = React.useCallback(
    async (file: File) => {
      // Client-side guard (mirrors backend limit)
      if (file.size > 5 * 1024 * 1024) {
        setErrorMsg(REASON_MESSAGES.file_too_large);
        setUploadState("error");
        return;
      }

      setUploadState("uploading");
      setErrorMsg(null);

      try {
        const result = await api.parseResume(file);
        setUploadState("success");
        onParsed(result.extracted, result.warnings);
      } catch (err) {
        setUploadState("error");
        setErrorMsg(mapError(err));
      }
    },
    [onParsed],
  );

  const onDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  };

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleFile(file);
    // Reset so the same file can be re-selected after an error
    e.target.value = "";
  };

  // ── Success state ──────────────────────────────────────────────────────────

  if (uploadState === "success") {
    return (
      <div
        role="status"
        className="flex flex-wrap items-center gap-x-3 gap-y-2 border border-edge bg-panel px-4 py-3 text-[15px] text-ink"
      >
        <CheckCircle className="h-4 w-4 shrink-0 text-white" aria-hidden="true" />
        <span className="min-w-0 flex-1">
          Resume read. Your skills and education are filled in below: check them and adjust.
        </span>
        <button
          type="button"
          className="min-h-11 text-[15px] text-ink underline underline-offset-4 hover:text-white"
          onClick={() => setUploadState("idle")}
        >
          Upload a different file
        </button>
      </div>
    );
  }

  // ── Drop-zone ──────────────────────────────────────────────────────────────

  const open = () => inputRef.current?.click();

  return (
    <div className="space-y-2">
      <div
        role="button"
        tabIndex={0}
        aria-label="Upload resume file"
        aria-describedby="resume-help"
        aria-busy={uploadState === "uploading" || undefined}
        className={cn(
          "flex cursor-pointer select-none items-center gap-4 border border-dashed px-4 py-4",
          isDragOver ? "border-white bg-panel" : "border-edge hover:border-white hover:bg-panel",
        )}
        onClick={open}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            open();
          }
        }}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragOver(true);
        }}
        onDragLeave={() => setIsDragOver(false)}
        onDrop={onDrop}
      >
        <input
          ref={inputRef}
          type="file"
          tabIndex={-1}
          aria-hidden="true"
          accept=".pdf,.docx,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain"
          className="sr-only"
          onChange={onFileChange}
        />

        {uploadState === "uploading" ? (
          <>
            <Loader2 className="h-5 w-5 shrink-0 text-white motion-safe:animate-spin" aria-hidden="true" />
            <p role="status" className="text-[15px] text-ink">
              Reading your resume…
            </p>
          </>
        ) : (
          <>
            <Upload className="h-5 w-5 shrink-0 text-ink-2" aria-hidden="true" />
            <div>
              <p className="text-[15px] font-medium text-white">
                Import from a resume <span className="font-normal text-ink-2">(optional)</span>
              </p>
              <p id="resume-help" className="text-[13px] text-ink-2">
                PDF, DOCX or TXT, up to 5 MB. Drop it here or choose a file. It fills in your
                skills and education.
              </p>
            </div>
          </>
        )}
      </div>

      {uploadState === "error" && errorMsg && (
        <p role="alert" className="flex items-start gap-2 text-[15px] text-ink">
          <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-white" aria-hidden="true" />
          <span>{errorMsg}</span>
        </p>
      )}
    </div>
  );
}
