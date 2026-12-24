import type {
  CareerResult,
  ChatHistoryResponse,
  ChatMessage,
  Openings,
  PathStep,
  ProfileCreate,
  ProfileRead,
  RecommendationPublic,
  Questionnaire,
  RecommendationRead,
  ResumeParseResponse,
  Routes,
  SteerAction,
} from "@/lib/types";
import { wakeFetch } from "@/lib/wake";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await wakeFetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
    ...init,
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({})) as {
      error?: { code?: string; message?: string };
    };
    throw new ApiError(
      res.status,
      body.error?.code ?? "UNKNOWN_ERROR",
      body.error?.message ?? `HTTP ${res.status}`,
    );
  }

  return res.json() as Promise<T>;
}

export const api = {
  createProfile: (data: ProfileCreate) =>
    request<ProfileRead>("/profiles", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  getProfile: (id: string) => request<ProfileRead>(`/profiles/${id}`),

  getQuestionnaire: () => request<Questionnaire>("/profiles/questionnaire"),

  createRecommendation: (profileId: string, refresh = false) =>
    request<RecommendationRead>("/recommendations", {
      method: "POST",
      body: JSON.stringify({ profile_id: profileId, refresh }),
    }),

  getRecommendation: (id: string) =>
    request<RecommendationRead>(`/recommendations/${id}`),

  steer: (id: string, code: string, action: SteerAction) =>
    request<RecommendationRead>(`/recommendations/${id}/steer`, {
      method: "POST",
      body: JSON.stringify({ code, action }),
    }),

  /** One career's card; for a reserve career past the "more" cards it is built on demand. */
  getCareer: (id: string, code: string) =>
    request<CareerResult>(
      `/recommendations/${id}/careers/${encodeURIComponent(code)}`,
    ),

  /** Built on demand by the backend, so the first call can be slow. */
  getPath: (id: string, code: string) =>
    request<PathStep[]>(
      `/recommendations/${id}/careers/${encodeURIComponent(code)}/path`,
    ),

  /** How people usually get into a career, from O*NET data. Deterministic and cached. */
  getRoutes: (code: string) =>
    request<Routes>(`/careers/${encodeURIComponent(code)}/routes`),

  /** Job-site links for a career. Links only: nothing about the person is sent. */
  getOpenings: (code: string) =>
    request<Openings>(`/careers/${encodeURIComponent(code)}/openings`),

  shareRecommendation: (id: string) =>
    request<RecommendationRead>(`/recommendations/${id}/share`, { method: "POST" }),

  /** Read by the share id from `shareRecommendation`, never the recommendation id. */
  getPublicRecommendation: (shareId: string) =>
    request<RecommendationPublic>(
      `/recommendations/public/${encodeURIComponent(shareId)}`,
    ),

  /** Vantage chatbot — list messages for a recommendation. */
  getChatHistory: (recommendationId: string) =>
    request<ChatHistoryResponse>(`/chat/${recommendationId}/messages`),

  /** Vantage chatbot — send a message with optional attachment. `careerCode` scopes it to
   * the career being viewed (its Routes go into Vantage's context). */
  sendChatMessage: async (
    recommendationId: string,
    message: string,
    file?: File | null,
    careerCode?: string,
  ): Promise<ChatMessage> => {
    const form = new FormData();
    form.append("message", message);
    if (file) form.append("file", file);
    if (careerCode) form.append("career_code", careerCode);
    const res = await wakeFetch(
      `${API_BASE}/chat/${recommendationId}/messages`,
      { method: "POST", body: form },
    );
    if (!res.ok) {
      const body = (await res.json().catch(() => ({}))) as {
        error?: { code?: string; message?: string };
        detail?: { code?: string; message?: string } | string;
      };
      const err = body.error ?? body.detail;
      const code = typeof err === "object" ? err?.code : undefined;
      const msg = typeof err === "object" ? err?.message : (err as string);
      throw new ApiError(res.status, code ?? "UNKNOWN_ERROR", msg ?? `HTTP ${res.status}`);
    }
    return res.json() as Promise<ChatMessage>;
  },

  /** Multipart upload — does not go through the JSON `request` helper. */
  parseResume: async (file: File): Promise<ResumeParseResponse> => {
    const form = new FormData();
    form.append("file", file);
    const res = await wakeFetch(`${API_BASE}/resume/parse`, {
      method: "POST",
      body: form,
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({})) as {
        error?: { code?: string; message?: string };
      };
      throw new ApiError(
        res.status,
        body.error?.code ?? "UNKNOWN_ERROR",
        body.error?.message ?? `HTTP ${res.status}`,
      );
    }
    return res.json() as Promise<ResumeParseResponse>;
  },
};
