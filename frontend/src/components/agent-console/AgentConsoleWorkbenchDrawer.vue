<template>
  <section class="workbench-drawer panel-shell" :class="{ expanded: showWorkbench }">
    <div class="panel-title-row workbench-title">
      <div>
        <span class="panel-kicker">Professional Tools</span>
        <h2>专业工具</h2>
      </div>
      <button type="button" class="outline-action" @click="emit('toggle-workbench')">
        {{ showWorkbench ? '收起专业工具' : '展开专业工具' }}
      </button>
    </div>

    <div class="workbench-tabs">
      <button
        v-for="tool in previewTools"
        :key="tool.id"
        type="button"
        class="workbench-tab"
        :class="{ active: activeWorkbenchId === tool.id }"
        @click="emit('open-workbench', tool.id)"
      >
        {{ tool.label }}
      </button>
    </div>

    <div v-if="showWorkbench" class="workbench-frame">
      <component v-if="activeWorkbenchComponent" :is="activeWorkbenchComponent" :preferred-mode="activeWorkbenchId === 'detection' ? detectionWorkbenchMode : undefined" />
      <div v-else class="empty-workbench">当前能力没有可展开的专业工具。</div>
    </div>
  </section>
</template>

<script setup>
defineProps({
  showWorkbench: { type: Boolean, required: true },
  previewTools: { type: Array, required: true },
  activeWorkbenchId: { type: String, required: true },
  activeWorkbenchComponent: { default: null },
  detectionWorkbenchMode: { type: String, default: undefined },
})

const emit = defineEmits(['toggle-workbench', 'open-workbench'])
</script>

<style scoped>
.workbench-drawer {
  position: fixed;
  right: 0.85rem;
  bottom: 0.85rem;
  width: min(1100px, calc(100vw - 1.7rem));
  max-height: calc(100vh - 1.7rem);
  z-index: 40;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  backdrop-filter: blur(18px);
  padding: 0.85rem;
}

.workbench-drawer.expanded {
  left: 0.85rem;
}

.workbench-drawer:not(.expanded) {
  display: none;
}

.outline-action,
.workbench-tab {
  padding: 0.5rem 0.82rem;
  border-radius: 999px;
  background: rgba(13, 40, 74, 0.9);
  color: #cfe4ff;
  border: 1px solid rgba(56, 116, 183, 0.22);
  font-weight: 700;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.outline-action:hover,
.workbench-tab:hover {
  transform: translateY(-2px);
}

.workbench-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
  margin-top: 0.75rem;
}

.workbench-tab.active {
  background: linear-gradient(135deg, #0f5fb4, #1d7dff);
}

.workbench-frame {
  margin-top: 0.75rem;
  flex: 1;
  min-height: 0;
  border-radius: 18px;
  overflow: hidden;
  border: 1px solid rgba(56, 116, 183, 0.18);
  background: rgba(5, 18, 38, 0.96);
}

.empty-workbench {
  padding: 1.5rem;
  color: rgba(184, 213, 240, 0.8);
  text-align: center;
}

.workbench-frame :deep(.database-container),
.workbench-frame :deep(.behavior-container),
.workbench-frame :deep(.identification-container),
.workbench-frame :deep(.detection-workspace),
.workbench-frame :deep(.visualization-container) {
  height: min(62vh, 680px);
  min-height: min(62vh, 680px);
  max-height: min(62vh, 680px);
}

@media (max-width: 1200px) {
  .workbench-drawer {
    position: static;
    right: auto;
    bottom: auto;
    left: auto;
    width: auto;
    max-height: none;
  }

  .workbench-drawer.expanded,
  .workbench-drawer:not(.expanded) {
    width: auto;
  }

  .workbench-drawer:not(.expanded) {
    display: flex;
  }
}

@media (max-width: 768px) {
  .workbench-drawer {
    padding: 0.85rem;
  }

  .workbench-tabs {
    width: 100%;
  }

  .outline-action,
  .workbench-tab {
    width: 100%;
    justify-content: center;
  }
}
</style>
