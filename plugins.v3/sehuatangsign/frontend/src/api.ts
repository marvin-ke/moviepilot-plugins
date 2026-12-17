import type {
  Account,
  HostApi,
  OverviewItem,
  PluginConfig,
  RecordStatus,
  RetryState,
  SigninRecord,
  Workbench,
} from './types';

export const DEFAULT_CONFIG: PluginConfig = {
  enabled: false,
  notify: true,
  tg_bot_token: '',
  tg_chat_id: '',
  tg_bot_cmd_enabled: true,
  cron: '0 12 * * *',
  random_delay: 300,
  retry: 3,
  retry_interval: 10,
  remark: '',
  uid: '',
  cookie: '',
  remark2: '',
  uid2: '',
  cookie2: '',
  proxy: '',
  use_system_proxy: true,
  auto_reply_enabled: false,
  auto_reply_fid: '141',
  auto_reply_messages: '',
  run_once: false,
};

export const cloneConfig = (value?: PluginConfig): PluginConfig =>
  JSON.parse(JSON.stringify({ ...DEFAULT_CONFIG, ...value })) as PluginConfig;

export const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

export const errorMessage = (error: unknown): string =>
  error instanceof Error ? error.message : String(error || '请求失败');

export function pluginPath(id: string, suffix = ''): string {
  if (!id) throw new Error('宿主未提供插件实例 ID');
  return `plugin/${encodeURIComponent(id)}${suffix}`;
}

export async function requestHost(
  api: HostApi,
  method: 'get' | 'put' | 'post',
  path: string,
  payload?: Record<string, unknown>,
  signal?: AbortSignal,
  timeoutMs = 30_000,
): Promise<unknown> {
  if (signal?.aborted) throw new Error('请求已取消');
  const response = await new Promise<unknown>((resolve, reject) => {
    const cleanup = () => {
      clearTimeout(timer);
      signal?.removeEventListener('abort', abort);
    };
    const abort = () => {
      cleanup();
      reject(new Error('请求已取消'));
    };
    const timer = setTimeout(() => {
      cleanup();
      reject(new Error('请求超时；结果可能仍在处理中，请先刷新本地记录，勿重复执行。'));
    }, timeoutMs);
    signal?.addEventListener('abort', abort, { once: true });
    Promise.resolve()
      .then(() => {
        if (signal?.aborted) throw new Error('请求已取消');
        if (method === 'get') {
          if (!api.get) throw new Error('宿主未提供 GET API');
          return api.get(path);
        }
        const invoke = api[method];
        if (!invoke) throw new Error(`宿主未提供 ${method.toUpperCase()} API`);
        return invoke.call(api, path, payload ?? {});
      })
      .then(
        (value) => {
          cleanup();
          resolve(value);
        },
        (error) => {
          cleanup();
          reject(error);
        },
      );
  });
  let result = response;
  if (isRecord(result) && 'status' in result && 'data' in result) result = result.data;
  if (isRecord(result) && result.success === false)
    throw new Error(String(result.message || result.msg || '请求失败'));
  if (isRecord(result) && result.success === true && 'data' in result) result = result.data;
  if (isRecord(result) && 'code' in result) {
    if (result.code !== 0) throw new Error(String(result.msg || '操作失败'));
    return result.data ?? result;
  }
  return result;
}

export function configFromResponse(value: unknown): PluginConfig {
  if (!isRecord(value)) throw new Error('宿主配置格式无效');
  if (isRecord(value.data)) return configFromResponse(value.data);
  if ('model' in value || 'default_config' in value || 'config' in value) {
    return {
      ...(isRecord(value.default_config) ? value.default_config : {}),
      ...(isRecord(value.model) ? value.model : {}),
      ...(isRecord(value.config) ? value.config : {}),
    };
  }
  return { ...value };
}

