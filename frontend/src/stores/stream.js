/**
 * 视频流状态管理 Store
 * 管理视频流连接、播放状态
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { ElMessage } from 'element-plus'


export const useStreamStore = defineStore('stream', () => {
  // ==================== 响应式数据 ====================
  const previewAutoConnect = ref(true)
  const previewStreamUrl = ref('')
  const previewPlayer = ref('')
  const previewSocketState = ref('idle')
  /** 重连令牌：用于强制播放器重建，即使 URL 未变化 */
  const previewReconnectToken = ref(0)
  const lastPreviewBarn = ref(null)
  const lastPreviewCameraCode = ref('')

  // ==================== 方法 ====================
  /** 重连保护：记录最近一次重连的时间戳和次数 */
  const reconnectState = ref({
    lastReconnectTime: 0,
    reconnectCount: 0,
    lastCameraCode: '',
  })
  function resetReconnectState(targetKey = '') {
    reconnectState.value.lastReconnectTime = 0
    reconnectState.value.reconnectCount = 0
    reconnectState.value.lastCameraCode = targetKey
  }
/**
 * 统一重连函数：根据当前选中的卡片重新请求路由并恢复播放
 * @param {Object} options - 重连选项
 * @param {string} options.cameraCode - 摄像头编码
 * @param {string} options.barnId - 牛舍ID
 * @param {string} options.reason - 重连原因
 */
async function reconnectCurrentPreview(options = {}) {
  const barn = options.barn || lastPreviewBarn.value
  const barnId = options.barnId || barn?.id || ''
  const cameraCode = options.cameraCode || lastPreviewCameraCode.value
  const reason = options.reason || 'unknown'
  const targetKey = barnId === 'barn-test' ? 'barn-test' : cameraCode
  if (!targetKey) return

  // 重连保护：同一路 3 秒内只允许触发一次重连
  const now = Date.now()
  const isSameTarget = targetKey === reconnectState.value.lastCameraCode
  const timeSinceLastReconnect = now - reconnectState.value.lastReconnectTime

  if (isSameTarget && timeSinceLastReconnect < 3000) {
    console.warn('[AgentConsole] 重连过于频繁，已忽略:', reason)
    return
  }

  // 重连保护：连续失败最多自动重试 3 次
  if (isSameTarget && reconnectState.value.reconnectCount >= 3) {
    console.error('[AgentConsole] 重连次数已达上限，停止自动重连:', reason)
    ElMessage.warning('视频流重连失败次数过多，请手动切换卡片重试')
    return
  }

  // 更新重连状态
  reconnectState.value.lastReconnectTime = now
  reconnectState.value.lastCameraCode = targetKey
  reconnectState.value.reconnectCount = isSameTarget ? reconnectState.value.reconnectCount + 1 : 1
  previewReconnectToken.value += 1

  try {
    if (barnId === 'barn-test') {
      await openTestBarnPreview(barn)
    } else if (cameraCode) {
      await openApiCameraPreview(cameraCode)
    }
  } catch (error) {
    console.error('[AgentConsole] 重连过程出错:', { reason, error })
  }
}

/**
 * 处理子组件的重连请求
 */
function handleReconnectRequest(options) {
  return reconnectCurrentPreview(options)
}

function syncPreviewBySelection(options = {}) {
  const barn = options.barn || null
  const cameraCode = options.cameraCode || ''
  const autoConnect = options.autoConnect ?? previewAutoConnect.value
  const targetKey = barn?.id === 'barn-test' ? 'barn-test' : cameraCode

  if (targetKey && targetKey !== reconnectState.value.lastCameraCode) {
    resetReconnectState()
  }

  if (!autoConnect) {
    return closePreview()
  }

  if (barn?.id === 'barn-test') {
    return openTestBarnPreview(barn)
  }

  if (cameraCode) {
    return openApiCameraPreview(cameraCode)
  }

  return closePreview()
}

/**
 * 处理子组件的播放恢复成功通知
 * 只有真正恢复播放后才重置 retry count
 */
function handleStreamRecovered(options) {
  console.log('[AgentConsole] 播放恢复成功:', options)
  resetReconnectState()
}

/**
 * 打开 API 摄像头的视频流预览
 * 调用新的 /api/monitor/cameras/{code}/route 接口
 * @param {string} cameraCode - 摄像头编码
 */
