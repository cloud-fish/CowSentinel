<template>
  <main class="center-column">
    <section class="panel-shell top-center-card">
      <div class="panel-title-row center-title-row">
        <div>
          <span class="panel-kicker">Realtime Screen</span>
          <h2>牛舍监控数据大屏</h2>
        </div>
        <div class="center-top-meta">
          <span class="monitor-chip">实时监控中</span>
          <span>{{ timeDisplay }}</span>
          <span>{{ dateDisplay }}</span>
          <span>{{ weatherSummary }}</span>
        </div>
      </div>

      <div class="selected-barn-title">
        <div>
          <h3>{{ selectedBarn.name }}（{{ selectedBarn.zone }}）</h3>
          <p>{{ selectedBarn.manager }} · {{ selectedBarn.statusHeadline }}</p>
        </div>
        <div class="title-actions">
          <div class="workbench-launcher">
            <span class="workbench-inline-label">Professional Tools</span>
            <button type="button" class="outline-action" @click="emit('open-workbench')">打开专业工具</button>
          </div>
          <div class="download-launcher">
            <span class="workbench-inline-label download-label">Recording</span>
            <button
              type="button"
              class="outline-action download-btn"
              :disabled="!canDownloadRecording || downloadTask.status === 'submitting' || downloadTask.status === 'downloading'"
              @click="emit('toggle-download-panel')"
            >
              {{ downloadPanelVisible ? '收起下载' : '下载录像' }}
            </button>
          </div>
        </div>
      </div>

      <div v-if="downloadPanelVisible" class="download-panel">
        <div class="download-form">
          <div class="download-form-row">
            <label class="download-field">
              <span>当前摄像头</span>
              <span class="download-value">{{ selectedBarn.cameraCode || '未选择' }}</span>
            </label>
          </div>
          <div class="download-form-row">
            <label class="download-field">
              <span>开始时间</span>
              <input
                type="datetime-local"
                class="download-input"
                :value="downloadForm.startTimeLocal"
                @input="emit('update-download-form', { ...downloadForm, startTimeLocal: $event.target.value })"
              >
            </label>
            <label class="download-field">
              <span>下载时长</span>
              <select
                class="download-input"
                :value="downloadForm.durationSeconds"
                @change="emit('update-download-form', { ...downloadForm, durationSeconds: parseInt($event.target.value) })"
              >
                <option value="30">30 秒</option>
                <option value="60">60 秒</option>
                <option value="120">120 秒</option>
                <option value="300">300 秒</option>
                <option value="600">600 秒</option>
              </select>
            </label>
          </div>
          <div class="download-form-row">
            <label class="download-field download-field-full">
              <span>文件名（可选）</span>
              <input
                type="text"
                class="download-input"
                placeholder="留空自动生成"
                :value="downloadForm.outputFilename"
                @input="emit('update-download-form', { ...downloadForm, outputFilename: $event.target.value })"
              >
            </label>
          </div>
          <div class="download-form-actions">
            <button
              type="button"
              class="download-submit-btn"
              :disabled="downloadTask.isSubmitting || downloadTask.status === 'downloading'"
              @click="emit('submit-download')"
            >
              {{ downloadTask.isSubmitting ? '提交中...' : '开始下载' }}
            </button>
            <button
              type="button"
              class="download-cancel-btn"
              @click="emit('toggle-download-panel')"
            >
              收起
            </button>
          </div>
        </div>

        <div v-if="downloadTask.status !== 'idle' && downloadTask.status !== 'submitting'" class="download-status">
          <div v-if="downloadTask.status === 'queued'" class="download-status-queued">
            <span class="download-spinner"></span>
            <span>任务排队中...</span>
          </div>
          <div v-else-if="downloadTask.status === 'downloading'" class="download-status-progress">
            <div class="download-progress-header">
              <span>下载中 {{ downloadTask.progressPercent }}%</span>
              <span v-if="downloadTask.speed">{{ downloadTask.speed }}</span>
            </div>
            <div class="download-progress-bar">
              <div class="download-progress-fill" :style="{ width: downloadTask.progressPercent + '%' }"></div>
            </div>
            <div class="download-progress-detail">
              {{ formatDuration(downloadTask.downloadedDuration) }} / {{ formatDuration(downloadTask.totalDuration) }}
            </div>
          </div>
          <div v-else-if="downloadTask.status === 'completed'" class="download-status-completed">
            <div class="download-success-icon">✓</div>
            <div class="download-success-text">
              <span>录像已生成</span>
              <span v-if="downloadTask.filePath" class="download-filepath">{{ downloadTask.filePath }}</span>
            </div>
            <button
              v-if="downloadTask.downloadUrl"
              type="button"
              class="download-link-btn"
              @click="handleDownloadClick(downloadTask.downloadUrl)"
            >
              点击下载
            </button>
          </div>
          <div v-else-if="downloadTask.status === 'failed'" class="download-status-failed">
            <div class="download-error-icon">✗</div>
            <span class="download-error-text">{{ downloadTask.errorMessage || '下载失败' }}</span>
            <button type="button" class="download-retry-btn" @click="emit('clear-download-result')">清除</button>
          </div>
        </div>
      </div>

      <div class="live-scene-card" :class="selectedBarn.status">
        <div v-if="selectedBarn.alertHeadline" class="alert-strip">
          <strong>{{ selectedBarn.alertHeadline }}</strong>
          <span>{{ selectedBarn.alertDetail }}</span>
        </div>

        <div class="live-scene-wrapper">
          <template v-if="shouldUseVideoStream">
            <video ref="videoRef" class="live-scene-image" autoplay muted controls playsinline />
            <div class="scene-stream-pill" :class="streamStateClass">{{ streamStatusText }}</div>
          </template>
          <img v-else :src="liveImage || selectedBarn.thumbnail || selectedBarn.liveImage" :alt="selectedBarn.name" class="live-scene-image">

          <div class="scene-info-box">
            <strong>{{ selectedBarn.cameraLabel || selectedBarn.name }}</strong>
            <span v-if="selectedBarn.slotNo">画面位 #{{ selectedBarn.slotNo }} · </span>
            <span>{{ selectedBarn.statusText || '在线' }}</span>
          </div>
        </div>
      </div>
    </section>

    <section class="behavior-row">
      <article
        v-for="item in selectedBarn.behaviorStats"
        :key="item.key"
        class="behavior-card panel-shell"
        :class="item.tone"
      >
        <div class="behavior-card-topline">
          <div class="behavior-card-label">{{ item.label }}</div>
          <div class="behavior-card-note">{{ item.note }}</div>
        </div>
        <div class="behavior-card-value">{{ item.value }}</div>
      </article>
    </section>

    <section class="analytics-row">
      <article class="panel-shell env-card">
        <div class="section-head">
          <div>
            <span class="panel-kicker">Environment</span>
            <h3>环境监控数据</h3>
          </div>
        </div>

        <div class="env-metric-list">
          <div class="env-metric-item">
            <span>温度</span>
            <strong>{{ selectedBarn.environment.temperature }}°C</strong>
            <small>{{ selectedBarn.environment.temperatureState }}</small>
          </div>
          <div class="env-metric-item">
            <span>湿度</span>
            <strong>{{ selectedBarn.environment.humidity }}%RH</strong>
            <small>{{ selectedBarn.environment.humidityState }}</small>
          </div>
          <div class="env-metric-item">
            <span>氨气浓度</span>
            <strong>{{ selectedBarn.environment.ammonia }} PPM</strong>
            <small>{{ selectedBarn.environment.ammoniaState }}</small>
          </div>
          <div class="env-metric-item">
            <span>活动舒适度</span>
            <strong>{{ selectedBarn.environment.comfort }}</strong>
            <small>{{ selectedBarn.environment.note }}</small>
          </div>
        </div>
      </article>

      <article class="panel-shell chart-card trend-card">
        <EChartPanel
          :option="behaviorTrendOption"
          title="今日行为趋势"
          :subtitle="selectedBarn.trendSubtitle"
        >
          <template #extra>
            <div class="mini-badge">{{ selectedBarn.highlightTime }}</div>
          </template>
        </EChartPanel>
      </article>

      <article class="panel-shell chart-card ai-chart-card">
        <EChartPanel
          :option="activeInsightChart.option"
          :title="activeInsightChart.title"
          :subtitle="activeInsightChart.subtitle"
        >
          <template #extra>
            <div class="mini-badge accent">{{ activeInsightChart.badge }}</div>
          </template>
        </EChartPanel>
      </article>
    </section>
  </main>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import Hls from 'hls.js'
