<template>
  <div class="point-cloud-container">
    <!-- 功能控制区 -->
    <div class="control-panel">
      <div style="position: relative; display: inline-block;">
        <el-button type="primary" :loading="isLoading" class="control-btn">
          <i class="el-icon-download"></i> 加载点云数据
        </el-button>
        <input 
          type="file" 
          accept=".pcd" 
          @change="handleFileUpload" 
          style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; opacity: 0; cursor: pointer;"
        >
      </div>
      
      <el-button type="success" @click="startPointCloudDetection" :loading="isDetecting" class="control-btn">
        <i class="el-icon-search"></i> 开始检测
      </el-button>
      
      <el-button type="default" @click="resetDetection" class="control-btn">
        <i class="el-icon-refresh"></i> 重置
      </el-button>
      
      <div class="custom-dropdown" style="position: relative; display: inline-block;">
        <el-button type="default" class="control-btn" @click="toggleDropdown">
          <i class="el-icon-setting"></i> 视图设置
          <i class="el-icon-arrow-down el-icon--right"></i>
        </el-button>
        <div v-if="isDropdownOpen" class="dropdown-menu" style="position: absolute; top: 100%; right: 0; background: white; border: 1px solid #ddd; border-radius: 4px; box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1); z-index: 2000; min-width: 120px; margin-top: 4px;">
          <div class="dropdown-item" @click="rotateView" style="padding: 10px 16px; cursor: pointer; white-space: nowrap; transition: background-color 0.3s;" @mouseenter="hoverItem = true" @mouseleave="hoverItem = false">
            旋转视图
          </div>
          <div class="dropdown-item" @click="zoomIn" style="padding: 10px 16px; cursor: pointer; white-space: nowrap; transition: background-color 0.3s;" @mouseenter="hoverItem = true" @mouseleave="hoverItem = false">
            放大视图
          </div>
          <div class="dropdown-item" @click="zoomOut" style="padding: 10px 16px; cursor: pointer; white-space: nowrap; transition: background-color 0.3s;" @mouseenter="hoverItem = true" @mouseleave="hoverItem = false">
            缩小视图
          </div>
          <div class="dropdown-item" @click="resetView" style="padding: 10px 16px; cursor: pointer; white-space: nowrap; transition: background-color 0.3s;" @mouseenter="hoverItem = true" @mouseleave="hoverItem = false">
            重置视图
          </div>
        </div>
      </div>
    </div>
    
    <!-- 点云显示区域 -->
    <div class="point-cloud-display-area">
      <!-- 点云可视化容器 -->
      <div v-if="hasPointCloudData" class="point-cloud-canvas-container">
        <!-- 模拟点云可视化 -->
        <div 
          class="point-cloud-simulation" 
          :style="{
            transform: `rotate(${viewRotation}deg) scale(${viewZoom})`,
            transformOrigin: 'center center',
            cursor: isDragging ? 'grabbing' : 'grab',
            userSelect: 'none'
          }"
          @mousedown="handleMouseDown"
          @mousemove="handleMouseMove"
          @mouseup="handleMouseUp"
          @mouseleave="handleMouseUp"
        >
          <!-- 点云点 -->
          <div 
            v-for="(point, index) in pointCloudPoints" 
            :key="index" 
            class="point-cloud-point"
            :style="{
              left: point.x + '%',
              top: point.y + '%',
              backgroundColor: getPointColor(point),
              opacity: point.opacity,
              zIndex: point.zIndex
            }"
            :title="`点 ${index}: (${point.x.toFixed(1)}, ${point.y.toFixed(1)})`"
          ></div>
          
          <!-- 检测结果 - 奶牛轮廓 -->
          <div 
            v-for="(result, index) in detectionResults" 
            :key="index" 
            class="point-cloud-detection-result"
            :style="{
              left: result.x + '%',
              top: result.y + '%',
              width: result.width + '%',
              height: result.height + '%',
              borderColor: result.status === '正常' ? '#4CAF50' : '#FF9800'
            }"
          >
            <div class="detection-label">
              奶牛 #{{ index + 1 }} ({{ result.confidence }}%)
            </div>
          </div>
        </div>
      </div>
      
      <!-- 无数据时的提示 -->
      <div v-else class="no-data-hint">
        <i class="el-icon-connection"></i>
        <p>请加载点云数据进行检测</p>
      </div>
    </div>
    
    <!-- 点云统计信息 -->
    <div class="point-cloud-stats" v-if="hasPointCloudData">
      <el-card class="stat-card" :body-style="{ padding: '15px' }">
        <div class="stat-item">
          <div class="stat-value">{{ pointCloudPoints.length }}</div>
          <div class="stat-label">点云数量</div>
        </div>
      </el-card>
      
      <el-card class="stat-card" :body-style="{ padding: '15px' }">
        <div class="stat-item">
          <div class="stat-value">{{ detectedCows }}</div>
          <div class="stat-label">检测到的奶牛</div>
        </div>
      </el-card>
      
      <el-card class="stat-card" :body-style="{ padding: '15px' }">
        <div class="stat-item">
          <div class="stat-value">{{ currentViewMode }}</div>
          <div class="stat-label">当前视图模式</div>
        </div>
      </el-card>
    </div>
    
    <!-- 检测结果详情 -->
    <div class="detection-results" v-if="detectionResults.length > 0">
      <h3>点云检测结果详情</h3>
      <el-table :data="detectionResults" stripe border>
        <el-table-column prop="id" label="编号" width="80" align="center"/>
        <el-table-column prop="confidence" label="置信度" width="100" align="center"/>
        <el-table-column prop="position" label="位置" align="center"/>
        <el-table-column prop="size" label="大小" width="100" align="center"/>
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
  name: 'PointCloudView',
  data() {
    return {
      isLoading: false, // 是否正在加载数据
      isDetecting: false, // 是否正在检测
      hasPointCloudData: false, // 是否有点云数据
      pointCloudPoints: [], // 点云数据点
      detectionResults: [], // 检测结果
      detectedCows: 0, // 检测到的奶牛数量
      currentViewMode: '俯视图', // 当前视图模式
      viewRotation: 0, // 视图旋转角度
      viewZoom: 1, // 视图缩放比例
      isDropdownOpen: false, // 下拉菜单是否打开
      hoverItem: false, // 是否悬停在菜单项上
      // 鼠标拖拽相关状态
      isDragging: false, // 是否正在拖拽
      startX: 0, // 拖拽开始时的X坐标
      startRotation: 0 // 拖拽开始时的视图旋转角度
    }
  },
  
  mounted() {
    // 添加点击外部关闭下拉菜单的事件监听
    document.addEventListener('click', this.handleClickOutside)
  },
  
  beforeDestroy() {
    // 移除事件监听
    document.removeEventListener('click', this.handleClickOutside)
  },
  methods: {
    /**
     * 处理文件上传
     */
    handleFileUpload(event) {
      const file = event.target.files[0]
      if (!file) return
      
      // 检查文件类型
      if (!file.name.endsWith('.pcd')) {
        this.$message.error('请选择.pcd格式的点云文件')
        return
      }
      
      this.loadPointCloudData(file)
      
      // 重置input，允许重复选择同一个文件
      event.target.value = ''
    },
    
    /**
     * 加载点云数据
     * @param {File} file - .pcd格式的点云文件
     */
    loadPointCloudData(file) {
      this.isLoading = true
      this.$message.info('正在加载点云数据，请稍候...')
      
      const reader = new FileReader()
      
      reader.onload = (e) => {
        try {
          const fileContent = e.target.result
          const points = this.parsePCDFile(fileContent)
          this.pointCloudPoints = points
          this.hasPointCloudData = true
          this.isLoading = false
          this.$message.success(`点云数据加载完成，共${points.length}个点`)  
        } catch (error) {
          this.isLoading = false
          this.$message.error(`文件解析失败：${error.message}`)
          console.error('PCD文件解析错误：', error)
        }
      }
      
      reader.onerror = () => {
        this.isLoading = false
        this.$message.error('文件读取失败')
      }
      
      reader.readAsText(file)
    },
    
    /**
     * 解析PCD文件内容
     * @param {string} fileContent - PCD文件的文本内容
     * @returns {Array} 解析后的点云数据数组
     */
    parsePCDFile(fileContent) {
      // 分割文件内容为行
      const lines = fileContent.trim().split('\n')
      
      // 查找数据开始的位置
      let dataStartIndex = -1
      let pointFormat = 'ascii' // 默认ASCII格式
      let pointCount = 0
      let fields = []
      
      // 解析文件头
      for (let i = 0; i < lines.length; i++) {
        const line = lines[i].trim()
        
        if (line.startsWith('#')) continue // 跳过注释
        
        if (line === 'DATA ascii') {
          dataStartIndex = i + 1
          pointFormat = 'ascii'
          break
        }
        
        // 解析点格式信息
        if (line.startsWith('FIELDS')) {
          fields = line.substring(7).trim().split(' ')
        }
        
        // 解析点数量
        if (line.startsWith('POINTS')) {
          pointCount = parseInt(line.substring(6).trim(), 10)
        }
      }
      
      if (dataStartIndex === -1) {
        throw new Error('无效的PCD文件格式，未找到数据部分')
      }
      
      const points = []
      
      // 解析点数据
      for (let i = dataStartIndex; i < lines.length; i++) {
        const line = lines[i].trim()
        if (!line) continue
        
        const values = line.split(/\s+/)
        
        // 提取必要的坐标信息，假设至少包含x、y、z字段
        let x = 0, y = 0, z = 0
        
        fields.forEach((field, index) => {
          if (index < values.length) {
            const value = parseFloat(values[index])
            
            if (field === 'x' || field === 'X') x = value
            if (field === 'y' || field === 'Y') y = value
            if (field === 'z' || field === 'Z') z = value
          }
        })
        
        // 如果没有明确的fields定义，使用默认顺序（x, y, z）
        if (fields.length === 0) {
          if (values.length >= 3) {
            x = parseFloat(values[0])
            y = parseFloat(values[1])
            z = parseFloat(values[2])
          }
        }
        
        // 转换三维坐标到二维显示坐标（这里进行简化处理）
        // 在实际应用中，可能需要更复杂的投影算法
        const displayX = ((x + 10) / 20) * 100 // 假设坐标范围在[-10, 10]之间
        const displayY = ((y + 10) / 20) * 100
        
        points.push({
          x: Math.max(0, Math.min(100, displayX)), // 确保在0-100%范围内
          y: Math.max(0, Math.min(100, displayY)),
          opacity: 0.7, // 默认不透明
          zIndex: Math.floor((z + 10) / 20 * 10) + 1, // 基于z坐标设置z-index
          isCow: Math.random() > 0.7 // 模拟奶牛点，实际应用中应根据检测结果设置
        })
      }
      
      if (points.length === 0) {
        throw new Error('PCD文件中未找到有效点数据')
      }
      
      return points
    },
    
    /**
     * 生成模拟点云数据
     */
    generateMockPointCloudData() {
      const points = []
      // 生成500-1000个随机点
      const pointCount = Math.floor(Math.random() * 500) + 500
      
      for (let i = 0; i < pointCount; i++) {
        // 随机生成点的位置和属性
        const x = Math.random() * 100
        const y = Math.random() * 100
        // 根据位置和深度设置不同的颜色和透明度
        const opacity = 0.3 + Math.random() * 0.7
        const zIndex = Math.floor(Math.random() * 10) + 1
        
        points.push({
          x: x,
          y: y,
          opacity: opacity,
          zIndex: zIndex,
          isCow: Math.random() > 0.7 // 70%的点不是奶牛，30%的点是奶牛
        })
      }
      
      this.pointCloudPoints = points
    },
    
    /**
     * 根据点的属性获取颜色
     */
    getPointColor(point) {
      // 奶牛点用绿色系，背景点用蓝色系
      if (point.isCow) {
        return `rgba(76, 175, 80, ${point.opacity})`
      } else {
        return `rgba(33, 150, 243, ${point.opacity})`
      }
    },
    
    /**
     * 开始点云检测
     */
    startPointCloudDetection() {
      if (!this.hasPointCloudData) {
        this.$message.warning('请先加载点云数据')
        return
      }
      
      this.isDetecting = true
      this.$message.info('开始点云检测，请稍候...')
      
      // 模拟检测过程
      setTimeout(() => {
        this.generateMockDetectionResults()
        this.isDetecting = false
        this.$message.success('点云检测完成')
      }, 2000)
    },
    
    /**
     * 生成模拟检测结果
     */
    generateMockDetectionResults() {
      const results = []
      // 随机生成2-6个检测结果
      const count = Math.floor(Math.random() * 5) + 2
      
      for (let i = 0; i < count; i++) {
        // 随机生成位置和大小
        const x = Math.floor(Math.random() * 70) + 10
        const y = Math.floor(Math.random() * 70) + 10
        const width = Math.floor(Math.random() * 15) + 15
        const height = Math.floor(Math.random() * 15) + 15
        const confidence = Math.floor(Math.random() * 10) + 85
        
        results.push({
          id: i + 1,
          x: x,
          y: y,
          width: width,
          height: height,
          confidence: confidence,
          position: `(${x}%, ${y}%)`,
          size: `${width}% × ${height}%`,
          status: Math.random() > 0.1 ? '正常' : '异常'
        })
      }
      
      this.detectionResults = results
      this.detectedCows = count
    },
    
    /**
     * 重置检测状态
     */
    resetDetection() {
      this.pointCloudPoints = []
      this.detectionResults = []
      this.hasPointCloudData = false
      this.detectedCows = 0
    },
    
    /**
     * 旋转视图
     */
    rotateView() {
      this.viewRotation = (this.viewRotation + 90) % 360
      this.currentViewMode = this.getViewModeByRotation()
      this.$message.info(`视图已切换为${this.currentViewMode}`)
    },
    
    /**
     * 根据旋转角度获取视图模式
     */
    getViewModeByRotation() {
      switch(this.viewRotation) {
        case 0: return '俯视图'
        case 90: return '侧视图'
        case 180: return '仰视图'
        case 270: return '正视图'
        default: return '自定义视图'
      }
    },
    
    /**
     * 放大视图
     */
    zoomIn() {
      if (this.viewZoom < 2) {
        this.viewZoom += 0.2
        this.$message.info('视图已放大')
      }
    },
    
    /**
     * 缩小视图
     */
    zoomOut() {
      if (this.viewZoom > 0.5) {
        this.viewZoom -= 0.2
        this.$message.info('视图已缩小')
      }
    },
    
    /**
     * 重置视图
     */
    resetView() {
      this.viewRotation = 0
      this.viewZoom = 1
      this.currentViewMode = '俯视图'
      this.$message.info('视图已重置')
    },
    
    /**
     * 切换下拉菜单显示状态
     */
    toggleDropdown() {
      this.isDropdownOpen = !this.isDropdownOpen
    },
    
    /**
     * 处理点击外部关闭下拉菜单
     */
    handleClickOutside(event) {
      // 如果不是点击在下拉菜单按钮或下拉菜单本身上，并且不在菜单项悬停状态，则关闭下拉菜单
      if (!event.target.closest('.custom-dropdown') && !this.hoverItem) {
        this.isDropdownOpen = false
      }
    },
    
    /**
     * 处理鼠标按下事件，开始拖拽旋转
     */
    handleMouseDown(event) {
      this.isDragging = true
      this.startX = event.clientX
      this.startRotation = this.viewRotation
    },
    
    /**
     * 处理鼠标移动事件，更新旋转角度
     */
    handleMouseMove(event) {
      if (!this.isDragging) return
      
      const deltaX = event.clientX - this.startX
      // 根据水平移动距离计算旋转角度（每10像素对应1度）
      const rotation = this.startRotation + deltaX * 0.3
      // 确保角度在0-360范围内
      this.viewRotation = ((rotation % 360) + 360) % 360
      // 更新视图模式
      this.currentViewMode = this.getViewModeByRotation()
    },
    
    /**
     * 处理鼠标松开事件，结束拖拽旋转
     */
    handleMouseUp() {
      this.isDragging = false
    }
  }
}
</script>

