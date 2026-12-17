# webapp

## Project setup
```
npm install
```

### Compiles and hot-reloads for development
```
npm run dev
```

The webapp is then served at http://localhost:8080/.

### Choosing an API

The webapp calls the API at a relative URL. In the stack, the `www` container
routes these requests to the API. To work on the webapp without running the
stack next to it, set `API_PROXY` to the origin of the API to use, and the dev
server forwards `/api` there. For example, with a development stack as set up
in the top-level [README](../../README.md):
```
API_PROXY=https://desec.example.dedyn.io npm run dev
```
Without `API_PROXY`, the dev server does not forward API requests.

The settings that the stack passes in through the environment (nameserver
names, local public suffixes, ...) have example values in `.env.development`,
which Vite reads in development mode only. To use other values, put them in
`.env.development.local`, which is not tracked by git.

### Compiles and minifies for production
```
npm run build
```

### Checks in a browser that the production build renders
```
npm run test:smoke
```
This serves the build from `dist/` and loads a few pages in headless Chrome.
Set `CHROME_PATH` to use another Chromium-based browser.

### Lints and fixes files
```
npm run lint
```

### Customize configuration
See [Configuration Reference](https://vitejs.dev/config/).
