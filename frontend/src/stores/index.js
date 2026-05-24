/**
 * Pinia Store 实例导出
 * 统一管理所有 Store 的创建和导出
 */
import { createPinia } from 'pinia'

// 创建 Pinia 实例
const pinia = createPinia()

export default pinia

// 导出所有 Store（方便按需导入）
export { useBarnStore } from './barn'
export { useChatStore } from './chat'
export { useStreamStore } from './stream'
export { useWorkbenchStore } from './workbench'
export { useDownloadStore } from './download'
