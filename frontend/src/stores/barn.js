/**
 * 牛舍状态管理 Store
 * 管理所有牛舍数据、选择状态、过滤逻辑
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { createBarns } from '@/components/agent-console/barnData'

export const useBarnStore = defineStore('barn', () => {
  // ==================== 响应式数据 ====================
  const staticBarns = ref(createBarns())    
  const apiCameras = ref([])
  const barns = computed(() => {
    if (!apiCameras.value.length) {
      return staticBarns.value
    }

    return [
      ...apiCameras.value,
      ...(testBarn.value ? [testBarn.value] : []),
    ]
  })
  const testBarn = computed(() => staticBarns.value.find(item => item.id === 'barn-test'))
  const staticBarnMap = computed(() => new Map(
    staticBarns.value
      .filter(item => item.id !== 'barn-test')
      .flatMap(item => [[item.cameraCode || item.id, item], [item.id, item]])
  ))
  const selectedCameraCode = ref('cam-barn-02')
  const selectedBarnId = computed(() => selectedCameraCode.value)
  const monitorSearch = ref('')
  const activeStatusFilter = ref('all')

  const camerasLoading = ref(false)
  const camerasError = ref(null)

  // ==================== 计算属性 ====================
  /** 当前选中的牛舍对象 */
  const selectedBarn = computed(() =>
    barns.value.find(item => item.cameraCode === selectedCameraCode.value)
    || barns.value[0]
  )

  const activeLiveImage = computed(() => selectedBarn.value.liveImage)

  const systemHealthText = computed(() => 
    barns.value.some(barn => barn.status === 'alert') ? '系统存在告警' : '系统运行正常'
  )

  const systemHealthClass = computed(() => 
    barns.value.some(barn => barn.status === 'alert') ? 'warning' : 'healthy'
  )

  const statusFilters = computed(() => {
    const counts = {
      all: barns.value.length,
      normal: barns.value.filter(barn => barn.status === 'normal').length,
      alert: barns.value.filter(barn => barn.status === 'alert').length,
      running: barns.value.filter(barn => barn.status === 'running').length,
    }

    return [
      { id: 'all', label: '全部状态', count: counts.all },
      { id: 'normal', label: '正常', count: counts.normal },
      { id: 'alert', label: '告警', count: counts.alert },
      { id: 'running', label: '运行中', count: counts.running },
    ]
  })

  const filteredBarns = computed(() => {
    const keyword = monitorSearch.value.trim().toLowerCase()
    return barns.value.filter(barn => {
      const matchFilter = activeStatusFilter.value === 'all' || barn.status === activeStatusFilter.value
      const matchKeyword = !keyword || 
        [barn.name, barn.zone, barn.manager].some(field => 
          field.toLowerCase().includes(keyword)
        )
      return matchFilter && matchKeyword
    })
  })

  // ==================== 方法 ====================
  function selectBarn(cameraCode) {
    selectedCameraCode.value = cameraCode
  }

  function setSearch(keyword) {
    monitorSearch.value = keyword
  }

  function setStatusFilter(status) {
    activeStatusFilter.value = status
  }
  /**
   * 从后端 API 加载摄像头注册表
   * 调用 GET /api/monitor/cameras 获取 7 路摄像头配置
   */
  async function loadCameras() {
    camerasLoading.value = true
    camerasError.value = null

    try {
      const response = await fetch('/api/monitor/cameras')

      if (!response.ok) throw new Error(`HTTP ${response.status}`)

      const data = await response.json()

      if (data.success) {
        apiCameras.value = data.items.map(item => {
          const staticBarn = staticBarnMap.value.get(item.camera_code)
            || staticBarnMap.value.get(item.barn_id)
            || {}

          return {
            ...staticBarn,
            id: item.barn_id || staticBarn.id || item.camera_code,
            cameraCode: item.camera_code,
            slotNo: item.slot_no,
            name: item.camera_name || item.barn_name || staticBarn.name,
            zone: item.barn_name || staticBarn.zone || '',
            manager: staticBarn.manager || '系统管理员',
            status: item.status === 'online' ? 'normal' : 'offline',
            statusText: item.status_text || (item.status === 'online' ? '在线' : '离线'),
            statusHeadline: staticBarn.statusHeadline || `${item.camera_name} 监控中`,
            herdCount: staticBarn.herdCount || 0,
            cameraLabel: item.camera_name || staticBarn.cameraLabel,
            currentEvent: staticBarn.currentEvent || '实时监控中',
            description: staticBarn.description || `${item.camera_name} 实时监控画面`,
            streamName: item.player || staticBarn.streamName || 'hls',
            streamStatus: item.status_text || staticBarn.streamStatus || '待接入',
            latency: staticBarn.latency || 800,
            resolution: item.resolution || staticBarn.resolution || '1920x1080',
            thumbnail: `/api/monitor/cameras/${item.camera_code}/snapshot`,
            liveImage: item.live_url || staticBarn.liveImage || '',
            liveUrl: item.live_url || staticBarn.liveUrl || '',
            playbackSupported: item.playback_supported || false,
            player: item.player || staticBarn.player || 'hls',
            alertHeadline: staticBarn.alertHeadline || '',
            alertDetail: staticBarn.alertDetail || '',
            overlayTargets: (staticBarn.overlayTargets || []).map(target => ({ ...target })),
            highlightTime: staticBarn.highlightTime || '监控中',
            trendSubtitle: staticBarn.trendSubtitle || '实时监控数据',
            behaviorStats: (staticBarn.behaviorStats || [
              { key: 'alert', label: '异常行为', value: '0 头', note: '-', tone: 'danger' },
              { key: 'feeding', label: '采食中', value: '- 头', note: '-', tone: 'info' },
              { key: 'standing', label: '站立', value: '- 头', note: '-', tone: 'success' },
              { key: 'lying', label: '卧倒', value: '- 头', note: '-', tone: 'neutral' },
            ]).map(stat => ({ ...stat })),
            environment: staticBarn.environment ? { ...staticBarn.environment } : {
              temperature: '-',
              temperatureState: '-',
              humidity: '-',
              humidityState: '-',
              ammonia: '-',
              ammoniaState: '-',
              comfort: '-',
              note: '等待传感器接入',
            },
            trend: staticBarn.trend ? {
              time: [...staticBarn.trend.time],
              feeding: [...staticBarn.trend.feeding],
              standing: [...staticBarn.trend.standing],
              lying: [...staticBarn.trend.lying],
              abnormal: [...staticBarn.trend.abnormal],
            } : {
              time: ['--:--', '--:--', '--:--', '--:--', '--:--', '--:--', '--:--'],
              feeding: [0, 0, 0, 0, 0, 0, 0],
              standing: [0, 0, 0, 0, 0, 0, 0],
              lying: [0, 0, 0, 0, 0, 0, 0],
              abnormal: [0, 0, 0, 0, 0, 0, 0],
            },
          }
        })

        apiCameras.value.sort((a, b) => a.slotNo - b.slotNo)

        if (apiCameras.value.length > 0 && !selectedCameraCode.value) {
          selectedCameraCode.value = apiCameras.value[0].cameraCode
        }
      }
    } catch (e) {
      camerasError.value = e.message
      console.error('[AgentConsole] 加载摄像头列表失败:', e)
    } finally {
      camerasLoading.value = false
    }
  }
  // ==================== 导出 ====================
  return {
    // 数据
    barns,
    monitorSearch,
    selectedCameraCode,
    activeStatusFilter,
    selectedBarnId,
    // 计算属性
    selectedBarn,
    activeLiveImage,
    systemHealthText,
    systemHealthClass,
    statusFilters,
    filteredBarns,
    // 方法
    selectBarn,
    setSearch,
    setStatusFilter,
    loadCameras,
  }
})
