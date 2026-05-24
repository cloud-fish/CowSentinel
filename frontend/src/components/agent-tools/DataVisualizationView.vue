<template>
  <div class="visualization-container">
    <div class="page-header">
      <div class="page-header-inner">
        <span class="eyebrow">Visualization</span>
        <h1>奶牛数据可视化</h1>
        <p>聚合展示牛群规模、产奶表现、环境状态与趋势分析结果。</p>
      </div>
    </div>

    <div class="viz-grid">
      <section class="panel-card rank-card">
        <div class="panel-title">产奶量 TOP 5</div>
        <ul class="rank-list">
          <li v-for="item in topMilkCows" :key="item.id">
            <div>
              <strong>{{ item.id }}</strong>
              <span>{{ item.label }}</span>
            </div>
            <b>{{ item.value }} kg</b>
          </li>
        </ul>
      </section>

      <section class="panel-card summary-card">
        <div class="panel-title">牛群总览</div>
        <div class="summary-grid">
          <article v-for="item in summaryCards" :key="item.label" class="summary-item">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
            <small>{{ item.note }}</small>
          </article>
        </div>
      </section>

      <section class="panel-card env-card">
        <div class="panel-title">环境监控</div>
        <div class="metric-list">
          <article v-for="item in environmentMetrics" :key="item.label" class="metric-item">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
            <small>{{ item.status }}</small>
          </article>
        </div>
      </section>

      <section class="panel-card chart-card wide">
        <div class="panel-title">行为趋势分析</div>
        <div ref="trendChartRef" class="chart-host"></div>
      </section>

      <section class="panel-card chart-card">
        <div class="panel-title">健康状态占比</div>
        <div ref="healthChartRef" class="chart-host"></div>
      </section>

      <section class="panel-card chart-card">
        <div class="panel-title">牛舍产奶对比</div>
        <div ref="milkChartRef" class="chart-host"></div>
      </section>
    </div>
  </div>
</template>

<script>
import * as echarts from 'echarts'

export default {
  name: 'DataVisualizationView',
  data() {
    return {
      topMilkCows: [
        { id: 'COW-008', label: '泌乳牛群', value: 30.0 },
        { id: 'COW-016', label: '泌乳牛群', value: 28.0 },
        { id: 'COW-025', label: '泌乳牛群', value: 27.4 },
        { id: 'COW-005', label: '泌乳牛群', value: 26.2 },
        { id: 'COW-061', label: '泌乳牛群', value: 24.8 },
      ],
      summaryCards: [
        { label: '奶牛总数', value: '80', note: '当前在线牛只' },
        { label: '健康奶牛', value: '75', note: '健康率 93%' },
        { label: '发情奶牛', value: '3', note: '需重点观察' },
        { label: '跛行奶牛', value: '2', note: '建议复查' },
      ],
      environmentMetrics: [
        { label: '温度', value: '26.8°C', status: '正常' },
        { label: '湿度', value: '68%RH', status: '正常' },
        { label: '氨气浓度', value: '8 PPM', status: '优良' },
        { label: '通风状态', value: '运行中', status: '稳定' },
      ],
      chartInstances: [],
      resizeHandler: null,
    }
  },
  mounted() {
    this.initCharts()
    this.resizeHandler = () => {
      this.chartInstances.forEach((chart) => chart.resize())
    }
    window.addEventListener('resize', this.resizeHandler)
  },
  beforeUnmount() {
    window.removeEventListener('resize', this.resizeHandler)
    this.chartInstances.forEach((chart) => chart.dispose())
    this.chartInstances = []
  },
  methods: {
    initCharts() {
      this.chartInstances.forEach((chart) => chart.dispose())
      this.chartInstances = []

      const trendChart = echarts.init(this.$refs.trendChartRef)
      trendChart.setOption({
        tooltip: { trigger: 'axis' },
        legend: {
          top: 8,
          textStyle: { color: '#4a6658' },
        },
        grid: { left: 36, right: 20, top: 54, bottom: 28 },
        xAxis: {
          type: 'category',
          boundaryGap: false,
          data: ['06:00', '08:00', '10:00', '12:00', '14:00', '16:00', '18:00'],
          axisLine: { lineStyle: { color: '#bcd0c4' } },
          axisLabel: { color: '#60796d' },
        },
        yAxis: {
          type: 'value',
          axisLine: { show: false },
          splitLine: { lineStyle: { color: 'rgba(80, 116, 99, 0.12)' } },
          axisLabel: { color: '#60796d' },
        },
        series: [
          { name: '采食', type: 'line', smooth: true, data: [96, 118, 132, 125, 138, 142, 136], itemStyle: { color: '#1e8f67' }, areaStyle: { color: 'rgba(30, 143, 103, 0.14)' } },
          { name: '站立', type: 'line', smooth: true, data: [82, 90, 86, 94, 88, 92, 98], itemStyle: { color: '#3d86ff' } },
          { name: '卧倒', type: 'line', smooth: true, data: [60, 54, 49, 46, 58, 63, 68], itemStyle: { color: '#f0a63b' } },
        ],
      })

      const healthChart = echarts.init(this.$refs.healthChartRef)
      healthChart.setOption({
        tooltip: { trigger: 'item' },
        legend: {
          bottom: 0,
          textStyle: { color: '#4a6658' },
        },
        series: [
          {
            type: 'pie',
            radius: ['48%', '74%'],
            center: ['50%', '44%'],
            label: { color: '#365447' },
            data: [
              { value: 75, name: '健康', itemStyle: { color: '#1e8f67' } },
              { value: 3, name: '发情', itemStyle: { color: '#f0a63b' } },
              { value: 2, name: '跛行', itemStyle: { color: '#d84d3f' } },
            ],
          },
        ],
      })

      const milkChart = echarts.init(this.$refs.milkChartRef)
      milkChart.setOption({
        tooltip: { trigger: 'axis' },
        grid: { left: 42, right: 18, top: 26, bottom: 28 },
        xAxis: {
          type: 'category',
          data: ['1号牛舍', '2号牛舍', '3号牛舍', '挤奶厅'],
          axisLine: { lineStyle: { color: '#bcd0c4' } },
          axisLabel: { color: '#60796d' },
        },
        yAxis: {
          type: 'value',
          axisLabel: { color: '#60796d' },
          splitLine: { lineStyle: { color: 'rgba(80, 116, 99, 0.12)' } },
        },
        series: [
          {
            type: 'bar',
            barWidth: 26,
            data: [26.5, 24.1, 21.8, 28.9],
            itemStyle: {
              borderRadius: [8, 8, 0, 0],
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: '#25a676' },
                { offset: 1, color: '#14704f' },
              ]),
            },
          },
        ],
      })

      this.chartInstances = [trendChart, healthChart, milkChart]
    },
  },
}
</script>

