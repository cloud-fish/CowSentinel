/**
 * AI 聊天状态管理 Store
 * 管理聊天消息、任务执行状态、工具目录
 */
import { defineStore, storeToRefs } from 'pinia'
import { nextTick, ref } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import { useBarnStore } from './barn'
import { useWorkbenchStore } from './workbench'
import {
  suggestedPrompts as suggestedPromptOptions,
  createBehaviorTrendOption,
  createBarChart,
  createDonutChart,
  createDefaultInsightChart,
  countBy,
  normalizeConfidence,
  translateBehaviorName,
} from '../components/agent-console/chartHelpers'

const llmApiUrl = '/api/agent/chat'

export const useChatStore = defineStore('chat', () => {
  // ==================== 响应式数据 ====================
  const barnStore = useBarnStore()
  const workbenchStore = useWorkbenchStore()
  const { barns, selectedBarn, selectedCameraCode } = storeToRefs(barnStore)
  const suggestedPrompts = ref(suggestedPromptOptions)
  const userInput = ref('')
  const selectedDigitalEmployee = ref(null)
  const attachedFile = ref(null)
  const fileInputRef = ref(null)
  const messageStreamRef = ref(null)
  const setMessageStreamRef = (el) => { messageStreamRef.value = el }
  function scrollMessageStreamToBottom() {
    nextTick(() => {
      const el = messageStreamRef.value
      if (el) {
        el.scrollTop = el.scrollHeight
      }
    })
  }
  function setUserInput(value) {
    userInput.value = value
  }
  function setDigitalEmployee(employee) {
    selectedDigitalEmployee.value = employee
  }
  function setAttachedFile(file) {
    attachedFile.value = file
  }
  function clearAttachedFile() {
    attachedFile.value = null
    if (fileInputRef.value) {
      fileInputRef.value.value = ''
    }
  }
  const executing = ref(false)
  const streamingReply = ref(false)
  const currentPlan = ref(null)
  const executionSteps = ref([])
  const latestResult = ref(null)
  const messages = ref([
    {
      role: 'assistant',
      content: '你好，我是奶牛行为智能监管系统的 AI 助手。\
      你可以直接提问，或上传图片、视频、点云文件，我会自动选择最合适的工具执行，\
      并把结果图表同步到中间监控大屏。',
    },
  ])
  async function executePlannedTask(plan, prompt, file) {
    if (plan.tool === 'llm') return executeGeneralLlm(prompt)
    if (plan.tool === 'database') return executeDatabase(prompt)
    if (plan.tool === 'visualization') return executeVisualization()
    if (plan.tool === 'detection') return executeDetection(file)
    if (plan.tool === 'identification') return executeIdentification(file)
    if (plan.tool === 'behavior') return executeBehavior(file)
    return executeGeneralLlm(prompt)
  }

  async function submitTask() {
    if (executing.value) return

    const prompt = userInput.value.trim()
    const file = attachedFile.value
    if (!prompt && !file) {
      ElMessage.warning('请输入问题或上传附件后再发送')
      return
    }

    const promptBarn = findBarnByPrompt(prompt)
    if (promptBarn) {
      selectedCameraCode.value = promptBarn.cameraCode
    }

    messages.value.push({
      role: 'user',
      content: prompt || `请处理我上传的 ${fileKindLabel(file)}`,
      fileName: file?.name || '',
    })

    userInput.value = ''
    currentPlan.value = null
    executionSteps.value = []
    latestResult.value = null
    streamingReply.value = false
    executing.value = true

    try {
      const plannerIndex = pushStep('分析用户需求', '正在判断最适合的模型与工具')
      const plan = selectedDigitalEmployee.value
        ? {
            tool: 'llm',
            reason: `已选择数字员工「${selectedDigitalEmployee.value.label}」，任务将交由后端统一路由处理。`,
            source: 'digital_employee',
          }
        : await callPlanner(prompt, file)
      currentPlan.value = plan
      updateStep(plannerIndex, {
        status: 'success',
        detail: `已选择 ${workbenchStore.toolCatalog[plan.tool]?.label || plan.tool}`,
      })

      if (plan.mode === 'pointcloud') {
        workbenchStore.setDetectionMode('pointcloud')
      } else if (plan.mode === 'image') {
        workbenchStore.setDetectionMode('image')
      }

      const result = await executePlannedTask(plan, prompt, file)
      latestResult.value = result
      if (!result.streamed) {
        messages.value.push({ role: 'assistant', content: result.message, bullets: result.highlights, tool: result.tool })
      }

      if (workbenchStore.toolCatalog[result.tool]?.component) {
        workbenchStore.openWorkbench(result.tool)
      }
    } catch (error) {
      pushStep('任务执行失败', error.message || '未知错误', 'error')
      messages.value.push({ role: 'assistant', content: `任务执行失败：${error.message || '未知错误'}`, tool: currentPlan.value?.tool || 'llm' })
    } finally {
      executing.value = false
      streamingReply.value = false
      clearAttachedFile()
    }
  }

function handleComposerKeydown(event) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    submitTask()
  }
}

