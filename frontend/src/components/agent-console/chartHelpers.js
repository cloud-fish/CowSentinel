import * as echarts from 'echarts'

export const suggestedPrompts = [
  '介绍一下系统使用方式',
  '查询 COW-2023-001 的健康状态',
  '统计当前数据库中的健康状态分布',
  '上传图片后识别这头奶牛是谁',
  '上传视频后分析这段视频里的主要行为',
]

function chartBaseOption() {
  return {
    animationDuration: 600,
    textStyle: { color: '#cfe4ff' },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(7, 27, 49, 0.94)',
      borderColor: 'rgba(0, 163, 255, 0.18)',
      textStyle: { color: '#eef7ff' },
    },
    grid: { left: 24, right: 24, top: 34, bottom: 30, containLabel: true },
  }
}

export function createBehaviorTrendOption(barn) {
  const option = chartBaseOption()
  return {
    ...option,
    legend: {
      top: 0,
      left: 'center',
      textStyle: { color: '#b7d3ef' },
      itemWidth: 12,
      itemHeight: 8,
    },
    xAxis: {
      type: 'category',
      data: barn.trend.time,
      boundaryGap: false,
      axisLine: { lineStyle: { color: 'rgba(121, 157, 193, 0.32)' } },
      axisLabel: { color: '#8fb5dd' },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: 'rgba(121, 157, 193, 0.16)' } },
      axisLine: { show: false },
      axisLabel: { color: '#8fb5dd' },
    },
    series: [
      { name: '采食', type: 'line', smooth: true, data: barn.trend.feeding, symbol: 'none', lineStyle: { width: 3, color: '#3ba2ff' }, areaStyle: { color: 'rgba(59, 162, 255, 0.12)' } },
      { name: '站立', type: 'line', smooth: true, data: barn.trend.standing, symbol: 'none', lineStyle: { width: 3, color: '#2ed89b' }, areaStyle: { color: 'rgba(46, 216, 155, 0.1)' } },
      { name: '卧倒', type: 'line', smooth: true, data: barn.trend.lying, symbol: 'none', lineStyle: { width: 3, color: '#8f9db8' }, areaStyle: { color: 'rgba(143, 157, 184, 0.1)' } },
      { name: '异常', type: 'line', smooth: true, data: barn.trend.abnormal, symbol: 'none', lineStyle: { width: 3, color: '#ff5d5d' }, areaStyle: { color: 'rgba(255, 93, 93, 0.08)' } },
    ],
  }
}

export function createBarChart({ categories, values, color = '#3ba2ff', secondaryColor = '#2ed89b' }) {
  const option = chartBaseOption()
  return {
    ...option,
    xAxis: {
      type: 'category',
      data: categories,
      axisLine: { lineStyle: { color: 'rgba(121, 157, 193, 0.32)' } },
      axisLabel: { color: '#8fb5dd', interval: 0 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: 'rgba(121, 157, 193, 0.16)' } },
      axisLabel: { color: '#8fb5dd' },
      axisLine: { show: false },
    },
    series: [
      {
        type: 'bar',
        data: values,
        barWidth: 22,
        itemStyle: {
          borderRadius: [8, 8, 0, 0],
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color },
            { offset: 1, color: secondaryColor },
          ]),
        },
      },
    ],
  }
}

export function createDonutChart(data) {
  const option = chartBaseOption()
  return {
    ...option,
    tooltip: { trigger: 'item', backgroundColor: 'rgba(7, 27, 49, 0.94)', borderColor: 'rgba(0, 163, 255, 0.18)', textStyle: { color: '#eef7ff' } },
    legend: { bottom: 0, textStyle: { color: '#b7d3ef' } },
    series: [
      {
        type: 'pie',
        radius: ['48%', '70%'],
        center: ['50%', '44%'],
        label: { color: '#eaf6ff', formatter: '{b}\n{d}%' },
        labelLine: { lineStyle: { color: '#85a8cd' } },
        itemStyle: { borderWidth: 4, borderColor: '#09192a' },
        data,
      },
    ],
  }
}

export function createDefaultInsightChart(barn, barnList) {
  const statusData = [
    { name: '正常', value: barnList.filter((item) => item.status === 'normal').length, itemStyle: { color: '#2ed89b' } },
    { name: '告警', value: barnList.filter((item) => item.status === 'alert').length, itemStyle: { color: '#ff5d5d' } },
    { name: '运行中', value: barnList.filter((item) => item.status === 'running').length, itemStyle: { color: '#f0b25e' } },
  ]
  return {
    title: 'AI 分析结果图表',
    subtitle: `${barn.name} 当前未收到新的 AI 图表，先展示全场状态分布。`,
    badge: '待分析',
    option: createDonutChart(statusData),
  }
}

export function countBy(list, key) {
  return list.reduce((map, item) => {
    const bucket = item[key] || '未知'
    map[bucket] = (map[bucket] || 0) + 1
    return map
  }, {})
}

export function normalizeConfidence(value) {
  if (typeof value !== 'number') return 0
  return value > 1 ? Math.round(value) : Math.round(value * 100)
}

export function translateBehaviorName(name) {
  const map = { standing: '站立', lying: '卧倒', diet: '采食', walking: '行走', drinkwater: '饮水' }
  return map[name] || name || '未知'
}