import EChartPanel from '@/components/dashboard/EChartPanel.vue'

const props = defineProps({
  selectedBarn: { type: Object, required: true },
  liveImage: { type: String, default: '' },
  streamUrl: { type: String, default: '' },
  streamPlayer: { type: String, default: '' },
  streamState: { type: String, default: 'idle' },
  reconnectToken: { type: Number, default: 0 },
  timeDisplay: { type: String, required: true },
  dateDisplay: { type: String, required: true },
  weatherSummary: { type: String, required: true },
  behaviorTrendOption: { type: Object, required: true },
  activeInsightChart: { type: Object, required: true },
  downloadPanelVisible: { type: Boolean, default: false },
  downloadForm: { type: Object, required: true },
  downloadTask: { type: Object, required: true },
  canDownloadRecording: { type: Boolean, default: false },
})

const emit = defineEmits(['open-workbench', 'request-reconnect', 'stream-recovered', 'toggle-download-panel', 'update-download-form', 'submit-download', 'clear-download-result'])
const videoRef = ref(null)
let hls = null
let hlsSourceUrl = ''
let isManualDestroy = false

const shouldUseVideoStream = computed(() => {
  const normalizedPlayer = (props.streamPlayer || '').toLowerCase()
  const isHlsPlayer = !normalizedPlayer || normalizedPlayer === 'hls'
  const hasStreamUrl = !!props.streamUrl
  return isHlsPlayer && hasStreamUrl
})
const streamStatusText = computed(() => {
  if (!props.streamUrl) return ''
  return {
    idle: '未连接',
    connecting: '连接中',
    open: 'HLS 播放中',
    closed: '已断开',
    error: '播放异常',
  }[props.streamState] || props.streamState
})
const streamStateClass = computed(() => props.streamState || 'idle')