function handleFileChange(event) {
  const [file] = event.target.files || []
  attachedFile.value = file || null
}

function fileKind(file) {
  if (!file) return 'none'
  const name = file.name.toLowerCase()
  if (file.type?.startsWith('image/')) return 'image'
  if (file.type?.startsWith('video/')) return 'video'
  if (name.endsWith('.pcd')) return 'pointcloud'
  return 'file'
}

function fileKindLabel(file) {
  const labels = {
    image: '图片附件',
    video: '视频附件',
    pointcloud: '点云附件',
    file: '文件附件',
    none: '无附件',
  }
  return labels[fileKind(file)] || '附件'
}

  function findBarnByPrompt(prompt) {
    if (!prompt) return null

    return barns.value.find((barn) => {
      const aliases = Array.isArray(barn.aliases) ? barn.aliases : []
      return aliases.some((alias) => prompt.includes(alias))
    }) || null
  }

  function pushStep(title, detail, status = 'running') {
    executionSteps.value.push({ title, detail, status })
    return executionSteps.value.length - 1
  }

  function updateStep(index, patch) {
    executionSteps.value[index] = { ...executionSteps.value[index], ...patch }
  }

  function createToolAssistantMessage(tool, initialReasoning) {
    const message = {
      role: 'assistant',
      content: '',
      reasoning: initialReasoning,
      streaming: true,
      tool,
    }
    messages.value.push(message)
    scrollMessageStreamToBottom()
    return message
  }

  function appendToolReasoning(message, text) {
    message.reasoning = [message.reasoning, text].filter(Boolean).join('\n')
    scrollMessageStreamToBottom()
  }

  function finalizeToolAssistantMessage(message, result) {
    message.streaming = false
    message.content = result.message || ''
    message.bullets = result.highlights || []
    scrollMessageStreamToBottom()
    return {
      ...result,
      streamed: true,
    }
  }


  function extractJsonBlock(text) {
    if (!text) return null
    const start = text.indexOf('{')
    const end = text.lastIndexOf('}')
    if (start === -1 || end === -1 || end <= start) return null
    try {
      return JSON.parse(text.slice(start, end + 1))
    } catch {
      return null
    }
  }

  function sanitizeLlmText(text) {
    if (!text) return '未获得有效回复。'
    return text.replace(/<think>[\s\S]*?<\/think>/gi, '').replace(/```json|```/g, '').trim()
  }

  function heuristicPlanner(prompt, file) {
    const kind = fileKind(file)
    const text = (prompt || '').toLowerCase()

    if (kind === 'video') return { tool: 'behavior', reason: '检测到视频附件，优先走行为分析流程。', source: 'heuristic' }
    if (kind === 'pointcloud') return { tool: 'detection', reason: '检测到点云文件，切换到点云检测工作区。', source: 'heuristic', mode: 'pointcloud' }
    if (kind === 'image') {
      if (/(身份|识别|是谁|哪头|个体|id)/.test(prompt)) {
        return { tool: 'identification', reason: '检测到图片附件且任务更像个体识别。', source: 'heuristic' }
      }
      return { tool: 'detection', reason: '检测到图片附件，优先走目标检测流程。', source: 'heuristic', mode: 'image' }
    }
    if (/(数据库|档案|记录|健康状态|检查记录|cow-|牛只信息|查询)/.test(text)) return { tool: 'database', reason: '需求中包含档案或查询意图，适合调用数据库能力。', source: 'heuristic' }
    if (/(趋势|统计|分布|图表|可视化|dashboard)/.test(text)) return { tool: 'visualization', reason: '需求偏向统计汇总，适合调用数据可视化能力。', source: 'heuristic' }
    if (/(行为识别|监控视频|行为分析|异常卧倒|采食下降)/.test(prompt)) return { tool: 'behavior', reason: '需求中明确提到了行为识别或异常分析。', source: 'heuristic' }
    return { tool: 'llm', reason: '更适合先交给大模型进行问答与解释。', source: 'heuristic' }
  }

