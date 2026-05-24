<template>
  <section class="right-column panel-shell">
    <div class="assistant-resize-handle" @pointerdown="emit('resize-start', $event)"></div>

    <div class="panel-title-row ai-title-row">
      <div>
        <span class="panel-kicker">AI Assistant</span>
        <h2>AI 智能问答助手</h2>
      </div>
      <div class="run-indicator connected">
        <span class="dot"></span>
        大模型已连接
      </div>
    </div>

    <p class="assistant-subtitle">基于你的牛场数据，自动选择工具并把分析图表同步到中间监控区。</p>

    <!-- 快捷问题 -->
    <div class="question-shortcuts">
      <button v-for="item in suggestedPrompts" :key="item" type="button" class="shortcut-chip" @click="emit('prompt-select', item)">
        {{ item }}
      </button>
    </div>

    <!-- AI 回复流 -->
    <div :ref="setMessageStreamRef" class="assistant-stream">
      <article v-for="(message, index) in messages" :key="index" class="assistant-message" :class="message.role">
        <div class="assistant-avatar">{{ message.role === 'user' ? '你' : 'AI' }}</div>
        <div class="assistant-bubble">
          <div class="assistant-bubble-head">
            <strong>{{ message.role === 'user' ? '用户任务' : '系统回复' }}</strong>
            <span v-if="message.tool">{{ toolCatalog[message.tool]?.label }}</span>
          </div>
          <div v-if="message.reasoning" class="assistant-thinking">
            <div class="assistant-thinking-head">
              <span class="thinking-pulse"></span>
              <strong>{{ message.tool === 'llm' ? '模型思考' : '执行过程' }}</strong>
            </div>
            <p>{{ message.reasoning }}</p>
          </div>
          <p v-if="message.content">{{ message.content }}</p>
          <p v-else-if="message.reasoning" class="assistant-answer-pending">正在整理最终回复...</p>
          <div v-else-if="message.streaming" class="assistant-inline-loading">
            <span></span><span></span><span></span>
            <p>正在连接模型流...</p>
          </div>
          <div v-if="message.fileName" class="assistant-file-note">附件：{{ message.fileName }}</div>
          <ul v-if="message.bullets?.length" class="assistant-bullet-list">
            <li v-for="bullet in message.bullets" :key="bullet">{{ bullet }}</li>
          </ul>
        </div>
      </article>

      <article v-if="executing && !hasStreamingAssistantMessage" class="assistant-message pending">
        <div class="assistant-avatar">AI</div>
        <div class="assistant-bubble pending-bubble">
          <div class="typing-line"><span></span><span></span><span></span></div>
          <p>{{ streamingReply ? '正在生成回复，请稍候。' : '思考中，正在规划任务。' }}</p>
        </div>
      </article>
    </div>

    <!-- 工具规划卡片 -->
    <div class="tool-plan-card compact-plan-card">
      <div class="tool-plan-head compact-plan-head">
        <div>
          <span class="tool-plan-label">规划与轨迹</span>
          <strong>{{ currentPlan ? toolCatalog[currentPlan.tool].label : '等待问题输入' }}</strong>
        </div>
        <small>{{ plannerSourceLabel }}</small>
      </div>
      <p class="compact-plan-reason">{{ currentPlan ? currentPlan.reason : '用户提问后，系统会先规划最匹配的工具。' }}</p>
      <div v-if="executionSteps.length" class="trace-list compact-trace-list">
        <div v-for="(step, index) in executionSteps" :key="`${step.title}-${index}`" class="trace-item compact-trace-item" :class="step.status">
          <span class="trace-dot"></span>
          <div>
            <strong>{{ step.title }}</strong>
            <p>{{ step.detail }}</p>
          </div>
        </div>
      </div>
      <p v-else class="empty-helper compact-empty-helper">这里会显示模型规划、工具调用和结果整理的过程。</p>
    </div>

    <div v-if="latestResult" class="report-card">
      <div class="report-head">
        <strong>分析结果报告</strong>
        <span>{{ latestResult.tool ? toolCatalog[latestResult.tool].label : '系统输出' }}</span>
      </div>
      <p class="report-summary">{{ latestResult.summary }}</p>
      <div v-if="latestResult.facts?.length" class="report-facts">
        <div v-for="fact in latestResult.facts" :key="fact.label" class="report-fact-item">
          <span>{{ fact.label }}</span>
          <strong>{{ fact.value }}</strong>
        </div>
      </div>
      <ul v-if="latestResult.highlights?.length" class="report-highlights">
        <li v-for="item in latestResult.highlights" :key="item">{{ item }}</li>
      </ul>
    </div>

    <div class="composer-card">
      <div class="agent-switcher" aria-label="智能体快捷入口">
        <button
          v-for="agent in intelligenceAgents"
          :key="agent.id"
          type="button"
          class="agent-button"
          :class="{ active: selectedDigitalEmployeeId === agent.id }"
          @click="emit('agent-select', agent)"
        >
          <span class="agent-mark">{{ agent.mark }}</span>
          <span class="agent-copy">
            <strong>{{ agent.label }}</strong>
            <small>{{ agent.description }}</small>
          </span>
        </button>
      </div>
      <div v-if="attachedFile" class="attached-file-card">
        <div>
          <strong>{{ attachedFile.name }}</strong>
          <span>{{ fileKindLabel(attachedFile) }}</span>
        </div>
        <button type="button" class="ghost-action" @click="clearFileAndInput">移除</button>
      </div>

      <textarea
        :value="userInput"
        class="question-input"
        placeholder="输入你的问题，例如：分析 2号牛舍今天异常卧倒偏多的原因；或上传视频后直接让系统分析。"
        @input="emit('update:userInput', $event.target.value)"
        @keydown="emit('composer-keydown', $event)"
      ></textarea>

      <div class="composer-footer">
        <label class="ghost-action upload-action">
          上传附件
          <input ref="fileInputRef" type="file" accept="image/*,video/*,.pcd" hidden @change="emit('file-change', $event)">
        </label>
        <span class="composer-tip">支持图片、视频、点云文件</span>
        <button type="button" class="primary-action" :disabled="executing || (!userInput.trim() && !attachedFile)" @click="emit('submit')">
          {{ executing ? '执行中...' : '发送问题' }}
        </button>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  suggestedPrompts: { type: Array, required: true },
  messages: { type: Array, required: true },
  executing: { type: Boolean, required: true },
  streamingReply: { type: Boolean, required: true },
  latestResult: { type: Object, default: null },
  currentPlan: { type: Object, default: null },
  toolCatalog: { type: Object, required: true },
  plannerSourceLabel: { type: String, required: true },
  executionSteps: { type: Array, required: true },
  userInput: { type: String, required: true },
  attachedFile: { default: null },
  fileKindLabel: { type: Function, required: true },
  setMessageStreamRef: { type: Function, default: null },
  selectedDigitalEmployeeId: { type: String, default: '' },
})

