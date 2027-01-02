<template>
  <v-container class="flex-grow-1 d-flex align-center flex-wrap" fluid>
    <v-row class="align-center justify-center" style="max-width: 100%">

      <v-col cols="12" :sm="fullWidth ? '12' : '10'">
        <v-card>
          <!-- Error Snackbar -->
          <v-snackbar
            v-model="snackbar"
            color="error"
            min-height="68"
            vertical
            :timeout="-1"
          >
            {{ errors[errors.length - 1] }}
            <template #actions>
              <v-btn color="white" class="text-error" variant="flat" @click="snackbar = false">
                Dismiss
              </v-btn>
            </template>
          </v-snackbar>

          <!-- Notification Snackbar -->
          <v-snackbar
            v-model="notificationShown"
            :color="notificationColor"
            min-height="68"
            :timeout="10000"
          >
            <span v-html="notification"></span>
            <template #actions>
              <v-btn variant="text" @click="notificationShown = false">
                Dismiss
              </v-btn>
            </template>
          </v-snackbar>

          <!-- The Actual Table -->
          <v-data-table
                  :headers="headers"
                  :row-props="rowProps"
                  :items="rows"
                  :search="search"
                  :custom-filter="filterSearchableCols"
                  :loading="user.working || createDialogWorking || destroyDialogWorking"
                  :items-per-page="itemsPerPage"
                  :items-per-page-options="[10, 20, 30, 50, 100, -1]"
                  :sort-by="sortBy"
                  multi-sort
                  class="elevation-1"
                  v-bind="rowEventProps"
                  @update:options="updatePagination"
                  @update:sort-by="updateSortBy"
          >
            <template #top>
              <!-- Headline & Toolbar, Including New Form -->
              <v-toolbar class="bg-white" flat>
                <v-toolbar-title>{{ headlines.table }}</v-toolbar-title>
                <v-spacer />
                <v-text-field
                        v-model="search"
                        v-if="display.smAndUp"
                        :append-inner-icon="mdiMagnify"
                        label="Search"
                        variant="underlined"
                        single-line
                        hide-details
                />
                <v-spacer v-if="Object.keys(writeableAdvancedColumns).length > 0"/>
                <v-switch
                    v-model="showAdvanced"
                    v-if="Object.keys(writeableAdvancedColumns).length > 0"
                    color="primary"
                    label="Show advanced settings"
                    class="mt-6"
                />
                <v-spacer />
                <v-btn
                        id="create"
                        color="primary"
                        size="small"
                        icon
                        variant="flat"
                        :disabled="user.working"
                >
                  <v-icon :icon="mdiPlus" />
                </v-btn>
                <template #extension v-if="display.xs">
                  <v-text-field
                          v-model="search"
                          :append-inner-icon="mdiMagnify"
                          label="Search"
                          variant="underlined"
                          single-line
                          hide-details
                  />
                </template>
                <v-dialog
                        v-if="creatable"
                        v-model="createDialog"
                        activator="#create"
                        max-width="500px"
                        persistent
                        @keydown.esc="close"
                >
                  <v-card>
                    <v-form ref="createForm" v-model="valid" @submit.prevent="save()">
                      <v-card-title>
                        <span class="text-headline-small">{{ headlines.create }}</span>
                        <v-spacer />
                        <v-icon :icon="mdiClose" @click.stop="close" />
                      </v-card-title>
                      <v-divider />
                      <v-progress-linear
                              v-if="createDialogWorking"
                              height="2"
                              :indeterminate="true"
                      />

                      <error-alert v-if="createDialogError" :errors="errors"></error-alert>

                      <v-alert
                              :model-value="createDialogSuccess"
                              type="success"
                              style="overflow: auto"
                      >
                        <span v-html="createSuccessText"></span>
                      </v-alert>

                      <v-alert
                              :model-value="!!createWarningText"
                              type="warning"
                      >
                        <span v-html="createWarningText"></span>
                      </v-alert>

                      <v-card-text v-if="createDialog">
                        <!-- v-if required here to make autofocus below working for the 2nd+ times, cf stackoverflow.com/a/51476992 -->
                        <span v-html="createText"></span>
                        <!-- New Form -->
                        <component
                                :is="c.datatype"
                                v-for="(c, id) in writeableStandardColumns"
                                :key="id"
                                v-model="createDialogItem[c.value]"
                                v-bind="c.fieldProps ? c.fieldProps(createDialogItem) : {}"
                                :label="c.textCreate || c.text"
                                :error-messages="c.createErrors"
                                :required="c.required || false"
                                :disabled="createInhibited || createDialogSuccess || c.disabled?.(createDialogItem)"
                                :hint="c.hint"
                                autofocus
                                @update:modelValue="clearErrors(c)"
                        />

                          <v-expansion-panels
                              flat
                              v-if="Object.keys(writeableAdvancedColumns).length > 0"
                          >
                            <v-expansion-panel>
                              <v-expansion-panel-title class="bg-primary-lighten-5">
                                <span>Advanced settings</span>
                              </v-expansion-panel-title>
                              <v-expansion-panel-text>
                                <component
                                        :is="c.datatype"
                                        v-for="(c, id) in writeableAdvancedColumns"
                                        :key="id"
                                        v-model="createDialogItem[c.value]"
                                        v-bind="c.fieldProps ? c.fieldProps(createDialogItem) : {}"
                                        :label="c.textCreate || c.text"
                                        :error-messages="c.createErrors"
                                        :required="c.required || false"
                                        :disabled="createInhibited || createDialogSuccess || c.disabled?.(createDialogItem)"
                                        autofocus
                                        @update:modelValue="clearErrors(c)"
                                />
                              </v-expansion-panel-text>
                            </v-expansion-panel>
                          </v-expansion-panels>

                        <div class="mt-4" v-html="createBottomText"></div>
                      </v-card-text>

                      <v-card-actions class="pb-4">
                        <v-spacer />
                        <v-btn
                                color="primary"
                                class="grow"
                                :variant="createDialogSuccess ? 'text' : 'outlined'"
                                :disabled="createDialogWorking"
                                @click="close"
                        >
                          {{ createDialogSuccess ? 'Close' : 'Cancel' }}
                        </v-btn>
                        <v-btn
                                type="submit"
                                color="primary"
                                class="grow"
                                variant="flat"
                                :disabled="createInhibited || createFormInvalid || createDialogWorking || createDialogSuccess"
                                :loading="createDialogWorking"
                                v-if="!createDialogSuccess"
                        >
                          Save
                        </v-btn>
                        <v-spacer />
                      </v-card-actions>
                    </v-form>
                  </v-card>
                </v-dialog>
              </v-toolbar>
              <v-alert variant="tonal" type="info" v-if="bannerText"><span v-html="bannerText"></span></v-alert>
            </template>

            <template
              v-for="(column, id) in columns"
              #[column.name]="itemFieldProps"
            >
              <router-link
                v-if="cellUsesPlainText(column, rawItem(itemFieldProps.item)) && column.link"
                :key="`${id}-link`"
                class="crud-readonly-value crud-link"
                :to="column.link(rawItem(itemFieldProps.item))"
                @click.stop
              >{{ readonlyDisplayValue(column, rawItem(itemFieldProps.item)) }}</router-link>
              <div
                v-else-if="cellUsesPlainText(column, rawItem(itemFieldProps.item))"
                :key="`${id}-readonly`"
                class="crud-readonly-value"
                v-text="readonlyDisplayValue(column, rawItem(itemFieldProps.item))"
              ></div>
              <component
                v-else
                :is="column.datatype"
                :key="id"
                :readonly="column.readonly || itemIsReadOnly(rawItem(itemFieldProps.item))"
                :disabled="user.working || column.disabled?.(rawItem(itemFieldProps.item))"
                :model-value="rawItem(itemFieldProps.item)[column.value]"
                v-bind="column.fieldProps ? column.fieldProps(rawItem(itemFieldProps.item)) : {}"
                @update:modelValue="value => updateItemValue(rawItem(itemFieldProps.item), column.value, value)"
                @keyup="keyupHandler"
                @dirty="dirty.add(rawItem(itemFieldProps.item)); dirtyError.delete(rawItem(itemFieldProps.item));"
              />
            </template>
            <template #[`item.actions`]="itemFieldProps">
              <div class="crud-actions my-1 py-3">
                <v-btn
                    v-for="[key, action] in getActions(actions, rawItem(itemFieldProps.item))"
                    :key="key"
                    variant="text"
                    :disabled="user.working || itemIsReadOnly(rawItem(itemFieldProps.item), key) || !!action.loading?.(rawItem(itemFieldProps.item))"
                    :loading="!!action.loading?.(rawItem(itemFieldProps.item))"
                    :class="'button-' + key"
                    color="grey"
                    density="compact"
                    icon
                    @click.stop="action.go(rawItem(itemFieldProps.item), $event)"
                >
                  <v-icon :icon="action.icon" />
                  <v-tooltip
                      v-if="action.tooltip"
                      activator="parent"
                      location="top"
                      transition="fade-transition"
                  >
                    <span>{{ action.tooltip }}</span>
                  </v-tooltip>
                </v-btn>
              </div>
            </template>
            <template #no-data>
              <div v-if="!pagination_required">
                <div class="py-4 text-center">
                  <h2 class="text-title-large">Feels so empty here!</h2>
                  <p v-html="emptyText"></p>
                </div>
              </div>
              <v-alert
                  v-else
                  border="top"
                  variant="text"
                  prominent
                  type="warning"
              >
                <div class="py-4">
                  <h2 class="text-title-large">Too much data!</h2>
                  <p>
                    Wow! There are more than 500 entries here.<br>
                    Unfortunately, the web interface can't handle this.
                  </p>
                  <p>
                    Please use the <a href="https://desec.readthedocs.io" target="_blank">API</a>
                    or <a href="https://talk.desec.io/t/tools-implementing-desec/11" target="_blank">another tool</a>
                    that provides an interface to deSEC.
                  </p>
                </div>
              </v-alert>
            </template>
          </v-data-table>

          <!-- Delete Dialog -->
          <v-dialog
            v-model="destroyDialog"
            max-width="500px"
            persistent
          >
            <v-card>
              <v-form @submit.prevent="destroy(destroyDialogItem)">
                <v-card-title>
                  <span class="text-headline-small">{{ headlines.destroy }}</span>
                </v-card-title>

                <v-divider />
                <v-progress-linear
                  v-if="destroyDialogWorking"
                  height="2"
                  :indeterminate="true"
                />

                <v-alert
                        :model-value="!!destroyInfoText"
                        type="info"
                >
                  {{ destroyInfoText }}
                </v-alert>
                <v-alert
                        :model-value="!!destroyWarningText"
                        type="warning"
                >
                  {{ destroyWarningText }}
                </v-alert>
                <error-alert v-if="destroyDialogError" :errors="errors"></error-alert>

                <v-card-text>
                  {{ destroyText }}
                </v-card-text>

                <v-card-actions>
                  <v-spacer />
                  <v-btn
                    color="primary"
                    class="grow"
                    variant="outlined"
                    :disabled="destroyDialogWorking"
                    @click="destroyClose"
                  >
                    Cancel
                  </v-btn>
                  <v-btn
                    color="primary"
                    class="grow"
                    variant="flat"
                    type="submit"
                    :disabled="destroyInhibited(destroyDialogItem)"
                    :loading="destroyDialogWorking"
                  >
                    Delete
                  </v-btn>
                  <v-spacer />
                </v-card-actions>
              </v-form>
            </v-card>
          </v-dialog>
          <component
                  :is="extraComponentName"
                  v-bind="extraComponentBind"
                  @update:modelValue="() => { this.extraComponentName = ''; }"
                  v-if="extraComponentName"
          ></component>
        </v-card>
      </v-col>
    </v-row>
  </v-container>
