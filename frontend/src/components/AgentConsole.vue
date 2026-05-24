<template>
  <div class="monitor-shell" :style="{ '--assistant-panel-width': `${assistantPanelWidth}px` }">
    <AgentConsoleMonitorList
      :system-health-class="systemHealthClass"
      :system-health-text="systemHealthText"
      :monitor-search="monitorSearch"
      :status-filters="statusFilters"
      :active-status-filter="activeStatusFilter"
      :filtered-barns="filteredBarns"
      :selected-barn-id="selectedBarnId"
      @update:monitor-search="setSearch"
      @update:active-status-filter="setStatusFilter"
      @select-barn="selectBarn"
    />

    <AgentConsoleRealtimePanel
      :selected-barn="selectedBarn"
      :live-image="activeLiveImage"
      :stream-url="previewStreamUrl"
      :stream-player="previewPlayer"
      :stream-state="previewSocketState"
      :reconnect-token="previewReconnectToken"
      :time-display="timeDisplay"
      :date-display="dateDisplay"
      :weather-summary="weatherSummary"
      :behavior-trend-option="behaviorTrendOption"
      :active-insight-chart="activeInsightChart"
      :download-panel-visible="downloadPanelVisible"
      :download-form="downloadForm"
      :download-task="downloadTask"
      :can-download-recording="!!selectedBarn.cameraCode && selectedBarn.playbackSupported !== false"
      @open-workbench="showWorkbench = true"
      @request-reconnect="handleReconnectRequest"
      @stream-recovered="handleStreamRecovered"
      @toggle-download-panel="toggleDownloadPanel"
      @update-download-form="downloadForm = $event"
      @submit-download="submitRecordingDownload(selectedBarn.cameraCode)"
      @clear-download-result="clearDownloadResult"
    />

    <AgentConsoleAssistantPanel
      :suggested-prompts="suggestedPrompts"
      :messages="messages"
      :executing="executing"
      :streaming-reply="streamingReply"
      :latest-result="latestResult"
      :current-plan="currentPlan"
      :tool-catalog="toolCatalog"
      :planner-source-label="plannerSourceLabel"
      :execution-steps="executionSteps"
      :user-input="userInput"
      :attached-file="attachedFile"
      :file-kind-label="fileKindLabel"
      :set-message-stream-ref="setMessageStreamRef"
      :selected-digital-employee-id="selectedDigitalEmployee?.id || ''"
      @update:user-input="setUserInput($event)"
      @prompt-select="setUserInput($event)"
      @agent-select="setDigitalEmployee"
      @composer-keydown="handleComposerKeydown"
      @file-change="handleFileChange"
      @clear-file="clearAttachedFile"
      @submit="submitTask"
      @resize-start="startAssistantResize"
    />

    <AgentConsoleWorkbenchDrawer
      :show-workbench="showWorkbench"
      :preview-tools="previewTools"
      :active-workbench-id="activeWorkbenchId"
      :active-workbench-component="activeWorkbenchComponent"
      :detection-workbench-mode="detectionWorkbenchMode"
      @toggle-workbench="toggleWorkbench"
      @open-workbench="openWorkbench"
    />
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { useBarnStore } from '@/stores/barn'
import { useChatStore } from '@/stores/chat'
import { useWorkbenchStore } from '@/stores/workbench'
import { useDownloadStore } from '@/stores/download'
import { useStreamStore } from '@/stores/stream'

import AgentConsoleMonitorList from '@/components/agent-console/AgentConsoleMonitorList.vue'
import AgentConsoleRealtimePanel from '@/components/agent-console/AgentConsoleRealtimePanel.vue'
import AgentConsoleAssistantPanel from '@/components/agent-console/AgentConsoleAssistantPanel.vue'
import AgentConsoleWorkbenchDrawer from '@/components/agent-console/AgentConsoleWorkbenchDrawer.vue'

const systemName = '奶牛行为智能监管系统'

const barnStore = useBarnStore()
const chatStore = useChatStore()
const workbenchStore = useWorkbenchStore()
const downloadStore = useDownloadStore()
const streamStore = useStreamStore()

const {
  barns,
  monitorSearch,
  activeStatusFilter,
  selectedBarn,
  selectedBarnId,
  selectedCameraCode,
  activeLiveImage,
  systemHealthText,
  systemHealthClass,
  statusFilters,
  filteredBarns,
} = storeToRefs(barnStore)
const { selectBarn, setSearch, setStatusFilter, loadCameras } = barnStore

const {
  suggestedPrompts,
  messages,
  userInput,
  attachedFile,
  messageStreamRef,
  executing,
  streamingReply,
  currentPlan,
  executionSteps,
  latestResult,
  selectedDigitalEmployee,
} = storeToRefs(chatStore)
const {
  setMessageStreamRef,
  setUserInput,
  setDigitalEmployee,
  clearAttachedFile,
  handleFileChange,
  handleComposerKeydown,
  fileKindLabel,
  createBehaviorTrendOption,
  createDefaultInsightChart,
  submitTask,
} = chatStore

const {
  showWorkbench,
  activeWorkbenchId,
  detectionWorkbenchMode,
  activeWorkbenchComponent,
} = storeToRefs(workbenchStore)
const { toolCatalog, previewTools, openWorkbench, toggleWorkbench } = workbenchStore

const {
  downloadPanelVisible,
  downloadForm,
  downloadTask,
} = storeToRefs(downloadStore)
const {
  toggleDownloadPanel,
  submitRecordingDownload,
  stopDownloadStatusPolling,
  clearDownloadResult,
} = downloadStore

