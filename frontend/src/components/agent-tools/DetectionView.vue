<template>
  <div class="detection-workspace">
    <div class="workspace-top">
      <div>
        <span class="eyebrow">Detection Hub</span>
        <h3>奶牛目标检测</h3>
        <p>{{ currentMode.summary }}</p>
      </div>

      <div class="mode-switch" role="tablist" aria-label="检测模式切换">
        <button
          type="button"
          class="mode-pill"
          :class="{ active: activeTab === 'image' }"
          @click="setMode('image')"
        >
          图像检测
        </button>
        <button
          type="button"
          class="mode-pill"
          :class="{ active: activeTab === 'pointcloud' }"
          @click="setMode('pointcloud')"
        >
          点云检测
        </button>
      </div>
    </div>

    <div class="meta-grid">
      <article class="meta-card">
        <span>当前模式</span>
        <strong>{{ currentMode.label }}</strong>
        <small>{{ activeTab === 'image' ? '适合快速发现目标' : '适合空间结构观察' }}</small>
      </article>
      <article class="meta-card">
        <span>检测数量</span>
        <strong>{{ detectedCows }}</strong>
        <small>{{ activeTab === 'image' ? '来自最近一次图像检测' : '点云模式下请结合右侧结果表查看' }}</small>
      </article>
      <article class="meta-card">
        <span>处理耗时</span>
        <strong>{{ processingTime }} ms</strong>
        <small>{{ activeTab === 'image' ? '由子模块上报' : '点云模式以内置交互为主' }}</small>
      </article>
      <article class="meta-card">
        <span>平均置信度</span>
        <strong>{{ detectionAccuracy }}%</strong>
        <small>在图像检测模式下自动更新</small>
      </article>
    </div>

    <div class="detection-stage">
      <ImageView
        v-if="activeTab === 'image'"
        @detectionComplete="updateDetectionStats"
      />
      <PointCloudViewNew v-else />
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import ImageView from '@/components/detection/ImageView.vue'
import PointCloudViewNew from '@/components/detection/PointCloudViewNew.vue'

const props = defineProps({
  preferredMode: {
    type: String,
    default: 'image',
  },
  syncRoute: {
    type: Boolean,
    default: false,
  },
})

const activeTab = ref(resolveMode(props.preferredMode))
const detectedCows = ref(0)
const detectionAccuracy = ref(0)
const processingTime = ref(0)

const modeMap = {
  image: {
    label: '图像检测',
    summary: '基于计算机视觉技术，完成奶牛目标检测。',
  },
  pointcloud: {
    label: '点云检测',
    summary: '直接切到三维点云视角，在同一个工作台中完成空间结构检查。',
  },
}

const currentMode = computed(() => modeMap[activeTab.value] ?? modeMap.image)

function resolveMode(mode) {
  return mode === 'pointcloud' ? 'pointcloud' : 'image'
}

function resetStats() {
  detectedCows.value = 0
  detectionAccuracy.value = 0
  processingTime.value = 0
}

function setMode(mode) {
  const nextMode = resolveMode(mode)
  if (activeTab.value === nextMode) {
    return
  }

  activeTab.value = nextMode

  // 路由功能已废弃，保留 syncRoute 属性以保持向后兼容
  // if (props.syncRoute) {
  //   router.replace(`/detection/${nextMode}`)
  // }
}

function updateDetectionStats(payload) {
  if (!payload || !Array.isArray(payload.results)) {
    resetStats()
    return
  }

  detectedCows.value = payload.results.length
  processingTime.value = Math.round(payload.processingTime || 0)

  if (payload.results.length === 0) {
    detectionAccuracy.value = 0
    return
  }

  const confidenceTotal = payload.results.reduce((sum, item) => sum + (item.confidence || 0), 0)
  detectionAccuracy.value = Math.round(confidenceTotal / payload.results.length)
}

watch(
  () => props.preferredMode,
  (mode) => {
    const nextMode = resolveMode(mode)
    if (nextMode !== activeTab.value) {
      activeTab.value = nextMode
    }
  }
)


watch(activeTab, () => {
  resetStats()
})
</script>

<style scoped>
.detection-workspace {
  display: flex;
  height: 100%;
  min-height: 100%;
  overflow: auto;
  padding: 18px;
  border-radius: 28px;
  background: linear-gradient(180deg, #eef6f1 0%, #f7faf8 100%);
  flex-direction: column;
  gap: 1.5rem;
}

.workspace-top {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  align-items: end;
  padding: 1.2rem 1.3rem;
  border-radius: 24px;
  background: linear-gradient(135deg, rgba(15, 74, 51, 0.95), rgba(28, 124, 85, 0.86));
  color: #f7fff9;
  box-shadow: 0 24px 50px rgba(10, 46, 32, 0.22);
}

.eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.3rem 0.7rem;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.14);
  font-size: 0.75rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.workspace-top h3 {
  margin: 0.65rem 0 0.4rem;
  font-size: clamp(1.5rem, 2vw, 2.1rem);
  color: #ffffff;
}

.workspace-top p {
  margin: 0;
  max-width: 40rem;
  color: rgba(244, 255, 248, 0.82);
}

.mode-switch {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 0.65rem;
}

.mode-pill {
  border: 1px solid rgba(255, 255, 255, 0.18);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  color: #f4fff8;
  padding: 0.75rem 1.15rem;
  font-weight: 600;
}

.mode-pill.active {
  background: #f7fff9;
  color: #0f4a33;
  box-shadow: 0 16px 30px rgba(7, 25, 17, 0.16);
}

.meta-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 1rem;
}

.meta-card {
  padding: 1rem 1.1rem;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.88);
  border: 1px solid rgba(20, 70, 48, 0.08);
  box-shadow: 0 16px 35px rgba(18, 53, 39, 0.08);
}

.meta-card span {
  display: block;
  font-size: 0.83rem;
  color: #587564;
}

.meta-card strong {
  display: block;
  margin: 0.35rem 0;
  font-size: 1.65rem;
  color: #10281d;
}

.meta-card small {
  color: #6f877a;
}

.detection-stage {
  border-radius: 26px;
  background: rgba(255, 255, 255, 0.9);
  border: 1px solid rgba(20, 70, 48, 0.08);
  box-shadow: 0 24px 45px rgba(18, 53, 39, 0.1);
  padding: 18px;
}

@media (max-width: 1100px) {
  .meta-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .workspace-top {
    padding: 1.15rem;
    flex-direction: column;
    align-items: stretch;
  }

  .mode-switch {
    width: 100%;
  }

  .mode-pill {
    flex: 1;
    justify-content: center;
  }

  .meta-grid {
    grid-template-columns: 1fr;
  }

  .detection-stage {
    padding: 0.75rem;
  }
}
</style>

