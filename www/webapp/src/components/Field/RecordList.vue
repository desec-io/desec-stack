<template>
  <div>
    <div class="record-list-scroller" style="overflow: auto hidden; padding-bottom: 1px; width: 100%">
      <table class="record-list-values" style="border-spacing: 0; width: 100%" @keydown="keydownHandler($event)" @paste.prevent="pasteHandler($event)">
        <component
                :is="getRecordComponentName(type)"
                v-for="(item, index) in inputValue"
                :key="index"
                :content="item"
                :error-messages="itemErrors(index)"
                :hide-label="index > 0"
                :append-icon="inputValue.length > 1 ? mdiClose : ''"
                :density="index > 0 ? 'compact' : 'default'"
                :disabled="disabled"
                :readonly="readonly"
                :required="required"
                ref="inputFields"
                @update:content="updateContent(index, $event)"
                @dirty="$emit('dirty', $event)"
                @remove="(e) => removeHandler(index, e)"
                @keyup="(e) => $emit('keyup', e)"
        />
      </table>
    </div>
    <v-messages
            class="record-list-errors text-error my-1"
            :active="listErrors.length > 0"
            :messages="listErrors"
    />
    <v-btn
            @click="addHandler"
            class="px-0 text-none"
            color="grey"
            size="small"
            variant="text"
            v-if="!readonly && !disabled"
    ><v-icon :icon="mdiPlus" /> add another value</v-btn>
  </div>
</template>

<script>
import RecordItem from './RecordItem.vue';
import RecordA from './RecordA.vue';
import RecordAAAA from './RecordAAAA.vue';
import RecordCAA from './RecordCAA.vue';
import RecordCDNSKEY from './RecordCDNSKEY.vue';
import RecordCDS from './RecordCDS.vue';
import RecordCNAME from './RecordCNAME.vue';
import RecordDNSKEY from './RecordDNSKEY.vue';
import RecordDS from './RecordDS.vue';
import RecordHTTPS from './RecordHTTPS.vue';
import RecordMX from './RecordMX.vue';
import RecordNS from './RecordNS.vue';
import RecordOPENPGPKEY from './RecordOPENPGPKEY.vue';
import RecordPTR from './RecordPTR.vue';
import RecordSMIMEA from './RecordSMIMEA.vue';
import RecordSRV from './RecordSRV.vue';
import RecordSVCB from './RecordSVCB.vue';
import RecordTLSA from './RecordTLSA.vue';
import RecordTXT from './RecordTXT.vue';
import RecordSubnet from './RecordSubnet.vue';
import {flattenErrors} from '@/utils';
import {mdiClose, mdiPlus} from "@mdi/js";

