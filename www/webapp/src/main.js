import { createApp } from 'vue'
import App from '@/App.vue'
import router from '@/router'
import vuetify from '@/plugins/vuetify'
import '@fontsource-variable/roboto/wght.css'; /* Specify axis */
import '@fontsource-variable/roboto/wght-italic.css'; /* Specify axis and style */
import { createPinia } from "pinia";

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)
app.use(vuetify)

app.mount('#app')
