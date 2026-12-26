"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  Brain,
  CheckCircle2,
  ImagePlus,
  Info,
  Loader2,
  RefreshCw,
  Send,
  ShieldCheck,
  X,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import { apiFetch, uploadWithProgress } from "@/lib/api";

const ALLOWED_IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_IMAGE_BYTES = 5 * 1024 * 1024;

const MESSAGE_MARKDOWN_COMPONENTS = {
  p: ({ children }) => (
    <p className="my-2 leading-7 first:mt-0 last:mb-0">{children}</p>
  ),
  h1: ({ children }) => (
    <h3 className="mb-2 mt-4 text-lg font-bold text-[#111111] first:mt-0">
      {children}
    </h3>
  ),
  h2: ({ children }) => (
    <h3 className="mb-2 mt-4 text-base font-bold text-[#111111] first:mt-0">
      {children}
    </h3>
  ),
  h3: ({ children }) => (
    <h4 className="mb-1.5 mt-3 text-sm font-bold text-[#111111] first:mt-0">
      {children}
    </h4>
  ),
  ul: ({ children }) => (
    <ul className="my-2 list-disc space-y-1.5 pl-5 marker:text-[#E9432E]">
      {children}
    </ul>
  ),
  ol: ({ children }) => (
    <ol className="my-2 list-decimal space-y-1.5 pl-5 marker:font-semibold marker:text-[#E9432E]">
      {children}
    </ol>
  ),
  li: ({ children }) => <li className="pl-1 leading-6">{children}</li>,
  strong: ({ children }) => (
    <strong className="font-semibold text-[#111111]">{children}</strong>
  ),
  em: ({ children }) => <em className="text-[#555555]">{children}</em>,
  a: ({ href, children }) => (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="font-semibold text-[#D83B29] underline decoration-[#E9432E]/40 underline-offset-2 hover:text-[#FF6333]"
    >
      {children}
    </a>
  ),
  blockquote: ({ children }) => (
    <blockquote className="my-3 border-l-2 border-[#E9432E] pl-3 text-[#555555]">
      {children}
    </blockquote>
  ),
  code: ({ children }) => (
    <code className="rounded bg-[#F4D8CC]/60 px-1.5 py-0.5 font-mono text-[0.9em] text-[#A52A1C]">
      {children}
    </code>
  ),
  pre: ({ children }) => (
    <pre className="my-3 overflow-x-auto rounded-xl bg-[#111111] p-3 text-xs text-white">
      {children}
    </pre>
  ),
  hr: () => <hr className="my-3 border-black/10" />,
};

const EXAMPLE_PROMPTS = [
  "Find a cardiologist in Dhanmondi.",
  "ঢাকায় O+ রক্তের ডোনার খুঁজে দাও।",
  "Open image analysis.",
  "What should I do for a mild headache?",
];