function normalizePlannerDecision(rawDecision, fallbackDecision) {
  if (!rawDecision || !workbenchStore.toolCatalog[rawDecision.tool]) {
    return fallbackDecision
  }
  return {
    tool: rawDecision.tool,
    reason: rawDecision.reason || fallbackDecision.reason,
    source: 'llm',
    mode: rawDecision.mode || fallbackDecision.mode,
  }
}
async function callPlanner(prompt, file) {
  const fallback = heuristicPlanner(prompt, file)
  const attachment = file ? `附件名称: ${file.name}; 附件类型: ${fileKind(file)}` : '无附件'

  try {
    const plannerPrompt = [
      '你是奶牛行为智能监管系统的任务规划器。',
      '请根据用户请求在 llm、detection、identification、behavior、database、visualization 中选择一个工具。',
      '只输出 JSON，格式为 {"tool":"...","reason":"...","mode":"image|pointcloud|none"}。不要输出额外文本。',
      `用户请求: ${prompt || '用户仅上传了附件'}`,
      attachment,
    ].filter(Boolean).join('\n')

    const response = await fetch(llmApiUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: plannerPrompt,
        stream: false,
      }),
    })

    if (!response.ok) return fallback
    const data = await response.json()
    const content = data.response || data.message || data.answer || ''
    return normalizePlannerDecision(extractJsonBlock(content), fallback)
  } catch {
    return fallback
  }
}

async function callGeneralLlm(prompt, handlers = {}) {
  const generalPrompt = [
    '你是奶牛行为智能监管系统的智能助理，擅长基于奶牛行为、健康、环境和监管数据进行解释与建议输出。',
    prompt,
  ].filter(Boolean).join('\n')

  const response = await fetch(llmApiUrl, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(buildAgentRequestPayload({
      message: generalPrompt,
      stream: true,
    })),
  })

  if (!response.ok) {
    throw new Error('大模型服务调用失败')
  }

  if (!response.body) {
    const data = await response.json()
    const content = sanitizeLlmText(data.response || data.message || data.answer || '')
    handlers.onToken?.(content)
    return content
  }

  return readAgentEventStream(response, handlers)
}

async function readAgentEventStream(response, handlers = {}) {
  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  let answer = ''
  const allowStreamPaint = () => new Promise((resolve) => requestAnimationFrame(resolve))

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const events = buffer.split('\n\n')
    buffer = events.pop() || ''

    for (const eventBlock of events) {
      const dataLines = eventBlock
        .split('\n')
        .filter((line) => line.startsWith('data:'))
        .map((line) => line.slice(5).trim())
      if (!dataLines.length) continue

      const dataText = dataLines.join('\n')
      if (dataText === '[DONE]') {
        handlers.onDone?.()
        return sanitizeLlmText(answer)
      }

      try {
        const event = JSON.parse(dataText)
        if (event.type === 'output') {
          const token = event.content || ''
          answer += token
          handlers.onToken?.(token)
          await allowStreamPaint()
        } else if (event.type === 'action') {
          handlers.onAction?.(event.content)
        } else if (event.type === 'observation') {
          handlers.onObservation?.(event.content)
        } else if (event.type === 'reasoning') {
          handlers.onReasoning?.(event.content)
          await allowStreamPaint()
        }
      } catch {
        answer += dataText
        handlers.onToken?.(dataText)
        await allowStreamPaint()
      }
    }
  }

  if (buffer.trim()) {
    const token = buffer.trim()
    answer += token
    handlers.onToken?.(token)
    await allowStreamPaint()
  }
  handlers.onDone?.()
  return sanitizeLlmText(answer)
}

