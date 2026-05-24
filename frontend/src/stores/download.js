import { defineStore } from 'pinia'
import { ref } from 'vue'
import { ElMessage } from 'element-plus'

export const useDownloadStore = defineStore('download', () => {
/** ==================== 录像下载相关状态 ==================== */
const downloadPanelVisible = ref(false)
const downloadPollingTimer = ref(null)
const downloadPollingFailCount = ref(0)

/** 录像下载表单状态 */
const downloadForm = ref({
  startTimeLocal: '',
  durationSeconds: 60,
  outputFilename: '',
})

/** 录像下载任务状态 */
const downloadTask = ref({
  taskId: '',
  status: 'idle',
  progressPercent: 0,
  downloadedDuration: 0,
  totalDuration: 0,
  speed: '',
  filePath: '',
  downloadUrl: '',
  errorMessage: '',
  isSubmitting: false,
  relatedCameraCode: '',
})

/**
 * 切换录像下载面板显示/隐藏
 */
function toggleDownloadPanel() {
  downloadPanelVisible.value = !downloadPanelVisible.value
}

/**
 * 重置录像下载状态
 */
function resetDownloadState() {
  stopDownloadStatusPolling()
  downloadForm.value = {
    startTimeLocal: '',
    durationSeconds: 60,
    outputFilename: '',
  }
  downloadTask.value = {
    taskId: '',
    status: 'idle',
    progressPercent: 0,
    downloadedDuration: 0,
    totalDuration: 0,
    speed: '',
    filePath: '',
    downloadUrl: '',
    errorMessage: '',
    isSubmitting: false,
    relatedCameraCode: '',
  }
  downloadPollingFailCount.value = 0
}

/**
 * 生成默认下载文件名
 * @param {string} cameraCode - 摄像头编码
 * @param {string} startTimeLocal - 本地开始时间
 * @param {number} durationSeconds - 下载时长
 * @returns {string} 默认文件名
 */
function buildDefaultDownloadFilename(cameraCode, startTimeLocal, durationSeconds) {
  const now = new Date(startTimeLocal)
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  const hours = String(now.getHours()).padStart(2, '0')
  const minutes = String(now.getMinutes()).padStart(2, '0')
  const seconds = String(now.getSeconds()).padStart(2, '0')
  return `${cameraCode}_${year}${month}${day}_${hours}${minutes}${seconds}_${durationSeconds}s.mp4`
}

/**
 * 将本地时间字符串转换为 UTC ISO 字符串
 * @param {string} localValue - datetime-local 输入的值
 * @returns {string} UTC ISO 格式字符串
 */
function toUtcIsoString(localValue) {
  if (!localValue) return ''

  // NVR 使用北京时间（UTC+8），后端按 UTC 解析
  // 将本地时间加 8 小时，后端按 UTC 解析后得到正确的北京时间
  const date = new Date(localValue)
  date.setHours(date.getHours() + 8)
  return date.toISOString().replace(/\.\d{3}Z$/, 'Z')
}

/**
 * 提交录像下载请求
 */
async function submitRecordingDownload(cameraCode) {

  if (!cameraCode) {
    ElMessage.warning('请先选择要下载录像的摄像头')
    return
  }

  if (!downloadForm.value.startTimeLocal) {
    ElMessage.warning('请选择录像开始时间')
    return
  }

  if (downloadForm.value.durationSeconds <= 0) {
    ElMessage.warning('下载时长必须大于 0')
    return
  }

  downloadTask.value.isSubmitting = true
  downloadTask.value.status = 'submitting'
  downloadTask.value.errorMessage = ''

  try {
    const filename = downloadForm.value.outputFilename || buildDefaultDownloadFilename(
      cameraCode,
      downloadForm.value.startTimeLocal,
      downloadForm.value.durationSeconds
    )

    const response = await fetch(`/api/monitor/cameras/${encodeURIComponent(cameraCode)}/download_clip`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        camera_code: cameraCode,
        start_time: toUtcIsoString(downloadForm.value.startTimeLocal),
        duration_seconds: downloadForm.value.durationSeconds,
        output_filename: filename,
      }),
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || `请求失败 (${response.status})`)
    }

    downloadTask.value.taskId = data.task_id || data.taskId
    downloadTask.value.status = data.status || 'queued'
    downloadTask.value.filePath = data.file_path || data.filePath || ''
    downloadTask.value.relatedCameraCode = cameraCode

    ElMessage.success('录像下载任务已创建')

    if (downloadTask.value.taskId) {
      startDownloadStatusPolling(downloadTask.value.taskId)
    }
  } catch (error) {
    downloadTask.value.status = 'failed'
    downloadTask.value.errorMessage = error.message || '下载任务创建失败'
    ElMessage.error(downloadTask.value.errorMessage)
  } finally {
    downloadTask.value.isSubmitting = false
  }
}