/**
 * 格式化时长（秒）为 MM:SS 或 HH:MM:SS 格式
 * @param {number} seconds - 秒数
 * @returns {string} 格式化后的时间字符串
 */
function handleDownloadClick(url) {
  window.open(url, '_blank')
}

function formatDuration(seconds) {
  if (!seconds || seconds < 0) return '00:00'
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  if (h > 0) {
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  }
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

function destroyHls() {
  isManualDestroy = true
  if (hls) {
    hls.destroy()
    hls = null
  }
  hlsSourceUrl = ''
  if (videoRef.value) {
    videoRef.value.pause()
    videoRef.value.removeAttribute('src')
    videoRef.value.load()
  }
  // 延迟重置标记，避免 teardown 过程中的事件触发重连
  setTimeout(() => {
    isManualDestroy = false
  }, 100)
}

async function attachStream() {
  await nextTick()
  const video = videoRef.value
  if (!video || !shouldUseVideoStream.value || !props.streamUrl) {
    destroyHls()
    return
  }

  destroyHls()

  if (video.canPlayType('application/vnd.apple.mpegurl')) {
    video.src = props.streamUrl
    await video.play().catch(() => {})
    return
  }

  if (Hls.isSupported()) {
    hlsSourceUrl = props.streamUrl.includes('?')
      ? `${props.streamUrl}&_ts=${Date.now()}`
      : `${props.streamUrl}?_ts=${Date.now()}`
    hls = new Hls({
      enableWorker: true,
      lowLatencyMode: true,
      liveSyncDurationCount: 2,
      liveMaxLatencyDurationCount: 4,
      backBufferLength: 8,
      maxBufferLength: 8,
      maxMaxBufferLength: 12,
      liveBackBufferLength: 0,
      manifestLoadingMaxRetry: 6,
      levelLoadingMaxRetry: 6,
      fragLoadingMaxRetry: 6,
      manifestLoadingRetryDelay: 800,
      levelLoadingRetryDelay: 800,
      fragLoadingRetryDelay: 800,
    })
    hls.loadSource(hlsSourceUrl)
    hls.attachMedia(video)
    hls.on(Hls.Events.MANIFEST_PARSED, () => {
      video.play().catch(() => {})
    })
    
    // 监听播放成功事件，通知父组件重连恢复
    hls.on(Hls.Events.FRAG_BUFFERED, () => {
      if (video.readyState >= 2) {
        emit('stream-recovered', {
          cameraCode: props.selectedBarn?.cameraCode,
          barnId: props.selectedBarn?.id,
        })
      }
    })
    hls.on(Hls.Events.ERROR, (_, data) => {
      if (!hls || isManualDestroy) return
      
      // NETWORK_ERROR: 尝试重新加载
      if (data?.fatal && data.type === Hls.ErrorTypes.NETWORK_ERROR) {
        console.warn('[RealtimePanel] HLS NETWORK_ERROR, 尝试 startLoad')
        hls.startLoad()
        return
      }
      
      // MEDIA_ERROR: 尝试恢复媒体错误
      if (data?.fatal && data.type === Hls.ErrorTypes.MEDIA_ERROR) {
        console.warn('[RealtimePanel] HLS MEDIA_ERROR, 尝试 recoverMediaError')
        hls.recoverMediaError()
        return
      }
      
      // 其他 fatal error: 无法自动恢复，触发重连请求
      if (data?.fatal) {
        console.error('[RealtimePanel] HLS fatal error, 触发重连:', data)
        destroyHls()
        emit('request-reconnect', {
          cameraCode: props.selectedBarn?.cameraCode,
          barnId: props.selectedBarn?.id,
          reason: data?.details || data?.type || 'fatal-hls-error',
        })
      }
    })
    return
  }

  video.src = props.streamUrl
  await video.play().catch(() => {})
}

watch(() => [props.streamUrl, props.streamPlayer, props.selectedBarn.id, props.reconnectToken], () => {
  attachStream()
}, { immediate: true })

onBeforeUnmount(() => {
  destroyHls()
})
</script>

<style scoped>
.center-column {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
  min-height: 0;
  overflow: hidden;
  height: calc(100vh - 1.7rem);
}

.top-center-card {
  display: flex;
  flex: 1.28;
  flex-direction: column;
  min-height: 0;
  padding: 0.85rem;
}

.center-top-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
  align-items: center;
  color: #cde1f6;
  font-size: 0.88rem;
  font-weight: 600;
}