const {
  previewAutoConnect,
  previewStreamUrl,
  previewPlayer,
  previewSocketState,
  previewReconnectToken,
} = storeToRefs(streamStore)
const {
  closePreview,
  handleReconnectRequest,
  handleStreamRecovered,
  syncPreviewBySelection,
} = streamStore

const now = ref(new Date())
const assistantPanelWidth = ref(360)
const assistantPanelMinWidth = 340
const assistantPanelMaxWidth = 680
let timer = null
let stopAssistantResize = null

const timeDisplay = computed(() => new Intl.DateTimeFormat('zh-CN', {
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hour12: false,
}).format(now.value))

const dateDisplay = computed(() => new Intl.DateTimeFormat('zh-CN', {
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
}).format(now.value))

const weatherSummary = computed(() => `多云 ${selectedBarn.value.environment.temperature}°C`)

const plannerSourceLabel = computed(() => {
  if (!currentPlan.value) return '尚未规划'
  if (currentPlan.value.source === 'digital_employee') return '由数字员工接待'
  return currentPlan.value.source === 'llm' ? '由大模型自动规划' : '由本地规则兜底规划'
})

const behaviorTrendOption = computed(() => createBehaviorTrendOption(selectedBarn.value))
const activeInsightChart = computed(() => latestResult.value?.chart || createDefaultInsightChart(selectedBarn.value, barns.value))

function startAssistantResize(event) {
  event.preventDefault()

  const startX = event.clientX
  const startWidth = assistantPanelWidth.value

  // 处理鼠标移动事件
  function handlePointerMove(moveEvent) {
    const nextWidth = startWidth + startX - moveEvent.clientX
    assistantPanelWidth.value = Math.min(assistantPanelMaxWidth, Math.max(assistantPanelMinWidth, nextWidth))
  }

  // 处理鼠标释放事件
  function handlePointerUp() {
    document.body.classList.remove('assistant-panel-resizing')
    window.removeEventListener('pointermove', handlePointerMove)
    window.removeEventListener('pointerup', handlePointerUp)
    stopAssistantResize = null
  }

  document.body.classList.add('assistant-panel-resizing')
  window.addEventListener('pointermove', handlePointerMove)
  window.addEventListener('pointerup', handlePointerUp)
  stopAssistantResize = handlePointerUp
}

onMounted(() => {
  document.title = systemName
  timer = window.setInterval(() => {
    now.value = new Date()
  }, 1000)
  loadCameras()
})

onBeforeUnmount(() => {
  if (timer) {
    window.clearInterval(timer)
  }
  if (stopAssistantResize) {
    stopAssistantResize()
  }
  closePreview()
  stopDownloadStatusPolling()
})

watch(
  () => [selectedCameraCode.value, selectedBarn.value?.id, previewAutoConnect.value],
  () => {
    syncPreviewBySelection({
      barn: selectedBarn.value,
      cameraCode: selectedCameraCode.value,
      autoConnect: previewAutoConnect.value,
    })
  },
  { immediate: true }
)

watch(
  () => messages.value.length,
  async () => {
    await nextTick()
    if (messageStreamRef.value) {
      messageStreamRef.value.scrollTop = messageStreamRef.value.scrollHeight
    }
  }
)
</script>

<style>
.monitor-shell {
  display: grid;
  grid-template-columns: 320px minmax(0, 1fr) var(--assistant-panel-width, 360px);
  gap: 0.85rem;
  height: 100vh;
  padding: 0.85rem;
  box-sizing: border-box;
  overflow: hidden;
  align-items: stretch;
  color: #eef7ff;
}

.assistant-panel-resizing {
  cursor: col-resize;
  user-select: none;
}

.panel-shell {
  border-radius: 24px;
  background: linear-gradient(180deg, rgba(5, 18, 38, 0.96), rgba(7, 27, 49, 0.94));
  border: 1px solid rgba(32, 127, 255, 0.22);
  box-shadow: 0 18px 48px rgba(4, 16, 34, 0.34), inset 0 0 0 1px rgba(64, 152, 255, 0.05);
}

.panel-title-row,
.section-head,
.selected-barn-title,
.tool-plan-head,
.report-head,
.trace-card-head,
.composer-footer {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  align-items: start;
}

.panel-kicker {
  display: inline-flex;
  padding: 0.28rem 0.72rem;
  border-radius: 999px;
  background: rgba(0, 163, 255, 0.12);
  border: 1px solid rgba(0, 163, 255, 0.16);
  color: #7fcfff;
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.panel-title-row h2,
.section-head h3,
.selected-barn-title h3,
.report-head strong,
.tool-plan-head strong,
.trace-card-head strong,
.ai-title-row h2 {
  margin: 0.55rem 0 0;
}

.run-indicator {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.45rem 0.8rem;
  font-size: 0.88rem;
  border-radius: 999px;
  background: rgba(18, 173, 109, 0.12);
  color: #8df7be;
}

.run-indicator.warning {
  background: rgba(255, 105, 97, 0.12);
  color: #ff8a85;
}

.run-indicator.connected {
  background: rgba(56, 217, 169, 0.12);
}

.dot {
  width: 9px;
  height: 9px;
  border-radius: 999px;
  background: currentColor;
  box-shadow: 0 0 12px currentColor;
}


@media (max-width: 1480px) {
  .monitor-shell {
    grid-template-columns: 300px minmax(0, 1fr) var(--assistant-panel-width, 340px);
  }
}

@media (max-width: 1200px) {
  .monitor-shell {
    grid-template-columns: 1fr;
    height: auto;
    overflow: visible;
  }
}

@media (max-width: 768px) {
  .monitor-shell {
    padding: 0.75rem;
  }

  .panel-title-row,
  .section-head,
  .selected-barn-title,
  .composer-footer {
    flex-direction: column;
    align-items: stretch;
  }

}
</style>
