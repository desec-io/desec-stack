import { flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { mountWithVuetify } from '@/test/vuetify';
import DomainSelect from './DomainSelect.vue';

function mount(props) {
  return mountWithVuetify(DomainSelect, {props});
}

describe('DomainSelect', () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  afterEach(() => {
    document.body.innerHTML = '';
  });

  it('offers any domain, plus the domains of the account', async () => {
    const wrapper = mount({
      label: 'Domain',
      domains: ['example.com', 'example.net'],
      modelValue: null,
    });
    await flushPromises();

    expect(wrapper.findComponent({name: 'VSelect'}).exists()).toBe(true);
    expect(wrapper.vm.selectItems).toEqual([
      {title: 'Any domain', value: null},
      {title: 'example.com', value: 'example.com'},
      {title: 'example.net', value: 'example.net'},
    ]);
  });

  it('lets the user type the name when the domain list is incomplete', async () => {
    const wrapper = mount({
      label: 'Domain',
      domains: ['example.com'],
      domainsComplete: false,
      modelValue: null,
    });
    await flushPromises();

    expect(wrapper.findComponent({name: 'VSelect'}).exists()).toBe(false);
    expect(wrapper.findComponent({name: 'VCombobox'}).exists()).toBe(true);
  });

  it('emits the selected domain', async () => {
    const wrapper = mount({label: 'Domain', domains: ['example.com'], modelValue: null});
    wrapper.vm.input('example.com');
    expect(wrapper.emitted('update:modelValue')).toEqual([['example.com']]);
  });
});