const emit = defineEmits(['update:userInput', 'prompt-select', 'agent-select', 'composer-keydown', 'file-change', 'clear-file', 'submit', 'resize-start'])
const fileInputRef = ref(null)

const hasStreamingAssistantMessage = computed(() => (
  props.messages.at(-1)?.role === 'assistant'
))

const intelligenceAgents = [
  {
    id: 'knowledge_agent',
    mark: '知',
    label: '知识顾问',
    description: '疾病问答',
  },
  {
    id: 'memory_agent',
    mark: '档',
    label: '档案管理员',
    description: '追溯历史',
  },
  {
    id: 'monitoring_agent',
    mark: '监',
    label: '数字监管员',
    description: '现场巡检',
  },
]

function clearFileAndInput() {
  emit('clear-file')
  if (fileInputRef.value) {
    fileInputRef.value.value = ''
  }
}
</script>

<style scoped>
.right-column {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  min-height: calc(100vh - 1.7rem);
  height: calc(100vh - 1.7rem);
  overflow-y: auto;
  overflow-x: hidden;
  padding: 0.85rem;
}

.assistant-resize-handle {
  position: absolute;
  top: 1rem;
  bottom: 1rem;
  left: -0.48rem;
  width: 0.72rem;
  cursor: col-resize;
  z-index: 4;
}