</template>

<script>
import { HTTP, withWorking, digestError } from '@/utils';
import RRSetType from '@/components/Field/RRSetType.vue';
import TimeAgo from '@/components/Field/TimeAgo.vue';
import GenericCheckbox from '@/components/Field/GenericCheckbox.vue';
import GenericText from '@/components/Field/GenericText.vue';
import GenericTextarea from '@/components/Field/GenericTextarea.vue';
import RecordItem from '@/components/Field/RecordItem.vue';
import RecordList from '@/components/Field/RecordList.vue';
import GenericSwitchbox from '@/components/Field/GenericSwitchbox.vue';
import TTL from '@/components/Field/TTL.vue';
import ErrorAlert from '@/components/ErrorAlert.vue'
import {useUserStore} from "@/store/user";
import {mdiClose, mdiContentSaveEdit, mdiDelete, mdiMagnify, mdiPlus} from "@mdi/js";

const filter = function (obj, predicate) {
  const result = {};
  let key;
  for (key in obj) {
    if (Object.prototype.hasOwnProperty.call(obj, key) && predicate(obj[key])) {
      result[key] = obj[key];
    }
  }

  return result;
};

export default {
  name: 'CrudList',
  components: {
    RRSetType,
    TimeAgo,
    GenericSwitchbox,
    GenericCheckbox,
    GenericText,
    GenericTextarea,
    RecordItem,
    RecordList,
    TTL,
    ErrorAlert,
  },
  data() { return {
    user: useUserStore(),
    createDialog: false,
    createDialogWorking: false,
    createDialogIndex: null,
    createDialogItem: {},
    createDialogError: false,
    createDialogSuccess: false,
    destroyDialog: false,
    destroyDialogWorking: false,
    destroyDialogItem: {},
    destroyDialogIndex: null,
    destroyDialogError: false,
    errors: [],
    extraComponentName: '',
    extraComponentBind: {},
    fullWidth: false,
    notification: '',
    notificationColor: 'success',
    notificationShown: false,
    snackbar: false,
    showAdvanced: false,
    search: '',
    rows: [],
    sortBy: [],
    valid: null,
    dirty: new Set(),
    dirtyError: new Set(),
    flashing: new Set(),
    flashTimers: new Map(),
    /* to be overwritten */
    // features
    creatable: true,
    updatable: false,
    destroyable: true,
    // optics
    headlines: {
      table: 'Crud List',
      create: 'New Object',
      destroy: 'Delete Object',
    },
    texts: {
      banner: undefined,
      create: () => ('Create a new object.'),
      createBottom: () => undefined,
      createSuccess: () => undefined,
      createWarning: () => false,
      destroy: () => ('Delete an object permanently. This operation can likely not be undone.'),
      destroyInfo: () => false,
      destroyWarning: () => false,
    },
    columns: {},
    // resource
    paths: {
      list: 'needs/to/be/overwritten/',
      create: 'needs/to/be/overwritten/',
      delete: 'needs/to/be/overwritten/',
      update: 'needs/to/be/overwritten/',
    },
    // object
    itemDefaults: () => ({}),
    rowsClickable: false,
    // callbacks
    itemIsReadOnly: () => false,
    destroyInhibited: () => false,  // (item) => true keeps the item from being deleted; say why in texts.destroyWarning
    pagination_required: false,
    postcreate: this.close,
    precreate: () => undefined,
    preupdate: () => undefined,
    keyupHandler: (e) => {
      // Intercept Enter key
      if (e.keyCode === 13) {
        // Submit
        document.activeElement.blur();
        e.target.closest('tr.crud-item').querySelector('.button-save').click();
      }
    },
    handleRowClick: () => {},
    mdiClose,
    mdiDelete,
    mdiContentSaveEdit,
    mdiMagnify,
    mdiPlus,
  }},
  computed: {
    display() {
      return this.$vuetify.display;
    },
    actions: () => {},
    createInhibited: () => false,
    defaultActions() {
      return {
        'save': {
          go: this.save,
          if: this.updatable,
          icon: mdiContentSaveEdit,
          tooltip: 'Save',
        },
        'delete': {
          go: this.destroyAsk,
          if: this.destroyable,
          icon: mdiDelete,
          tooltip: 'Delete',
        },
      }
    },
    headers() {
      let cols = Object.values(Object.assign({}, this.columns)); // (shallowly) copy cols and convert to array
      if (!this.showAdvanced) {
        cols = cols.filter(col => !(col.advanced || false));
      }
      cols = cols.filter(col => !(col.hideFromTable || false));
      if (this.display.xs) {
        // Columns that are not worth pushing the actions out of view on phones
        cols = cols.filter(col => !(col.hideOnXs || false));
      }
      cols = cols.map(col => ({
        ...col,
        title: col.title || col.text,
        key: col.key || col.value,
      }));
      cols.push({
        title: 'Actions',
        text: 'Actions',
        key: 'actions',
        sortable: false,
        align: 'right',
        value: 'actions',
        width: '130px',
      });
      return cols; // data table expects an array
    },
    itemsPerPage() {
      return this.user.component_arg(`${this.$options.name}/itemsPerPage`) || 30;
    },
    rowEventProps() {
      return this.rowsClickable ? {'onClick:row': this.rowClick} : {};
    },
    writeableStandardColumns() {
      return this.filterWriteableColumns(col => !(col.advanced || false));
    },
    writeableAdvancedColumns() {
      return this.filterWriteableColumns(col => (col.advanced || false));
    },
    bannerText() {
      if (typeof this.texts?.banner === 'function') {
        return this.texts.banner();
      }
      return this.texts?.banner || '';
    },
    emptyText() {
      if (typeof this.texts?.empty === 'function') {
        return this.texts.empty();
      }
      return this.texts?.empty || 'No entries yet.';
    },
    createText() {
      if (typeof this.texts?.create !== 'function') {
        return '';
      }
      return this.texts.create();
    },
    createSuccessText() {
      if (typeof this.texts?.createSuccess !== 'function') {
        return '';
      }
      return this.texts.createSuccess(this.createDialogItem);
    },
    createWarningText() {
      if (typeof this.texts?.createWarning !== 'function') {
        return '';
      }
      return this.texts.createWarning(this.createDialogItem);
    },
    createBottomText() {
      if (typeof this.texts?.createBottom !== 'function') {
        return '';
      }
      return this.texts.createBottom();
    },
    createFormInvalid() {
      return this.valid === false;
    },
    destroyInfoText() {
      if (typeof this.texts?.destroyInfo !== 'function') {
        return '';
      }
      return this.texts.destroyInfo(this.destroyDialogItem);
    },
    destroyText() {
      if (typeof this.texts?.destroy !== 'function') {
        return '';
      }
      return this.texts.destroy(this.destroyDialogItem);
    },
    destroyWarningText() {
      if (typeof this.texts?.destroyWarning !== 'function') {
        return '';
      }
      return this.texts.destroyWarning(this.destroyDialogItem);
    },
  },
  watch: {
    search: function() {
      this.user.updateComponentArg(`${this.$options.name}/search`, this.search);
    },
  },
  async created() {
    const self = this;
    const url = self.resourcePath(self.paths.list, self.$route.params, '::');
    await withWorking(this.error, () => HTTP
            .get(url)
            .then(r => self.rows = r.data)
    );
    this.createDialogItem = Object.assign({}, this.itemDefaults());
    this.search = this.user.component_arg(`${this.$options.name}/search`) || '';
  },
  methods: {
    rowProps({ item }) {
      const raw = item?.raw ?? item;
      return { class: this.itemClass(raw) };
    },
    itemClass(item) {
      const classes = ['crud-item'];
      if (this.rowsClickable) {
        classes.push('crud-item--clickable');
      }
      if (this.flashing.has(item)) {
        classes.push('successFade');
      }
      if (this.itemIsReadOnly(item)) {
        return classes.join(' ');
      }
      if (this.dirtyError.has(item)) {
        return [...classes, 'bg-red-lighten-5'].join(' ');
      }
      if (this.dirty.has(item)) {
        return [...classes, 'bg-orange-lighten-5'].join(' ');
      }
      return classes.join(' ');
    },
    filterWriteableColumns(callback) {
      const columns = filter(this.columns, c => !c.readonly || c.writeOnCreate);
      return filter(columns, callback);
    },
    clearErrors(c) {
      c.createErrors = [];
    },
    rowClick(value, row) {
      if (!this.rowsClickable) {
        return;
      }
      const raw = row?.item?.raw ?? row?.item ?? value?.raw ?? value?.item ?? value;
      this.handleRowClick(raw);
    },
    cellIsReadOnly(column, item) {
      return column.readonly || this.itemIsReadOnly(item);
    },
    cellUsesPlainText(column, item) {
      // Read-only cells are plain text, except for display components (TimeAgo,
      // or any column with richReadonly), which render themselves.
      return this.cellIsReadOnly(column, item) && column.datatype !== TimeAgo.name && !column.richReadonly;
    },
    readonlyDisplayValue(column, item) {
      const value = item[column.value];
      const props = column.fieldProps ? column.fieldProps(item) : {};
      if (props.value_override) {
        return props.value_override;
      }
      if (value === null || value === undefined || value === '') {
        return props.placeholder || '—';
      }
      if (Array.isArray(value)) {
        return value.join(', ');
      }
      if (typeof value === 'boolean') {
        return value ? 'yes' : 'no';
      }
      return value;
    },
    rawItem(item) {
      return item?.raw ?? item;
    },
    updateItemValue(item, key, value) {
      item[key] = value;
    },
    /** *
     * The row actions to show. An action's `if` may be a boolean, or a
     * function of the row, to show the action for some rows only.
     */
    getActions(actions, item) {
      return Object.entries({...actions, ...this.defaultActions}).filter(
          ([, action]) => (typeof action.if === 'function' ? action.if(item) : action.if ?? true)
      );
    },
    /** *
     * Show a message that is not an error. The text is rendered as HTML.
     */
    notify(text, color = 'success') {
      this.notification = text;
      this.notificationColor = color;
      this.notificationShown = true;
    },
    updatePagination(options) {
      this.user.updateComponentArg(`${this.$options.name}/itemsPerPage`, options.itemsPerPage);
    },
    /** *
     * Makes the clicked column the primary sort, followed by the previous sort
     * columns, so that rows tying on it keep their previous order. Clicking
     * the primary sort column again reverses it.
     *
     * The table reports its sort columns after its own update, so the clicked
     * column is the one that it added, reversed, or removed.
     */
    updateSortBy(next) {
      const previous = this.sortBy;
      const clicked = next.find(n => !previous.some(p => p.key === n.key && p.order === n.order))
          ?? previous.find(p => !next.some(n => n.key === p.key));
      if (!clicked) {
        return;
      }
      const reverse = previous[0]?.key === clicked.key && previous[0].order === 'asc';
      this.sortBy = [
        {key: clicked.key, order: reverse ? 'desc' : 'asc'},
        ...previous.filter(p => p.key !== clicked.key),
      ];
    },
    /** *
     * Ask the user to delete the given item.
     * @param item
     */
    destroyAsk(item) {
      this.destroyDialogIndex = this.rows.indexOf(item);
      this.destroyDialogItem = item;
      this.destroyDialog = true;
    },
    /** *
     * Delete an item from table and server.
     * Errors are handled by calling the error function.
     * On success, the destroy dialog will be closed (if opened)
     * @param item
     */
    async destroy(item) {
      if (this.destroyInhibited(item)) {
        return;
      }
      this.destroyDialogWorking = true;
      this.destroyDialogError = null;
      const url = this.resourcePath(
              this.resourcePath(this.paths.delete, this.$route.params, '::'),
              item, ':',
      );
      const r = await withWorking(this.error, () => HTTP.delete(url));
      if (r) {
        this.rows.splice(this.rows.indexOf(item), 1);
        this.destroyClose();
      }
      this.destroyDialogWorking = false;
    },
    /** *
     * Closes the destroy dialog and cleans up.
     */
    destroyClose() {
      this.destroyDialogIndex = null;
      this.destroyDialogItem = {};
      this.destroyDialog = false;
      this.destroyDialogError = null;
    },
    /** *
     * Save an edited or new item in table and server.
     * The item is given by this.dialogIndex and this.dialogItem.
     * Errors are handled by calling the error function.
     */
    async save(item) {
      for (const c in this.columns) {
        this.columns[c].createErrors = [];
      }
      const self = this;
      if (item) {
        // edit item
        this.preupdate(item);
        const url = this.resourcePath(
                this.resourcePath(this.paths.update, this.$route.params, '::'),
                item,
                ':',
        );
        await withWorking(this.error, () => HTTP
                .patch(url, item)
                .then(r => {
                  Object.assign(self.rows[self.rows.indexOf(item)], r.data);
                  self.dirty.delete(item);
                  self.dirtyError.delete(item);
                  self.flash(item);
                })
                .catch(function (error) {
                  self.dirtyError.add(item);
                  throw error;
                })
        );
      } else {
        const createForm = this.$refs.createForm;
        if (createForm?.validate) {
          const result = await createForm.validate();
          if (!result.valid) {
            return;
          }
        }
        // new item
        this.createDialogWorking = true;
        this.createDialogError = false;
        this.createDialogSuccess = false;
        this.precreate();
        const url = this.resourcePath(
                this.resourcePath(this.paths.create, this.$route.params, '::'),
                this.createDialogItem,
                ':',
        );
        const r = await withWorking(this.error, () => HTTP.post(url, self.createDialogItem))
        if (r) {
          if (r.status == 201) {
            this.createDialogItem = r.data;
            this.createDialogSuccess = true;
            const l = this.rows.push(r.data);
            this.postcreate(this.rows[l - 1]);
          } else {
            this.postcreate(r, self.createDialogItem);
          }
        }
      }
      this.createDialogWorking = false;
    },
    /** *
     * Briefly highlight a row, to confirm that it was saved.
     */
    flash(item) {
      clearTimeout(this.flashTimers.get(item));
      this.flashing.delete(item);  // restart the animation if the row is still flashing
      this.$nextTick(() => {
        this.flashing.add(item);
        this.flashTimers.set(item, setTimeout(() => this.flashing.delete(item), 1000));
      });
    },
    /** *
     * Close the dialog and clean up state.
     */
    close() {
      this.createDialog = false;
      this.createDialogItem = Object.assign({}, this.itemDefaults());
      this.createDialogIndex = null;
      this.createDialogError = false;
      this.createDialogSuccess = false;
      for (const c in this.columns) {
        this.columns[c].createErrors = [];
      }
    },
    /** *
     * Handle the error e by displaying it to the user.
     * @param e
     */
    async error(ex) {
      this.errors.splice(0, this.errors.length);
      let errors = await digestError(ex, this);
      for (const c in errors) {
        if (this.createDialog && this.columns[c] !== undefined) {
          this.columns[c].createErrors = errors[c];
        } else {
          this.errors.push(...errors[c]);
          this.createDialogError = this.createDialog;
          this.destroyDialogError = this.destroyDialog;
          this.snackbar = !this.createDialog && !this.destroyDialog;
        }
      }
    },
    /** *
     * Converts a URL template with parameters into a URL.
     * All colon-prefixed placeholders, enclosed in braces,
     * (e.g., ":{name}") in p are replaced with a value if
     * obj contains a property with the corresponding name.
     *
     * @param p URL template, like /api/users/:{id}/posts/
     * @param obj An object to take values from, like { id: 23, text: 'foo' }
     * @returns URL, like /api/users/23/posts/
     */
    resourcePath(p, obj, marker) {
      for (const property in obj) {
        if (Object.prototype.hasOwnProperty.call(obj, property)) {
          p = p.replace(`${marker}{${property}}`, obj[property]);
        }
      }
      return p;
    },
    filterSearchableCols (value, search) {
      // TODO only search searchable columns
      return value != null &&
              search != null &&
              typeof value !== 'boolean' &&
              // Objects would match "object" via "[object Object]"; arrays
              // (record contents) are searched as their joined values.
              (typeof value !== 'object' || Array.isArray(value)) &&
              value.toString().toLocaleLowerCase().indexOf(search.toLocaleLowerCase()) !== -1
    },
  },
};
</script>