function buildAgentRequestPayload(payload) {
  const employee = selectedDigitalEmployee.value
  return {
    ...payload,
    digitalEmployee: employee?.id || null,
    context: {
      cameraId: selectedCameraCode.value || '',
      barnId: selectedBarn.value?.id || '',
      farmId: selectedBarn.value?.farmId || selectedBarn.value?.farm_id || '',
      digitalEmployeeLabel: employee?.label || '',
      monitoringFields: employee?.id === 'monitoring_agent' ? ['behavior', 'stream_status'] : [],
    },
  }
}

async function executeGeneralLlm(prompt) {
  const stepIndex = pushStep('调用大模型问答', '正在生成文字分析结论')
  const assistantMessage = {
    role: 'assistant',
    content: '',
    reasoning: '',
    streaming: true,
    tool: 'llm',
  }
  messages.value.push(assistantMessage)
  scrollMessageStreamToBottom()
  streamingReply.value = true

  const answer = await callGeneralLlm(prompt || '请结合当前监控场景给出建议', {
    onToken: (token) => {
      assistantMessage.content += token
      streamingReply.value = false
      scrollMessageStreamToBottom()
    },
    onAction: (content) => {
      pushStep('准备调用工具', String(content).slice(0, 120), 'running')
    },
    onObservation: (content) => {
      pushStep('工具返回观察', String(content).slice(0, 120), 'success')
    },
    onReasoning: (content) => {
      assistantMessage.reasoning += content
      updateStep(stepIndex, { status: 'running', detail: '模型正在推理，等待生成可展示回复' })
      scrollMessageStreamToBottom()
    },
  })
  streamingReply.value = false
  assistantMessage.streaming = false
  assistantMessage.content = answer || assistantMessage.content || '未获得有效回复。'
  assistantMessage.bullets = ['系统已通过流式响应返回分析结论。']
  updateStep(stepIndex, { status: 'success', detail: '大模型回答已生成' })

  return {
    tool: 'llm',
    summary: '已完成智能问答。',
    message: answer,
    highlights: assistantMessage.bullets,
    streamed: true,
  }
}

async function executeDatabase(prompt) {
  const assistantMessage = createToolAssistantMessage(
    'database',
    '已识别为牛只档案或健康状态查询。\n准备读取牛只档案数据库，并根据问题中的编号、名称或健康关键词进行匹配。'
  )
  const fetchIndex = pushStep('查询数据库', '正在拉取奶牛档案数据')
  const response = await axios.get('/api/cows')
  const cows = response.data?.cows || []
  appendToolReasoning(assistantMessage, `已读取 ${cows.length} 条牛只档案，开始筛选与当前问题相关的记录。`)
  const healthMap = countBy(cows, 'health_status')
  const filtered = filterCowsByPrompt(cows, prompt)
  appendToolReasoning(assistantMessage, `筛选完成，命中 ${filtered.length} 条记录。接下来整理可展示的健康状态和档案摘要。`)
  updateStep(fetchIndex, { status: 'success', detail: `已拉取 ${cows.length} 条记录，命中 ${filtered.length} 条` })

  const chart = {
    title: '数据库查询结果图表',
    subtitle: '按健康状态统计当前数据库中的奶牛分布。',
    badge: '数据库',
    option: createBarChart({
      categories: Object.keys(healthMap),
      values: Object.values(healthMap),
      color: '#00c6ff',
      secondaryColor: '#0072ff',
    }),
  }

  if (!filtered.length) {
    const result = {
      tool: 'database',
      summary: '数据库查询完成，但没有命中具体记录。',
      message: '我已经查询了数据库，但没有找到和你当前描述完全匹配的个体档案。可以补充奶牛 ID、名称、品种或健康状态。',
      facts: [
        { label: '数据库总量', value: cows.length },
        { label: '命中结果', value: 0 },
      ],
      chart,
    }
    return finalizeToolAssistantMessage(assistantMessage, result)
  }

  const result = {
    tool: 'database',
    summary: '数据库查询完成。',
    message: `数据库中已找到 ${filtered.length} 条与你问题相关的奶牛档案。`,
    facts: [
      { label: '数据库总量', value: cows.length },
      { label: '命中结果', value: filtered.length },
    ],
    highlights: filtered.slice(0, 5).map((cow) => `${cow.id} / ${cow.name} / ${cow.health_status} / 最近检查 ${cow.last_check}`),
    chart,
  }
  return finalizeToolAssistantMessage(assistantMessage, result)
}

