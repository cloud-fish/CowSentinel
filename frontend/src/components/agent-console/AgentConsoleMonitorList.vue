<template>
  <aside class="left-column panel-shell">
    <div class="panel-title-row">
      <div>
        <span class="panel-kicker">Farm Monitor</span>
        <h2>牛场监控列表</h2>
      </div>
      <div class="run-indicator" :class="systemHealthClass">
        <span class="dot"></span>
        {{ systemHealthText }}
      </div>
    </div>

    <label class="search-box">
      <input :value="monitorSearch" type="text" placeholder="搜索牛舍 / 区域 / 负责人..." @input="emit('update:monitorSearch', $event.target.value)">
    </label>

    <div class="filter-tabs">
      <button
        v-for="filter in statusFilters"
        :key="filter.id"
        type="button"
        class="filter-tab"
        :class="{ active: activeStatusFilter === filter.id }"
        @click="emit('update:activeStatusFilter', filter.id)"
      >
        {{ filter.label }}
        <span>{{ filter.count }}</span>
      </button>
    </div>

    <div class="barn-list">
      <button
        v-for="barn in filteredBarns"
        :key="barn.cameraCode"
        type="button"
        class="barn-card"
        :class="[barn.status, { active: selectedBarnId === barn.cameraCode }]"
        @click="emit('select-barn', barn.cameraCode)"
      >
        <div class="barn-card-head">
          <div>
            <h3>{{ barn.name }} <small>（{{ barn.zone }}）</small></h3>
            <p>奶牛数量：{{ barn.herdCount }} 头</p>
          </div>
          <span class="status-badge" :class="barn.status">{{ barn.statusText }}</span>
        </div>

        <div class="barn-meta-row">
          <span>负责人：{{ barn.manager }}</span>
          <span>{{ barn.cameraLabel }}</span>
        </div>

        <div class="barn-event" :class="{ warning: barn.status === 'alert' }">
          {{ barn.currentEvent }}
        </div>

        <div class="barn-preview-row">
          <div class="barn-preview-copy">
            <p>{{ barn.description }}</p>
            <div class="barn-stream-meta">
              <span>摄像头 {{ barn.streamName }}</span>
              <span>{{ barn.streamStatus }}</span>
            </div>
          </div>
          <img :src="barn.thumbnail" :alt="barn.name">
        </div>

        <div class="barn-footer-row">
          <span>延迟 {{ barn.latency }}ms</span>
          <span>{{ barn.resolution }}</span>
        </div>
      </button>
    </div>

    <slot name="after-list" />
  </aside>
</template>

<script setup>
defineProps({
  systemHealthClass: { type: String, required: true },
  systemHealthText: { type: String, required: true },
  monitorSearch: { type: String, required: true },
  statusFilters: { type: Array, required: true },
  activeStatusFilter: { type: String, required: true },
  filteredBarns: { type: Array, required: true },
  selectedBarnId: { type: String, required: true },
})

const emit = defineEmits(['update:monitorSearch', 'update:activeStatusFilter', 'select-barn'])
</script>

<style scoped>
.left-column {
  display: flex;
  flex-direction: column;
  min-height: calc(100vh - 1.7rem);
  height: calc(100vh - 1.7rem);
  overflow: hidden;
  padding: 0.85rem;
}

.search-box {
  display: block;
  margin-top: 0.75rem;
}

.search-box input {
  width: 100%;
  padding: 0.78rem 0.92rem;
  border: 1px solid rgba(56, 116, 183, 0.22);
  border-radius: 16px;
  background: rgba(11, 28, 52, 0.88);
  color: #eef7ff;
  outline: none;
}

.filter-tabs {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
  margin-top: 0.75rem;
}

.filter-tab {
  display: inline-flex;
  align-items: center;
  gap: 0.38rem;
  padding: 0.56rem 0.78rem;
  border-radius: 999px;
  background: rgba(11, 28, 52, 0.9);
  color: #b6d3ee;
  border: 1px solid rgba(56, 116, 183, 0.2);
  font-weight: 700;
}

