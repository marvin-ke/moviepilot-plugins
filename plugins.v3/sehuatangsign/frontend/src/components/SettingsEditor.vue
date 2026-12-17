<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import Icon from './Icon.vue';
import { cloneConfig } from '../api';
import type { PluginConfig, RetryState } from '../types';

const props = withDefaults(
  defineProps<{
    initialConfig?: PluginConfig;
    saving?: boolean;
    canSave?: boolean;
    feedback?: string;
    error?: string;
    retryState?: RetryState;
  }>(),
  {
    initialConfig: () => ({}),
    saving: false,
    canSave: false,
    feedback: '',
    error: '',
    retryState: undefined,
  },
);
const emit = defineEmits<{ save: [config: PluginConfig]; reload: []; cancel: [] }>();
const draft = ref<PluginConfig>(cloneConfig(props.initialConfig));
const revealed = ref<Record<string, boolean>>({});
const localError = ref('');
const dirty = computed(
  () => JSON.stringify(draft.value) !== JSON.stringify(cloneConfig(props.initialConfig)),
);

watch(
  () => props.initialConfig,
  (value) => {
    draft.value = cloneConfig(value);
    localError.value = '';
  },
  { deep: true },
);

const retrySummary = computed(() => {
  const state = props.retryState;
  if (!state) return '';
  if (state.count === 0) return '当前为不重试。';
  const pending = state.next_at ? `，下次重试 ${state.next_at}` : '';
  return `今日已尝试 ${state.attempts}/${state.budget} 次${pending}。`;
});

function submit(event: Event): void {
  event.preventDefault();
  if (!props.canSave || props.saving) return;
  const randomDelay = Number(draft.value.random_delay ?? 300);
  if (!Number.isInteger(randomDelay) || randomDelay < 0 || randomDelay > 360) {
    localError.value = '随机延迟区间必须是 0 到 360 分钟之间的整数。';
    return;
  }
  const retry = Number(draft.value.retry);
  if (!Number.isInteger(retry) || retry < 0 || retry > 5) {
    localError.value = '失败重试次数必须是 0 到 5 之间的整数。';
    return;
  }
  const interval = Number(draft.value.retry_interval);
  if (!Number.isInteger(interval) || interval < 1 || interval > 240) {
    localError.value = '失败重试间隔必须是 1 到 240 分钟之间的整数。';
    return;
  }
  const cron = String(draft.value.cron ?? '').trim();
  if (cron && cron.split(/\s+/).length !== 5) {
    localError.value = '定时表达式应包含 5 段 Cron 字段。';
    return;
  }
  const replyFid = String(draft.value.auto_reply_fid ?? '141').trim() || '141';
  if (draft.value.auto_reply_enabled && !/^\d+$/.test(replyFid)) {
    localError.value = '目标版块 FID 必须是纯数字（默认 141）。';
    return;
  }
  localError.value = '';
  emit('save', {
    ...cloneConfig(props.initialConfig),
    ...draft.value,
    random_delay: randomDelay,
    retry,
    retry_interval: interval,
    cron: cron || '0 12 * * *',
    auto_reply_fid: /^\d+$/.test(replyFid) ? replyFid : '141',
  });
}

function reset(): void {
  draft.value = cloneConfig(props.initialConfig);
  localError.value = '';
  emit('cancel');
}
</script>

