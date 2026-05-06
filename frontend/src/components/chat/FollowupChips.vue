<template>
  <div class="followup-chips" v-if="followups.length > 0">
    <div class="chips-label">建议追问：</div>
    <div class="chips-list">
      <el-tag
        v-for="(item, i) in followups"
        :key="i"
        type="primary"
        effect="plain"
        class="chip"
        @click="$emit('select', item)"
      >
        {{ item }}
      </el-tag>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{ followups: string[] }>()
defineEmits<{ select: [text: string] }>()
</script>

<style scoped>
.followup-chips {
  margin-top: 10px;
}
.chips-label {
  font-size: 12px;
  color: #909399;
  margin-bottom: 6px;
}
.chips-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.chip {
  cursor: pointer;
  transition: all 0.2s;
}
.chip:hover {
  transform: translateY(-1px);
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.1);
}
</style>
