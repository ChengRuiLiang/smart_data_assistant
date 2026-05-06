<template>
  <div class="structured-data" v-if="data">
    <!-- 数据表格 -->
    <el-table
      v-if="data.records.length > 0"
      :data="data.records"
      size="small"
      border
      max-height="300"
      style="width: 100%; margin-bottom: 12px"
    >
      <el-table-column
        v-for="field in data.fields"
        :key="field.name"
        :prop="field.name"
        :label="field.label"
        :formatter="(_row: any, _col: any, val: any) => formatValue(val, field)"
      />
    </el-table>

    <!-- ECharts 图表 -->
    <div v-if="data.chart_config && chartOption" class="chart-wrapper">
      <v-chart :option="chartOption" autoresize style="height: 300px" />
    </div>

    <!-- 数据摘要 -->
    <div v-if="data.narrative" class="narrative">
      <el-icon><DataLine /></el-icon>
      {{ data.narrative }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { DataLine } from '@element-plus/icons-vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { BarChart, LineChart, PieChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, TitleComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { StructuredData } from '@/types/chat'

use([BarChart, LineChart, PieChart, GridComponent, TooltipComponent, LegendComponent, TitleComponent, CanvasRenderer])

const props = defineProps<{ data: StructuredData }>()

// 递归剥离配置中的函数类型值，防止代码注入
function sanitizeChartConfig(obj: unknown): unknown {
  if (obj === null || obj === undefined) return obj
  if (typeof obj === 'function') return undefined
  if (Array.isArray(obj)) return obj.map(sanitizeChartConfig)
  if (typeof obj === 'object') {
    const safe: Record<string, unknown> = {}
    for (const [k, v] of Object.entries(obj as Record<string, unknown>)) {
      const cleaned = sanitizeChartConfig(v)
      if (cleaned !== undefined) safe[k] = cleaned
    }
    return safe
  }
  return obj
}

const chartOption = computed(() => {
  if (!props.data.chart_config) return null
  return sanitizeChartConfig(props.data.chart_config) as Record<string, unknown>
})

function formatValue(val: unknown, field: { type: string; unit?: string }): string {
  if (val == null) return '-'
  const s = String(val)
  if (field.type === 'currency') return `¥${Number(s).toLocaleString()}`
  if (field.type === 'percent') return `${(Number(s) * 100).toFixed(1)}%`
  if (field.unit) return `${s} ${field.unit}`
  return s
}
</script>

<style scoped>
.structured-data {
  margin-top: 8px;
}
.chart-wrapper {
  margin-bottom: 12px;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  padding: 8px;
}
.narrative {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: #606266;
  background: #f5f7fa;
  padding: 8px 12px;
  border-radius: 4px;
}
</style>
