import { flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { mountWithVuetify } from '@/test/vuetify';
import { useUserStore } from '@/store/user';
import { HTTP } from '@/utils';
import CrudListToken from './CrudListToken.vue';

async function mount() {
  vi.spyOn(HTTP, 'get').mockImplementation(async url => {
    if (url === 'auth/tokens/') return {status: 200, data: []};
    throw new Error(`unexpected GET ${url}`);
  });
  const wrapper = mountWithVuetify(CrudListToken, {
    global: {
      mocks: {
        $route: {params: {}, fullPath: '/tokens'},
        $router: {push: vi.fn()},
      },
    },
    attachTo: document.body,
  });
  await flushPromises();
  return wrapper;
}

async function create(wrapper, item) {
  const post = vi.spyOn(HTTP, 'post').mockImplementation(async (url, data) => (
      {status: 201, data: {id: 'new', token: 'secret', ...data}}
  ));
  Object.assign(wrapper.vm.createDialogItem, item);
  await wrapper.vm.save();
  await flushPromises();
  return post;
}

function createDialogSwitch(label) {
  return [...document.querySelectorAll('.v-dialog .v-switch')]
      .find(s => s.querySelector('label')?.textContent.includes(label))
      .querySelector('input');
}

describe('CrudListToken', () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    useUserStore().login({id: 'login-token'});
  });

  afterEach(() => {
    vi.restoreAllMocks();
    document.body.innerHTML = '';
  });

  it('creates a read-only token with a restrictive default policy, in one request', async () => {
    const wrapper = await mount();
    const post = await create(wrapper, {name: 'ci', read_only: true, perm_create_domain: true, perm_delete_domain: true, perm_manage_tokens: true});

    expect(post).toHaveBeenCalledTimes(1);
    expect(post).toHaveBeenCalledWith('auth/tokens/', {
      name: 'ci',
      auto_policy: true,
      perm_create_domain: false,
      perm_delete_domain: false,
      perm_manage_tokens: false,
    });
  });

  it('creates other tokens without a policy', async () => {
    const wrapper = await mount();
    const post = await create(wrapper, {name: 'rw', read_only: false, perm_create_domain: true});

    expect(post).toHaveBeenCalledWith('auth/tokens/', {
      name: 'rw',
      perm_create_domain: true,
      perm_manage_tokens: false,
    });
  });

  it('keeps the form as entered when creation fails, so that a retry sends what the form shows', async () => {
    const wrapper = await mount();
    const rejection = Object.assign(new Error('bad request'), {response: {status: 400, headers: {}, data: {max_age: ['Invalid.']}}});
    const post = vi.spyOn(HTTP, 'post').mockRejectedValueOnce(rejection);
    Object.assign(wrapper.vm.createDialogItem, {name: 'ci', read_only: true});
    await wrapper.vm.save();
    await flushPromises();

    expect(wrapper.vm.createDialogItem).toEqual({
      name: 'ci', allowed_subnets: [''], read_only: true,
      perm_create_domain: false, perm_delete_domain: false, perm_manage_tokens: false,
    });

    // The user changes their mind
    post.mockResolvedValueOnce({status: 201, data: {id: 'new', token: 'secret'}});
    Object.assign(wrapper.vm.createDialogItem, {read_only: false, perm_create_domain: true});
    await wrapper.vm.save();
    await flushPromises();

    expect(post).toHaveBeenLastCalledWith('auth/tokens/', {
      name: 'ci', perm_create_domain: true, perm_delete_domain: false, perm_manage_tokens: false,
    });
  });

  it('turns off and locks the permission switches while read-only is on', async () => {
    const wrapper = await mount();
    wrapper.vm.createDialog = true;
    wrapper.vm.createDialogItem.perm_create_domain = true;
    await flushPromises();
    document.querySelector('.v-dialog .v-expansion-panel-title').click();  // reveal advanced settings
    await flushPromises();
    expect(createDialogSwitch('Can create domains').disabled).toBe(false);

    wrapper.vm.createDialogItem.read_only = true;
    await flushPromises();
    expect(wrapper.vm.createDialogItem.perm_create_domain).toBe(false);
    for (const label of ['Can create domains', 'Can delete domains', 'Can manage tokens']) {
      expect(createDialogSwitch(label).disabled).toBe(true);
    }

    wrapper.vm.createDialogItem.read_only = false;
    await flushPromises();
    expect(createDialogSwitch('Can create domains').disabled).toBe(false);
  });

  it('does not show read-only as a table column', async () => {
    const wrapper = await mount();
    expect(wrapper.vm.headers.map(h => h.key)).not.toContain('read_only');
  });
});