<style scoped>
.point-cloud-container {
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
  gap: 5px;
}

.control-dropdown {
  margin-left: auto;
}

.point-cloud-display-area {
  background-color: #121212;
  border-radius: 8px;
  padding: 20px;
  min-height: 500px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.point-cloud-canvas-container {
  width: 100%;
  height: 500px;
  position: relative;
  overflow: hidden;
  border: 1px solid #333;
  border-radius: 4px;
}

.point-cloud-simulation {
  width: 100%;
  height: 100%;
  position: relative;
}

.point-cloud-point {
  position: absolute;
  width: 2px;
  height: 2px;
  border-radius: 50%;
  pointer-events: none;
}

.point-cloud-detection-result {
  position: absolute;
  border: 2px dashed;
  background-color: rgba(255, 255, 255, 0.05);
  transition: all 0.3s ease;
}
  
  .point-cloud-detection-result:hover {
    background-color: rgba(255, 255, 255, 0.1);
    transform: scale(1.02);
  }
  
  .dropdown-item:hover {
    background-color: #f5f5f5;
  }

.detection-label {
  position: absolute;
  top: -25px;
  left: 0;
  background-color: rgba(0, 0, 0, 0.8);
  color: white;
  padding: 2px 8px;
  font-size: 0.8em;
  border-radius: 4px;
  white-space: nowrap;
}

.no-data-hint {
  text-align: center;
  color: #666;
}

.no-data-hint i {
  font-size: 5em;
  margin-bottom: 10px;
}

.point-cloud-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 20px;
  margin-top: 20px;
}

.stat-card {
  text-align: center;
  background: linear-gradient(135deg, #2a2a2a 0%, #1a1a1a 100%);
  color: #fff;
}

.stat-item {
  padding: 10px;
}

.stat-value {
  font-size: 2em;
  font-weight: bold;
  color: #2196F3;
  margin-bottom: 5px;
}

.stat-label {
  font-size: 0.9em;
  color: #ccc;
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
  
  .control-dropdown {
    margin-left: 0;
    width: 100%;
  }
  
  .control-dropdown .el-button {
    width: 100%;
    justify-content: center;
  }
}
</style>