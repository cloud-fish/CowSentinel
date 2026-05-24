# CowSentinel Frontend

`apps/cowsentinel/frontend` 是奶牛智能监管业务前端，基于 Vue 3 + Vite，负责把检测、识别、行为分析、问答、数据库和可视化能力整合到统一界面里。

## 技术栈

- Vue 3
- Vue Router
- Element Plus
- Axios
- ECharts
- HLS.js
- Vite

## 目录概览

```text
frontend/
├─ public/          # 静态资源
├─ src/
│  ├─ components/   # 业务页面与复用组件
│  ├─ router/       # 路由定义
│  ├─ services/     # 预留服务层
│  ├─ App.vue
│  └─ main.js
└─ package.json
```

## 当前页面路由

项目已废弃 Vue Router，采用单页应用架构：

- `/`：Agent 控制台（主入口）
- 所有功能页面（目标检测、身份识别、行为分析、数据库查询、数据可视化）均作为 AgentConsole 的子组件通过工作台抽屉加载
- 后端接口通过 `/api/XX` 路径调用，由 Nginx 反向代理

## 后端接口约定

前端当前主要通过相对路径访问后端与算法服务：

- `/api/detection/...`
- `/api/identifi/...`
- `/api/behavior/...`
- `/api/cows...`
- `/api/agent/...`
- `/api/camera-stream/route`

说明：

- 生产环境推荐由 Nginx 统一反向代理这些接口。
- 相机访问正在从旧版 WebSocket JPEG 预览逐步迁移到标准流，前端会先请求 `/api/camera-stream/route`，再根据返回结果优先使用 HLS / WebRTC。
- 旧版 `/ws/camera-preview/stream` 仍然保留为调试兜底链路。

## 本地开发

```bash
cd apps/cowsentinel/frontend
pnpm install
pnpm dev
```

默认构建：

```bash
pnpm build
pnpm preview
```

## 依赖版本说明

当前 `package.json` 里主要依赖包括：

- `vue`
- `vue-router`
- `element-plus`
- `axios`
- `echarts`
- `echarts-liquidfill`
- `hls.js`

## 部署关系

- 云服务器通常只部署前端打包产物 `dist/` 和 Nginx。
- Agent、数据库、算法服务、边缘汇聚服务通常部署在本地服务器或实验室服务器。
- 详细部署可继续阅读：
- [apps/cowsentinel/README.md](/E:/MuSmart-Cloud/apps/cowsentinel/README.md)
- [apps/cowsentinel/deploy/README.md](/E:/MuSmart-Cloud/apps/cowsentinel/deploy/README.md)
- [apps/cowsentinel/deploy/cloud/README.md](/E:/MuSmart-Cloud/apps/cowsentinel/deploy/cloud/README.md)
- [apps/cowsentinel/deploy/lab/README.md](/E:/MuSmart-Cloud/apps/cowsentinel/deploy/lab/README.md)

## 开发提示

- 路由定义已废弃，当前采用单页应用架构。
- 业务页面主要集中在 `src/components/`。
- 所有功能页面通过 AgentConsole 的工作台抽屉按需加载（使用 `defineAsyncComponent`）。
- 当前很多接口是直接在页面组件里通过 `axios` 或 `fetch` 调用的，后续如果页面复杂度继续增加，建议逐步把 API 访问收敛到 `src/services/`。

