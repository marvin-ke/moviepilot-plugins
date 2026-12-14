<script setup lang="ts">
import { ref } from 'vue';
import type { PluginConfig } from '../types';

const props = defineProps<{
  draft: PluginConfig;
  dirty: boolean;
  loading: boolean;
  saving: boolean;
  statusMessage: string;
}>();

const emit = defineEmits<{
  save: [];
  reset: [];
  reload: [];
  'jump-site': [];
}>();

const showCookie = ref(false);
const showCookie2 = ref(false);
const CRON_PRESETS = ['43 9 * * *', '15 8 * * *', '30 12 * * *', '43 9,21 * * *'];

function numberInput(key: 'retry' | 'retry_interval', event: Event, fallback: number) {
  const raw = (event.target as HTMLInputElement).value;
  if (raw === '') {
    props.draft[key] = fallback;
    return;
  }
  const value = Number(raw);
  if (Number.isFinite(value)) props.draft[key] = Math.trunc(value);
}

function submit(event: Event) {
  event.preventDefault();
  emit('save');
}
</script>

<template>
  <form class="shtsign-settings-form" autocomplete="off" @submit="submit">
    <div class="settings-sections">
      <section class="panel settings-card">
        <div class="section-head">
          <div>
            <h2>通用调度与重试</h2>
            <p>定时每天执行一次完整签到与点选验证码识别；失败后按配置自动重试。</p>
          </div>
          <span class="section-kicker">GENERAL</span>
        </div>

        <div class="toggle-grid">
          <label class="toggle-tile">
            <span class="toggle-copy"
              ><strong>启用插件</strong
              ><small>开启后按 Cron 表达式定时自动执行 98堂签到。</small></span
            >
            <input v-model="draft.enabled" class="switch-input" type="checkbox" />
          </label>
          <label class="toggle-tile">
            <span class="toggle-copy"
              ><strong>发送通知</strong
              ><small>每次签到完成后合并发送一条汇总通知（纯文本）。</small></span
            >
            <input v-model="draft.notify" class="switch-input" type="checkbox" />
          </label>
          <label class="toggle-tile">
            <span class="toggle-copy"
              ><strong>立即签到一次</strong
              ><small>保存后立即执行一轮签到与核验，随后自动复位。</small></span
            >
            <input v-model="draft.run_once" class="switch-input" type="checkbox" />
          </label>
        </div>

        <div class="fields-grid">
          <div class="field-group span-2">
            <label for="sht-cron">定时表达式</label
            ><input
              id="sht-cron"
              v-model="draft.cron"
              class="text-input mono"
              placeholder="43 9 * * *"
            />
            <div class="preset-row">
              <button
                v-for="preset in CRON_PRESETS"
                :key="preset"
                type="button"
                class="preset-chip"
                :class="{ active: draft.cron === preset }"
                @click="draft.cron = preset"
              >
                {{ preset }}
              </button>
            </div>
          </div>
          <div class="field-group">
            <label for="sht-retry">失败重试次数</label
            ><input
              id="sht-retry"
              :value="draft.retry"
              class="text-input mono"
              type="number"
              min="0"
              max="5"
              @input="numberInput('retry', $event, 2)"
            /><small>范围 0~5；设 0 表示不自动重试。</small>
          </div>
          <div class="field-group">
            <label for="sht-retry-interval">失败重试间隔（分钟）</label
            ><input
              id="sht-retry-interval"
              :value="draft.retry_interval"
              class="text-input mono"
              type="number"
              min="1"
              max="240"
              @input="numberInput('retry_interval', $event, 10)"
            /><small>范围 1~240 分钟。</small>
          </div>
        </div>
      </section>

      <section class="panel settings-card forum-sht">
        <div class="section-head">
          <div>
            <h2>98堂账号与网络</h2>
            <p>支持双账号对称配置 UID 与完整 Cookie，凭据仅保存在插件配置中。</p>
          </div>
          <button type="button" class="section-link" @click="$emit('jump-site')">站点任务</button>
        </div>

        <div class="fields-grid">
          <div class="field-group span-2">
            <label for="sht-remark">账号 1 备注（可选）</label
            ><input
              id="sht-remark"
              v-model="draft.remark"
              class="text-input"
              placeholder="例如：主号 / 小号（留空默认显示 UID）"
            /><small>用于状态页卡片与通知标题区分账号。</small>
          </div>
          <div class="field-group">
            <label for="sht-uid">账号 1 · 数字 UID</label
            ><input
              id="sht-uid"
              v-model="draft.uid"
              class="text-input mono"
              placeholder="例如：123456"
            /><small>98堂个人空间地址中的数字 UID。</small>
          </div>
          <div class="field-group span-2">
            <label for="sht-cookie">账号 1 · 完整 Cookie</label>
            <div class="secret-row">
              <input
                id="sht-cookie"
                v-model="draft.cookie"
                class="text-input mono"
                :type="showCookie ? 'text' : 'password'"
                placeholder="粘贴浏览器完整 Cookie（需包含 *_auth 与 *_saltkey）"
              /><button type="button" class="ghost-button" @click="showCookie = !showCookie">
                {{ showCookie ? '隐藏' : '显示' }}
              </button>
            </div>
            <small>仅保存在插件配置中，工作台接口不会返回原文。</small>
          </div>

          <div class="field-group span-2 account-divider">
            <label for="sht-remark2">账号 2 备注（可选）</label
            ><input
              id="sht-remark2"
              v-model="draft.remark2"
              class="text-input"
              placeholder="例如：备用号（若配置下方 UID 与 Cookie 将与账号 1 一起自动签到）"
            /><small>留空不启用账号 2；填写下方 UID 与 Cookie 后与账号 1 一起自动签到。</small>
          </div>
          <div class="field-group">
            <label for="sht-uid2">账号 2 · 数字 UID</label
            ><input
              id="sht-uid2"
              v-model="draft.uid2"
              class="text-input mono"
              placeholder="例如：654321"
            /><small>第二个账号的数字 UID。</small>
          </div>
          <div class="field-group span-2">
            <label for="sht-cookie2">账号 2 · 完整 Cookie</label>
            <div class="secret-row">
              <input
                id="sht-cookie2"
                v-model="draft.cookie2"
                class="text-input mono"
                :type="showCookie2 ? 'text' : 'password'"
                placeholder="粘贴第二个账号的完整 Cookie（需包含 *_auth 与 *_saltkey）"
              /><button type="button" class="ghost-button" @click="showCookie2 = !showCookie2">
                {{ showCookie2 ? '隐藏' : '显示' }}
              </button>
            </div>
            <small>与账号 1 完全隔离执行，并合并至同一条汇总通知。</small>
          </div>

          <div class="field-group">
            <label for="sht-proxy">自定义代理（可选）</label
            ><input
              id="sht-proxy"
              v-model="draft.proxy"
              class="text-input mono"
              placeholder="http://127.0.0.1:7890"
            /><small>开启下方「使用系统代理」时将忽略此项。</small>
          </div>
          <label class="toggle-tile inline-toggle">
            <span class="toggle-copy"
              ><strong>使用系统代理</strong
              ><small>使用 MoviePilot 系统设置中的代理服务器（推荐开启）。</small></span
            >
            <input v-model="draft.use_system_proxy" class="switch-input" type="checkbox" />
          </label>
        </div>
      </section>
    </div>

    <div class="info-banner muted-banner">
      <span class="banner-icon" aria-hidden="true">i</span
      ><span>页面展示后端本地缓存。打开页面与刷新数据都不会发起签到或访问站点。</span>
    </div>

    <div class="panel save-bar">
      <div class="save-meta">
        <span v-if="dirty" class="dirty-dot" aria-hidden="true" />{{ statusMessage }}
      </div>
      <div class="save-actions">
        <button
          type="button"
          class="ghost-button"
          :disabled="loading || saving"
          @click="$emit('reload')"
        >
          重新读取</button
        ><button
          type="button"
          class="ghost-button"
          :disabled="!dirty || saving"
          @click="$emit('reset')"
        >
          撤销修改</button
        ><button type="submit" class="primary-button" :disabled="saving || loading">
          <span v-if="saving" class="spinner" aria-hidden="true" /><span v-else>✓</span>
          {{ saving ? '保存中…' : '保存配置' }}
        </button>
      </div>
    </div>
  </form>
</template>