async function executeVisualization() {
  const assistantMessage = createToolAssistantMessage(
    'visualization',
    '已识别为统计可视化任务。\n准备读取牛只档案数据，并按关键字段汇总生成图表。'
  )
  const fetchIndex = pushStep('汇总统计图表', '正在统计全场结构化信息')
  const response = await axios.get('/api/cows')
  const cows = response.data?.cows || []
  appendToolReasoning(assistantMessage, `已读取 ${cows.length} 条牛只档案，开始统计品种、健康状态等结构化字段。`)
  const breedMap = countBy(cows, 'breed')
  appendToolReasoning(assistantMessage, `统计完成，共识别 ${Object.keys(breedMap).length} 个品种分类，正在同步到可视化工作区。`)
  updateStep(fetchIndex, { status: 'success', detail: `已完成 ${cows.length} 条记录的汇总统计` })

  workbenchStore.openWorkbench('visualization')

  const result = {
    tool: 'visualization',
    summary: '已生成整体数据可视化图表。',
    message: `系统已根据数据库生成整体分布图，并切换到数据可视化工作区。`,
    facts: [
      { label: '奶牛总数', value: cows.length },
      { label: '品种数', value: Object.keys(breedMap).length },
    ],
    highlights: Object.entries(breedMap).sort((a, b) => b[1] - a[1]).slice(0, 4).map(([key, value]) => `${key}: ${value} 头`),
    chart: {
      title: '全场品种分布图',
      subtitle: '按品种统计奶牛数量。',
      badge: '可视化',
      option: createDonutChart(
        Object.entries(breedMap).map(([key, value], index) => ({
          name: key,
          value,
          itemStyle: { color: ['#2ed89b', '#3ba2ff', '#f0b25e', '#ff6b6b', '#8f9db8'][index % 5] },
        }))
      ),
    },
  }
  return finalizeToolAssistantMessage(assistantMessage, result)
}