async function openApiCameraPreview(cameraCode) {
  closePreview()
  lastPreviewBarn.value = null
  lastPreviewCameraCode.value = cameraCode
  previewSocketState.value = 'connecting'

  try {
    const routeResponse = await fetch(`/api/monitor/cameras/${encodeURIComponent(cameraCode)}/route`)

    if (!routeResponse.ok) {
      throw new Error(`获取播放路由失败：${routeResponse.status}`)
    }

    const routeData = await routeResponse.json()

    if (!routeData.success) {
      throw new Error(routeData.detail || '获取路由失败')
    }

    if (!routeData.live_url) {
      throw new Error('未返回 HLS 播放地址')
    }

    previewPlayer.value = routeData.player || 'hls'
    previewStreamUrl.value = routeData.live_url
    previewSocketState.value = 'open'
  } catch (error) {
    previewSocketState.value = 'error'
    previewPlayer.value = ''
    previewStreamUrl.value = ''
    ElMessage.error(error.message || '视频流连接失败')
  }
}
  /**
   * 关闭视频流预览
   * 清空流地址和播放器状态
   */
  function closePreview() {
    previewStreamUrl.value = ''
    previewPlayer.value = ''
    previewSocketState.value = 'idle'
  }

  /**
   * 连接视频流预览
   * 设置自动连接并打开预览
   */
  function connectPreview(target = {}) {
    previewAutoConnect.value = true
    if (typeof target === 'string') return openApiCameraPreview(target)
    if (target?.id === 'barn-test') return openTestBarnPreview(target)
    return openPreview(target)
  }

  /**
   * 断开视频流预览
   * 取消自动连接并关闭预览
   */
  function disconnectPreview() {
    previewAutoConnect.value = false
    resetReconnectState()
    lastPreviewBarn.value = null
    lastPreviewCameraCode.value = ''
    closePreview()
  }

  /**
   * 打开视频流预览
   * 调用后端 API 获取流地址并播放
   * @param {Object} barn - 牛舍对象，包含 previewFarmId 和 previewCameraId
   */
  async function openTestBarnPreview(barn) {
    closePreview()
    lastPreviewBarn.value = barn || lastPreviewBarn.value
    lastPreviewCameraCode.value = ''
    const targetBarn = lastPreviewBarn.value
    if (!targetBarn || targetBarn.id !== 'barn-test') return

    previewSocketState.value = 'connecting'
    try {
      const routeResponse = await fetch(`/api/camera-stream/route?farm_id=${encodeURIComponent(targetBarn.previewFarmId || 'farm-demo')}&camera_id=${encodeURIComponent(targetBarn.previewCameraId || 'cow-barn-01')}`)
      if (!routeResponse.ok) throw new Error(`获取标准流路由失败：${routeResponse.status}`)
      const routeData = await routeResponse.json()
      if (!routeData.hls_url) throw new Error('当前未返回 HLS 播放地址')
      previewPlayer.value = routeData.player || 'hls'
      previewStreamUrl.value = routeData.hls_url
      previewSocketState.value = 'open'
    } catch (error) {
      previewSocketState.value = 'error'
      previewPlayer.value = ''
      previewStreamUrl.value = ''
      ElMessage.error(error.message || '测试牛舍标准流连接失败')
    }
  }

  function openPreview(target = {}) {
    if (typeof target === 'string') return openApiCameraPreview(target)
    if (target?.id === 'barn-test') return openTestBarnPreview(target)
    const { barn = null, cameraCode = '' } = target
    if (cameraCode) return openApiCameraPreview(cameraCode)
    if (barn?.id === 'barn-test') return openTestBarnPreview(barn)
    return closePreview()
  }

  // ==================== 导出 ====================
  return {
    // 数据
    previewAutoConnect,
    previewStreamUrl,
    previewPlayer,
    previewSocketState,
    previewReconnectToken,
    reconnectState,
    // 方法
    closePreview,
    connectPreview,
    disconnectPreview,
    openPreview,
    openTestBarnPreview,
    openApiCameraPreview,
    syncPreviewBySelection,
    resetReconnectState,
    reconnectCurrentPreview,
    handleReconnectRequest,
    handleStreamRecovered,
  }
})