export async function readFullConfig(
  api: HostApi,
  id: string,
  signal?: AbortSignal,
): Promise<PluginConfig> {
  pluginPath(id);
  const [form, current] = await Promise.all([
    requestHost(api, 'get', `plugin/form/${encodeURIComponent(id)}`, undefined, signal),
    requestHost(api, 'get', pluginPath(id), undefined, signal),
  ]);
  return { ...DEFAULT_CONFIG, ...configFromResponse(form), ...configFromResponse(current) };
}

export const EMPTY_TEXT = '—';

function textOrNull(value: unknown): string | null {
  if (value === null || value === undefined) return null;
  const text = String(value).trim();
  return text ? text : null;
}

function numberOrNull(value: unknown): number | null {
  if (typeof value === 'number' && Number.isFinite(value)) return value;
  if (typeof value === 'string' && value.trim() !== '') {
    const parsed = Number(value);
    if (Number.isFinite(parsed)) return parsed;
  }
  return null;
}

function display(value: number | string | null | undefined): string {
  if (value === null || value === undefined || value === '') return EMPTY_TEXT;
  if (typeof value === 'number') return value.toLocaleString();
  return String(value);
}

function accountFromResponse(value: Record<string, unknown>): Account {
  return {
    uid: textOrNull(value.uid),
    total: numberOrNull(value.total),
    money: numberOrNull(value.money),
    days: numberOrNull(value.days),
    reward_total: numberOrNull(value.reward_total),
    last_signin_date: textOrNull(value.last_signin_date),
  };
}

interface StoredRecord {
  date: string;
  time: string;
  message: string;
  award: number | null;
  balance: number | null;
  days: number | null;
  success: boolean;
  already: boolean;
}

function storedRecords(value: unknown): StoredRecord[] {
  if (!Array.isArray(value)) return [];
  return value.filter(isRecord).map((row) => ({
    date: String(row.date ?? ''),
    time: String(row.time ?? ''),
    message: String(row.message ?? ''),
    award: numberOrNull(row.award),
    balance: numberOrNull(row.balance),
    days: numberOrNull(row.days),
    success: row.success === true,
    already: row.already === true,
  }));
}

function retryFrom(value: unknown): RetryState | undefined {
  if (!isRecord(value)) return undefined;
  const count = numberOrNull(value.count);
  const interval = numberOrNull(value.interval);
  const budget = numberOrNull(value.budget);
  const attempts = numberOrNull(value.attempts);
  const safeCount =
    count !== null && count >= 0 && count <= 5 ? count : (DEFAULT_CONFIG.retry ?? 2);
  return {
    count: safeCount,
    interval:
      interval !== null && interval >= 1 && interval <= 240
        ? interval
        : (DEFAULT_CONFIG.retry_interval ?? 10),
    budget: budget !== null && budget >= 1 ? budget : safeCount + 1,
    attempts: attempts !== null && attempts >= 0 ? attempts : 0,
    next_at: textOrNull(value.next_at),
  };
}

function statusOf(record: StoredRecord): RecordStatus {
  if (!record.success) return 'failed';
  return record.already ? 'already' : 'success';
}

function statusText(record: StoredRecord): string {
  if (!record.success) return '❌ 签到失败';
  return record.already ? '✅ 已签到' : '✅ 签到成功';
}

