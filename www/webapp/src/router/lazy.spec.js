import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createPinia, setActivePinia} from 'pinia';
import {createMemoryHistory, createRouter} from 'vue-router';

import {useUserStore} from '@/store/user';
import {RouteLoadError, lazy, reloadOnRouteLoadError} from './lazy';

const View = {render: () => null};

// Stands for one page load: router and store are new, the session storage is kept.
function loadPage({failing = true} = {}) {
  setActivePinia(createPinia());
  const load = () => failing ? Promise.reject(new TypeError('Failed to fetch module')) : Promise.resolve(View);
  const router = createRouter({
    history: createMemoryHistory('/base/'),
    routes: [
      {path: '/', component: View},
      {path: '/a', component: lazy(load)},
      {path: '/b', component: lazy(load)},
      {path: '/guarded', component: View, beforeEnter: () => { throw new Error('guard failed'); }},
    ],
  });
  const location = {assign: vi.fn()};
  reloadOnRouteLoadError(router, location);
  return {
    location,
    alerts: useUserStore().alerts,
    visit: (path) => router.push(path).catch(() => {}),
  };
}

describe('reloadOnRouteLoadError', () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.spyOn(console, 'error').mockImplementation(() => {});
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('loads the target with a full page load when its component fails to load', async () => {
    const page = loadPage();
    await page.visit('/a?x=1#y');

    expect(page.location.assign).toHaveBeenCalledExactlyOnceWith('/base/a?x=1#y');
    expect(page.alerts).toEqual([]);
    expect(console.error).not.toHaveBeenCalled();
  });

  it('does not load the target again when its component still fails to load', async () => {
    await loadPage().visit('/a');

    const page = loadPage();
    await page.visit('/a');
    await page.visit('/a');

    expect(page.location.assign).not.toHaveBeenCalled();
    expect(page.alerts).toHaveLength(1);
    expect(page.alerts[0]).toMatchObject({href: '/base/a', button: 'Reload'});
    expect(console.error).toHaveBeenCalledWith(expect.any(RouteLoadError));
  });

  it('loads another target whose component fails to load', async () => {
    await loadPage().visit('/a');

    const page = loadPage();
    await page.visit('/a');
    await page.visit('/b');

    expect(page.location.assign).toHaveBeenCalledExactlyOnceWith('/base/b');
  });

  it('starts over once a navigation has succeeded', async () => {
    await loadPage().visit('/a');

    const reloaded = loadPage({failing: false});
    await reloaded.visit('/a');
    expect(reloaded.location.assign).not.toHaveBeenCalled();

    const page = loadPage();
    await page.visit('/a');
    expect(page.location.assign).toHaveBeenCalledExactlyOnceWith('/base/a');
  });

  it('removes the alert once a navigation has succeeded', async () => {
    await loadPage().visit('/a');

    const page = loadPage();
    await page.visit('/a');
    expect(page.alerts).toHaveLength(1);

    await page.visit('/');
    expect(page.alerts).toEqual([]);
  });

  it('only logs other navigation errors', async () => {
    const page = loadPage();
    await page.visit('/guarded');

    expect(page.location.assign).not.toHaveBeenCalled();
    expect(page.alerts).toEqual([]);
    expect(console.error).toHaveBeenCalledWith(expect.objectContaining({message: 'guard failed'}));
  });
});