async function executeDetection(file) {
  const assistantMessage = createToolAssistantMessage(
    'detection',
    '已识别为目标检测任务。\n准备检查附件类型，并选择图片检测或点云检测流程。'
  )
  if (!file) {
    appendToolReasoning(assistantMessage, '当前没有检测附件，无法调用目标检测模型。')
    const result = {
      tool: 'detection',
      summary: '缺少图片附件。',
      message: '目标检测需要先上传图片。如果你上传的是点云文件，我会把结果切到点云工作区。',
      facts: [{ label: '状态', value: '待补充图片' }],
    }
    return finalizeToolAssistantMessage(assistantMessage, result)
  }

  if (fileKind(file) === 'pointcloud') {
    appendToolReasoning(assistantMessage, `检测到点云文件 ${file.name}，切换到点云检测工作区。`)
    workbenchStore.setDetectionMode('pointcloud')
    workbenchStore.openWorkbench('detection')
    const result = {
      tool: 'detection',
      summary: '已识别为点云任务。',
      message: '当前项目中的点云检测主要通过专业工具执行，我已经为你打开点云检测工具。',
      facts: [{ label: '附件类型', value: '点云文件' }],
      chart: {
        title: '点云任务已接管',
        subtitle: '请在专业工具中继续完成点云解析。',
        badge: '点云',
        option: createBarChart({ categories: ['点云文件', '待解析'], values: [1, 1], color: '#6a8cff', secondaryColor: '#5ad1ff' }),
      },
    }
    return finalizeToolAssistantMessage(assistantMessage, result)
  }

  appendToolReasoning(assistantMessage, `检测到图片附件 ${file.name}，开始上传到目标检测服务。`)
  const uploadIndex = pushStep('上传检测图片', '正在上传图片到目标检测服务')
  const formData = new FormData()
  formData.append('image', file)
  await axios.post('/api/detection/images/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } })
  appendToolReasoning(assistantMessage, '图片上传完成，开始调用奶牛目标检测模型。')
  updateStep(uploadIndex, { status: 'success', detail: '图片已上传' })

  const detectIndex = pushStep('调用目标检测模型', '正在执行奶牛目标检测')
  const response = await axios.post('/api/detection/images/detect')
  const results = response.data?.results || []
  appendToolReasoning(assistantMessage, `检测完成，共识别 ${results.length} 个目标，正在整理置信度和图表结果。`)
  updateStep(detectIndex, { status: 'success', detail: `检测完成，共识别 ${results.length} 个目标` })

  workbenchStore.setDetectionMode('image')
  workbenchStore.openWorkbench('detection')

  const result = {
    tool: 'detection',
    summary: '目标检测已完成。',
    message: `本次共识别到 ${results.length} 个奶牛目标，相关结果已经同步到监控大屏。`,
    facts: [
      { label: '识别目标数', value: results.length },
      { label: '平均置信度', value: results.length ? `${Math.round(results.reduce((sum, item) => sum + normalizeConfidence(item.confidence), 0) / results.length)}%` : '0%' },
    ],
    highlights: results.slice(0, 5).map((item, index) => `目标 ${index + 1}：置信度 ${normalizeConfidence(item.confidence)}%`),
    chart: {
      title: '目标检测置信度图',
      subtitle: '展示本次图片检测中各目标的置信度。',
      badge: '检测',
      option: createBarChart({
        categories: results.map((_, index) => `目标${index + 1}`),
        values: results.map((item) => normalizeConfidence(item.confidence)),
        color: '#ff9f43',
        secondaryColor: '#ff5d5d',
      }),
    },
  }
  return finalizeToolAssistantMessage(assistantMessage, result)
}

function filterCowsByPrompt(cows, prompt) {
  if (!prompt) return cows.slice(0, 10)

  const idMatch = prompt.match(/COW-\d{4}-\d{3}/i)
  if (idMatch) {
    return cows.filter((cow) => cow.id?.toLowerCase() === idMatch[0].toLowerCase())
  }

  const nameMatches = cows.filter((cow) => cow.name && prompt.includes(cow.name))
  if (nameMatches.length) return nameMatches

  const healthKeywords = ['健康', '异常', '观察']
  const matchedHealth = healthKeywords.find((keyword) => prompt.includes(keyword))
  if (matchedHealth) {
    return cows.filter((cow) => (cow.health_status || '').includes(matchedHealth))
  }

  return cows.slice(0, 10)
}

function getCowField(cow, snakeKey, camelKey = snakeKey) {
  return cow?.[snakeKey] ?? cow?.[camelKey] ?? ''
}

function getCowSerialNumber(cowId) {
  const match = String(cowId || '').match(/(\d+)\s*$/)
  return match ? String(Number(match[1])) : ''
}

async function findCowProfileById(cowId) {
  if (!cowId) return null
  const response = await axios.get('/api/cows')
  const cows = response.data?.cows || []
  const normalizedId = String(cowId).toLowerCase()
  const exactMatch = cows.find((cow) => String(cow.id || '').toLowerCase() === normalizedId)
  if (exactMatch) return exactMatch

  const serialNumber = getCowSerialNumber(cowId)
  if (!serialNumber) return null

  return cows.find((cow) => getCowSerialNumber(cow.id) === serialNumber) || null
}

async function executeIdentification(file) {
  const assistantMessage = createToolAssistantMessage(
    'identification',
    '已识别为奶牛身份识别任务。\n准备检查图片附件，并调用个体识别服务匹配牛只档案。'
  )
  if (!file) {
    appendToolReasoning(assistantMessage, '当前没有图片附件，无法执行个体身份识别。')
    const result = {
      tool: 'identification',
      summary: '缺少图片附件。',
      message: '身份识别需要先上传一张奶牛图片。',
      facts: [{ label: '状态', value: '待补充图片' }],
    }
    return finalizeToolAssistantMessage(assistantMessage, result)
  }

  appendToolReasoning(assistantMessage, `检测到图片附件 ${file.name}，开始上传到身份识别服务。`)
  const uploadIndex = pushStep('上传识别图片', '正在上传图片到身份识别服务')
  const formData = new FormData()
  formData.append('file', file)
  await axios.post('/api/identifi/images/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } })
  appendToolReasoning(assistantMessage, '图片上传完成，开始调用奶牛个体识别模型。')
  updateStep(uploadIndex, { status: 'success', detail: '图片已上传' })

  const identifyIndex = pushStep('调用身份识别模型', '正在执行奶牛个体识别')
  const response = await axios.post('/api/identifi/detect')
  const identityResult = response.data?.identificationResult
  if (!identityResult?.id) {
    appendToolReasoning(assistantMessage, '识别服务没有返回明确个体结果，正在生成重试建议。')
    updateStep(identifyIndex, { status: 'warning', detail: '识别服务未返回个体结果' })
    const result = {
      tool: 'identification',
      summary: '身份识别未返回有效结果。',
      message: '身份识别接口已经调用，但这次没有拿到明确的个体结果。请换一张更清晰的图片再试。',
    }
    return finalizeToolAssistantMessage(assistantMessage, result)
  }

  appendToolReasoning(assistantMessage, `识别完成，模型返回身份 ${identityResult.id}，置信度 ${normalizeConfidence(identityResult.confidence)}%。`)
  updateStep(identifyIndex, { status: 'success', detail: `识别完成，目标个体为 ${identityResult.id}` })

  appendToolReasoning(assistantMessage, '正在根据识别出的身份 ID 查询数据库档案，以数据库记录作为展示依据。')
  const cowProfile = await findCowProfileById(identityResult.id)
  if (!cowProfile) {
    appendToolReasoning(assistantMessage, `数据库中没有找到 ${identityResult.id} 对应档案，只保留识别身份和置信度。`)
    workbenchStore.openWorkbench('identification')

    const result = {
      tool: 'identification',
      summary: '身份识别已完成，但未关联到数据库档案。',
      message: `识别服务判断这头奶牛为 ${identityResult.id}，但数据库中没有找到对应档案。`,
      facts: [
        { label: '识别 ID', value: identityResult.id },
        { label: '识别置信度', value: `${normalizeConfidence(identityResult.confidence)}%` },
      ],
      highlights: ['请检查识别模型返回 ID 是否已录入数据库，或在档案库中补充该牛只记录。'],
    }
    return finalizeToolAssistantMessage(assistantMessage, result)
  }

  appendToolReasoning(assistantMessage, `已关联数据库档案 ${cowProfile.id}，正在整理名称、品种、年龄、健康状态和最近检查记录。`)
  workbenchStore.openWorkbench('identification')

  const healthStatus = getCowField(cowProfile, 'health_status', 'healthStatus')
  const lastCheck = getCowField(cowProfile, 'last_check', 'lastCheck')
  const result = {
    tool: 'identification',
    summary: '身份识别已完成。',
    message: `这头奶牛已识别为 ${cowProfile.id}（${cowProfile.name}），档案信息已从数据库关联。`,
    facts: [
      { label: '奶牛 ID', value: cowProfile.id },
      { label: '名称', value: cowProfile.name },
      { label: '识别置信度', value: `${normalizeConfidence(identityResult.confidence)}%` },
    ],
    highlights: [
      `品种：${cowProfile.breed}`,
      `年龄：${cowProfile.age}`,
      `健康状态：${healthStatus}`,
      `最近检查：${lastCheck}`,
    ],
    chart: {
      title: '个体识别结果图',
      subtitle: '识别置信度与数据库档案关联结果。',
      badge: '识别',
      option: createBarChart({
        categories: ['识别置信度', '健康评分'],
        values: [normalizeConfidence(identityResult.confidence), healthStatus === '异常' ? 40 : 88],
        color: '#14c8ff',
        secondaryColor: '#2ed89b',
      }),
    },
  }
  return finalizeToolAssistantMessage(assistantMessage, result)
}

async function executeBehavior(file) {
  const assistantMessage = createToolAssistantMessage(
    'behavior',
    '已识别为行为识别任务。\n准备检查视频附件，并调用行为分析服务判断主要行为类别。'
  )
  if (!file) {
    appendToolReasoning(assistantMessage, '当前没有视频附件，无法执行行为识别。')
    const result = {
      tool: 'behavior',
      summary: '缺少视频附件。',
      message: '行为分析通常需要一段视频。你可以上传视频后直接提问。',
      facts: [{ label: '状态', value: '待补充视频' }],
    }
    return finalizeToolAssistantMessage(assistantMessage, result)
  }

  appendToolReasoning(assistantMessage, `检测到视频附件 ${file.name}，开始上传到行为分析服务。`)
  const uploadIndex = pushStep('上传行为视频', '正在上传视频到行为分析服务')
  const formData = new FormData()
  formData.append('video', file)
  await axios.post('/api/behavior/video/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } })
  appendToolReasoning(assistantMessage, '视频上传完成，开始调用行为识别模型。')
  updateStep(uploadIndex, { status: 'success', detail: '视频已上传' })

  const behaviorIndex = pushStep('调用行为识别模型', '正在执行行为分析')
  const response = await axios.post('/api/behavior/detect')
  const detection = response.data?.detection
  if (!detection) {
    appendToolReasoning(assistantMessage, '行为分析服务没有返回完整结果，正在生成检查建议。')
    updateStep(behaviorIndex, { status: 'warning', detail: '行为分析服务未返回有效结果' })
    const result = {
      tool: 'behavior',
      summary: '行为分析未返回有效结果。',
      message: '行为分析接口已经调用，但没有得到完整结果。请检查视频是否上传成功。',
    }
    return finalizeToolAssistantMessage(assistantMessage, result)
  }

  appendToolReasoning(assistantMessage, `行为分析完成，主要行为为 ${translateBehaviorName(detection.behavior)}，正在整理置信度分布。`)
  updateStep(behaviorIndex, { status: 'success', detail: `主要行为为 ${translateBehaviorName(detection.behavior)}` })
  workbenchStore.openWorkbench('behavior')

  const probabilityEntries = Object.entries(detection.probabilities || {})
  const result = {
    tool: 'behavior',
    summary: '行为分析已完成。',
    message: `视频中的主要行为被判断为“${translateBehaviorName(detection.behavior)}”。`,
    facts: [
      { label: '主要行为', value: translateBehaviorName(detection.behavior) },
      { label: '行为置信度', value: `${normalizeConfidence(detection.confidence)}%` },
    ],
    highlights: probabilityEntries.sort((a, b) => b[1] - a[1]).slice(0, 3).map(([key, value]) => `${translateBehaviorName(key)} ${Math.round(value * 100)}%`),
    chart: {
      title: '行为分析概率图',
      subtitle: '展示行为模型对各类别的判断概率。',
      badge: '行为',
      option: createBarChart({
        categories: probabilityEntries.map(([key]) => translateBehaviorName(key)),
        values: probabilityEntries.map(([, value]) => Math.round(value * 100)),
        color: '#6a8cff',
        secondaryColor: '#00d2ff',
      }),
    },
  }
  return finalizeToolAssistantMessage(assistantMessage, result)
}
  return {
    suggestedPrompts,
    messages,
    userInput,
    selectedDigitalEmployee,
    attachedFile,
    fileInputRef,
    messageStreamRef,
    executing,
    streamingReply,
    currentPlan,
    executionSteps,
    latestResult,
    setMessageStreamRef,
    setUserInput,
    setDigitalEmployee,
    setAttachedFile,
    clearAttachedFile,
    handleComposerKeydown,
    pushStep,
    updateStep,
    fileKind,
    fileKindLabel,
    findBarnByPrompt,
    createBehaviorTrendOption,
    createDefaultInsightChart,
    submitTask,
    handleFileChange,
  }
})
