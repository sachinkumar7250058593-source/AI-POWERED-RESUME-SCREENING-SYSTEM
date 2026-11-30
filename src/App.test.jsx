import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App.jsx";

const account = {
  id: "user-1",
  name: "Test User",
  email: "user@example.com",
  created_at: "2026-11-30T00:00:00Z",
};

function response(status, body) {
  return { ok: status >= 200 && status < 300, status, json: async () => body };
}

function mockAuthenticatedApi(analysis = null) {
  vi.stubGlobal("fetch", vi.fn(async (url) => {
    const path = String(url);
    if (path.endsWith("/api/auth/me")) return response(401, { detail: "Sign in to access this resource." });
    if (path.endsWith("/api/auth/register")) return response(201, account);
    if (path.endsWith("/api/auth/login")) return response(200, account);
    if (path.endsWith("/api/auth/logout")) return response(204, null);
    if (path.endsWith("/api/history")) return response(200, []);
    if (path.endsWith("/api/preferences")) return response(200, { default_job_title: "" });
    if (path.endsWith("/api/analyses") && analysis) return response(201, analysis);
    throw new Error(`Unexpected request: ${path}`);
  }));
}

async function createTestAccount() {
  expect(await screen.findByRole("heading", { name: /make your resume interview-ready with ai/i })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /analyze my resume/i }));
  expect(await screen.findByRole("heading", { name: /create your account/i })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText(/full name/i), { target: { value: account.name } });
  fireEvent.change(screen.getByLabelText(/email address/i), { target: { value: account.email } });
  fireEvent.change(screen.getByLabelText(/password/i), { target: { value: "a-long-test-password" } });
  fireEvent.click(screen.getByRole("button", { name: /create account/i }));
  expect(await screen.findByRole("heading", { name: /a stronger next move starts here/i })).toBeInTheDocument();
}

