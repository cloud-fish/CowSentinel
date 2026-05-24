<template>
  <div class="image-detection-container">
    <!-- 功能控制区 -->
    <div class="control-panel">
      <el-button type="primary" @click="uploadImage" class="control-btn">
        <i class="el-icon-upload2"></i> 上传图像
      </el-button>
      <input type="file" ref="fileInput" accept="image/*" style="display: none" @change="handleFileUpload">
      
      <el-button type="success" @click="startDetection" :loading="isDetecting" :disabled="isUploading || !imageUrl" class="control-btn">
        <i class="el-icon-search"></i> 开始检测
      </el-button>
      
      <el-button type="default" @click="resetDetection" class="control-btn">
        <i class="el-icon-refresh"></i> 重置
      </el-button>
    </div>
    
    <!-- 图像显示与检测结果 -->
    <div class="image-display-area">
      <div class="image-container" v-if="imageUrl">
        <!-- 上传的图像 -->
        <img :src="imageUrl" alt="待检测图像" class="uploaded-image">
        
        <!-- 检测结果覆盖层 -->
        <div v-if="detectionResults.length > 0" class="detection-overlay">
          <!-- 绘制检测框 -->
          <div 
            v-for="(result, index) in detectionResults" 
            :key="index" 
            class="detection-box"
            :style="{
              left: result.x + '%',
              top: result.y + '%',
              width: result.width + '%',
              height: result.height + '%'
            }"
          >
            <div class="detection-label">
              奶牛 #{{ index + 1 }} ({{ result.confidence }}%)
            </div>
          </div>
        </div>
      </div>
      
      <!-- 无图像时的提示 -->
      <div v-else class="no-image-hint">
        <i class="el-icon-picture-outline"></i>
        <p>请上传一张包含奶牛的图像进行检测</p>
      </div>
    </div>
    
    <!-- 检测结果列表 -->
    <div class="detection-results" v-if="detectionResults.length > 0">
      <h3>检测结果详情</h3>
      <el-table :data="detectionResults" stripe border>
        <el-table-column prop="id" label="编号" width="80" align="center"/>
        <el-table-column prop="confidence" label="置信度" width="100" align="center"/>
        <el-table-column prop="position" label="位置" align="center"/>
        <el-table-column prop="status" label="状态" width="100" align="center">
          <template #default="scope">
            <el-tag :type="scope.row.status === '正常' ? 'success' : 'warning'">
              {{ scope.row.status }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script>
export default {
  name: 'ImageView',
  data() {
    return {
      imageUrl: '', // 上传的图像URL
      isDetecting: false, // 是否正在检测中
      isUploading: false, // 是否正在上传中
      detectionResults: [] // 检测结果数组
    }
  },
  methods: {
    /**
     * 触发文件上传输入框
     */
    uploadImage() {
      this.$refs.fileInput.click()
    },
    
    /**
     * 处理文件上传
     */
    handleFileUpload(e) {
      const file = e.target.files[0]
      if (file) {
        // 设置上传中状态
        this.isUploading = true
        
        // 显示上传提示
        const uploadMessage = this.$message({
          message: '正在上传图像...',
          type: 'info',
          duration: 0
        })
        
        // 将文件转换为DataURL显示
        const reader = new FileReader()
        reader.onload = (event) => {
          this.imageUrl = event.target.result
          // 清除之前的检测结果
          this.detectionResults = []
          // 上传图像到服务器保存
          this.uploadImageToServer(file, uploadMessage)
        }
        reader.readAsDataURL(file)
      }
    },
    
    /**
     * 上传图像到服务器保存
     */
    uploadImageToServer(file, uploadMessage) {
      const formData = new FormData()
      formData.append('image', file)
      
      this.$axios.post('/api/detection/images/upload', formData, {
        headers: {
          'Content-Type': 'multipart/form-data'
        }
      })
      .then(response => {
        uploadMessage.close()
        this.isUploading = false
        this.$message.success('图像上传成功')
      })
      .catch(error => {
        uploadMessage.close()
        this.isUploading = false
        console.error('图像上传失败:', error)
        const errorMessage = error.response?.data?.error || '图像上传失败，请重试'
        this.$message.error(errorMessage)
      })
    },
    
    /**
     * 开始检测过程
     */
    startDetection() {
      if (!this.imageUrl) {
        this.$message.warning('请先上传图像')
        return
      }
      
      if (this.isUploading) {
        this.$message.warning('图像正在上传中，请稍候...')
        return
      }
      
      this.isDetecting = true
      this.$message.info('开始检测，请稍候...')
      
      // 记录开始时间
      const startTime = Date.now()
      
      // 调用后端API进行检测
      this.$axios.post('/api/detection/images/detect')
      .then(response => {
        this.isDetecting = false
        
        // 计算处理时间
        const processingTime = Date.now() - startTime
        
        // 处理检测结果
        console.log('后端返回的原始数据:', response.data);
        if (response.data && response.data.results) {
          console.log('后端返回的检测结果:', response.data.results);


          // 将后端返回的检测结果转换为前端需要的格式
          this.detectionResults = response.data.results.map((result, index) => {
            // 获取图像元素
            const imgElement = document.querySelector('.uploaded-image');
            if (!imgElement) {
              // 如果图像元素不存在，返回默认值
              return {
                id: index + 1,
                x: 0,
                y: 0,
                width: 0,
                height: 0,
                confidence: result.confidence,
                position: `(0%, 0%)`,
                status: Math.random() > 0.1 ? '正常' : '异常'
              };
            }
            
            // 获取图像的原始尺寸
            const naturalWidth = imgElement.naturalWidth || imgElement.width;
            const naturalHeight = imgElement.naturalHeight || imgElement.height;
            
            // 获取检测框的原始坐标
            const [x1, y1, x2, y2] = result.bbox;
            
            // 直接计算检测框在原始图像上的百分比位置
            // 这样无论图像如何缩放，检测框都会保持在正确的相对位置
            const x = (x1 / naturalWidth) * 100;
            const y = (y1 / naturalHeight) * 100;
            const width = ((x2 - x1) / naturalWidth) * 100;
            const height = ((y2 - y1) / naturalHeight) * 100;
            
            const processedResult = {
              id: index + 1,
              x: x,
              y: y,
              width: width,
              height: height,
              confidence: result.confidence,
              position: `(${Math.round(x)}, ${Math.round(y)})`,
              status: Math.random() > 0.1 ? '正常' : '异常'  // 暂时随机生成状态
            };
            console.log(`处理后的检测结果 ${index + 1}:`, processedResult);
            return processedResult
          });
          console.log('所有处理后的检测结果:', this.detectionResults);
          
          // 发送检测完成事件，并传递实际检测结果数据给父组件
          this.$emit('detectionComplete', {
            results: this.detectionResults,
            processingTime: response.data.processingTime || processingTime
          })
          
          this.$message.success('检测完成')
        } else {
          this.$message.error('检测结果格式错误')
        }
      })
      .catch(error => {
        this.isDetecting = false
        console.error('检测失败:', error)
        this.$message.error('检测失败，请重试')
      })
    },
    
    
    /**
     * 重置检测状态
     */
    resetDetection() {
      this.imageUrl = ''
      this.detectionResults = []
      this.$refs.fileInput.value = ''
    }
  }
}
</script>

<style scoped>
.image-detection-container {
  height: 100%;
}

.control-panel {
  margin-bottom: 20px;
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.control-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 24px;
  padding: 12px 20px;
  font-weight: 500;
}

.control-btn i {
  font-size: 28px;
}

.image-display-area {
  background-color: #f5f5f5;
  border-radius: 8px;
  padding: 20px;
  min-height: 400px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.image-container {
  position: relative;
  max-width: 100%;
  max-height: 500px;
}

.uploaded-image {
  max-width: 100%;
  max-height: 500px;
  border-radius: 4px;
}

.detection-overlay {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}

.detection-box {
  position: absolute;
  border: 2px solid #4CAF50;
  background-color: rgba(76, 175, 80, 0.1);
  pointer-events: all;
  cursor: pointer;
  transition: all 0.3s ease;
}

.detection-box:hover {
  background-color: rgba(76, 175, 80, 0.2);
}

.detection-label {
  position: absolute;
  top: -25px;
  left: 0;
  background-color: #4CAF50;
  color: white;
  padding: 2px 8px;
  font-size: 0.8em;
  border-radius: 4px;
  white-space: nowrap;
}

.no-image-hint {
  text-align: center;
  color: #999;
}

.no-image-hint i {
  font-size: 5em;
  margin-bottom: 10px;
}

.detection-results {
  margin-top: 30px;
}

.detection-results h3 {
  margin-bottom: 15px;
  color: #333;
}

@media (max-width: 768px) {
  .control-panel {
    flex-direction: column;
  }
  
  .control-btn {
    width: 100%;
    justify-content: center;
  }
}
</style>