<template>
  <el-dialog
    :model-value="visible"
    :title="isEdit ? '编辑API' : '新增API'"
    width="680px"
    @close="$emit('close')"
  >
    <el-form ref="formRef" :model="form" :rules="rules" label-width="120px">
      <el-form-item label="API ID" prop="id">
        <el-input v-model="form.id" :disabled="isEdit" placeholder="如: sales_by_product" />
      </el-form-item>
      <el-form-item label="名称" prop="name">
        <el-input v-model="form.name" placeholder="如: 产品销售查询" />
      </el-form-item>
      <el-form-item label="描述" prop="description">
        <el-input v-model="form.description" type="textarea" :rows="2" />
      </el-form-item>
      <el-form-item label="分类" prop="category">
        <el-select v-model="form.category" placeholder="选择分类" clearable style="width: 100%">
          <el-option label="sales" value="sales" />
          <el-option label="inventory" value="inventory" />
          <el-option label="customer" value="customer" />
          <el-option label="finance" value="finance" />
        </el-select>
      </el-form-item>
      <el-form-item label="Endpoint" prop="endpoint">
        <el-input v-model="form.endpoint" placeholder="https://..." />
      </el-form-item>
      <el-form-item label="Input Schema" prop="input_schema_str">
        <el-input v-model="form.input_schema_str" type="textarea" :rows="3" placeholder="JSON Schema" />
      </el-form-item>
      <el-form-item label="Output Schema" prop="output_schema_str">
        <el-input v-model="form.output_schema_str" type="textarea" :rows="3" placeholder="JSON Schema" />
      </el-form-item>
      <el-form-item label="示例问题" prop="example_questions" :rules="[{ validator: validateQuestions, trigger: 'change' }]">
        <div v-for="(_, i) in form.example_questions" :key="i" style="display: flex; gap: 8px; margin-bottom: 6px">
          <el-input v-model="form.example_questions[i]" placeholder="示例问题（RAG检索用）" />
          <el-button type="danger" :icon="Delete" circle @click="form.example_questions.splice(i, 1)" />
        </div>
        <el-button @click="form.example_questions.push('')" size="small">添加示例问题</el-button>
      </el-form-item>
      <el-form-item label="标签">
        <el-select v-model="form.tags" multiple allow-create filterable placeholder="输入后回车添加" style="width: 100%" />
      </el-form-item>
      <el-form-item label="状态" v-if="isEdit">
        <el-switch v-model="form.status" active-value="active" inactive-value="disabled" active-text="active" inactive-text="disabled" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="$emit('close')">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="handleSubmit">
        {{ isEdit ? '保存' : '创建' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, reactive, watch } from 'vue'
import { Delete } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import type { ApiRegistry, ApiRegistryCreate, ApiRegistryUpdate } from '@/types/registry'

const props = defineProps<{
  visible: boolean
  isEdit: boolean
  initialData?: ApiRegistry | null
}>()

const emit = defineEmits<{
  close: []
  submit: [data: ApiRegistryCreate | ApiRegistryUpdate]
}>()

const formRef = ref<FormInstance>()
const submitting = ref(false)

const defaultForm = () => ({
  id: '',
  name: '',
  description: '',
  category: '',
  endpoint: '',
  input_schema_str: '{\n  "type": "object",\n  "required": [],\n  "properties": {\n    "param_name": {\n      "type": "string",\n      "description": "参数说明"\n    }\n  }\n}',
  output_schema_str: '{\n  "type": "object",\n  "properties": {\n    "field_name": {\n      "type": "string",\n      "description": "字段说明"\n    }\n  }\n}',
  example_questions: [''],
  tags: [] as string[],
  status: 'active' as 'active' | 'disabled',
})

const form = reactive(defaultForm())

watch(() => props.visible, (v) => {
  if (v && props.initialData) {
    Object.assign(form, {
      id: props.initialData.id,
      name: props.initialData.name,
      description: props.initialData.description,
      category: props.initialData.category || '',
      endpoint: props.initialData.endpoint,
      input_schema_str: JSON.stringify(props.initialData.input_schema, null, 2),
      output_schema_str: JSON.stringify(props.initialData.output_schema, null, 2),
      example_questions: [...props.initialData.example_questions],
      tags: props.initialData.tags ? [...props.initialData.tags] : [],
      status: props.initialData.status,
    })
  } else if (v) {
    Object.assign(form, defaultForm())
  }
})

const validateJson = (_rule: unknown, value: string, callback: (err?: Error) => void) => {
  try {
    JSON.parse(value)
    callback()
  } catch {
    callback(new Error('请输入有效的 JSON'))
  }
}

const validateQuestions = (_rule: unknown, _value: unknown, callback: (err?: Error) => void) => {
  const questions = form.example_questions.filter((q: string) => q.trim())
  if (questions.length === 0) {
    callback(new Error('至少添加一个示例问题'))
  } else {
    callback()
  }
}

const rules: FormRules = {
  id: [{ required: true, message: '请输入 API ID', trigger: 'blur' }],
  name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
  description: [{ required: true, message: '请输入描述', trigger: 'blur' }],
  endpoint: [{ required: true, message: '请输入 Endpoint', trigger: 'blur' }],
  input_schema_str: [{ required: true, validator: validateJson, trigger: 'blur' }],
  output_schema_str: [{ required: true, validator: validateJson, trigger: 'blur' }],
}

async function handleSubmit() {
  try {
    await formRef.value?.validate()
  } catch {
    ElMessage.warning('请检查表单填写是否完整')
    return
  }

  submitting.value = true
  try {
    const questions = form.example_questions.filter((q: string) => q.trim())

    if (props.isEdit) {
      const data: ApiRegistryUpdate = {
        name: form.name,
        description: form.description,
        category: form.category || undefined,
        endpoint: form.endpoint,
        input_schema: JSON.parse(form.input_schema_str),
        output_schema: JSON.parse(form.output_schema_str),
        example_questions: questions,
        tags: form.tags.length > 0 ? form.tags : undefined,
        status: form.status,
      }
      emit('submit', data)
    } else {
      const data: ApiRegistryCreate = {
        id: form.id,
        name: form.name,
        description: form.description,
        category: form.category || undefined,
        endpoint: form.endpoint,
        input_schema: JSON.parse(form.input_schema_str),
        output_schema: JSON.parse(form.output_schema_str),
        example_questions: questions,
        tags: form.tags.length > 0 ? form.tags : undefined,
        status: form.status,
      }
      emit('submit', data)
    }
  } catch (err) {
    ElMessage.error(`提交失败: ${(err as Error).message}`)
  } finally {
    submitting.value = false
  }
}
</script>