describe("ResumeAI landing experience", () => {
  beforeEach(() => { vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline"))); });

  it("shows the product promise and clear privacy note", async () => {
    render(<App />);
    expect(await screen.findByRole("heading", { name: /make your resume interview-ready with ai/i })).toBeInTheDocument();
    expect(screen.getByText(/no external ai apis/i)).toBeInTheDocument();
    expect(screen.getByText(/interface preview/i)).toBeInTheDocument();
    expect(screen.getByText(/no sample scores/i)).toBeInTheDocument();
    expect(screen.queryByText("78%")).not.toBeInTheDocument();
  });

  it("prompts for login when an expired session is restored", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => response(401, {
      detail: "Your session is invalid or has expired. Please sign in again.",
    })));
    render(<App />);
    expect(await screen.findByRole("heading", { name: /sign in to resumeai/i })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(/session expired/i);
  });

  it("requires signup before opening the protected workspace", async () => {
    mockAuthenticatedApi();
    render(<App />);
    await createTestAccount();
    expect(screen.getByRole("heading", { name: /a stronger next move starts here/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/choose a resume file/i)).toBeInTheDocument();
    expect(vi.mocked(fetch).mock.calls.some(([url]) => String(url).endsWith("/api/auth/register"))).toBe(true);
  });

  it("explains how to resolve an API connection failure during signup", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url) => {
      if (String(url).endsWith("/api/auth/me")) {
        return response(401, { detail: "Sign in to access this resource." });
      }
      throw new TypeError("Failed to fetch");
    }));
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: /analyze my resume/i }));
    fireEvent.change(await screen.findByLabelText(/full name/i), { target: { value: account.name } });
    fireEvent.change(screen.getByLabelText(/email address/i), { target: { value: account.email } });
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: "a-long-test-password" } });
    fireEvent.click(screen.getByRole("button", { name: /create account/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /could not connect to the resumeai api at the same-origin \/api route.*backend is running.*vite api proxy/i,
    );
  });

  it("supports logging in to an existing account", async () => {
    mockAuthenticatedApi();
    render(<App />);
    expect(await screen.findByRole("heading", { name: /make your resume interview-ready with ai/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Log in" }));
    fireEvent.change(screen.getByLabelText(/email address/i), { target: { value: account.email } });
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: "a-long-test-password" } });
    fireEvent.click(screen.getByRole("button", { name: /^log in$/i }));
    expect(await screen.findByRole("heading", { name: /a stronger next move starts here/i })).toBeInTheDocument();
    expect(vi.mocked(fetch).mock.calls.some(([url]) => String(url).endsWith("/api/auth/login"))).toBe(true);
  });

  it("opens private workspace preferences and profile", async () => {
    mockAuthenticatedApi();
    render(<App />);
    await createTestAccount();
    fireEvent.click(screen.getByRole("button", { name: /preferences/i }));
    expect(screen.getByRole("heading", { name: "Preferences" })).toBeInTheDocument();
    expect(screen.getByLabelText(/role title/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /profile/i }));
    expect(screen.getByRole("heading", { name: "Your profile" })).toBeInTheDocument();
    expect(screen.getAllByText(account.email)).toHaveLength(2);
  });

  it("logs out and returns the user to the public landing page", async () => {
    mockAuthenticatedApi();
    render(<App />);
    await createTestAccount();
    fireEvent.click(screen.getByRole("button", { name: /log out/i }));
    expect(await screen.findByRole("heading", { name: /make your resume interview-ready with ai/i })).toBeInTheDocument();
    expect(vi.mocked(fetch).mock.calls.some(([url, options]) => String(url).endsWith("/api/auth/logout") && options.method === "POST")).toBe(true);
  });

  it("renders the analysis response with required, preferred, and unclear skills separately", async () => {
    const analysis = {
      id: "analysis-1",
      created_at: "2026-11-30T00:00:00Z",
      candidate: { name: "Test Candidate", email: "test@example.test", phone: null, education: [], technical_skills: ["Python"], projects: [], experience: [], certifications: [] },
      job: { title: "Engineer", required_skills: ["Python", "Docker"], preferred_skills: ["AWS"], unspecified_skills: ["SQL"], experience_requirements: [], education_requirements: [] },
      match_score: 42,
      score_explanation: "Text relevance only, not a hiring prediction.",
      matching_method: "Weighted TF-IDF and semantic cosine similarity",
      similarity_scores: { requested_mode: "hybrid", used_mode: "hybrid", tfidf: 42, semantic: 55, hybrid: 49, hybrid_weights: { tfidf: 0.5, semantic: 0.5 }, fallback_reason: null },
      extraction: { method: "native_text", ocr_pages: 0 },
      skills: {
        matched: ["Python"], matched_required: ["Python"], matched_preferred: [], matched_unspecified: [],
        missing_required: ["Docker"], missing_preferred: ["AWS"], missing_unspecified: ["SQL"],
        required_skill_count: 2, required_coverage: 50, additional: [],
      },
      breakdown: { education: { present: false, items: [] }, skills: { present: true, items: ["Python"] }, projects: { present: false, items: [] }, experience: { present: false, items: [] }, certifications: { present: false, items: [] } },
      keywords: { important: [], found: [], missing: [], matched_required: ["Python"], missing_required: ["Docker"], missing_preferred: ["AWS"] },
      strengths: ["Your resume includes contact details."],
      improvements: [{ title: "Required skills not detected", why: "Docker was not detected.", action: "Only mention it if you genuinely have the skill.", draft: null }],
      section_scores: [{ section: "Skills", score: 50 }],
      section_contributions: [{ section: "projects", tfidf_similarity: 28 }],
      section_contribution_explanation: "Section comparisons are diagnostic, not additive.",
    };
    vi.stubGlobal("fetch", vi.fn(async (url) => {
      if (String(url).endsWith("/api/auth/me")) return response(401, { detail: "Sign in to access this resource." });
      if (String(url).endsWith("/api/auth/register")) return response(201, account);
      if (String(url).endsWith("/api/history")) return { ok: true, status: 200, json: async () => [] };
      if (String(url).endsWith("/api/preferences")) return { ok: true, status: 200, json: async () => ({ default_job_title: "" }) };
      if (String(url).endsWith("/api/analyses")) return { ok: true, status: 201, json: async () => analysis };
      throw new Error(`Unexpected request: ${url}`);
    }));

    render(<App />);
    await createTestAccount();
    fireEvent.change(await screen.findByLabelText(/choose a resume file/i), {
      target: { files: [new File(["resume"], "resume.pdf", { type: "application/pdf" })] },
    });
    fireEvent.change(screen.getByLabelText(/the opportunity/i), {
      target: { value: "A backend developer job requiring Python, Docker, SQL and cloud experience." },
    });
    fireEvent.change(screen.getByLabelText(/matching approach/i), { target: { value: "hybrid" } });
    fireEvent.click(screen.getByRole("button", { name: /analyze this match/i }));

    expect(await screen.findByRole("heading", { name: /a thoughtful look at your fit/i })).toBeInTheDocument();
    expect(await screen.findByText("Semantic", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText(/Native text extraction/)).toBeInTheDocument();
    expect(screen.getByText(/Section comparisons are diagnostic/)).toBeInTheDocument();
    const analysisRequest = vi.mocked(fetch).mock.calls.find(([url]) => String(url).endsWith("/api/analyses"));
    expect(analysisRequest[1].body.get("matching_mode")).toBe("hybrid");
    expect(screen.getByText("Required skills matched")).toBeInTheDocument();
    expect(screen.getByText("Required skills not detected", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("Preferred skills not detected", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("Mentioned · not detected (status unclear)", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("42")).toBeInTheDocument();
  });
});