/**
 * 开始轮询下载任务状态
 * @param {string} taskId - 任务ID
 */
function startDownloadStatusPolling(taskId) {
  stopDownloadStatusPolling()
  downloadPollingFailCount.value = 0
  downloadPollingTimer.value = window.setInterval(async () => {
    try {
      const response = await fetch(`/api/hikvision/download/${encodeURIComponent(taskId)}`)

      if (!response.ok) {
        downloadPollingFailCount.value++
        if (downloadPollingFailCount.value >= 3) {
          ElMessage.warning('状态查询失败次数过多，已暂停轮询')
          stopDownloadStatusPolling()
        }
        return
      }

      const data = await response.json()
      downloadPollingFailCount.value = 0
      applyDownloadStatus(data)
    } catch (error) {
      downloadPollingFailCount.value++
      console.warn('[AgentConsole] 轮询下载状态失败:', error)
      if (downloadPollingFailCount.value >= 3) {
        ElMessage.warning('状态查询失败，请稍后重试')
        stopDownloadStatusPolling()
      }
    }
  }, 1500)
}

/**
 * 停止轮询下载任务状态
 */
function stopDownloadStatusPolling() {
  if (downloadPollingTimer.value) {
    window.clearInterval(downloadPollingTimer.value)
    downloadPollingTimer.value = null
  }
}

/**
 * 应用下载状态更新
 * @param {Object} payload - 后端返回的状态数据
 */
function applyDownloadStatus(payload) {
  downloadTask.value.status = payload.status || 'unknown'
  downloadTask.value.progressPercent = payload.progress_percent ?? payload.progressPercent ?? 0
  downloadTask.value.downloadedDuration = payload.downloaded_duration ?? payload.downloadedDuration ?? 0
  downloadTask.value.totalDuration = payload.total_duration ?? payload.totalDuration ?? downloadForm.value.durationSeconds
  downloadTask.value.speed = payload.speed || ''
  downloadTask.value.filePath = payload.file_path || payload.filePath || downloadTask.value.filePath
  downloadTask.value.downloadUrl = payload.download_url || payload.downloadUrl || ''
  downloadTask.value.errorMessage = payload.error_message || payload.errorMessage || ''

  if (payload.status === 'completed') {
    stopDownloadStatusPolling()
    ElMessage.success('录像已生成')
  } else if (payload.status === 'failed') {
    stopDownloadStatusPolling()
    ElMessage.error(downloadTask.value.errorMessage || '录像下载失败')
  }
}

/**
 * 构建下载 URL（如果后端返回了 file_path 但没有 download_url）
 * @param {string} filePath - 服务端文件路径
 * @returns {string} 浏览器可访问的下载 URL
 */
function buildDownloadUrl(filePath) {
  if (downloadTask.value.downloadUrl) {
    return downloadTask.value.downloadUrl
  }
  if (filePath) {
    const filename = filePath.split('/').pop() || filePath.split('\\').pop() || ''
    return `/downloads/${filename}`
  }
  return ''
}

/**
 * 清除下载结果
 */
function clearDownloadResult() {
  downloadTask.value.status = 'idle'
  downloadTask.value.taskId = ''
  downloadTask.value.progressPercent = 0
  downloadTask.value.downloadedDuration = 0
  downloadTask.value.totalDuration = 0
  downloadTask.value.speed = ''
  downloadTask.value.filePath = ''
  downloadTask.value.downloadUrl = ''
  downloadTask.value.errorMessage = ''
  downloadTask.value.relatedCameraCode = ''
}

return {
  downloadPanelVisible,
  downloadForm,
  downloadTask,
  toggleDownloadPanel,
  resetDownloadState,
  submitRecordingDownload,
  startDownloadStatusPolling,
  stopDownloadStatusPolling,
  buildDownloadUrl,
  clearDownloadResult,
}
})