.filter-tab span {
  min-width: 24px;
  padding: 0.12rem 0.42rem;
  border-radius: 999px;
  background: rgba(0, 163, 255, 0.16);
  color: #7fcfff;
  text-align: center;
}

.filter-tab.active {
  background: linear-gradient(135deg, #004eb7, #0c7cff);
  color: #ffffff;
}

.filter-tab.active span {
  background: rgba(255, 255, 255, 0.16);
  color: #ffffff;
}

.barn-list {
  display: flex;
  flex-direction: column;
  flex: 1;
  gap: 0.6rem;
  min-height: 0;
  margin-top: 0.75rem;
  overflow-y: auto;
  overflow-x: hidden;
  scrollbar-width: thin;
  scrollbar-color: rgba(83, 155, 255, 0.65) transparent;
}

.barn-list::-webkit-scrollbar {
  width: 8px;
}

.barn-list::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(83, 155, 255, 0.55);
}

.barn-card {
  text-align: left;
  padding: 0.82rem;
  border-radius: 18px;
  background: linear-gradient(180deg, rgba(10, 33, 60, 0.94), rgba(8, 27, 48, 0.92));
  border: 1px solid rgba(50, 118, 194, 0.22);
  color: inherit;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.barn-card:hover {
  transform: translateY(-2px);
}

.barn-card.active {
  border-color: rgba(80, 167, 255, 0.56);
  box-shadow: 0 0 0 1px rgba(80, 167, 255, 0.24), 0 20px 40px rgba(3, 18, 40, 0.38);
}

.barn-card.alert {
  border-color: rgba(255, 97, 97, 0.56);
}

.barn-card-head {
  display: flex;
  justify-content: space-between;
  gap: 0.8rem;
  align-items: start;
}

.barn-card-head h3 {
  margin: 0;
  font-size: 1rem;
}

.barn-card-head h3 small {
  color: #8fb5dd;
  font-weight: 500;
}

.status-badge {
  padding: 0.28rem 0.66rem;
  border-radius: 999px;
  font-size: 0.76rem;
  font-weight: 700;
}

.status-badge.normal { background: rgba(27, 189, 126, 0.16); color: #7ef0b3; }
.status-badge.alert { background: rgba(255, 84, 84, 0.16); color: #ff9595; }
.status-badge.running { background: rgba(240, 178, 94, 0.16); color: #ffd38d; }

.barn-meta-row,
.barn-footer-row,
.barn-stream-meta {
  display: flex;
  justify-content: space-between;
  gap: 0.6rem;
  font-size: 0.78rem;
  color: rgba(184, 213, 240, 0.82);
}

.barn-meta-row {
  margin-top: 0.55rem;
}

.barn-event {
  margin-top: 0.55rem;
  padding: 0.56rem 0.7rem;
  border-radius: 14px;
  background: rgba(13, 40, 74, 0.88);
  font-size: 0.84rem;
  line-height: 1.38;
  color: rgba(184, 213, 240, 0.82);
}

.barn-event.warning {
  background: rgba(111, 22, 22, 0.55);
  color: #ffb0a9;
}

.barn-preview-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 88px;
  gap: 0.65rem;
  margin-top: 0.6rem;
  align-items: center;
}

.barn-preview-row img {
  width: 88px;
  height: 62px;
  object-fit: cover;
  border-radius: 12px;
  border: 1px solid rgba(77, 147, 226, 0.2);
}

.barn-preview-copy p {
  margin: 0;
  font-size: 0.82rem;
  line-height: 1.42;
  color: rgba(184, 213, 240, 0.82);
}

@media (max-width: 1200px) {
  .left-column {
    min-height: auto;
    height: auto;
  }
}

@media (max-width: 768px) {
  .filter-tabs {
    width: 100%;
  }

  .barn-preview-row {
    grid-template-columns: 1fr;
  }

  .status-badge,
  .filter-tab {
    width: 100%;
    justify-content: center;
  }
}
</style>
