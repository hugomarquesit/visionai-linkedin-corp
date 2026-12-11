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
