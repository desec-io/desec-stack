/* eslint-env node */
import {defineConfig} from 'vite'
import {resolve} from 'node:path';
import vue from '@vitejs/plugin-vue'
import vuetify from 'vite-plugin-vuetify'

export default defineConfig({
    cacheDir: '.vite',
    css: {
        preprocessorOptions: {
            sass: {
                api: 'modern-compiler',
                /** @type {import('sass').Options.silenceDeprecations } */
                silenceDeprecations: ['global-builtin', 'import', 'slash-div'],
            },
        },
    },
    plugins: [
        vue({
            template: {
                transformAssetUrls: {
                    img: ['src'],
                    image: ['xlink:href', 'href'],
                    source: ['src', 'srcset'],
                    video: ['src', 'poster'],
                    audio: ['src'],
                    use: ['xlink:href', 'href'],
                    'v-img': ['src'],
                    'v-video': ['src', 'poster'],
                },
            },
        }),
        vuetify({ autoImport: true }),
    ],
    optimizeDeps: {
        // vite-plugin-vuetify adds Vuetify component imports when it compiles
        // a template, after Vite's dependency scan at startup. Pre-bundling
        // each newly seen component would force a full page reload in the
        // dev server, so Vuetify is served unbundled there instead.
        exclude: ['vuetify'],
    },
    server: {
        port: 8080,
        // When developing against a locally running API (e.g. `manage.py runserver`),
        // set API_PROXY to its origin (e.g. http://localhost:8000). The dev server
        // then forwards API requests there, so the web interface works standalone.
        proxy: process.env.API_PROXY ? {
            '/api': {target: process.env.API_PROXY, changeOrigin: true},
        } : undefined,
        allowedHosts: process.env.API_PROXY ? true : undefined,
    },
    resolve: {
        alias: [{
            find: '@', replacement: resolve(import.meta.dirname, 'src')
        }],
        extensions: ['.mjs', '.js', '.ts', '.jsx', '.tsx', '.json', '.vue'],
    },
})
