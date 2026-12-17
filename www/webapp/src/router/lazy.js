import {mdiAlertCircleOutline} from '@mdi/js';
import {useUserStore} from '@/store/user';

const STORAGE_KEY = 'routeLoadRetry';
const ALERT_ID = 'route-load-error';

export class RouteLoadError extends Error {
  constructor(cause) {
    super(cause?.message, {cause});
    this.name = 'RouteLoadError';
  }
}

/**
 * Wraps the loader of a route's component, so that a failure to load it can be told apart from
 * other navigation errors.
 */
export const lazy = (loader) => () => loader().catch((error) => {
  throw new RouteLoadError(error);
});

/**
 * Loading a route's component fails when its files are gone from the server. That is the case
 * after a deployment, for a page that was loaded before it. A full page load of the navigation
 * target gets the current files.
 *
 * The target is kept in the session storage until a navigation succeeds. A component that still
 * fails to load after the page load is therefore not loaded again; an alert offers a reload.
 */
export function reloadOnRouteLoadError(router, location = window.location) {
  router.onError((error, to) => {
    if (!(error instanceof RouteLoadError)) {
      console.error(error);
      return;
    }

    const href = router.resolve(to.fullPath).href;
    if (sessionStorage.getItem(STORAGE_KEY) !== to.fullPath) {
      sessionStorage.setItem(STORAGE_KEY, to.fullPath);
      location.assign(href);
      return;
    }

    console.error(error);
    useUserStore().alert({
      id: ALERT_ID,
      icon: mdiAlertCircleOutline,
      teaser: 'This page could not be loaded. Please try again in a moment.',
      href,
      button: 'Reload',
    });
  });

  router.afterEach((to, from, failure) => {
    if (!failure) {
      sessionStorage.removeItem(STORAGE_KEY);
      useUserStore().unalert(ALERT_ID);
    }
  });
}
