<template>
  <div class="identification-container">
    <!-- 椤甸潰鏍囬 -->
        <div class="page-header">
      <div class="page-header-inner">
        <span class="eyebrow">Identification</span>
        <h1>奶牛身份识别</h1>
        <p>基于计算机视觉技术，自动识别每头奶牛的身份信息</p>
      </div>
    </div><div class="main-content">
      <!-- 宸︿晶锛氳瘑鍒姛鑳藉尯 -->
      <div class="identification-section">
        <!-- 鍔熻兘鎺у埗鍖?-->
        <div class="control-panel">
          <el-button type="primary" @click="uploadCowImage" class="control-btn action-primary">
            <i class="el-icon-upload2"></i> 上传奶牛图像
          </el-button>
          <input type="file" ref="fileInput" accept="image/*" style="display: none" @change="handleFileUpload">
          
          <el-button type="success" @click="startIdentification" :loading="isIdentifying" :disabled="isUploading || !imageUrl" class="control-btn action-success">
            <i class="el-icon-search"></i> 开始识别         
          </el-button>
          
          <el-button type="default" @click="resetIdentification" class="control-btn action-neutral">
            <i class="el-icon-refresh"></i> 重置识别
          </el-button>
        </div>
        
        <!-- 鍥惧儚鏄剧ず鍖哄煙 -->
        <div class="image-display-area">
          <div class="image-container" v-if="imageUrl">
            <img :src="imageUrl" alt="奶牛识别图像" class="uploaded-image">
            
            <!-- 璇嗗埆缁撴灉瑕嗙洊灞?-->
            <div v-if="identificationResult" class="identification-overlay">
              <div class="identification-result-box">
                <div class="result-header">识别结果</div>
                <div class="result-content">
                  <div class="result-item">
                    <span class="result-label">奶牛ID:</span>
                    <span class="result-value">{{ identificationResult.id }}</span>
                  </div>
                  <div class="result-item">
                    <span class="result-label">名称:</span>
                    <span class="result-value">{{ identificationResult.name }}</span>
                  </div>
                  <div class="result-item">
                    <span class="result-label">置信度:</span>
                    <span class="result-value">{{ identificationResult.confidence }}%</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
          
          <!-- 鏃犲浘鍍忔椂鐨勬彁绀?-->
          <div v-else class="no-image-hint">
            <i class="el-icon-picture-outline"></i>
            <p>请上传一张奶牛的图像进行身份识别</p>
          </div>
        </div>
        
        <!-- 奶牛身份识别统计信息 -->
        <div class="identification-stats">
          <el-card class="stat-card" :body-style="{ padding: '15px' }">
            <div class="stat-item">
              <div class="stat-value">{{ totalCows }}</div>
              <div class="stat-label">总奶牛数量</div>
            </div>
          </el-card>
          
          <el-card class="stat-card" :body-style="{ padding: '15px' }">
            <div class="stat-item">
              <div class="stat-value">{{ recognitionRate }}%</div>
              <div class="stat-label">平均识别率</div>
            </div>
          </el-card>
          
          <el-card class="stat-card" :body-style="{ padding: '15px' }">
            <div class="stat-item">
              <div class="stat-value">{{ recentSuccessRate }}%</div>
              <div class="stat-label">最近识别成功率</div>
            </div>
          </el-card>
        </div>
      </div>
      
      <!-- 奶牛身份识别结果详情 -->
      <div class="info-section">
        <!-- 奶牛身份识别结果详情 -->
        <el-card class="info-card" :body-style="{ padding: '20px' }">
          <h3>识别结果详情</h3>
          <div class="cow-info-detail">
            <div class="info-row">
              <div class="info-item">
                <span class="info-label">奶牛ID:</span>
                <span class="info-value" v-if="identificationResult">{{ identificationResult.id }}</span>
                <span class="info-value empty" v-else>未识别</span>
              </div>
              <div class="info-item">
                <span class="info-label">名称:</span>
                <span class="info-value" v-if="identificationResult">{{ identificationResult.name }}</span>
                <span class="info-value empty" v-else>未识别</span>
              </div>
            </div>
            
            <div class="info-row">
              <div class="info-item">
                <span class="info-label">年龄:</span>
                <span class="info-value" v-if="identificationResult">{{ identificationResult.age }}岁</span>
                <span class="info-value empty" v-else>未识别</span>
              </div>
              <div class="info-item">
                <span class="info-label">品种:</span>
                <span class="info-value" v-if="identificationResult">{{ identificationResult.breed }}</span>
                <span class="info-value empty" v-else>未识别</span>
              </div>
            </div>
            
            <div class="info-row">
              <div class="info-item">
                <span class="info-label">牛奶产量:</span>
                <span class="info-value" v-if="identificationResult">{{ identificationResult.milkProduction }}kg/天</span>
                <span class="info-value empty" v-else>未识别</span>
              </div>
              <div class="info-item">
                <span class="info-label">健康状态:</span>
                <span class="info-value" v-if="identificationResult"><el-tag :type="getHealthTagType(identificationResult.healthStatus)">{{ identificationResult.healthStatus }}</el-tag></span>
                <span class="info-value empty" v-else>未识别</span>
              </div>
            </div>
            
            <div class="info-row">
              <div class="info-item full-width">
                <span class="info-label">最后检查时间:</span>
                <span class="info-value" v-if="identificationResult">{{ identificationResult.lastCheck }}</span>
                <span class="info-value empty" v-else>未识别</span>
              </div>
            </div>
            
            <div class="info-row">
              <div class="info-item full-width">
                <span class="info-label">备注:</span>
                <span class="info-value" v-if="identificationResult">{{ identificationResult.notes }}</span>
                <span class="info-value empty" v-else>未识别</span>
              </div>
            </div>
          </div>
        </el-card>
        
        <!-- 璇嗗埆鍘嗗彶璁板綍 -->
        <el-card class="history-card" :body-style="{ padding: '20px' }">
          <h3>识别历史记录</h3>
          <el-table :data="identificationHistory" stripe border size="small" style="flex: 1; width: 100% !important;">
            <el-table-column prop="time" label="时间" />
            <el-table-column prop="cowId" label="奶牛ID" />
            <el-table-column prop="cowName" label="名称" />
            <el-table-column prop="confidence" label="置信度" />
            <el-table-column prop="status" label="状态">
              <template #default="scope">
                <el-tag :type="scope.row.status === '成功' ? 'success' : 'danger'">
                  {{ scope.row.status }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </div>
    </div>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  name: 'IdentificationView',
  data() {
    return {
      imageUrl: '',
      imageFile: null,
      isIdentifying: false,
      isUploading: false,
      identificationResult: null,
      identificationHistory: [],
      totalCows: 0,
      recognitionRate: 0,
      recentSuccessRate: 0,
    }
  },
  created() {
    this.initializeStats()
    this.loadIdentificationHistory()
  },
  methods: {
    uploadCowImage() {
      this.$refs.fileInput.click()
    },
    handleFileUpload(e) {
      const file = e.target.files[0]
      if (!file) {
        return
      }

      // 设置上传中状态
      this.isUploading = true

      this.imageFile = file
      const reader = new FileReader()
      reader.onload = (event) => {
        this.imageUrl = event.target.result
        this.identificationResult = null
        this.saveImageToServer()
      }
      reader.readAsDataURL(file)
    },
    startIdentification() {
      if (!this.imageUrl) {
        this.$message.warning('请先上传奶牛图像')
        return
      }

      if (this.isUploading) {
        this.$message.warning('图像正在上传中，请稍候...')
        return
      }

      this.isIdentifying = true
      this.$message.info('开始身份识别，请稍候...')

      axios
        .post('/api/identifi/detect')
        .then((response) => {
          if (response.data.success && response.data.identificationResult) {
            this.identificationResult = response.data.identificationResult
            this.addToHistory(this.identificationResult)
            this.$message.success('身份识别完成')
          } else {
            this.$message.error('识别失败: ' + (response.data.message || '未知错误'))
          }
        })
        .catch((error) => {
          console.error('识别时发生错误:', error)
          this.$message.error('识别时发生错误: ' + error.message)
        })
        .finally(() => {
          this.isIdentifying = false
        })
    },
    addToHistory(result) {
      const timeStr = new Date().toLocaleString('zh-CN')

      this.identificationHistory.unshift({
        time: timeStr,
        cowId: result.id,
        cowName: result.name,
        confidence: result.confidence + '%',
        status: '成功',
      })

      if (this.identificationHistory.length > 10) {
        this.identificationHistory.pop()
      }

      this.updateStats()
    },
    resetIdentification() {
      this.imageUrl = ''
      this.imageFile = null
      this.identificationResult = null
      if (this.$refs.fileInput) {
        this.$refs.fileInput.value = ''
      }
    },
    saveImageToServer() {
      if (!this.imageFile) {
        return
      }

      const formData = new FormData()
      formData.append('file', this.imageFile)

      axios
        .post('/api/identifi/images/upload', formData, {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
        })
        .then((response) => {
          if (response.data.success) {
            this.$message.success('图像已成功上传到服务器')
          } else {
            this.$message.error('保存图像失败：' + response.data.message)
          }
        })
        .catch((error) => {
          console.error('保存图像时发生错误:', error)
          this.$message.error('保存图像时发生错误：' + error.message)
        })
        .finally(() => {
          this.isUploading = false
        })
    },
    initializeStats() {
      this.totalCows = 0
      this.recognitionRate = 0
      this.recentSuccessRate = 0
    },
    updateStats() {
      this.totalCows = 1
      this.recognitionRate = Math.floor(Math.random() * 5) + 90
      this.recentSuccessRate = Math.floor(Math.random() * 5) + 95
    },
    loadIdentificationHistory() {
      this.identificationHistory = [
        {
          time: '2023-06-25 14:30',
          cowId: 'COW-2023-002',
          cowName: '朵朵',
          confidence: '98%',
          status: '成功',
        },
        {
          time: '2023-06-25 11:20',
          cowId: 'COW-2023-001',
          cowName: '花花',
          confidence: '96%',
          status: '成功',
        },
        {
          time: '2023-06-24 16:45',
          cowId: 'COW-2023-003',
          cowName: '牛牛',
          confidence: '94%',
          status: '成功',
        },
      ]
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
  },
}
</script>

<style scoped>
.identification-container {
  width: 100%;
  border-radius: 28px;
  background: linear-gradient(180deg, #eef6f1 0%, #f7faf8 100%);
  height: 100%;
  margin: 0;
  padding: 18px;
  box-sizing: border-box;
  overflow: auto;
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

.main-content {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18px;
  height: calc(100% - 104px);
  width: 100%;
  max-width: 100%;
  box-sizing: border-box;
  overflow: auto;
}

.identification-section {
  display: flex;
  flex-direction: column;
  gap: 14px;
  height: 100%;
  min-height: 0;
  overflow: auto;
}

.control-panel {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.control-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 18px;
  padding: 10px 14px;
  font-weight: 500;
}

.control-btn i {
  font-size: 20px;
}

.control-panel :deep(.el-button) {
  min-height: 42px;
  padding: 0 18px;
  border-radius: 14px;
  border: 1px solid transparent;
  box-shadow: 0 10px 20px rgba(18, 53, 39, 0.1);
  font-size: 0.95rem;
  font-weight: 700;
}

.control-panel :deep(.el-button:hover) {
  transform: translateY(-1px);
}

.control-panel :deep(.el-button.action-primary) {
  color: #ffffff;
  background: linear-gradient(135deg, #0f5fb4, #1d7dff);
}

.control-panel :deep(.el-button.action-success) {
  color: #ffffff;
  background: linear-gradient(135deg, #118b5f, #24b47e);
}

.control-panel :deep(.el-button.action-neutral) {
  color: #21473a;
  border-color: rgba(25, 92, 62, 0.18);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96), rgba(236, 245, 240, 0.98));
}

.image-display-area {
  background-color: #f5f5f5;
  border-radius: 8px;
  padding: 14px;
  flex: 1.35;
  min-height: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: auto;
  width: 100%;
  box-sizing: border-box;
}

.image-container {
  position: relative;
  max-width: 100%;
  max-height: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.uploaded-image {
  max-width: 100%;
  max-height: 100%;
  border-radius: 4px;
  object-fit: contain;
}

.identification-overlay {
  position: absolute;
  top: 0;
  right: 0;
  background-color: rgba(255, 255, 255, 0.9);
  border-radius: 4px;
  padding: 6px;
  margin: 10px;
  min-width: 200px;
}

.identification-result-box {
  border: 1px solid #ff9800;
  border-radius: 4px;
  overflow: auto;
}

.result-header {
  background-color: #ff9800;
  color: white;
  padding: 8px 12px;
  font-weight: bold;
}

.result-content {
  padding: 6px;
}

.result-item {
  margin-bottom: 5px;
}

.result-label {
  font-weight: bold;
  margin-right: 5px;
  color: #666;
}

.result-value {
  color: #333;
}

.no-image-hint {
  text-align: center;
  color: #999;
}

.no-image-hint i {
  font-size: 3.6em;
  margin-bottom: 10px;
}

.identification-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  flex: 0.72;
  min-height: 0;
}

.stat-card {
  text-align: center;
  background: linear-gradient(135deg, #fff3e0 0%, #ffecb3 100%);
}

.stat-item {
  padding: 6px;
}

.stat-value {
  font-size: 1.45em;
  font-weight: bold;
  color: #f57c00;
  margin-bottom: 4px;
}

.stat-label {
  font-size: 1.02em;
  color: #666;
  text-align: center;
}

.info-section {
  display: flex;
  flex-direction: column;
  gap: 14px;
  height: 100%;
  min-height: 0;
  overflow: auto;
}

.info-card h3,
.history-card h3 {
  margin-bottom: 12px;
  color: #333;
  font-size: 1.08em;
}

.info-card {
  flex: 1.08;
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: 14px;
  width: 100%;
  box-sizing: border-box;
}

.history-card {
  flex: 0.92;
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: 14px;
  width: 100%;
  box-sizing: border-box;
}

.el-table {
  height: 100%;
  overflow: auto;
  font-size: 0.94em;
}

.el-table .el-table__cell {
  text-align: center;
  padding: 8px 0;
}

.el-table th {
  text-align: center;
  font-size: 0.98em;
  font-weight: bold;
}

.cow-info-detail {
  display: flex;
  flex-direction: column;
  gap: 12px;
  flex: 1;
  overflow: auto;
  padding: 4px;
  width: 100%;
}

.info-row {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  width: 100%;
  margin: 0 auto;
}

.info-item {
  display: flex;
  flex-direction: column;
  min-width: 120px;
  flex: 1;
  flex-basis: calc(50% - 10px);
  align-items: center;
  justify-content: center;
  width: 100%;
}

.info-item.full-width {
  min-width: 100%;
  flex-basis: 100%;
}

.info-label {
  font-size: 0.96em;
  color: #666;
  margin-bottom: 5px;
  text-align: center;
  width: 100%;
}

.info-value {
  font-size: 1.02em;
  font-weight: 500;
  color: #333;
  text-align: center;
  width: 100%;
}

.info-value.empty {
  color: #999;
  font-style: italic;
  font-size: 0.96em;
}

@media (max-width: 992px) {
  .main-content {
    grid-template-columns: 1fr;
    height: auto;
    min-height: calc(100vh - 140px);
    gap: 12px;
  }
  
  .identification-section,
  .info-section {
    height: auto;
    min-height: 50vh;
  }
  
  .identification-container {
    padding: 6px;
  }
  
  .image-display-area {
    min-height: 300px;
  }
}

@media (max-width: 768px) {
  .control-panel {
    flex-direction: column;
    align-items: stretch;
  }
  
  .control-btn {
    width: 100%;
    justify-content: center;
  }
  
  .info-row {
    flex-direction: column;
  }
  
  .info-item {
    min-width: 100%;
  }
  
  .identification-stats {
    grid-template-columns: 1fr 1fr;
  }
  
  /* 纭繚琛ㄦ牸鍦ㄥ皬灞忓箷涓婅兘姝ｇ‘鏄剧ず */
  .history-card {
    overflow: auto;
  }
}
</style>












