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
  localError.value = '';
  emit('save', {
    ...cloneConfig(props.initialConfig),
    ...draft.value,
    extra_accounts: '',
    random_delay: randomDelay,
    retry,
    retry_interval: interval,
    cron: cron || '0 12 * * *',
  });
}
function reset(): void {
  draft.value = cloneConfig(props.initialConfig);
  localError.value = '';
  emit('cancel');
}
</script>

<template>
  <form class="dian115sign-settings-form" autocomplete="off" @submit="submit">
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
              ><small>签到成功 / 已签到 / 失败时发送消息通知。</small></span
            ><input v-model="draft.notify" name="notify" type="checkbox" role="switch" /><i
              class="switch"
          /></label>
          <label class="setting-row"
            ><span
              ><strong>普通签模式</strong
              ><small>固定领取每日基础签到积分，稳定不扣分。</small></span
            ><input
              :checked="!draft.lucky_mode"
              name="normal_mode"
              type="checkbox"
              role="switch"
              @change="draft.lucky_mode = !($event.target as HTMLInputElement).checked" /><i
              class="switch"
          /></label>
          <label class="setting-row"
            ><span
              ><strong>运气签模式</strong
              ><small>49% 得 3~10 倍、10% 平手、20% 空签、21% 扣分。</small></span
            ><input v-model="draft.lucky_mode" name="lucky_mode" type="checkbox" role="switch" /><i
              class="switch"
          /></label>
          <label class="setting-row"
            ><span
              ><strong
                >签到后最大抽奖（消耗积分）<span
                  class="help-tip"
                  tabindex="0"
                  data-tip="定时任务及保存“立即运行一次”时，签到成功或今日已签到后会按剩余额度逐次抽奖，至少保留 5 积分。请关闭独立转盘定时任务，避免双重执行。"
                  @click.prevent
                  >?</span
                ></strong
              ></span
            ><input
              v-model="draft.maximum_wheel"
              name="maximum_wheel"
              type="checkbox"
              role="switch" /><i class="switch"
          /></label>
          <label class="setting-row"
            ><span
              ><strong>保存后立即签到一次</strong
              ><small>仅勾选并保存时触发；执行后由后端自动复位。</small></span
            ><input v-model="draft.onlyonce" name="onlyonce" type="checkbox" role="switch" /><i
              class="switch"
          /></label>
          <div class="form-field config-field">
            <label for="dian-cron">定时表达式（起始时间）</label
            ><input
              id="dian-cron"
              v-model="draft.cron"
              name="cron"
              type="text"
              spellcheck="false"
              placeholder="0 12 * * *"
            /><small>五段 Cron；默认 <code>0 12 * * *</code>（每天 12:00 开始），时间以宿主时区为准。</small>
            <div class="field-inline">
              <button type="button" class="text-link" @click="draft.cron = '0 12 * * *'">
                每天 12:00</button
              ><button type="button" class="text-link" @click="draft.cron = '0 9 * * *'">
                每天 09:00</button
              ><button type="button" class="text-link" @click="draft.cron = '5 0 * * *'">
                每天 00:05
              </button>
            </div>
          </div>
          <div class="form-field config-field">
            <label for="dian-random-delay">随机延迟区间（分钟）</label
            ><input
              id="dian-random-delay"
              v-model.number="draft.random_delay"
              name="random_delay"
              type="number"
              min="0"
              max="360"
              step="1"
            /><small>0~360 分钟；默认 300 分钟（每天 12:00~17:00 随机签到，设为 0 则准点）。</small>
          </div>
          <div class="form-field config-field">
            <label for="dian-retry">失败重试次数</label
            ><input
              id="dian-retry"
              v-model.number="draft.retry"
              name="retry"
              type="number"
              min="0"
              max="5"
              step="1"
            /><small>0 为不重试；默认 3 次（含首次共 N+1 次，当日封顶）。</small>
          </div>
          <div class="form-field config-field">
            <label for="dian-retry-interval">失败重试间隔（分钟）</label
            ><input
              id="dian-retry-interval"
              v-model.number="draft.retry_interval"
              name="retry_interval"
              type="number"
              min="1"
              max="240"
              step="1"
            /><small>失败后等待 1–240 分钟再重试；默认 10 分钟。{{ retrySummary }}</small>
          </div>
          <div class="form-field config-field">
            <label for="dian-proxy">自定义代理（可选）</label
            ><input
              id="dian-proxy"
              v-model="draft.proxy"
              name="proxy"
              type="text"
              spellcheck="false"
              placeholder="http://10.0.0.2:7890"
            /><small>用于签到与 TG 机器人通知；开启右侧「使用系统代理」时忽略此项。</small>
          </div>
          <label class="setting-row"
            ><span
              ><strong>使用系统代理</strong
              ><small>使用 MoviePilot 系统设置中的代理服务器。</small></span
            ><input
              v-model="draft.use_system_proxy"
              name="use_system_proxy"
              type="checkbox"
              role="switch" /><i class="switch"
          /></label>
          <div class="form-field config-field">
            <label for="dian-tg-token">TG 机器人 Token（可选）</label>
            <div class="password-control">
              <input
                id="dian-tg-token"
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
            <label for="dian-tg-chat-id">TG Chat ID（可选）</label
            ><input
              id="dian-tg-chat-id"
              v-model="draft.tg_chat_id"
              name="tg_chat_id"
              type="text"
              placeholder="例如：123456789 或 -100..."
            /><small>接收通知的个人或群组 Chat ID。</small>
          </div>
        </div>
      </section>

      <section class="panel settings-card forum-dian">
        <div class="section-heading">
          <div>
            <span class="section-kicker">M.DIAN115.COM</span>
            <h2>癫影账号配置</h2>
            <p>凭据只保存在插件配置中，工作台接口不会返回。</p>
          </div>
          <span class="badge badge-forum">站点任务</span>
        </div>
        <div class="config-grid">
          <div class="form-field config-field config-wide">
            <label for="dian-remark">账号 1 备注（可选）</label
            ><input
              id="dian-remark"
              v-model="draft.remark"
              name="remark"
              type="text"
              placeholder="例如：主号"
            /><small>用于状态页卡片与通知标题区分账号，留空默认显示「账号 1」。</small>
          </div>
          <div class="form-field config-field">
            <label for="dian-email">账号 1 · 登录邮箱</label
            ><input
              id="dian-email"
              v-model="draft.email"
              name="email"
              type="text"
              inputmode="email"
              placeholder="you@example.com"
            /><small>与密码配合，用于 Token 过期后自动续期。</small>
          </div>
          <div class="form-field config-field">
            <label for="dian-password">账号 1 · 登录密码</label>
            <div class="password-control">
              <input
                id="dian-password"
                v-model="draft.password"
                name="password"
                :type="revealed.password ? 'text' : 'password'"
                autocomplete="new-password"
              /><button
                class="button button-secondary"
                type="button"
                @click="revealed.password = !revealed.password"
              >
                {{ revealed.password ? '隐藏' : '显示' }}
              </button>
            </div>
            <small>仅保存在插件配置中。</small>
          </div>
          <div class="form-field config-field config-wide">
            <label for="dian-token">账号 1 · 登录 Token（可选）</label>
            <div class="password-control">
              <input
                id="dian-token"
                v-model="draft.token"
                name="token"
                :type="revealed.token ? 'text' : 'password'"
                autocomplete="new-password"
                placeholder="可留空；也可粘贴 __Host-portal_token"
              /><button
                class="button button-secondary"
                type="button"
                @click="revealed.token = !revealed.token"
              >
                {{ revealed.token ? '隐藏' : '显示' }}
              </button>
            </div>
            <small>有邮箱与密码时可留空；手动粘贴仍可用。</small>
          </div>

          <div class="form-field config-field config-wide" style="margin-top: 8px; padding-top: 16px; border-top: 1px dashed rgba(255,255,255,0.12);">
            <label for="dian-remark2">账号 2 备注（可选）</label
            ><input
              id="dian-remark2"
              v-model="draft.remark2"
              name="remark2"
              type="text"
              placeholder="例如：小号"
            /><small>留空不启用账号 2；填写下方邮箱密码或 Token 后与账号 1 一起自动签到与抽奖。</small>
          </div>
          <div class="form-field config-field">
            <label for="dian-email2">账号 2 · 登录邮箱</label
            ><input
              id="dian-email2"
              v-model="draft.email2"
              name="email2"
              type="text"
              inputmode="email"
              placeholder="you2@example.com"
            /><small>与密码配合，用于 Token 过期后自动续期。</small>
          </div>
          <div class="form-field config-field">
            <label for="dian-password2">账号 2 · 登录密码</label>
            <div class="password-control">
              <input
                id="dian-password2"
                v-model="draft.password2"
                name="password2"
                :type="revealed.password2 ? 'text' : 'password'"
                autocomplete="new-password"
              /><button
                class="button button-secondary"
                type="button"
                @click="revealed.password2 = !revealed.password2"
              >
                {{ revealed.password2 ? '隐藏' : '显示' }}
              </button>
            </div>
            <small>仅保存在插件配置中。</small>
          </div>
          <div class="form-field config-field config-wide">
            <label for="dian-token2">账号 2 · 登录 Token（可选）</label>
            <div class="password-control">
              <input
                id="dian-token2"
                v-model="draft.token2"
                name="token2"
                :type="revealed.token2 ? 'text' : 'password'"
                autocomplete="new-password"
                placeholder="可留空；也可粘贴 __Host-portal_token"
              /><button
                class="button button-secondary"
                type="button"
                @click="revealed.token2 = !revealed.token2"
              >
                {{ revealed.token2 ? '隐藏' : '显示' }}
              </button>
            </div>
            <small>有邮箱与密码时可留空；手动粘贴仍可用。</small>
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