.monitor-chip {
  padding: 0.5rem 0.82rem;
  border-radius: 999px;
  background: rgba(39, 207, 128, 0.14);
  color: #8df7be;
  font-weight: 700;
}

.outline-action {
  padding: 0.5rem 0.82rem;
  border-radius: 999px;
  background: rgba(13, 40, 74, 0.9);
  color: #cfe4ff;
  border: 1px solid rgba(56, 116, 183, 0.22);
  font-weight: 700;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.outline-action:hover {
  transform: translateY(-2px);
}

.workbench-launcher {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
}

.workbench-inline-label {
  display: inline-flex;
  align-items: center;
  padding: 0.46rem 0.72rem;
  border-radius: 999px;
  background: rgba(0, 163, 255, 0.12);
  border: 1px solid rgba(0, 163, 255, 0.18);
  color: #7fcfff;
  font-size: 0.74rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.live-scene-card {
  margin-top: 0.75rem;
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
  border-radius: 22px;
  overflow: hidden;
  border: 1px solid rgba(56, 116, 183, 0.2);
  background: rgba(7, 20, 38, 0.8);
}

.alert-strip {
  display: flex;
  justify-content: space-between;
  gap: 0.8rem;
  padding: 0.72rem 0.84rem;
  background: linear-gradient(135deg, rgba(156, 34, 34, 0.92), rgba(120, 20, 20, 0.88));
  color: #ffe0de;
  font-size: 0.88rem;
}

.live-scene-wrapper {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #08131f;
}

.live-scene-image {
  width: 100%;
  height: 100%;
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  display: block;
  background: #08131f;
}

.scene-stream-pill {
  position: absolute;
  left: 0.85rem;
  top: 0.85rem;
  padding: 0.5rem 0.78rem;
  border-radius: 999px;
  background: rgba(7, 20, 38, 0.72);
  border: 1px solid rgba(80, 167, 255, 0.3);
  color: #dff3ff;
  font-size: 0.78rem;
  font-weight: 700;
}

.scene-stream-pill.open { color: #8df7be; }
.scene-stream-pill.connecting { color: #ffd794; }
.scene-stream-pill.error,
.scene-stream-pill.closed { color: #ffb1b1; }

.scene-info-box {
  position: absolute;
  right: 0.85rem;
  bottom: 0.85rem;
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  padding: 0.62rem 0.78rem;
  border-radius: 14px;
  background: rgba(5, 17, 34, 0.74);
  color: #f3fbff;
  font-size: 0.82rem;
}

.behavior-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.32rem;
  align-items: stretch;
}

.behavior-card {
  min-height: 0;
  padding: 0.34rem 0.42rem;
  border-radius: 14px;
  background: linear-gradient(180deg, rgba(8, 27, 48, 0.96), rgba(7, 20, 38, 0.94));
}

.behavior-card-topline {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.3rem;
}

.behavior-card.danger { border-color: rgba(255, 84, 84, 0.28); background: linear-gradient(180deg, rgba(76, 14, 24, 0.92), rgba(40, 8, 14, 0.96)); }
.behavior-card.info { border-color: rgba(59, 162, 255, 0.28); }
.behavior-card.success { border-color: rgba(46, 216, 155, 0.28); }
.behavior-card.neutral { border-color: rgba(143, 157, 184, 0.24); }

.behavior-card-label { color: #b6d3ee; font-size: 0.78rem; line-height: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.behavior-card-value { margin-top: 0.14rem; font-size: 1.22rem; font-weight: 800; line-height: 1; color: #ffffff; white-space: nowrap; }
.behavior-card-note { color: #85a8cd; font-size: 0.64rem; line-height: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; flex-shrink: 0; }

.analytics-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.38rem;
  flex: 0.62;
  width: 100%;
  min-width: 0;
  min-height: 0;
  align-self: stretch;
  justify-self: stretch;
}

.analytics-row > * {
  min-width: 0;
}

.chart-card,
.env-card {
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
  padding: 0.48rem;
}

.env-metric-list {
  display: grid;
  flex: 1;
  gap: 0.6rem;
  min-height: 0;
  margin-top: 0.75rem;
  overflow-y: auto;
  overflow-x: hidden;
  scrollbar-width: thin;
  scrollbar-color: rgba(83, 155, 255, 0.65) transparent;
}

.env-metric-list::-webkit-scrollbar { width: 8px; }
.env-metric-list::-webkit-scrollbar-thumb { border-radius: 999px; background: rgba(83, 155, 255, 0.55); }

.env-metric-item {
  padding: 0.72rem 0.82rem;
  border-radius: 16px;
  background: rgba(10, 33, 60, 0.86);
  border: 1px solid rgba(56, 116, 183, 0.18);
}

.env-metric-item span { display: block; color: #8fb5dd; font-size: 0.88rem; }
.env-metric-item strong { display: block; margin-top: 0.28rem; font-size: 1.18rem; color: #ffffff; }
.env-metric-item small { color: rgba(184, 213, 240, 0.82); }

.mini-badge {
  padding: 0.5rem 0.82rem;
  border-radius: 999px;
  background: rgba(12, 56, 104, 0.92);
  color: #9dd9ff;
  font-weight: 700;
}

.mini-badge.accent {
  background: rgba(163, 76, 0, 0.22);
  color: #ffd294;
}

@media (max-width: 1480px) {
  .analytics-row {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.4rem;
  }

  .ai-chart-card {
    grid-column: auto;
  }
}

@media (max-width: 1200px) {
  .center-column {
    min-height: auto;
    height: auto;
  }
}

@media (max-width: 900px) {
  .behavior-row,
  .analytics-row {
    grid-template-columns: 1fr;
  }

  .live-scene-image {
    height: 280px;
  }
}

@media (max-width: 768px) {
  .top-center-card,
  .behavior-card,
  .env-card,
  .chart-card {
    padding: 0.85rem;
  }

  .center-top-meta {
    width: 100%;
  }
}

.title-actions {
  display: flex;
  gap: 0.6rem;
  align-items: center;
}

.download-launcher {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
}

.workbench-inline-label.download-label {
  background: rgba(46, 216, 155, 0.12);
  border-color: rgba(46, 216, 155, 0.18);
  color: #8df7be;
}

.outline-action.download-btn {
  background: rgba(10, 40, 28, 0.9);
}

.outline-action.download-btn:hover:not(:disabled) {
  border-color: rgba(46, 216, 155, 0.4);
}

.outline-action:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.download-panel {
  margin-top: 0.6rem;
  padding: 0.75rem;
  border-radius: 16px;
  background: rgba(10, 33, 60, 0.86);
  border: 1px solid rgba(56, 116, 183, 0.28);
}

.download-form {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}

.download-form-row {
  display: flex;
  gap: 0.6rem;
  align-items: flex-end;
}

.download-field {
  display: flex;
  flex-direction: column;
  gap: 0.28rem;
  flex: 1;
}

.download-field-full {
  flex: 100%;
}

.download-field > span {
  font-size: 0.78rem;
  color: #8fb5dd;
  font-weight: 600;
}

.download-value {
  font-size: 0.88rem;
  color: #eef7ff;
  font-weight: 600;
}

.download-input {
  padding: 0.42rem 0.6rem;
  border-radius: 10px;
  background: rgba(7, 20, 38, 0.9);
  border: 1px solid rgba(56, 116, 183, 0.32);
  color: #eef7ff;
  font-size: 0.82rem;
  outline: none;
  transition: border-color 0.2s ease;
}

.download-input:focus {
  border-color: rgba(0, 163, 255, 0.5);
}

.download-input::-webkit-calendar-picker-indicator {
  filter: invert(1);
  cursor: pointer;
}

.download-form-actions {
  display: flex;
  gap: 0.5rem;
  margin-top: 0.3rem;
}

.download-submit-btn {
  flex: 1;
  padding: 0.5rem 0.82rem;
  border-radius: 10px;
  background: linear-gradient(135deg, rgba(46, 216, 155, 0.32), rgba(46, 216, 155, 0.18));
  border: 1px solid rgba(46, 216, 155, 0.4);
  color: #8df7be;
  font-size: 0.88rem;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.2s ease, transform 0.15s ease;
}

.download-submit-btn:hover:not(:disabled) {
  background: linear-gradient(135deg, rgba(46, 216, 155, 0.42), rgba(46, 216, 155, 0.28));
  transform: translateY(-1px);
}

.download-submit-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.download-cancel-btn {
  padding: 0.5rem 0.82rem;
  border-radius: 10px;
  background: transparent;
  border: 1px solid rgba(143, 157, 184, 0.32);
  color: #8fb5dd;
  font-size: 0.88rem;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.2s ease, color 0.2s ease;
}

.download-cancel-btn:hover {
  border-color: rgba(143, 157, 184, 0.5);
  color: #cfe4ff;
}

.download-status {
  margin-top: 0.75rem;
  padding: 0.6rem;
  border-radius: 12px;
  background: rgba(7, 20, 38, 0.8);
}

.download-status-queued {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  color: #ffd794;
  font-size: 0.88rem;
}

.download-spinner {
  display: inline-block;
  width: 14px;
  height: 14px;
  border: 2px solid rgba(255, 215, 148, 0.3);
  border-top-color: #ffd794;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.download-status-progress {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}

.download-progress-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  color: #8df7be;
  font-size: 0.88rem;
  font-weight: 600;
}

.download-progress-bar {
  height: 8px;
  border-radius: 4px;
  background: rgba(56, 116, 183, 0.32);
  overflow: hidden;
}

.download-progress-fill {
  height: 100%;
  background: linear-gradient(90deg, rgba(46, 216, 155, 0.6), rgba(46, 216, 155, 0.9));
  border-radius: 4px;
  transition: width 0.3s ease;
}

.download-progress-detail {
  text-align: center;
  color: #8fb5dd;
  font-size: 0.78rem;
}

.download-status-completed {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  flex-wrap: wrap;
}

.download-success-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: rgba(46, 216, 155, 0.22);
  color: #8df7be;
  font-size: 1rem;
  font-weight: 700;
}

.download-success-text {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  flex: 1;
}

.download-success-text > span:first-child {
  color: #8df7be;
  font-size: 0.88rem;
  font-weight: 600;
}

.download-filepath {
  color: #8fb5dd;
  font-size: 0.72rem;
  word-break: break-all;
}

.download-link-btn {
  padding: 0.4rem 0.72rem;
  border-radius: 8px;
  background: rgba(0, 163, 255, 0.22);
  border: 1px solid rgba(0, 163, 255, 0.4);
  color: #7fcfff;
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s ease;
}

.download-link-btn:hover {
  background: rgba(0, 163, 255, 0.32);
}

.download-status-failed {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.download-error-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: rgba(255, 84, 84, 0.22);
  color: #ff5d5d;
  font-size: 1rem;
  font-weight: 700;
}

.download-error-text {
  flex: 1;
  color: #ffb1b1;
  font-size: 0.88rem;
}

.download-retry-btn {
  padding: 0.4rem 0.72rem;
  border-radius: 8px;
  background: transparent;
  border: 1px solid rgba(143, 157, 184, 0.32);
  color: #8fb5dd;
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.2s ease, color 0.2s ease;
}

.download-retry-btn:hover {
  border-color: rgba(143, 157, 184, 0.5);
  color: #cfe4ff;
}
</style>