export function workbenchFromResponse(value: unknown): Workbench {
  if (!isRecord(value) || !Array.isArray(value.records) || typeof value.today !== 'string')
    throw new Error('工作台数据格式无效，请确认后端已更新。');
  const root = value;
  const today = root.today as string;
  const retry = retryFrom(root.retry);
  const rawAccounts = Array.isArray(root.accounts) ? root.accounts.filter(isRecord) : [];

  function buildSiteAndRecords(
    key: string,
    title: string,
    configured: boolean,
    acct: Account | null,
    acctRows: StoredRecord[],
  ) {
    const todayRows = acctRows.filter((row) => row.date === today);
    const signedToday = todayRows.some((row) => row.success);
    const failedToday = todayRows.some((row) => !row.success);
    const lastRow = acctRows[0];
    const lastSuccess =
      acctRows.find((row) => row.success && row.award !== null && row.award > 0) ??
      acctRows.find((row) => row.success && !row.already);
    const latestMoney =
      acct?.money ?? acctRows.find((row) => row.balance !== null)?.balance ?? null;

    const status = signedToday
      ? lastRow?.already
        ? '✅ 已签到'
        : '✅ 签到成功'
      : failedToday
        ? '❌ 最近签到失败'
        : '尚未执行';

    const overview: OverviewItem[] = [
      { label: 'UID', value: acct?.uid || EMPTY_TEXT },
      { label: '金钱', value: display(latestMoney) },
      { label: '积分', value: display(acct?.total) },
      {
        label: '累计签到',
        value: acct?.days != null ? `${display(acct.days)} 天` : EMPTY_TEXT,
      },
      {
        label: '最近签到',
        value: acct?.last_signin_date || lastRow?.date || EMPTY_TEXT,
      },
      {
        label: '最近奖励',
        value: lastSuccess && lastSuccess.award !== null ? `+${display(lastSuccess.award)}` : EMPTY_TEXT,
      },
      {
        label: '失败重试',
        value:
          retry === undefined
            ? EMPTY_TEXT
            : retry.count === 0
              ? '不重试'
              : `${retry.count} 次 · 间隔 ${retry.interval} 分钟`,
      },
    ];

    const recentRows = acctRows
      .slice(0, 10)
      .map((row) => [
        row.date || EMPTY_TEXT,
        row.time || EMPTY_TEXT,
        row.message || EMPTY_TEXT,
        row.award === null ? EMPTY_TEXT : `${row.award > 0 ? '+' : ''}${row.award}`,
        row.balance === null ? EMPTY_TEXT : String(row.balance),
        statusText(row).replace(/^[^\s]+\s/, ''),
      ]);

    const siteRecords: SigninRecord[] = acctRows.map((row) => ({
      forum: title,
      time: [row.date, row.time].filter(Boolean).join(' ') || EMPTY_TEXT,
      status: statusOf(row),
      message: row.message || EMPTY_TEXT,
      reward: row.award === null ? '' : `${row.award > 0 ? '+' : ''}${row.award}`,
      points: row.balance === null ? '' : String(row.balance),
      streak: row.days === null ? '' : `${row.days} 天`,
    }));

    return {
      site: {
        key,
        title,
        icon: '堂',
        domain: 'sehuatang.org',
        enabled: root.enabled === true,
        ready: configured,
        running: root.running === true,
        cron: String(root.cron ?? DEFAULT_CONFIG.cron),
        today: signedToday ? '已签到' : failedToday ? '未知（签到失败）' : '未签到',
        status,
        tone: signedToday ? 'success' : failedToday ? 'error' : 'grey',
        updated_at: typeof root.updated_at === 'string' ? root.updated_at : '',
        overview,
        recent: {
          headers: ['日期', '时间', '说明', '金钱变化', '金钱', '状态'],
          rows: recentRows,
        },
      },
      siteRecords,
    };
  }

  const forums = [];
  const allRecords: SigninRecord[] = [];
  if (rawAccounts.length === 0) {
    const empty = buildSiteAndRecords('sht_1', '98堂 · 未配置', false, null, []);
    forums.push(empty.site);
  } else {
    for (const item of rawAccounts) {
      const key = String(item.key ?? 'account');
      const lbl = String(item.label ?? '账号').trim() || '账号';
      const acct = isRecord(item.account) ? accountFromResponse(item.account) : null;
      const acctRows = storedRecords(item.records);
      const built = buildSiteAndRecords(
        `sht_${key}`,
        `98堂 · ${lbl}`,
        item.configured === true,
        acct,
        acctRows,
      );
      forums.push(built.site);
      allRecords.push(...built.siteRecords);
    }
  }
  allRecords.sort((a, b) => b.time.localeCompare(a.time));

  return {
    enabled: value.enabled === true,
    updated_at: typeof value.updated_at === 'string' ? value.updated_at : '',
    forums,
    records: allRecords,
    retry,
  };
}
