export type PluginConfig = Record<string, unknown> & {
  enabled?: boolean;
  notify?: boolean;
  tg_bot_token?: string;
  tg_chat_id?: string;
  tg_bot_cmd_enabled?: boolean;
  cron?: string;
  random_delay?: number;
  retry?: number;
  retry_interval?: number;
  remark?: string;
  uid?: string;
  cookie?: string;
  remark2?: string;
  uid2?: string;
  cookie2?: string;
  proxy?: string;
  use_system_proxy?: boolean;
  auto_reply_enabled?: boolean;
  auto_reply_fid?: string;
  auto_reply_messages?: string;
  run_once?: boolean;
};

export interface HostApi {
  get?: (path: string) => Promise<unknown>;
  post?: (path: string, payload?: Record<string, unknown>) => Promise<unknown>;
  put?: (path: string, payload: Record<string, unknown>) => Promise<unknown>;
}

export interface FederationProps {
  api?: HostApi;
  pluginId?: string;
  sourcePluginId?: string;
  initialConfig?: PluginConfig;
}

export type View = 'signin' | 'settings';

export interface Account {
  uid: string | null;
  total: number | null;
  money: number | null;
  days: number | null;
  reward_total: number | null;
  last_signin_date: string | null;
}

export interface OverviewItem {
  label: string;
  value: string;
}

export interface RecentData {
  headers: string[];
  rows: string[][];
}

export interface SiteSnapshot {
  key: string;
  title: string;
  icon: string;
  domain: string;
  enabled: boolean;
  ready: boolean;
  running: boolean;
  cron: string;
  today: string;
  status: string;
  tone: string;
  updated_at: string;
  overview: OverviewItem[];
  recent: RecentData;
}

export type RecordStatus = 'success' | 'already' | 'failed';

export interface SigninRecord {
  forum: string;
  time: string;
  status: RecordStatus;
  message: string;
  reward: string;
  points: string;
  streak: string;
}

export interface RetryState {
  count: number;
  interval: number;
  budget: number;
  attempts: number;
  next_at: string | null;
}

export interface Workbench {
  enabled: boolean;
  updated_at: string;
  forums: SiteSnapshot[];
  records: SigninRecord[];
  retry?: RetryState;
}