export default function ChatbotPage() {
  const [messages, setMessages] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [chatInput, setChatInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [statusMessage, setStatusMessage] = useState("");
  const [emergencyNotice, setEmergencyNotice] = useState(false);
  const [suggestedRoute, setSuggestedRoute] = useState(null);
  const [selectedImage, setSelectedImage] = useState(null);
  const [imagePreviewUrl, setImagePreviewUrl] = useState("");
  const [uploadProgress, setUploadProgress] = useState(0);
  const [capabilities, setCapabilities] = useState(null);
  const fileInputRef = useRef(null);
  const textareaRef = useRef(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    let active = true;
    async function loadInitial() {
      try {
        const [historyData, capsData] = await Promise.all([
          apiFetch("/api/chat/history"),
          apiFetch("/api/chat/capabilities").catch(() => null),
        ]);
        if (active) {
          setMessages(historyData || []);
          setCapabilities(capsData);
        }
      } catch (err) {
        if (active) setError(err.message || "Could not load chat history.");
      } finally {
        if (active) setLoadingHistory(false);
      }
    }
    loadInitial();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    return () => {
      if (imagePreviewUrl) URL.revokeObjectURL(imagePreviewUrl);
    };
  }, [imagePreviewUrl]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [chatInput]);

  function clearSelectedImage() {
    if (imagePreviewUrl) URL.revokeObjectURL(imagePreviewUrl);
    setSelectedImage(null);
    setImagePreviewUrl("");
    setUploadProgress(0);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  function handleImageSelect(event) {
    const file = event.target.files?.[0];
    setError("");
    setStatusMessage("");
    if (!file) return;

    if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
      setError("Unsupported image format. Please select a JPG, JPEG, PNG, or WebP file.");
      if (fileInputRef.current) fileInputRef.current.value = "";
      return;
    }

    if (file.size > MAX_IMAGE_BYTES) {
      setError("Image exceeds the 5 MB size limit. Please choose a smaller image.");
      if (fileInputRef.current) fileInputRef.current.value = "";
      return;
    }

    if (imagePreviewUrl) URL.revokeObjectURL(imagePreviewUrl);
    setSelectedImage(file);
    setImagePreviewUrl(URL.createObjectURL(file));
    setUploadProgress(0);
  }

  async function submitMessage(overrideText) {
    const trimmed = (overrideText ?? chatInput).trim();
    const hasImage = Boolean(selectedImage) && overrideText === undefined;
    if ((!trimmed && !hasImage) || sending) return;

    setError("");
    setStatusMessage("");
    setSending(true);
    try {
      let data;
      if (hasImage) {
        const formData = new FormData();
        formData.append("file", selectedImage);
        formData.append("message", trimmed);
        setUploadProgress(1);
        data = await uploadWithProgress("/api/chat/image", formData, (percent) => {
          setUploadProgress(percent);
        });
        clearSelectedImage();
        setStatusMessage("Image observations added to your conversation.");
      } else {
        data = await apiFetch("/api/chat", {
          method: "POST",
          body: JSON.stringify({ message: trimmed }),
        });
      }
      setMessages((prev) => [...prev, data.user_message, data.assistant_message]);
      setEmergencyNotice(Boolean(data.emergency_notice));
      setSuggestedRoute(data.suggested_route || null);
      if (overrideText === undefined) setChatInput("");
    } catch (err) {
      setError(
        err.message || "Could not reach the AI Healthcare Assistant. Please try again."
      );
    } finally {
      setSending(false);
      setUploadProgress(0);
    }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    await submitMessage();
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submitMessage();
    }
  }

  return (
    <div className="mx-auto flex h-[calc(100dvh-7.5rem)] sm:h-[calc(100dvh-8.75rem)] lg:h-[calc(100dvh-9.5rem)] min-h-[420px] w-full max-w-[840px] flex-col">
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-[1.5rem] sm:rounded-[2rem] bg-[#FFFFFF] p-4 sm:p-6 lg:p-8 shadow-sm ring-1 ring-black/5">
        {/* Header */}
        <div className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-black/5 pb-4">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#F4D8CC] text-[#E9432E]">
              <Brain className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <h2 className="font-editorial text-xl sm:text-2xl font-bold uppercase text-[#111111]">
                AI Healthcare Assistant
              </h2>
              <p className="text-xs text-[#666666]">
                Ask health questions, attach an injury photo, or search doctors &amp; blood donors
              </p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F8F7F4] px-3 py-1.5 text-[11px] font-medium text-[#666666]">
            <ShieldCheck className="h-3.5 w-3.5 text-[#E9432E]" aria-hidden="true" />
            Not a medical diagnosis
          </span>
        </div>

        {/* Example Prompts */}
        <div className="mt-3 flex shrink-0 flex-wrap gap-2">
          {EXAMPLE_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              disabled={sending}
              onClick={() => submitMessage(prompt)}
              className="rounded-full border border-black/10 bg-[#F8F7F4] px-3 py-1 text-[11px] font-medium text-[#111111] transition-colors hover:border-[#E9432E] hover:text-[#E9432E] disabled:opacity-50"
            >
              {prompt}
            </button>
          ))}
        </div>

        {/* Emergency Notice */}
        {emergencyNotice && (
          <div
            role="alert"
            className="mt-3 flex items-start gap-3 rounded-2xl border border-[#E9432E] bg-[#E9432E]/10 p-4 text-xs font-medium text-[#111111]"
          >
            <AlertTriangle className="h-5 w-5 shrink-0 text-[#E9432E]" />
            <span>
              Potentially urgent symptoms detected. Please call your local
              emergency number or go to the nearest hospital emergency
              department immediately.
            </span>
          </div>
        )}

        {/* Messages */}
        <div className="mt-4 min-h-0 flex-1 space-y-3 overflow-y-auto pr-1">
          {loadingHistory ? (
            <div className="flex items-center gap-2 text-sm text-[#666666]">
              <Loader2 className="h-4 w-4 animate-spin text-[#E9432E]" />
              Loading your conversation...
            </div>
          ) : messages.length === 0 ? (
            <div className="rounded-2xl bg-[#F8F7F4] p-5 text-sm leading-relaxed text-[#666666]">
              Try asking a health question or clicking one of the quick commands
              above to search doctors, find blood donors, or open image analysis.
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex items-end gap-2 ${
                  msg.sender === "user" ? "justify-end" : "justify-start"
                }`}
              >
                {msg.sender !== "user" && (
                  <span
                    aria-label="MediNexa AI"
                    className="mb-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#F4D8CC] text-[#E9432E]"
                  >
                    <Brain className="h-4 w-4" aria-hidden="true" />
                  </span>
                )}
                <div
                  className={`max-w-[88%] ${
                    msg.sender === "user"
                      ? "rounded-2xl rounded-br-md bg-[#E9432E] px-4 py-3 text-sm leading-6 text-white shadow-sm shadow-[#E9432E]/15"
                      : "min-w-0"
                  }`}
                >
                  {msg.sender !== "user" && (
                    <p className="mb-1.5 px-1 text-[10px] font-bold uppercase tracking-[0.14em] text-[#E9432E]">
                      MediNexa AI
                      <span className="ml-2 font-medium tracking-normal text-[#888888]">
                        Health assistant
                      </span>
                    </p>
                  )}
                  <div
                    className={
                      msg.sender === "user"
                        ? ""
                        : "rounded-2xl rounded-bl-md border border-black/5 bg-gradient-to-br from-white to-[#F8F7F4] px-5 py-4 text-sm text-[#222222] shadow-sm sm:px-6"
                    }
                  >
                    {msg.sender === "user" ? (
                      <p className="whitespace-pre-wrap">{msg.message}</p>
                    ) : (
                      <ReactMarkdown components={MESSAGE_MARKDOWN_COMPONENTS}>
                        {msg.message}
                      </ReactMarkdown>
                    )}
                  </div>
                </div>
              </div>
            ))
          )}

          {suggestedRoute && (
            <div className="flex justify-start">
              <Link
                href={suggestedRoute}
                className="inline-flex items-center gap-2 rounded-full bg-[#111111] px-5 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#E9432E]"
              >
                Open {suggestedRoute.replace("/dashboard/", "").replace("-", " ")}
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          )}

          {sending && (
            <div className="flex justify-start" aria-live="polite">
              <div className="inline-flex items-center gap-2.5 rounded-2xl border border-black/5 bg-[#F8F7F4] px-4 py-3 text-xs font-medium text-[#666666]">
                <span className="flex items-center gap-1" aria-hidden="true">
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#E9432E] [animation-delay:-0.3s]" />
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#E9432E] [animation-delay:-0.15s]" />
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#E9432E]" />
                </span>
                <span>
                  {selectedImage
                    ? uploadProgress > 0 && uploadProgress < 100
                      ? `Uploading image (${uploadProgress}%)...`
                      : "Analyzing image..."
                    : "MediNexa AI is thinking..."}
                </span>
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Success / Status */}
        {statusMessage && (
          <div
            role="status"
            className="mt-3 flex items-center gap-2 rounded-2xl border border-emerald-600/20 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{statusMessage}</span>
          </div>
        )}

        {/* Error */}
        {error && (
          <div
            role="alert"
            className="mt-3 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 px-4 py-2.5 text-xs font-medium text-[#E9432E]"
          >
            {error}
          </div>
        )}

        {/* Image Preview */}
        {selectedImage && imagePreviewUrl && (
          <div className="mt-3 rounded-2xl border border-black/10 bg-[#F8F7F4] p-3">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex min-w-0 items-center gap-3">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={imagePreviewUrl}
                  alt={`Preview of ${selectedImage.name}`}
                  className="h-16 w-16 shrink-0 rounded-xl border border-black/10 bg-white object-cover"
                />
                <div className="min-w-0">
                  <p className="truncate text-xs font-semibold text-[#111111]">
                    {selectedImage.name}
                  </p>
                  <p className="mt-0.5 text-[11px] text-[#666666]">
                    {(selectedImage.size / 1024).toFixed(0)} KB ·{" "}
                    {selectedImage.type.replace("image/", "").toUpperCase()}
                  </p>
                  {capabilities && !capabilities.vision_enabled && (
                    <p className="mt-1 flex items-start gap-1 text-[11px] font-medium text-[#A52A1C]">
                      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span>
                        Vision model not configured yet ({capabilities.text_model} is text-only).
                        Set <code className="rounded bg-white px-1">GROQ_VISION_MODEL</code> in{" "}
                        <code className="rounded bg-white px-1">backend/.env</code> to enable image analysis.
                      </span>
                    </p>
                  )}
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <button
                  type="button"
                  disabled={sending}
                  onClick={() => fileInputRef.current?.click()}
                  className="inline-flex items-center gap-1.5 rounded-full border border-black/10 bg-white px-3 py-1.5 text-xs font-semibold text-[#111111] transition-colors hover:border-[#E9432E] hover:text-[#E9432E] disabled:opacity-50"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Replace
                </button>
                <button
                  type="button"
                  disabled={sending}
                  onClick={clearSelectedImage}
                  aria-label="Remove attached image"
                  className="inline-flex items-center gap-1 rounded-full border border-black/10 bg-white px-3 py-1.5 text-xs font-semibold text-[#666666] transition-colors hover:border-[#E9432E] hover:text-[#E9432E] disabled:opacity-50"
                >
                  <X className="h-3.5 w-3.5" aria-hidden="true" />
                  Remove
                </button>
              </div>
            </div>
            {sending && uploadProgress > 0 && (
              <div className="mt-2.5">
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-black/10">
                  <div
                    className="h-full rounded-full bg-[#E9432E] transition-all duration-200"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            )}
          </div>
        )}

        {/* Input */}
        <form onSubmit={handleSubmit} className="mt-4 flex items-end gap-2 sm:gap-3 border-t border-black/5 pt-4">
          <input
            ref={fileInputRef}
            type="file"
            accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
            onChange={handleImageSelect}
            className="sr-only"
            aria-label="Attach injury or medical image"
          />
          <button
            type="button"
            disabled={sending}
            onClick={() => fileInputRef.current?.click()}
            aria-label={selectedImage ? "Replace attached image" : "Attach image (JPG, PNG, WebP)"}
            title="Attach image (JPG, PNG, WebP, max 5 MB)"
            className={`inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full border transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#E9432E] disabled:cursor-not-allowed disabled:opacity-50 ${
              selectedImage
                ? "border-[#E9432E] bg-[#F4D8CC]/60 text-[#E9432E]"
                : "border-black/10 bg-[#F8F7F4] text-[#111111] hover:border-[#E9432E] hover:text-[#E9432E]"
            }`}
          >
            <ImagePlus className="h-5 w-5" aria-hidden="true" />
          </button>
          <textarea
            ref={textareaRef}
            rows={1}
            value={chatInput}
            onChange={(e) => setChatInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={sending}
            placeholder={
              selectedImage
                ? "Describe the injury or symptoms (optional), then press Send..."
                : "Type your health question... (Enter to send, Shift+Enter for new line)"
            }
            aria-label="Message AI Healthcare Assistant"
            className="min-h-[44px] max-h-40 min-w-0 flex-1 resize-none overflow-y-auto rounded-2xl border border-black/10 bg-[#F8F7F4] px-3.5 py-2.5 sm:px-4 sm:py-3 text-sm leading-5 text-[#111111] placeholder:text-[#666666]/70 focus:border-[#E9432E] focus:bg-[#FFFFFF] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#E9432E]/25 disabled:opacity-60"
          />
          <button
            type="submit"
            disabled={sending || (!chatInput.trim() && !selectedImage)}
            className="inline-flex h-11 shrink-0 items-center gap-2 rounded-full bg-[#E9432E] px-4 sm:px-6 text-sm font-semibold text-white transition-all hover:bg-[#FF6333] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {sending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Send className="h-4 w-4" />
            )}
            <span className="hidden sm:inline">Send</span>
          </button>
        </form>
      </div>
    </div>
  );
}
