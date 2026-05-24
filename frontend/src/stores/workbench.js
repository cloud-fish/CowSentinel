/**
 * 工作台状态管理 Store
 * 管理工作台显示、工具选择与组件映射
 */
import { defineStore } from 'pinia'
import { ref, computed, defineAsyncComponent } from 'vue'

export const useWorkbenchStore = defineStore('workbench', () => {
  // ==================== 异步组件 ====================
  const DetectionView = defineAsyncComponent(() => import('@/components/agent-tools/DetectionView.vue'))
  const IdentificationView = defineAsyncComponent(() => import('@/components/agent-tools/IdentificationView.vue'))
  const BehaviorView = defineAsyncComponent(() => import('@/components/agent-tools/BehaviorView.vue'))
  const DatabaseView = defineAsyncComponent(() => import('@/components/agent-tools/DatabaseView.vue'))
  const DataVisualizationView = defineAsyncComponent(() => import('@/components/agent-tools/DataVisualizationView.vue'))

  // ==================== 工具目录 ====================
  const toolCatalog = {
    llm: { id: 'llm', label: '大模型问答', component: null },
    detection: { id: 'detection', label: '目标检测', component: DetectionView },
    identification: { id: 'identification', label: '身份识别', component: IdentificationView },
    behavior: { id: 'behavior', label: '行为分析', component: BehaviorView },
    database: { id: 'database', label: '数据库查询', component: DatabaseView },
    visualization: { id: 'visualization', label: '数据可视化', component: DataVisualizationView },
  }

  const previewTools = ['detection', 'identification', 'behavior', 'database', 'visualization']
    .map((id) => toolCatalog[id])

  // ==================== 响应式数据 ====================
  const showWorkbench = ref(false)
  const activeWorkbenchId = ref('detection')
  const detectionWorkbenchMode = ref('image')

  // ==================== 计算属性 ====================
  const activeWorkbenchComponent = computed(() => toolCatalog[activeWorkbenchId.value]?.component ?? null)

  // ==================== 方法 ====================
  /**
   * 切换工作台显示状态
   */
  function toggleWorkbench() {
    showWorkbench.value = !showWorkbench.value
  }

  /**
   * 打开指定工具的工作台
   * @param {string} toolId - 工具 ID，如 'detection', 'identification' 等
   */
  function openWorkbench(toolId) {
    if (!toolCatalog[toolId]) return
    activeWorkbenchId.value = toolId
    showWorkbench.value = true
  }

  /**
   * 关闭工作台
   */
  function closeWorkbench() {
    showWorkbench.value = false
  }

  /**
   * 设置检测工作台模式
   * @param {string} mode - 模式，如 'image', 'video' 等
   */
  function setDetectionMode(mode) {
    detectionWorkbenchMode.value = mode
  }

  // ==================== 导出 ====================
  return {
    //数据
    toolCatalog,
    previewTools,
    showWorkbench,
    activeWorkbenchId,
    detectionWorkbenchMode,
    // 计算属性
    activeWorkbenchComponent,
    // 方法
    toggleWorkbench,
    openWorkbench,
    closeWorkbench,
    setDetectionMode,
  }
})
