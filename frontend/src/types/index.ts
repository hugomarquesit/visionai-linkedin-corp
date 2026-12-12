export type Role = 'admin' | 'reviewer';

export interface AuthStatus {
  authenticated: boolean;
  role: Role | null;
}

export interface MonthlyStat {
  period_start: number | null;
  impressions: number;
  likes: number;
  comments: number;
  shares: number;
  clicks: number;
  unique_impressions: number;
  engagement: number;
}

export interface DashboardData {
  org: { id: string; name: string; vanity: string; url: string };
  kpis: {
    followers?: number;
    total_impressions_12m?: number;
    total_likes_12m?: number;
    total_comments_12m?: number;
    avg_engagement_pct?: number;
  };
  page_stats: { page_views?: number; website_clicks?: number };
  pipeline: { drafts?: number; scheduled?: number; published?: number; pending_approvals?: number };
  monthly_data?: MonthlyStat[];
  diagnostics: { share_stats_ok?: boolean; share_stats_status?: number | null; share_stats_error?: string };
  ai_insight?: string;
}

export interface PostDraft {
  id: number;
  topic: string;
  format_type: string;
  tone: string;
  post_text: string;
  image_prompt: string;
  image_base64: string;
  model: string;
  created_at: string | null;
}

export interface PublishedPost {
  urn: string;
  text: string;
  created_at: number | null;
  lifecycle_state: string;
  visibility: string;
  url: string;
  source: string;
}

export interface PublishedPostsResponse {
  ok: boolean;
  linkedin_ok: boolean;
  source: string;
  count: number;
  posts: PublishedPost[];
  diagnostics: { status: number | null; error: string };
}

export interface GeneratePostResponse {
  content: string;
  image_base64?: string;
  image_mime?: string;
  media_type?: string;
  model?: string;
  draft_id?: number;
}

export interface ApiErrorPayload {
  detail?: string | Array<{ msg?: string }>;
  message?: string;
}

// ── Calendário ───────────────────────────────────────────────────────────────

export interface ScheduledPost {
  id: number;
  topic: string;
  post_text: string;
  image_base64?: string;
  image_mime?: string;
  media_type?: string;
  scheduled_at: string;
  status: string;
  published_urn?: string;
  error_message?: string;
  created_at?: string | null;
}

export interface WeeklyPackItem {
  day_label: string;
  mix_label: string;
  objective: string;
  topic: string;
  content: string;
  image_prompt: string;
  quality_score: number;
  quality_notes: string;
  model: string;
  suggested_datetime: string;
  draft_id?: number;
}

// ── Analytics ────────────────────────────────────────────────────────────────

export interface AnalyticsElement {
  timeRange?: { start?: number | string } | null;
  totalShareStatistics?: { impressionCount?: number; engagement?: number } | null;
}

export interface AnalyticsData {
  raw?: { elements?: AnalyticsElement[] };
  source?: string;
  diagnostics?: { ok?: boolean; status?: number | null; error?: string };
  ai_insights?: string;
}

// ── Seguidores ───────────────────────────────────────────────────────────────

export interface FollowerCountItem {
  industry?: string;
  seniority?: string;
  function?: string;
  staffCountRange?: string;
  followerCounts?: { organicFollowerCount?: number };
}

export interface FollowerStatistics {
  elements?: Array<{
    followerCountsByIndustry?: FollowerCountItem[];
    followerCountsBySeniority?: FollowerCountItem[];
    followerCountsByFunction?: FollowerCountItem[];
    followerCountsByStaffCountRange?: FollowerCountItem[];
  }>;
}

export interface FollowersResponse {
  count: number;
  statistics?: FollowerStatistics;
  ai_analysis?: string;
}

// ── Organização ──────────────────────────────────────────────────────────────

export interface OrgDescription {
  localized?: Record<string, string>;
}

export interface OrgData {
  localizedName?: string;
  vanityName?: string;
  description?: OrgDescription | null;
  websiteUrl?: string;
  id?: string | number;
}

export interface OrgAdmin {
  'roleAssignee~'?: {
    firstName?: { localized?: Record<string, string> };
    lastName?: { localized?: Record<string, string> };
  };
}

export interface OrgResponse {
  org?: { ok?: boolean; data?: OrgData };
  admins?: { ok?: boolean; data?: { elements?: OrgAdmin[] } };
}

export interface BrandDNA {
  company_name?: string;
  website_url?: string;
  industry?: string;
  target_audience?: string;
  tone_of_voice?: string;
  core_services?: string;
  differentials?: string;
  content_pillars?: string;
}

// ── Perfil pessoal ───────────────────────────────────────────────────────────

export interface ProfileAnalyticsElement {
  memberFollowersCount?: number;
  dateRange?: { start?: { day?: number; month?: number; year?: number } };
}

export interface ProfileAnalytics {
  profile_views?: { followers_count?: number; elements?: ProfileAnalyticsElement[] };
  followers_count?: number;
  post_analytics?: { totals?: Record<string, number> };
  post_totals?: Record<string, number>;
  network_size?: number;
  diagnostics?: { network_ok?: boolean; followers_ok?: boolean; post_analytics_ok?: boolean };
}

// ── Config IA & APIs ─────────────────────────────────────────────────────────

export interface AIModel {
  id: string;
  label: string;
  provider: string;
  modality: string;
  tier?: string;
  adapter?: string;
  reasoning_style?: string;
  supports_vision?: boolean;
  supports_json_mode?: boolean;
  free_endpoint?: boolean;
  context_window?: number;
  enabled: boolean;
}

export interface AIConfig {
  text_provider: string;
  text_model: string;
  fast_model: string;
  image_provider: string;
  image_model: string;
  enable_thinking: boolean;
  reasoning_effort: string;
  fallback_to_gemini: boolean;
  nvidia_key_configured: boolean;
  nvidia_key_masked: string;
  gemini_key_configured: boolean;
  gemini_key_masked: string;
  last_used_provider?: string;
  last_used_model?: string;
}

export interface AIModelsResponse {
  ok: boolean;
  models?: AIModel[];
  config?: AIConfig;
}

export interface LinkedInConfigData {
  client_id?: string;
  org_id?: string;
  org_urn?: string;
  person_urn?: string;
  api_version?: string;
  access_token_configured?: boolean;
  access_token_masked?: string;
  refresh_token_configured?: boolean;
  refresh_token_masked?: string;
  client_secret_configured?: boolean;
  client_secret_masked?: string;
}

export interface LinkedInConfigResponse {
  ok: boolean;
  config?: LinkedInConfigData;
  oauth_redirect_uri?: string;
  oauth_authorize_url?: string;
}

export interface PersonalLinkedInConfigData {
  client_id?: string;
  access_token_configured?: boolean;
  access_token_masked?: string;
  refresh_token_configured?: boolean;
  refresh_token_masked?: string;
  client_secret_configured?: boolean;
  client_secret_masked?: string;
}

export interface PersonalLinkedInConfigResponse {
  ok: boolean;
  config?: PersonalLinkedInConfigData;
  oauth_redirect_uri?: string;
  oauth_authorize_url?: string;
  scopes?: string;
}

export interface TelegramConfigData {
  configured?: boolean;
  bot_token_configured?: boolean;
  bot_token_masked?: string;
  chat_id?: string;
  webhook_secret_configured?: boolean;
  enabled?: boolean;
  auto_notify_audits?: boolean;
  auto_notify_drafts?: boolean;
}

export interface TelegramConfigResponse {
  ok: boolean;
  config?: TelegramConfigData;
}