<template>
  <form class="shtsign-settings-form" autocomplete="off" @submit="submit">
    <fieldset :disabled="saving || !canSave" :aria-busy="saving" class="settings-sections">
      <section class="panel settings-card">
        <div class="section-heading">
          <div>
            <span class="section-kicker">01 · GENERAL</span>
            <h2>全局设置</h2>
            <p>总开关、定时随机区间、重试策略、代理与 TG 通知</p>
          </div>
        </div>
        <div class="config-grid">
          <label class="setting-row"
            ><span><strong>启用插件</strong><small>按定时计划自动签到。</small></span
            ><input v-model="draft.enabled" name="enabled" type="checkbox" role="switch" /><i
              class="switch"
          /></label>
          <label class="setting-row"
            ><span
              ><strong>签到结果通知</strong
              ><small>多账号签到完成后合并发送一条汇总通知。</small></span
            ><input v-model="draft.notify" name="notify" type="checkbox" role="switch" /><i
              class="switch"
          /></label>
          <label class="setting-row"
            ><span
              ><strong>立即签到一次</strong
              ><small>保存后立即执行一轮签到与点选验证码识别，随后自动复位。</small></span
            ><input v-model="draft.run_once" name="run_once" type="checkbox" role="switch" /><i
              class="switch"
          /></label>
          <div aria-hidden="true" />
          <div class="form-field config-field">
            <label for="sht-cron">定时表达式（起始时间）</label
            ><input
              id="sht-cron"
              v-model="draft.cron"
              name="cron"
              type="text"
              placeholder="0 12 * * *"
            /><small
              >五段 Cron：<code>0 12 * * *</code> 每天 12:00 · <code>30 9 * * *</code> 每天 09:30 ·
              <code>5 0 * * *</code> 每天 00:05</small
            >
          </div>
          <div class="form-field config-field">
            <label for="sht-random-delay">随机延迟区间（分钟）</label
            ><input
              id="sht-random-delay"
              v-model.number="draft.random_delay"
              name="random_delay"
              type="number"
              min="0"
              max="360"
              step="1"
            /><small
              >0~360 分钟；想固定时间准点签到请填 <code>0</code>（如 <code>0 12 * * *</code> +
              <code>0</code> = 每天 12:00 准点），默认 300 分钟（12:00~17:00 随机）。</small
            >
          </div>
          <div class="form-field config-field">
            <label for="sht-retry">失败重试次数</label
            ><input
              id="sht-retry"
              v-model.number="draft.retry"
              name="retry"
              type="number"
              min="0"
              max="5"
              step="1"
            /><small>0 为不重试；默认 3 次（含首次共 N+1 次，当日封顶）。{{ retrySummary }}</small>
          </div>
          <div class="form-field config-field">
            <label for="sht-retry-interval">失败重试间隔（分钟）</label
            ><input
              id="sht-retry-interval"
              v-model.number="draft.retry_interval"
              name="retry_interval"
              type="number"
              min="1"
              max="240"
              step="1"
            /><small>失败后等待 1~240 分钟再重试；默认 10 分钟。</small>
          </div>
          <div class="form-field config-field">
            <label for="sht-proxy">自定义代理（可选）</label
            ><input
              id="sht-proxy"
              v-model="draft.proxy"
              name="proxy"
              type="text"
              placeholder="http://127.0.0.1:7890"
            /><small>用于 98堂登录签到与 TG 机器人通知；开启右侧「使用系统代理」时忽略此项。</small>
          </div>
          <label class="setting-row"
            ><span
              ><strong>使用系统代理</strong
              ><small>使用 MoviePilot 系统设置中的代理服务器（推荐开启）。</small></span
            ><input
              v-model="draft.use_system_proxy"
              name="use_system_proxy"
              type="checkbox"
              role="switch" /><i class="switch"
          /></label>
          <div class="form-field config-field">
            <label for="sht-tg-token">TG 机器人 Token（可选）</label>
            <div class="password-control">
              <input
                id="sht-tg-token"
                v-model="draft.tg_bot_token"
                name="tg_bot_token"
                :type="revealed.tg_bot_token ? 'text' : 'password'"
                autocomplete="new-password"
                placeholder="123456:ABC-DEF..."
              /><button
                class="button button-secondary"
                type="button"
                @click="revealed.tg_bot_token = !revealed.tg_bot_token"
              >
                {{ revealed.tg_bot_token ? '隐藏' : '显示' }}
              </button>
            </div>
            <small>同时填写 Token 与 Chat ID 时使用 TG 机器人发送；留空默认用 MP 通知。</small>
          </div>
          <div class="form-field config-field">
            <label for="sht-tg-chat-id">TG Chat ID（可选）</label
            ><input
              id="sht-tg-chat-id"
              v-model="draft.tg_chat_id"
              name="tg_chat_id"
              type="text"
              placeholder="例如：123456789 或 -100..."
            /><small>接收通知的个人或群组 Chat ID。</small>
          </div>
          <label class="setting-row"
            ><span
              ><span class="label-with-tip"
                ><strong>TG 机器人命令遥控</strong
                ><span
                  class="help-tip tip-right"
                  tabindex="0"
                  role="button"
                  aria-label="TG 机器人命令遥控说明"
                  data-tip="单 Bot 总控：开启后可直接在上方 Bot 聊天框发送 /sign_all（一键全签）、/98_sign、/yd_sign、/chh_sign 或 /sign_help 遥控全部三个签到插件（多插件共用同一 Bot 时仅需在本插件开启此开关）。"
                  >?</span
                ></span
              ></span
            ><input
              v-model="draft.tg_bot_cmd_enabled"
              name="tg_bot_cmd_enabled"
              type="checkbox"
              role="switch" /><i class="switch"
          /></label>
        </div>
      </section>

      <section class="panel settings-card forum-sht">
        <div class="section-heading">
          <div>
            <span class="section-kicker">SEHUATANG.ORG</span>
            <h2>98堂账号配置</h2>
            <p>支持双账号对称配置 UID 与完整 Cookie，凭据仅保存在插件配置中。</p>
          </div>
          <span class="badge badge-forum">站点任务</span>
        </div>
        <div class="config-grid">
          <div class="form-field config-field config-wide">
            <label for="sht-remark">账号 1 备注（可选）</label
            ><input
              id="sht-remark"
              v-model="draft.remark"
              name="remark"
              type="text"
              placeholder="例如：主号"
            /><small>用于状态页卡片与通知标题区分账号，留空默认显示 UID。</small>
          </div>
          <div class="form-field config-field config-wide">
            <label for="sht-uid">账号 1 · 数字 UID</label
            ><input
              id="sht-uid"
              v-model="draft.uid"
              name="uid"
              type="text"
              placeholder="例如：123456"
            /><small>98堂个人空间地址中的数字 UID。</small>
          </div>
          <div class="form-field config-field config-wide">
            <label for="sht-cookie">账号 1 · 完整 Cookie</label>
            <div class="password-control">
              <input
                id="sht-cookie"
                v-model="draft.cookie"
                name="cookie"
                :type="revealed.cookie ? 'text' : 'password'"
                autocomplete="new-password"
                placeholder="粘贴浏览器完整 Cookie（需包含 *_auth 与 *_saltkey）"
              /><button
                class="button button-secondary"
                type="button"
                @click="revealed.cookie = !revealed.cookie"
              >
                {{ revealed.cookie ? '隐藏' : '显示' }}
              </button>
            </div>
            <small>仅保存在插件配置中，工作台接口不会返回原文。</small>
          </div>

          <div
            class="form-field config-field config-wide"
            style="border-top: 1px dashed var(--line); padding-top: 16px; margin-top: 4px"
          >
            <label for="sht-remark2">账号 2 备注（可选）</label
            ><input
              id="sht-remark2"
              v-model="draft.remark2"
              name="remark2"
              type="text"
              placeholder="例如：备用号（留空不启用账号 2）"
            /><small>填写下方 UID 与 Cookie 后与账号 1 一起自动签到。</small>
          </div>
          <div class="form-field config-field config-wide">
            <label for="sht-uid2">账号 2 · 数字 UID</label
            ><input
              id="sht-uid2"
              v-model="draft.uid2"
              name="uid2"
              type="text"
              placeholder="例如：654321"
            /><small>第二个账号的数字 UID。</small>
          </div>
          <div class="form-field config-field config-wide">
            <label for="sht-cookie2">账号 2 · 完整 Cookie</label>
            <div class="password-control">
              <input
                id="sht-cookie2"
                v-model="draft.cookie2"
                name="cookie2"
                :type="revealed.cookie2 ? 'text' : 'password'"
                autocomplete="new-password"
                placeholder="粘贴第二个账号的完整 Cookie（需包含 *_auth 与 *_saltkey）"
              /><button
                class="button button-secondary"
                type="button"
                @click="revealed.cookie2 = !revealed.cookie2"
              >
                {{ revealed.cookie2 ? '隐藏' : '显示' }}
              </button>
            </div>
            <small>与账号 1 独立执行，并合并至同一条汇总通知。</small>
          </div>
        </div>
      </section>

      <section class="panel settings-card forum-sht">
        <div class="section-heading">
          <div>
            <span class="section-kicker">03 · AUTO REPLY</span>
            <h2>每日自动回帖</h2>
            <p>签到完成后自动在指定版块最新帖子中随机挑选 1 贴发送随机回复，每日每账号最多 1 次。</p>
          </div>
          <span class="badge badge-forum">每日 1 次</span>
        </div>
        <div class="config-grid">
          <label class="setting-row"
            ><span
              ><strong>启用每日自动回帖</strong
              ><small>仅在目标版块按最新发帖抓取普通帖并限制当日最多回复 1 次。</small></span
            ><input
              v-model="draft.auto_reply_enabled"
              name="auto_reply_enabled"
              type="checkbox"
              role="switch" /><i class="switch"
          /></label>
          <div class="form-field config-field">
            <label for="sht-reply-fid">目标版块 FID</label
            ><input
              id="sht-reply-fid"
              v-model="draft.auto_reply_fid"
              name="auto_reply_fid"
              type="text"
              placeholder="141"
            /><small>对应 URL 中的 <code>fid=141</code>，自动跳过置顶帖、关闭帖及近期已回帖。</small>
          </div>
          <div class="form-field config-field config-wide">
            <label for="sht-reply-msgs">随机回复文案（每行一条，可选）</label
            ><textarea
              id="sht-reply-msgs"
              v-model="draft.auto_reply_messages"
              name="auto_reply_messages"
              placeholder="感谢分享，内容很赞，先收藏慢慢看。&#10;辛苦整理分享了，支持一下。&#10;留空将自动使用内置 16 条自然回复词库"
            /><small>每行一条随机选取，自动避开近期刚发过的句子；留空则使用内置默认词库。</small>
          </div>
        </div>
      </section>

      <div class="config-alert">
        <Icon name="info" /><span
          >页面展示后端本地缓存。打开页面与刷新数据都不会发起签到或访问站点。</span
        >
      </div>
    </fieldset>
    <div class="settings-savebar">
      <div class="save-feedback" aria-live="polite">
        <span v-if="localError || error" class="feedback-error">{{ localError || error }}</span
        ><span v-else>{{ feedback || (dirty ? '有尚未保存的更改。' : '配置已载入。') }}</span>
        <small v-if="error && feedback">{{ feedback }}</small>
      </div>
      <div class="save-actions">
        <button
          class="button button-secondary"
          type="button"
          :disabled="saving"
          @click="emit('reload')"
        >
          重新读取
        </button>
        <button
          class="button button-secondary"
          type="button"
          :disabled="saving || !canSave"
          @click="reset"
        >
          撤销修改
        </button>
        <button class="button button-primary" type="submit" :disabled="saving || !canSave">
          <Icon name="check" /><span>{{ saving ? '正在保存…' : '保存配置' }}</span>
        </button>
      </div>
    </div>
  </form>
</template>
