import { flushPromises } from '@vue/test-utils';
import { afterEach, describe, expect, it } from 'vitest';

import { mountWithVuetify } from '@/test/vuetify';
import RecordList from './RecordList.vue';

async function mount(props) {
  const wrapper = mountWithVuetify(RecordList, {props, attachTo: document.body});
  await flushPromises();
  return wrapper;
}

function itemTexts(wrapper) {
  return wrapper.findAll('tr').map(tr => tr.find('.v-messages').exists() ? tr.find('.v-messages').text() : '');
}

describe('RecordList', () => {
  afterEach(() => {
    document.body.innerHTML = '';
  });

  it('shows errors of plain items, reported by index', async () => {
    const wrapper = await mount({
      type: 'Subnet',
      modelValue: ['10.0.0.0/8', '2001:db8::/64'],
      errorMessages: {1: ['Must be a network address.']},
    });
    expect(itemTexts(wrapper)).toEqual(['', 'Must be a network address.']);
    expect(wrapper.find('.record-list-errors').text()).toBe('');
  });

  it('shows errors of record contents once per record', async () => {
    const wrapper = await mount({
      type: 'MX',
      modelValue: ['10 a.example.', '20 b.example.'],
      errorMessages: [{}, {content: ['Not a good record.']}],
    });
    const messages = wrapper.findAll('tr').map(tr => tr.findAll('.v-messages__message').map(m => m.text()));
    expect(messages).toEqual([[], ['Not a good record.']]);
  });

  it('shows errors about the list as a whole below it', async () => {
    const wrapper = await mount({type: 'A', modelValue: ['192.0.2.1'], errorMessages: ['Too many records.']});
    expect(itemTexts(wrapper)).toEqual(['']);
    expect(wrapper.find('.record-list-errors').text()).toBe('Too many records.');
  });

  it('suggests alternatives when a subnet has host bits set', async () => {
    const wrapper = await mount({type: 'Subnet', modelValue: ['']});
    await wrapper.setProps({modelValue: ['2001:db8::ee/64']});
    await flushPromises();
    expect(itemTexts(wrapper)).toEqual(['Did you mean 2001:db8::/64 (network) or 2001:db8::ee (single address)?']);
  });
});
