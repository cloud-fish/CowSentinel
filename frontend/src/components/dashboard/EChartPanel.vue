<template>
  <div class="chart-panel">
    <div v-if="title || subtitle" class="chart-head">
      <div>
        <h3 v-if="title">{{ title }}</h3>
        <p v-if="subtitle">{{ subtitle }}</p>
      </div>
      <slot name="extra" />
    </div>
    <div ref="chartRef" class="chart-body"></div>
  </div>
</template>

<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  option: {
    type: Object,
    default: () => ({}),
  },
  title: {
    type: String,
    default: '',
  },
  subtitle: {
    type: String,
    default: '',
  },
})

const chartRef = ref(null)
let chartInstance = null
let resizeObserver = null

function renderChart() {
  if (!chartRef.value) {
    return
  }

  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  chartInstance.setOption(props.option || {}, true)
  chartInstance.resize()
}

onMounted(async () => {
  await nextTick()
  renderChart()

  if (typeof ResizeObserver !== 'undefined' && chartRef.value) {
    resizeObserver = new ResizeObserver(() => {
      chartInstance?.resize()
    })
    resizeObserver.observe(chartRef.value)
  }
})

watch(
  () => props.option,
  async () => {
    await nextTick()
    renderChart()
  },
  { deep: true }
)

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  resizeObserver = null
  chartInstance?.dispose()
  chartInstance = null
})
</script>

<style scoped>
.chart-panel {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
}

.chart-head {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  align-items: start;
}

.chart-head h3 {
  margin: 0;
  font-size: 1rem;
  color: #eef7ff;
}

.chart-head p {
  margin: 0.3rem 0 0;
  font-size: 0.88rem;
  color: rgba(187, 214, 243, 0.78);
}

.chart-body {
  width: 100%;
  min-height: 180px;
  flex: 1;
}
</style>