<style scoped>
.visualization-container {
  min-height: 100%;
  padding: 18px;
  box-sizing: border-box;
  overflow: auto;
  background: linear-gradient(180deg, #eef6f1 0%, #f7faf8 100%);
}

.page-header {
  margin-bottom: 20px;
  padding: 1.2rem 1.3rem;
  border-radius: 24px;
  background: linear-gradient(135deg, rgba(15, 74, 51, 0.95), rgba(28, 124, 85, 0.86));
  color: #f7fff9;
  box-shadow: 0 24px 50px rgba(10, 46, 32, 0.22);
}

.page-header-inner {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.5rem;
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
  color: #f7fff9;
}

.page-header h1 {
  margin: 0.1rem 0 0;
  font-size: clamp(1.5rem, 2vw, 2.1rem);
  line-height: 1.2;
  color: #ffffff;
}

.page-header p {
  margin: 0;
  max-width: 40rem;
  font-size: 0.98rem;
  line-height: 1.6;
  color: rgba(244, 255, 248, 0.82);
  font-weight: 500;
}

.viz-grid {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr) 340px;
  gap: 18px;
}

.panel-card {
  border-radius: 22px;
  border: 1px solid rgba(16, 53, 39, 0.08);
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 18px 38px rgba(27, 43, 36, 0.08);
  padding: 18px;
  min-height: 0;
}

.panel-title {
  margin-bottom: 14px;
  font-size: 1rem;
  font-weight: 700;
  color: #173428;
}

.rank-card,
.env-card {
  grid-row: span 2;
}

.rank-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.rank-list li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  border-radius: 16px;
  background: linear-gradient(180deg, rgba(232, 242, 236, 0.9), rgba(247, 250, 248, 0.95));
}

.rank-list strong,
.metric-item strong,
.summary-item strong {
  display: block;
  color: #173428;
}

.rank-list span,
.metric-item span,
.summary-item span,
.rank-list b,
.metric-item small,
.summary-item small {
  color: #5b7568;
}

.summary-grid,
.metric-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.summary-item,
.metric-item {
  padding: 18px;
  border-radius: 16px;
  background: linear-gradient(180deg, rgba(232, 242, 236, 0.9), rgba(247, 250, 248, 0.95));
}

.summary-item strong,
.metric-item strong {
  margin: 10px 0 6px;
  font-size: 1.5rem;
}

.chart-card {
  min-height: 320px;
}

.chart-card.wide {
  grid-column: span 2;
}

.chart-host {
  width: 100%;
  height: 260px;
}

@media (max-width: 1200px) {
  .viz-grid {
    grid-template-columns: 1fr 1fr;
  }

  .rank-card,
  .env-card,
  .chart-card.wide {
    grid-column: auto;
    grid-row: auto;
  }
}

@media (max-width: 768px) {
  .viz-grid {
    grid-template-columns: 1fr;
  }

  .summary-grid,
  .metric-list {
    grid-template-columns: 1fr;
  }
}
</style>