export default {
  name: 'RecordList',
  components: {
    RecordItem,
    RecordA,
    RecordAAAA,
    RecordCAA,
    RecordCDNSKEY,
    RecordCDS,
    RecordCNAME,
    RecordDNSKEY,
    RecordDS,
    RecordHTTPS,
    RecordMX,
    RecordNS,
    RecordOPENPGPKEY,
    RecordPTR,
    RecordSMIMEA,
    RecordSRV,
    RecordSVCB,
    RecordTLSA,
    RecordTXT,
    RecordSubnet,
  },
  props: {
    // As reported by the API: errors by item index (array or object), or messages about the list as a whole
    errorMessages: {
      type: [Array, Object],
      default: () => [],
    },
    disabled: {
      type: Boolean,
      default: false,
    },
    readonly: {
      type: Boolean,
      default: false,
    },
    required: {
      type: Boolean,
      default: true,
    },
    modelValue: {
      type: Array,
      default: undefined,
    },
    value: {
      type: Array,
      default: () => [],
    },
    type: {
      type: String,
      required: true,
    },
  },
  data: function () {
    const self = this;
    return {
      mdiClose,
      mdiPlus,
      types: [
        'A',
        'AAAA',
        'CAA',
        'CDNSKEY',
        'CDS',
        'CNAME',
        'DNSKEY',
        'DS',
        'HTTPS',
        'MX',
        'NS',
        'OPENPGPKEY',
        'PTR',
        'SMIMEA',
        'SPF',
        'SRV',
        'SVCB',
        'TLSA',
        'TXT',
        'Subnet'
      ],
      addHandler: ($event) => {
        self.$emit('dirty', $event);
        let value = [].concat(this.inputValue);
        value.push('')
        self.$emit('update:modelValue', value);
        self.$emit('input', value);
        self.$nextTick(() => self.$refs.inputFields[self.$refs.inputFields.length - 1].focus());
      },
      removeHandler: (index, $event) => {
        self.$emit('dirty', $event);
        let value = [].concat(this.inputValue);
        value.splice(index, 1);
        self.$emit('update:modelValue', value);
        self.$emit('input', value);
      },
    }
  },
  computed: {
    inputValue() {
      return this.modelValue ?? this.value;
    },
    listErrors() {
      // Everything that is not shown at one of the items
      return Object.entries(this.errorMessages)
          .filter(([key, error]) => !this.isItemError(key, error))
          .flatMap(([, error]) => flattenErrors(error));
    },
  },
  methods: {
    isItemError(key, error) {
      return typeof error === 'object' && Number(key) < this.inputValue.length;
    },
    itemErrors(index) {
      const error = this.errorMessages[index];
      return this.isItemError(index, error) ? flattenErrors(error) : [];
    },
    updateContent(index, value) {
      const updated = [].concat(this.inputValue);
      updated.splice(index, 1, value);
      this.$emit('update:modelValue', updated);
      this.$emit('input', updated);
    },
    keydownHandler(e) {
      let offset;
      switch (e.key) {
        case "ArrowDown":
          offset = 1;
          break;
        case "ArrowUp":
          offset = -1
          break;
      }
      if (!offset) {
        return;
      }
      let index = this.$refs.inputFields.findIndex(ref => ref.$el === e.target.closest('tr'));
      const field = this.$refs.inputFields[index];
      let pos = field.getPosition();
      let i = 0;
      while (pos > field.fields[i].value.length && i + 1 < field.fields.length) {
        pos -= field.fields[i].value.length + 1;
        i++;
      }
      index += offset;
      if (index >= 0 && index < this.$refs.inputFields.length) {
        this.$nextTick(() => this.$refs.inputFields[index].select(i));
      }
    },
    pasteHandler(e) {
      const index = this.$refs.inputFields.findIndex(ref => ref.$el === e.target.closest('tr'));
      this.$emit('dirty', e);
      let [ index_value, selectionStart, selectionEnd, clipboardData ] = e.data;
      let lines = clipboardData.split("\n");

      // number of field gaps in last line covered by this paste, minus 1 (given by number of spaces in the clipboard
      // text, bounded from above by the number of fields (minus 1) at or to the right of the initial caret position
      const nBeforeCaret = (index_value.slice(0, selectionStart).match(/ /g) || []).length
      const n = Math.min((lines[lines.length - 1].match(/ /g) || []).length, this.$refs.inputFields[0].fields.length - 1 - nBeforeCaret);

      let value = [].concat(
          this.inputValue.slice(0, index),
          [index_value.slice(0, selectionStart) + lines[0]],
          lines.slice(1, -1),
          [lines[lines.length - 1] + index_value.slice(selectionEnd).replace(new RegExp(` {0,${n}}$`,'g'), '')],
          this.inputValue.slice(index + 1)
      );
      this.$emit('update:modelValue', value);
      this.$emit('input', value);
      this.$nextTick(() => this.$refs.inputFields[index + lines.length - 1].setPosition(lines[lines.length - 1].length));
    },
    getRecordComponentName(type) {
      const prefixComponentName = 'Record';
      const genericComponentName = prefixComponentName + 'Item';
      const specificComponentName = prefixComponentName + type;
      if (this.types.includes(type) && specificComponentName in this.$options.components) {
        return specificComponentName;
      }
      return genericComponentName;
    },
  },
};
</script>
<style scoped>
table {
  line-height: 1.25;
}
.record-list-values :deep(td:last-child) {
  padding-right: 4px;
}
.record-list-values :deep(.v-input) {
  margin-bottom: 0;
}
.record-list-values :deep(tr + tr .v-field) {
  min-height: 36px;
}
.record-list-values :deep(tr + tr .v-field__input) {
  padding-top: 0;
  padding-bottom: 0;
}
</style>