<style>
.crud-actions {
  align-items: center;
  column-gap: 4px;
  display: flex;
  flex-direction: row;
  justify-content: flex-end;
  white-space: nowrap;
}
.crud-actions .v-btn {
  flex: 0 0 auto;
}
.crud-readonly-value {
  align-items: center;
  display: flex;
  line-height: 1.5;
  min-height: 56px;
  padding: 20px 0 4px;
}
/* a real link, so that it can be opened in a new tab, but looking like the rest
   of the row (App.vue underlines it on hover, like any other link) */
.v-application a.crud-link {
  color: inherit !important;
  text-decoration: none;
}
</style>

<!-- Not scoped: the rows are rendered by the data table, and subclasses such as
     CrudListDomain render this template under their own scope id, so a scope
     attribute would match nothing. The .crud-item row class takes its place. -->
<style>
  tr.crud-item > td {
    vertical-align: top;
  }
  /* If this is on tr instead of td, it doesn't work for the first one */
  tr.crud-item.successFade > td {
    animation: successFade 1s;
  }
  @keyframes successFade {
    from { background-color: forestgreen; }
  }
  tr.crud-item.bg-orange-lighten-5 .button-save .v-icon,
  tr.crud-item.bg-red-lighten-5 .button-save .v-icon {
    color: forestgreen;
  }
  /* App.vue paints fields white, which would cover the row coloring and the
     save flash. In the tables, the row is the background. */
  tr.crud-item .v-field,
  tr.crud-item .v-field--variant-plain,
  tr.crud-item .v-input--disabled .v-field,
  tr.crud-item .v-field--disabled {
    background-color: transparent;
  }
  tbody tr.crud-item--clickable {
    cursor: pointer;
  }
  tbody tr.crud-item:hover > td {
    background-color: rgba(var(--v-theme-on-surface), 0.04);
  }
</style>
