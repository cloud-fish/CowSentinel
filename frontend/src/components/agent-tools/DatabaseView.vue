<template>
  <div class="database-container">
    <div class="page-header">
      <div class="page-header-inner">
        <span class="eyebrow">Database</span>
        <h1>奶牛数据库管理</h1>
        <p>管理奶牛基础档案、健康状态与识别记录。</p>
      </div>
    </div>

    <div class="operation-buttons">
      <div class="button-group">
        <el-button type="primary" class="tool-btn action-primary" @click="addCow" icon="el-icon-plus">新增奶牛</el-button>
        <el-button type="success" class="tool-btn action-neutral" @click="loadCows" icon="el-icon-refresh">刷新数据</el-button>
      </div>
      <el-input
        v-model="searchKeyword"
        placeholder="搜索奶牛 ID 或名称"
        prefix-icon="el-icon-search"
        class="search-input"
        clearable
        @input="handleSearch"
      />
    </div>

    <el-card class="database-card">
      <template #header>
        <div class="card-header">
          <span>奶牛信息列表</span>
          <span class="card-meta">共 {{ filteredCows.length }} 条记录</span>
        </div>
      </template>

      <el-table
        v-loading="loading"
        :data="paginatedCows"
        style="width: 100%"
        border
        stripe
        height="calc(100vh - 360px)"
      >
        <el-table-column prop="id" label="奶牛 ID" min-width="140" />
        <el-table-column prop="name" label="名称" min-width="100" />
        <el-table-column prop="age" label="年龄" width="90" />
        <el-table-column prop="breed" label="品种" min-width="140" />
        <el-table-column prop="milk_production" label="产奶量(kg/天)" min-width="140" />
        <el-table-column prop="health_status" label="健康状态" width="120">
          <template #default="scope">
            <el-tag :type="getHealthTagType(scope.row.health_status)">
              {{ scope.row.health_status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="last_check" label="最近检查" min-width="120" />
        <el-table-column prop="notes" label="备注" min-width="180" show-overflow-tooltip />
        <el-table-column prop="updated_at" label="更新时间" min-width="180" />
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="scope">
            <el-button type="primary" size="small" @click="editCow(scope.row)">编辑</el-button>
            <el-button type="danger" size="small" @click="deleteCow(scope.row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-container">
        <el-pagination
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
          :current-page="currentPage"
          :page-sizes="[10, 20, 50, 100]"
          :page-size="pageSize"
          layout="total, sizes, prev, pager, next, jumper"
          :total="filteredCows.length"
        />
      </div>
    </el-card>

    <el-dialog v-model="formVisible" :title="formTitle" width="600px" append-to-body>
      <el-form ref="cowForm" :model="formData" :rules="rules" label-width="100px">
        <el-form-item label="奶牛 ID" prop="id">
          <el-input v-model="formData.id" placeholder="请输入奶牛 ID" :disabled="!!currentCowId" />
        </el-form-item>
        <el-form-item label="名称" prop="name">
          <el-input v-model="formData.name" placeholder="请输入名称" />
        </el-form-item>
        <el-form-item label="年龄" prop="age">
          <el-input-number v-model="formData.age" :min="1" :max="20" />
        </el-form-item>
        <el-form-item label="品种" prop="breed">
          <el-select v-model="formData.breed" placeholder="请选择品种" style="width: 100%">
            <el-option label="荷斯坦奶牛" value="荷斯坦奶牛" />
            <el-option label="娟姗牛" value="娟姗牛" />
            <el-option label="西门塔尔牛" value="西门塔尔牛" />
            <el-option label="夏洛莱牛" value="夏洛莱牛" />
            <el-option label="爱尔夏牛" value="爱尔夏牛" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="产奶量" prop="milkProduction">
          <el-input-number v-model="formData.milkProduction" :min="0" :max="80" :step="0.1" />
        </el-form-item>
        <el-form-item label="健康状态" prop="healthStatus">
          <el-select v-model="formData.healthStatus" placeholder="请选择健康状态" style="width: 100%">
            <el-option label="健康" value="健康" />
            <el-option label="需要观察" value="需要观察" />
            <el-option label="异常" value="异常" />
          </el-select>
        </el-form-item>
        <el-form-item label="最近检查" prop="lastCheck">
          <el-date-picker
            v-model="formData.lastCheck"
            type="date"
            placeholder="选择最近检查日期"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="备注" prop="notes">
          <el-input v-model="formData.notes" type="textarea" :rows="3" placeholder="请输入备注信息" />
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="closeForm">取消</el-button>
          <el-button type="primary" @click="saveCow">确定</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script>
import axios from 'axios'

const createEmptyForm = () => ({
  id: '',
  name: '',
  age: 1,
  breed: '荷斯坦奶牛',
  milkProduction: 0,
  healthStatus: '健康',
  lastCheck: new Date().toISOString().split('T')[0],
  notes: '',
})

export default {
  name: 'DatabaseView',
  data() {
    return {
      cows: [],
      searchKeyword: '',
      currentPage: 1,
      pageSize: 10,
      formVisible: false,
      formTitle: '',
      formData: createEmptyForm(),
      currentCowId: null,
      loading: false,
      rules: {
        id: [
          { required: true, message: '请输入奶牛 ID', trigger: 'blur' },
          { pattern: /^COW-\d{4}-\d{3}$/, message: '格式示例: COW-2024-001', trigger: 'blur' },
        ],
        name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
        age: [{ required: true, message: '请输入年龄', trigger: 'change' }],
        breed: [{ required: true, message: '请选择品种', trigger: 'change' }],
        milkProduction: [{ required: true, message: '请输入产奶量', trigger: 'change' }],
        healthStatus: [{ required: true, message: '请选择健康状态', trigger: 'change' }],
        lastCheck: [{ required: true, message: '请选择最近检查日期', trigger: 'change' }],
      },
    }
  },
  computed: {
    filteredCows() {
      if (!this.searchKeyword) {
        return this.cows
      }
      const keyword = this.searchKeyword.toLowerCase()
      return this.cows.filter((cow) => {
        return cow.id.toLowerCase().includes(keyword) || cow.name.toLowerCase().includes(keyword)
      })
    },
    paginatedCows() {
      const start = (this.currentPage - 1) * this.pageSize
      return this.filteredCows.slice(start, start + this.pageSize)
    },
  },
  created() {
    this.loadCows()
  },
  methods: {
    loadCows() {
      this.loading = true
      axios
        .get('/api/cows')
        .then((response) => {
          if (response.data.success) {
            this.cows = response.data.cows || []
          } else {
            this.$message.error('加载奶牛信息失败: ' + response.data.message)
          }
        })
        .catch((error) => {
          console.error('加载奶牛信息失败:', error)
          this.$message.error('加载奶牛信息失败: ' + error.message)
        })
        .finally(() => {
          this.loading = false
        })
    },
    addCow() {
      this.formTitle = '新增奶牛'
      this.formData = createEmptyForm()
      this.currentCowId = null
      this.formVisible = true
    },
    editCow(cow) {
      this.formTitle = '编辑奶牛'
      this.formData = {
        id: cow.id,
        name: cow.name,
        age: cow.age,
        breed: cow.breed,
        milkProduction: cow.milk_production,
        healthStatus: cow.health_status,
        lastCheck: cow.last_check,
        notes: cow.notes || '',
      }
      this.currentCowId = cow.id
      this.formVisible = true
    },
    saveCow() {
      this.$refs.cowForm.validate((valid) => {
        if (!valid) {
          return
        }

        this.loading = true
        const submitData = {
          id: this.formData.id,
          name: this.formData.name,
          age: this.formData.age,
          breed: this.formData.breed,
          milkProduction: this.formData.milkProduction,
          healthStatus: this.formData.healthStatus,
          lastCheck: this.formData.lastCheck,
          notes: this.formData.notes,
        }

        const request = this.currentCowId
          ? axios.put(`/api/cows/${this.currentCowId}`, submitData)
          : axios.post('/api/cows', submitData)

        request
          .then((response) => {
            if (response.data.success) {
              this.$message.success(this.currentCowId ? '更新奶牛信息成功' : '新增奶牛信息成功')
              this.closeForm()
              this.loadCows()
            } else {
              this.$message.error((this.currentCowId ? '更新' : '新增') + '奶牛信息失败: ' + response.data.message)
            }
          })
          .catch((error) => {
            console.error('保存奶牛信息失败:', error)
            this.$message.error('保存奶牛信息失败: ' + error.message)
          })
          .finally(() => {
            this.loading = false
          })
      })
    },
    deleteCow(cowId) {
      this.$confirm('确定要删除该奶牛信息吗？', '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      })
        .then(() => {
          this.loading = true
          return axios.delete(`/api/cows/${cowId}`)
        })
        .then((response) => {
          if (!response) {
            return
          }
          if (response.data.success) {
            this.$message.success('删除奶牛信息成功')
            this.loadCows()
          } else {
            this.$message.error('删除奶牛信息失败: ' + response.data.message)
          }
        })
        .catch((error) => {
          if (error === 'cancel') {
            return
          }
          console.error('删除奶牛信息失败:', error)
          this.$message.error('删除奶牛信息失败: ' + (error.message || '请求异常'))
        })
        .finally(() => {
          this.loading = false
        })
    },
    closeForm() {
      this.formVisible = false
      this.resetForm()
    },
    resetForm() {
      if (this.$refs.cowForm) {
        this.$refs.cowForm.resetFields()
      }
      this.formData = createEmptyForm()
      this.currentCowId = null
    },
    getHealthTagType(status) {
      switch (status) {
        case '健康':
          return 'success'
        case '需要观察':
          return 'warning'
        case '异常':
          return 'danger'
        default:
          return 'info'
      }
    },
    handleSearch() {
      this.currentPage = 1
    },
    handleSizeChange(size) {
      this.pageSize = size
      this.currentPage = 1
    },
    handleCurrentChange(page) {
      this.currentPage = page
    },
  },
}
</script>

<style scoped>
.database-container {
  width: 100%;
  height: 100%;
  margin: 0;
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

.operation-buttons {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  margin-bottom: 20px;
}

.button-group {
  display: flex;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.button-group :deep(.el-button.tool-btn) {
  min-height: 42px;
  padding: 0 18px;
  border-radius: 14px;
  border: 1px solid transparent;
  box-shadow: 0 10px 20px rgba(18, 53, 39, 0.1);
  font-size: 0.95rem;
  font-weight: 700;
}

.button-group :deep(.el-button.tool-btn:hover) {
  transform: translateY(-1px);
}

.button-group :deep(.el-button.action-primary) {
  color: #ffffff;
  background: linear-gradient(135deg, #0f5fb4, #1d7dff);
}

.button-group :deep(.el-button.action-neutral) {
  color: #21473a;
  border-color: rgba(25, 92, 62, 0.18);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96), rgba(236, 245, 240, 0.98));
}

.search-input {
  width: 280px;
  max-width: 100%;
}

.database-card {
  border-radius: 22px;
  border: 1px solid rgba(16, 53, 39, 0.08);
  box-shadow: 0 18px 38px rgba(27, 43, 36, 0.08);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  font-weight: 700;
  color: #173428;
}

.card-meta {
  font-size: 0.9rem;
  color: #5b7568;
}

.pagination-container {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

@media (max-width: 992px) {
  .operation-buttons {
    flex-direction: column;
    align-items: stretch;
  }

  .button-group :deep(.el-button.tool-btn) {
  min-height: 42px;
  padding: 0 18px;
  border-radius: 14px;
  border: 1px solid transparent;
  box-shadow: 0 10px 20px rgba(18, 53, 39, 0.1);
  font-size: 0.95rem;
  font-weight: 700;
}

.button-group :deep(.el-button.tool-btn:hover) {
  transform: translateY(-1px);
}

.button-group :deep(.el-button.action-primary) {
  color: #ffffff;
  background: linear-gradient(135deg, #0f5fb4, #1d7dff);
}

.button-group :deep(.el-button.action-neutral) {
  color: #21473a;
  border-color: rgba(25, 92, 62, 0.18);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96), rgba(236, 245, 240, 0.98));
}

.search-input {
    width: 100%;
  }
}
</style>