.assistant-resize-handle::after {
  content: '';
  position: absolute;
  top: 50%;
  left: 50%;
  width: 3px;
  height: 3.8rem;
  border-radius: 999px;
  background: rgba(127, 207, 255, 0.18);
  transform: translate(-50%, -50%);
  transition: background 0.18s ease, box-shadow 0.18s ease;
}

.assistant-resize-handle:hover::after {
  background: rgba(127, 207, 255, 0.72);
  box-shadow: 0 0 14px rgba(29, 125, 255, 0.38);
}

.assistant-subtitle {
  margin: 0.2rem 0 0;
  font-size: 0.9rem;
  line-height: 1.45;
  color: rgba(184, 213, 240, 0.82);
}

.question-shortcuts {
  display: flex;
  flex-wrap: nowrap;
  gap: 0.36rem;
  margin-top: -0.12rem;
  flex-shrink: 0;
  padding-bottom: 0.12rem;
  overflow-x: auto;
  overflow-y: hidden;
  scrollbar-width: none;
}

.question-shortcuts::-webkit-scrollbar {
  display: none;
}

.shortcut-chip,
.ghost-action,
.primary-action {
  border-radius: 999px;
  font-weight: 700;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.shortcut-chip,
.ghost-action {
  padding: 0.34rem 0.62rem;
  background: rgba(13, 40, 74, 0.9);
  color: #cfe4ff;
  border: 1px solid rgba(56, 116, 183, 0.22);
}

.shortcut-chip {
  flex: 0 0 auto;
  max-width: 15rem;
  min-height: 30px;
  font-size: 0.78rem;
  line-height: 1.15;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.shortcut-chip:hover,
.ghost-action:hover,
.primary-action:hover {
  transform: translateY(-2px);
}

.agent-switcher {
  display: flex;
  flex-wrap: nowrap;
  gap: 0.45rem;
  flex-shrink: 0;
  overflow-x: auto;
  overflow-y: hidden;
  padding: 0.08rem 0 0.18rem;
  scrollbar-width: none;
}

.agent-switcher::-webkit-scrollbar {
  display: none;
}

.agent-button {
  display: inline-flex;
  align-items: center;
  gap: 0.48rem;
  flex: 0 0 auto;
  min-width: 8.4rem;
  max-width: 10.6rem;
  min-height: 42px;
  padding: 0.42rem 0.56rem;
  border-radius: 12px;
  border: 1px solid rgba(80, 143, 205, 0.28);
  background: rgba(8, 29, 55, 0.94);
  color: #eef7ff;
  text-align: left;
  transition: transform 0.18s ease, border-color 0.18s ease, background 0.18s ease;
}

.agent-button:hover {
  transform: translateY(-2px);
  border-color: rgba(127, 207, 255, 0.58);
  background: rgba(12, 47, 84, 0.96);
}

.agent-button.active {
  border-color: rgba(46, 216, 155, 0.72);
  background: rgba(12, 65, 69, 0.96);
}

.agent-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 28px;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: rgba(29, 125, 255, 0.2);
  color: #7fcfff;
  font-size: 0.82rem;
  font-weight: 800;
}

.agent-copy {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 0.08rem;
}

.agent-copy strong,
.agent-copy small {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.agent-copy strong {
  font-size: 0.82rem;
}

.agent-copy small {
  color: rgba(184, 213, 240, 0.72);
  font-size: 0.72rem;
}

.assistant-stream {
  display: flex;
  flex-direction: column;
  flex: 1 1 460px;
  gap: 0.65rem;
  min-height: 440px;
  max-height: none;
  padding-right: 0.2rem;
  overflow-y: auto;
  overflow-x: hidden;
}

.assistant-message {
  display: grid;
  grid-template-columns: 40px minmax(0, 1fr);
  gap: 0.75rem;
}

.assistant-message.user {
  grid-template-columns: minmax(0, 1fr) 40px;
}

.assistant-message.user .assistant-avatar { order: 2; }
.assistant-message.user .assistant-bubble { order: 1; background: linear-gradient(135deg, rgba(19, 81, 163, 0.95), rgba(11, 111, 224, 0.92)); }

.assistant-avatar {
  width: 40px;
  height: 40px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #0f5fb4, #1d7dff);
  color: #ffffff;
  font-weight: 800;
}

.assistant-bubble {
  padding: 0.72rem 0.82rem;
  border-radius: 16px;
  background: rgba(10, 33, 60, 0.92);
  border: 1px solid rgba(56, 116, 183, 0.18);
}

.assistant-bubble-head {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  font-size: 0.92rem;
}

.assistant-bubble p {
  margin: 0.38rem 0 0;
  font-size: 0.9rem;
  line-height: 1.5;
  white-space: pre-wrap;
  color: rgba(184, 213, 240, 0.82);
}

.assistant-thinking {
  margin-top: 0.5rem;
  padding: 0.56rem 0.62rem;
  border-left: 3px solid rgba(240, 178, 94, 0.82);
  background: rgba(56, 48, 18, 0.5);
}

.assistant-thinking-head {
  display: inline-flex;
  align-items: center;
  gap: 0.38rem;
  color: #ffd48d;
  font-size: 0.78rem;
}

.assistant-thinking p {
  max-height: 9rem;
  margin-top: 0.36rem;
  overflow-y: auto;
  color: rgba(255, 228, 185, 0.84);
  font-size: 0.82rem;
  line-height: 1.45;
}

.thinking-pulse {
  width: 7px;
  height: 7px;
  border-radius: 999px;
  background: #ffd48d;
  box-shadow: 0 0 0 rgba(255, 212, 141, 0.44);
  animation: thinkingPulse 1.25s infinite ease-out;
}

.assistant-answer-pending {
  color: rgba(184, 213, 240, 0.66);
  font-style: italic;
}

.assistant-inline-loading {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  margin-top: 0.48rem;
}

.assistant-inline-loading span {
  width: 7px;
  height: 7px;
  border-radius: 999px;
  background: #7fcfff;
  animation: pulse 1.1s infinite ease-in-out;
}

.assistant-inline-loading span:nth-child(2) { animation-delay: 0.16s; }
.assistant-inline-loading span:nth-child(3) { animation-delay: 0.32s; }

.assistant-inline-loading p {
  margin: 0 0 0 0.28rem;
  color: rgba(184, 213, 240, 0.72);
  font-size: 0.84rem;
}

.assistant-file-note { color: rgba(184, 213, 240, 0.82); }
.assistant-bullet-list,
.report-highlights { margin: 0.7rem 0 0; padding-left: 1rem; }
.pending-bubble { background: rgba(56, 48, 18, 0.92); }

.typing-line { display: inline-flex; gap: 0.35rem; }
.typing-line span {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: #ffd48d;
  animation: pulse 1.1s infinite ease-in-out;
}
.typing-line span:nth-child(2) { animation-delay: 0.16s; }
.typing-line span:nth-child(3) { animation-delay: 0.32s; }

.tool-plan-card,
.report-card,
.composer-card {
  flex-shrink: 0;
  padding: 0.78rem;
  border-radius: 16px;
  background: rgba(10, 33, 60, 0.88);
  border: 1px solid rgba(56, 116, 183, 0.18);
}

.composer-card {
  position: sticky;
  bottom: 0;
  z-index: 2;
  box-shadow: 0 -10px 24px rgba(4, 16, 34, 0.28);
}

.tool-plan-label {
  display: inline-flex;
  padding: 0.24rem 0.56rem;
  border-radius: 999px;
  background: rgba(0, 163, 255, 0.12);
  color: #7fcfff;
  font-size: 0.74rem;
}

.compact-plan-card { padding: 0.68rem; }
.compact-plan-head { align-items: center; }
.compact-plan-head > div { display: flex; flex-direction: column; gap: 0.32rem; }
.compact-plan-head small { white-space: nowrap; color: rgba(184, 213, 240, 0.82); }
.compact-plan-reason { margin: 0.45rem 0 0; font-size: 0.88rem; line-height: 1.42; color: rgba(184, 213, 240, 0.82); }
.compact-trace-list { gap: 0.45rem; margin-top: 0.5rem; }
.compact-trace-item { gap: 0.55rem; }
.compact-trace-item p { margin: 0.14rem 0 0; font-size: 0.82rem; line-height: 1.35; color: rgba(184, 213, 240, 0.82); }
.compact-empty-helper { margin: 0.45rem 0 0; font-size: 0.84rem; color: rgba(184, 213, 240, 0.82); }

.trace-list { display: flex; flex-direction: column; gap: 0.6rem; margin-top: 0.65rem; }
.trace-item { display: grid; grid-template-columns: 12px minmax(0, 1fr); gap: 0.7rem; }
.trace-dot {
  width: 12px;
  height: 12px;
  margin-top: 0.25rem;
  border-radius: 999px;
  background: rgba(102, 138, 177, 0.3);
}
.trace-item.running .trace-dot { background: #f0b25e; }
.trace-item.success .trace-dot { background: #2ed89b; }
.trace-item.warning .trace-dot { background: #ff9f43; }
.trace-item.error .trace-dot { background: #ff5d5d; }

.report-head span { color: #8fb5dd; font-size: 0.88rem; }
.report-summary { color: rgba(184, 213, 240, 0.82); }
.report-facts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.6rem; margin-top: 0.65rem; }
.report-fact-item {
  padding: 0.8rem 0.85rem;
  border-radius: 16px;
  background: rgba(7, 21, 39, 0.92);
  border: 1px solid rgba(56, 116, 183, 0.14);
}
.report-fact-item span { display: block; color: #8fb5dd; font-size: 0.88rem; }
.report-fact-item strong { display: block; margin-top: 0.28rem; font-size: 1.18rem; color: #ffffff; }

.attached-file-card {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  align-items: center;
  padding: 0.6rem 0.72rem;
  border-radius: 16px;
  background: rgba(7, 21, 39, 0.92);
  border: 1px solid rgba(56, 116, 183, 0.14);
}
.attached-file-card strong,
.attached-file-card span { display: block; }

.question-input {
  width: 100%;
  min-height: 82px;
  margin-top: 0.65rem;
  padding: 0.78rem 0.9rem;
  resize: none;
  border: 1px solid rgba(56, 116, 183, 0.22);
  border-radius: 16px;
  background: rgba(11, 28, 52, 0.88);
  color: #eef7ff;
  outline: none;
}

.composer-footer { margin-top: 0.65rem; align-items: center; }
.composer-tip { color: rgba(184, 213, 240, 0.82); }

.primary-action {
  padding: 0.62rem 0.94rem;
  background: linear-gradient(135deg, #0f5fb4, #1d7dff);
  color: #ffffff;
}
.primary-action:disabled { opacity: 0.6; cursor: not-allowed; }

@media (max-width: 1200px) {
  .right-column {
    min-height: auto;
    height: auto;
  }

  .assistant-resize-handle {
    display: none;
  }
}

@media (max-width: 900px) {
  .report-facts {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .right-column {
    padding: 0.85rem;
  }

  .question-shortcuts {
    width: 100%;
  }

  .assistant-message,
  .assistant-message.user {
    grid-template-columns: 1fr;
  }

  .assistant-message.user .assistant-avatar,
  .assistant-message.user .assistant-bubble {
    order: initial;
  }

  .ghost-action,
  .primary-action,
  .shortcut-chip {
    width: 100%;
    justify-content: center;
  }

  .agent-button {
    min-width: 8.2rem;
  }

  .shortcut-chip {
    flex-basis: auto;
    max-width: 12rem;
  }
}

@keyframes pulse {
  0%, 80%, 100% { opacity: 0.35; transform: translateY(0); }
  40% { opacity: 1; transform: translateY(-2px); }
}

@keyframes thinkingPulse {
  0% { box-shadow: 0 0 0 0 rgba(255, 212, 141, 0.44); }
  100% { box-shadow: 0 0 0 8px rgba(255, 212, 141, 0); }
}
</style>
