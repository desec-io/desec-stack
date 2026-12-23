import { flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { mountWithVuetify } from '@/test/vuetify';
import { HTTP } from '@/utils';
import CrudListToken from './CrudListToken.vue';

const TOKEN = {
  id: 'e1e1e1e1-0000-0000-0000-000000000001', name: 'acme', mfa: null, auto_policy: false,
  allowed_subnets: ['0.0.0.0/0', '::/0'], max_age: null, max_unused_period: null,
};
const MESSAGE = 'Must be a network address.';

function rejection(data) {
  return Object.assign(new Error('Bad Request'), {response: {status: 400, headers: {}, data}});
}

async function mount() {
  vi.spyOn(HTTP, 'get').mockResolvedValue({status: 200, data: [{...TOKEN}]});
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

describe('CrudListToken', () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.stubGlobal('visualViewport', new EventTarget());
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    document.body.innerHTML = '';
  });

  it('shows the API\'s subnet errors when creating a token', async () => {
    const wrapper = await mount();
    const post = vi.spyOn(HTTP, 'post').mockRejectedValue(rejection({allowed_subnets: {0: [MESSAGE]}}));
    wrapper.vm.createDialog = true;
    await flushPromises();
    document.querySelector('.v-dialog .v-expansion-panel-title').click();
    await flushPromises();
    wrapper.vm.createDialogItem.name = 'new';
    wrapper.vm.createDialogItem.allowed_subnets = ['2001:db8::/64'];
    await flushPromises();

    await wrapper.vm.save();
    await flushPromises();
    expect(post).toHaveBeenCalled();
    expect(document.querySelector('.v-dialog .record-list-values').textContent).toContain(MESSAGE);
  });

  it('shows the API\'s subnet errors when editing a token', async () => {
    const wrapper = await mount();
    vi.spyOn(HTTP, 'patch').mockRejectedValue(rejection({allowed_subnets: {0: [MESSAGE]}}));

    await wrapper.vm.save(wrapper.vm.rows[0]);
    await flushPromises();
    expect(wrapper.vm.errors).toEqual([MESSAGE]);
    expect(wrapper.vm.snackbar).toBe(true);
    expect(document.querySelector('.v-snackbar').textContent).toContain(MESSAGE);
  });
});
