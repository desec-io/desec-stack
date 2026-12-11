<template>
  <v-select
    v-if="domainsComplete"
    :label="label"
    :disabled="disabled || readonly"
    :error-messages="errorMessages"
    hint="Leave empty to apply to all domains."
    :persistent-hint="!readonly"
    :model-value="inputValue"
    :items="selectItems"
    :variant="disabled || readonly ? 'plain' : 'underlined'"
    :required="required"
    @update:modelValue="input"
  />
  <!-- More domains than fit on one page: let the user type the name instead. -->
  <v-combobox
    v-else
    :label="label"
    :disabled="disabled || readonly"
    :error-messages="errorMessages"
    hint="Enter the name of the domain this policy applies to. Leave empty to apply to all domains."
    :persistent-hint="!readonly"
    :model-value="inputValue"
    :items="domains || []"
    :variant="disabled || readonly ? 'plain' : 'underlined'"
    :required="required"
    @update:modelValue="input"
  />
</template>

<script>
export default {
  name: 'DomainSelect',
  props: {
    disabled: {
      type: Boolean,
      required: false,
    },
    domains: {
      // The account's domain names; null while they are being loaded.
      type: Array,
      required: false,
      default: null,
    },
    domainsComplete: {
      // False if the account has more domains than the first page, so that
      // the list is incomplete and a name can be typed instead.
      type: Boolean,
      required: false,
      default: true,
    },
    errorMessages: {
      type: [String, Array],
      default: () => [],
    },
    label: {
      type: String,
      required: false,
    },
    readonly: {
      type: Boolean,
      required: false,
    },
    required: {
      type: Boolean,
      required: false,
      default: false,
    },
    modelValue: {
      type: String,
      required: false,
    },
    value: {
      type: String,
      required: false,
    },
  },
  computed: {
    inputValue() {
      return this.modelValue ?? this.value;
    },
    selectItems() {
      return [
        {title: 'Any domain', value: null},
        ...(this.domains || []).map(name => ({title: name, value: name})),
      ];
    },
  },
  methods: {
    input(value) {
      this.$emit('update:modelValue', value);
      this.$emit('input', value);
    },
  },
};
</script>
