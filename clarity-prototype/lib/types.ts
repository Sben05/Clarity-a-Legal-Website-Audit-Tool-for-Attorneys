export type Provider = "nvidia" | "gemini" | "groq" | "ollama" | "rules";
export type ProviderState = { provider: Provider; available: boolean; configured: boolean; models: string[]; default: string; error?: string };

export type Finding = {
  id: string; title: string; severity: string; category: string; source_id: string; source_url: string; source_kind: string;
  quote: string; explanation: string; questions: string[]; next_step: string; issue_type: string; outcome?: string;
  legal_authority: string; agent_id?: string; inventory_ids?: string[]; evidence_type?: string; evidence_level?: number;
  occurrences?: { source_id: string; source_url: string; quote: string }[]; detail?: Record<string, unknown>;
};

export type Block = { id: string; kind: string; region: string; text: string };
export type Source = { id: string; url: string; title: string; kind: string; content_length: number; blocks?: Block[]; extracted_at: string };

export type AgentState = {
  id: string; name: string; status: string; activity?: string; blocks_selected: number; calls?: number; blocks_matched?: number; blocks_over_cap?: number; blocks_assessed: number; blocks_failed: number; findings_count: number; errors: string[];
  inventory_coverage?: { id: string; question: string; outcome: string; explanation: string; severity: string; evidence: string }[];
};

export type Recipient = {
  company: string; category: string; hosts: string[]; cookies: string[]; pages: string[]; sensitive_pages: string[];
  states: Record<string, { requests: number; pages: string[] }>; parameter_names: string[];
  carries_page_url: boolean; carries_title: boolean; has_identifier: boolean; post_observed: boolean; typing_traffic: boolean;
  disclosure: { status: string; quote: string | null; source_url: string | null }; evidence_level: number;
};
export type Tracking = {
  pages: { url: string; title: string; sensitive: boolean; states: string[] }[]; recipients: Recipient[];
  promises: { quote: string; source_url: string }[]; static_only: { company: string; category: string; host: string; url: string }[];
  not_assessed: string[]; states_tested: number;
};

export type CallResult = { agent_id: string; block_id: string; outcome: string; severity: string; title: string };
export type LlmCall = {
  id: number; agent_id: string; agents?: string[]; kind: string; blocks: number; passages?: string[]; pages?: string[]; model: string; prompt_chars?: number;
  queued_at: string; started_at: string | null; ended_at: string | null; seconds: number | null; status: string; note: string;
  partial?: string; out_chars?: number; results?: CallResult[]; http_version?: number; http_attempts?: number;
};

export type PassageState = [source_id: string, state: string, agents: string[], call: number | null];
export type LivePage = { url: string; path?: string; status: string; source_id: string | null; title: string; passages: number; ms: number | null; note: string };
export type BrowserSession = { key: string; url?: string; state?: string; action?: string; status: string; frame: number; requests: number; cookies?: number };
export type NetItem = { at: number; session: string; state: string; page: string; host: string; company: string; category: string; method: string; type: string; blocked: boolean; typing: boolean };
export type LiveEvent = { at: number; text: string; kind: string };
export type Live = {
  version: number; done: boolean; elapsed: number; stage: string; counts: Record<string, number | string>;
  pages: LivePage[]; passages: Record<string, PassageState>; agents: AgentState[]; calls: LlmCall[];
  browser: BrowserSession[]; network: NetItem[]; events: LiveEvent[];
  plan?: string[]; phase?: string; waiting?: string | null; step_mode?: boolean;
};
export type Passage = { id: string; kind: string; region: string; headings: string[]; text: string };

export type FoundPage = { url: string; path: string; label: string; tag: string; where: string; linked: boolean; blocked: boolean };
export type Discovery = { url: string; title: string; description: string; pages: FoundPage[]; suggested: string[]; counts: { linked: number; sitemap: number }; seconds: number };
export type RunEvent = { stage: string; message: string; at: string };

export type Review = {
  llm_calls?: LlmCall[]; events?: RunEvent[]; stage_index?: number;
  id: string; company_name: string; url: string; created_at: string; completed_at?: string; status: string; stage: string; operation: string;
  pages_processed: number; pages_discovered: number; analysis_mode?: string; model_used?: string; provider_used?: string;
  sources: Source[]; findings: Finding[]; warnings: string[]; error?: string; agents?: AgentState[]; tracking?: Tracking | null;
  cookie_report?: { status: string; warnings: string[]; limitations: string; pages_tested: number; states_tested: number } | null;
  duration: number; live?: Live | null; sample?: boolean; request?: { step_by_step?: boolean; inspect_cookies?: boolean; disclosure_pages?: string[]; batch_size?: number; shared_calls?: boolean; parallel?: number; pages?: string[] };
};

export type HttpTrace = { version: number; attempts: Array<{
  id: number; started_at: string;
  request: { method: string; url: string; headers: Record<string,string>; body: string; body_truncated: boolean };
  response: null | { status_code: number; reason: string; http_version: string; headers: Record<string,string>; body: string; bytes_received: number; body_truncated: boolean; complete: boolean };
}> };
