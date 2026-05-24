import { createApp } from 'vue'
import App from './App.vue'
import ElementPlus from 'element-plus'
import locale from 'element-plus/dist/locale/zh-cn.mjs'
import axios from 'axios'
import pinia from './stores'

import './style.css'
import 'element-plus/dist/index.css'

const app = createApp(App)

app.config.globalProperties.$axios = axios
app.use(pinia)
app.use(ElementPlus, { locale })
app.mount('#app')
