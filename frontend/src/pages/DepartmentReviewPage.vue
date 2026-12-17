<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const changes = ref([])
const department = ref(null)
const loading = ref(false)
const errorMessage = ref('')
const message = ref('')
const savingId = ref(null)
const editingId = ref(null)
const editForm = ref({})
const showCreateForm = ref(false)
const createForm = ref(emptyChangeForm())
const comments = ref({})
const commentId = ref(null)
const historyId = ref(null)
const history = ref([])
const contactEditor = ref(null)
const contactForm = ref({ name: '', email: '' })
const savingContact = ref(false)
const completingDepartment = ref(false)
const contactMessage = ref('')
const contactError = ref('')

const categoryTypes = {
  Ejendom: [
    { value: 'acquisition', label: 'Anskaffelse' },
    { value: 'disposal', label: 'Afhændelse' },
    { value: 'improvement', label: 'Forbedring' },
  ],
  'Teknisk anlæg': [
    { value: 'acquisition', label: 'Anskaffelse' },
    { value: 'disposal', label: 'Afhændelse' },
  ],
  Inventar: [
    { value: 'acquisition', label: 'Anskaffelse' },
    { value: 'disposal', label: 'Afhændelse' },
  ],
  Leasing: [
    { value: 'lease_agreement', label: 'Indgået leasingaftale' },
    { value: 'lease_termination', label: 'Opsagt leasingaftale' },
  ],
}

const categories = Object.keys(categoryTypes)
const amountFormatter = new Intl.NumberFormat('da-DK', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})
const departmentName = computed(
  () => department.value?.name
    ?? changes.value[0]?.department
    ?? 'Afdelingens Ændringer',
)
const canCompleteDepartment = computed(
  () => !loading.value
    && changes.value.length === 0
    && department.value?.status !== 'completed'
    && (
      department.value?.status === 'answered'
      || department.value?.handling_method === 'meeting'
    ),
)

function emptyChangeForm() {
  return {
    change_type: 'acquisition',
    category: 'Ejendom',
    description: '',
    voucher_number: '',
    change_date: '',
    amount: '',
    notes: '',
    contact_name: '',
    contact_phone: '',
  }
}

function roundUrl() {
  return `/api/annual-rounds/${route.params.roundId}`
}

async function apiRequest(url, options = {}) {
  const response = await fetch(url, options)
  const result = await response.json()

  if (!response.ok) {
    throw new Error(result.error ?? `HTTP ${response.status}`)
  }

  return result
}

function openContactEditor(contact = null) {
  contactEditor.value = contact
    ? { mode: 'edit', contactId: contact.id }
    : { mode: 'add' }
  contactForm.value = contact
    ? { name: contact.name, email: contact.email }
    : { name: '', email: '' }
  contactMessage.value = ''
  contactError.value = ''
}

function closeContactEditor() {
  contactEditor.value = null
  contactForm.value = { name: '', email: '' }
}

async function saveContact() {
  const departmentId = department.value?.department_id
  const editor = contactEditor.value

  if (!departmentId || !editor || savingContact.value) {
    return
  }

  savingContact.value = true
  contactMessage.value = ''
  contactError.value = ''

  const isEditing = editor.mode === 'edit'
  const url = isEditing
    ? `/api/contacts/${editor.contactId}`
    : `/api/departments/${departmentId}/contacts`

  try {
    const result = await apiRequest(url, {
      method: isEditing ? 'PATCH' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(contactForm.value),
    })

    closeContactEditor()
    contactMessage.value = isEditing
      ? 'Kontaktoplysningerne er opdateret for alle afdelinger, der deler kontakten.'
      : result.created
        ? 'Kontaktpersonen er tilføjet til afdelingen.'
        : 'Den eksisterende kontaktperson er tilknyttet afdelingen.'
    await loadChanges()
  } catch (error) {
    contactError.value =
      error instanceof Error ? error.message : 'Kunne ikke gemme kontaktpersonen.'
  } finally {
    savingContact.value = false
  }
}

async function removeContact(contact) {
  const departmentId = department.value?.department_id
  if (!departmentId || savingContact.value) {
    return
  }

  const confirmed = window.confirm(
    `Fjern ${contact.name} fra ${departmentName.value}? Kontakten fjernes ikke fra andre afdelinger.`,
  )
  if (!confirmed) {
    return
  }

  savingContact.value = true
  contactMessage.value = ''
  contactError.value = ''

  try {
    await apiRequest(
      `/api/departments/${departmentId}/contacts/${contact.id}`,
      { method: 'DELETE' },
    )
    contactMessage.value = 'Kontaktpersonen er fjernet fra afdelingen.'
    await loadChanges()
  } catch (error) {
    contactError.value =
      error instanceof Error ? error.message : 'Kunne ikke fjerne kontaktpersonen.'
  } finally {
    savingContact.value = false
  }
}

async function completeDepartment() {
  const roundDepartmentId = department.value?.round_department_id
  if (
    !roundDepartmentId
    || !canCompleteDepartment.value
    || completingDepartment.value
  ) {
    return
  }

  completingDepartment.value = true
  message.value = ''
  errorMessage.value = ''

  try {
    const result = await apiRequest(
      `${roundUrl()}/departments/${roundDepartmentId}/complete`,
      { method: 'POST' },
    )
    department.value.status = result.status
    message.value = 'Afdelingen er markeret som færdiggjort.'
  } catch (error) {
    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Kunne ikke færdigmelde afdelingen.'
  } finally {
    completingDepartment.value = false
  }
}

async function loadChanges() {
  const requestedRoundId = String(route.params.roundId)
  const requestedDepartmentId = String(route.params.roundDepartmentId)
  loading.value = true
  errorMessage.value = ''

  try {
    const [changeResult, departmentResult] = await Promise.all([
      apiRequest(`${roundUrl()}/reported-changes`),
      apiRequest(`${roundUrl()}/departments`),
    ])

    if (
      requestedRoundId !== String(route.params.roundId)
      || requestedDepartmentId !== String(route.params.roundDepartmentId)
    ) {
      return
    }

    changes.value = changeResult.changes.filter(
      (change) => String(change.round_department_id)
        === requestedDepartmentId,
    )
    department.value = departmentResult.departments.find(
      (item) => String(item.round_department_id) === requestedDepartmentId,
    ) ?? null
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : 'Kunne ikke hente afdelingens data.'
  } finally {
    if (
      requestedRoundId === String(route.params.roundId)
      && requestedDepartmentId === String(route.params.roundDepartmentId)
    ) {
      loading.value = false
    }
  }
}

function typesFor(category) {
  return categoryTypes[category] ?? []
}

function onCategoryChange(form) {
  const availableTypes = typesFor(form.category)
  if (!availableTypes.some((type) => type.value === form.change_type)) {
    form.change_type = availableTypes[0]?.value ?? ''
  }
}

function categoryFor(change) {
  const firstLine = (change.notes ?? '').split(/\r?\n/, 1)[0]
  if (categories.includes(firstLine)) {
    return firstLine
  }
  if (change.change_type.startsWith('lease_')) {
    return 'Leasing'
  }
  return 'Ejendom'
}

function typeLabel(value) {
  for (const types of Object.values(categoryTypes)) {
    const match = types.find((type) => type.value === value)
    if (match) {
      return match.label
    }
  }
  return value
}

function statusLabel(status) {
  return {
    pending: 'Afventer',
    approved: 'Godkendt',
    rejected: 'Afvist',
    needs_clarification: 'Kræver afklaring',
  }[status] ?? status
}

function startEditing(change) {
  const noteLines = (change.notes ?? '').split(/\r?\n/)
  const category = categoryFor(change)
  editForm.value = {
    change_type: change.change_type,
    category,
    description: change.description ?? '',
    voucher_number: change.voucher_number ?? '',
    change_date: change.change_date ?? '',
    amount: change.amount ?? '',
    notes: categories.includes(noteLines[0])
      ? noteLines.slice(1).join('\n')
      : change.notes ?? '',
  }
  editingId.value = change.id
  message.value = ''
  errorMessage.value = ''
}

async function createChange() {
  if (!createForm.value.description.trim()) {
    errorMessage.value = 'Beskrivelse skal udfyldes.'
    return
  }

  savingId.value = 'new'
  message.value = ''
  errorMessage.value = ''

  try {
    await apiRequest(`${roundUrl()}/reported-changes`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        round_department_id: Number(route.params.roundDepartmentId),
        ...createForm.value,
      }),
    })

    showCreateForm.value = false
    createForm.value = emptyChangeForm()
    message.value = 'Rækken er oprettet og afventer godkendelse.'
    await loadChanges()
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : 'Kunne ikke oprette rækken.'
  } finally {
    savingId.value = null
  }
}

async function saveEdit(change) {
  if (!editForm.value.description.trim()) {
    errorMessage.value = 'Beskrivelse skal udfyldes.'
    return
  }

  savingId.value = change.id
  message.value = ''
  errorMessage.value = ''

  try {
    await apiRequest(
      `${roundUrl()}/reported-changes/${change.id}`,
      {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(editForm.value),
      },
    )

    editingId.value = null
    message.value = 'Rækken er rettet og afventer nu godkendelse.'
    await loadChanges()
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : 'Kunne ikke gemme rettelsen.'
  } finally {
    savingId.value = null
  }
}

async function reviewChange(change, status) {
  savingId.value = change.id
  message.value = ''
  errorMessage.value = ''

  try {
    await apiRequest(
      `${roundUrl()}/reported-changes/${change.id}/review`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          status,
          comment: comments.value[change.id] ?? '',
        }),
      },
    )

    message.value = `Rækken er sat som ${statusLabel(status).toLowerCase()}.`
    await loadChanges()
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : 'Kunne ikke gemme beslutningen.'
  } finally {
    savingId.value = null
  }
}

function toggleComment(change) {
  commentId.value = commentId.value === change.id ? null : change.id
}

async function toggleHistory(change) {
  if (historyId.value === change.id) {
    historyId.value = null
    return
  }

  errorMessage.value = ''
  try {
    const result = await apiRequest(
      `${roundUrl()}/reported-changes/${change.id}/review`,
    )
    history.value = result.reviews
    historyId.value = change.id
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : 'Kunne ikke hente historikken.'
  }
}

function formatTime(value) {
  return new Date(value).toLocaleString('da-DK')
}

function formatAmount(value) {
  if (value === null || value === undefined || value === '') {
    return '—'
  }

  const amount = Number(value)
  return Number.isFinite(amount) ? amountFormatter.format(amount) : String(value)
}

function formatSnapshot(values) {
  if (!values) {
    return '—'
  }

  return JSON.stringify({
    ...values,
    amount: formatAmount(values.amount),
  }, null, 2)
}

watch(
  () => [route.params.roundId, route.params.roundDepartmentId],
  loadChanges,
  { immediate: true },
)
</script>

<template>
  <section class="department-review-page">
    <header class="department-review-heading">
      <div>
        <h2>{{ departmentName }}</h2>
        <p>Gennemgå, ret eller tilføj afdelingens Ændringer.</p>
      </div>
    </header>

    <aside class="department-review-contacts">
      <div class="department-review-contacts__heading button-group">
        <strong>Kontaktpersoner</strong>
        <button
          class="action-button action-button--secondary"
          type="button"
          :disabled="savingContact || !department"
          @click="openContactEditor()"
        >
          Tilføj kontakt
        </button>
      </div>
      <p class="department-review-contacts__note">
        Her ses kontaktpersonerne for afdelingen. Du kan fjerne, redigere eller tilføje nye kontakter.
      </p>
      <div v-if="department?.contacts?.length" class="contact-chip-list">
        <div
          v-for="contact in department.contacts"
          :key="contact.id"
          class="contact-chip"
        >
          <template
            v-if="contactEditor?.mode === 'edit'
              && contactEditor.contactId === contact.id"
          >
            <form class="contact-editor" @submit.prevent="saveContact">
              <label>
                Navn
                <input v-model="contactForm.name" maxlength="150" required>
              </label>
              <label>
                E-mail
                <input
                  v-model="contactForm.email"
                  type="email"
                  maxlength="255"
                  required
                >
              </label>
              <div class="contact-editor__actions button-group">
                <button
                  class="action-button action-button--primary"
                  type="submit"
                  :disabled="savingContact"
                >
                  Gem
                </button>
                <button
                  class="action-button action-button--secondary"
                  type="button"
                  :disabled="savingContact"
                  @click="closeContactEditor"
                >
                  Annullér
                </button>
              </div>
            </form>
          </template>
          <template v-else>
            <span>{{ contact.name }}</span>
            <a :href="`mailto:${contact.email}`">{{ contact.email }}</a>
            <div class="contact-chip__actions button-group">
              <button
                class="action-button action-button--secondary"
                type="button"
                :disabled="savingContact"
                @click="openContactEditor(contact)"
              >
                Redigér
              </button>
              <button
                class="action-button action-button--secondary"
                type="button"
                :disabled="savingContact"
                @click="removeContact(contact)"
              >
                Fjern fra afdeling
              </button>
            </div>
          </template>
        </div>
      </div>
      <span v-else>Ingen aktive kontaktpersoner registreret.</span>

      <form
        v-if="contactEditor?.mode === 'add'"
        class="contact-editor"
        @submit.prevent="saveContact"
      >
        <label>
          Navn
          <input v-model="contactForm.name" maxlength="150" required>
        </label>
        <label>
          E-mail
          <input
            v-model="contactForm.email"
            type="email"
            maxlength="255"
            required
          >
        </label>
        <p class="department-review-contacts__note">
        </p>
        <div class="contact-editor__actions button-group">
          <button
            class="action-button action-button--primary"
            type="submit"
            :disabled="savingContact"
          >
            Tilføj
          </button>
          <button
            class="action-button action-button--secondary"
            type="button"
            :disabled="savingContact"
            @click="closeContactEditor"
          >
            Annullér
          </button>
        </div>
      </form>
    </aside>

    <div class="department-review-actions button-group">
      <button
        class="action-button action-button--primary"
        type="button"
        @click="showCreateForm = !showCreateForm"
      >
        {{ showCreateForm ? 'Luk ny række' : 'Tilføj række' }}
      </button>
    </div>

    <p v-if="loading">Henter rækker …</p>
    <p v-if="message" role="status">{{ message }}</p>
    <p v-if="errorMessage" role="alert">{{ errorMessage }}</p>
    <p v-if="contactMessage" role="status">{{ contactMessage }}</p>
    <p v-if="contactError" role="alert">{{ contactError }}</p>
    <p v-if="!loading && changes.length === 0 && !showCreateForm">
      Der er ingen indberettede rækker for afdelingen.
    </p>
    <div
      v-if="!loading && (canCompleteDepartment || (
        changes.length === 0 && department?.status === 'completed'
      ))"
      class="department-completion"
    >
      <span v-if="department.status === 'completed'" class="status-badge status-badge--approved">
        Afdelingen er færdiggjort
      </span>
      <template v-else>
        <p>
          Der er ingen ændringer at gennemgå. Færdigmelding ændrer ikke
          indberetningens modtagelsesstatus.
        </p>
        <button
          class="action-button action-button--primary"
          type="button"
          :disabled="completingDepartment"
          @click="completeDepartment"
        >
          {{ completingDepartment ? 'Gemmer …' : 'Markér afdeling som færdiggjort' }}
        </button>
      </template>
    </div>

    <div v-if="changes.length || showCreateForm" class="review-table-scroll">
      <table class="review-table">
        <thead>
          <tr>
            <th>Kategori</th>
            <th>Type</th>
            <th class="review-table__description">Beskrivelse</th>
            <th>Bilagsnr.</th>
            <th class="review-table__date">Dato</th>
            <th>Beløb</th>
            <th>Status</th>
            <th>Handlinger</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="showCreateForm" class="review-table__edit-row">
            <td>
              <select
                v-model="createForm.category"
                aria-label="Kategori"
                @change="onCategoryChange(createForm)"
              >
                <option v-for="category in categories" :key="category">
                  {{ category }}
                </option>
              </select>
            </td>
            <td>
              <select v-model="createForm.change_type" aria-label="Type">
                <option
                  v-for="type in typesFor(createForm.category)"
                  :key="type.value"
                  :value="type.value"
                >
                  {{ type.label }}
                </option>
              </select>
            </td>
            <td class="review-table__description">
              <input
                v-model="createForm.description"
                aria-label="Beskrivelse"
                placeholder="Beskrivelse"
              >
              <textarea
                v-model="createForm.notes"
                aria-label="Noter"
                placeholder="Noter"
                rows="2"
              />
              <input
                v-model="createForm.contact_name"
                aria-label="Udfyldt af"
                placeholder="Kontaktperson (valgfrit)"
                maxlength="150"
              >
              <input
                v-model="createForm.contact_phone"
                aria-label="Telefon"
                placeholder="Telefon (valgfrit)"
                type="tel"
                maxlength="50"
              >
            </td>
            <td>
              <input
                v-model="createForm.voucher_number"
                aria-label="Bilagsnummer"
              >
            </td>
            <td class="review-table__date">
              <input
                v-model="createForm.change_date"
                aria-label="Dato"
                type="date"
              >
            </td>
            <td>
              <input
                v-model="createForm.amount"
                aria-label="Beløb"
                type="number"
                min="0"
                step="0.01"
              >
            </td>
            <td><span class="status-badge status-badge--pending">Afventer</span></td>
            <td class="review-table__actions">
              <button
                class="action-button action-button--primary"
                type="button"
                :disabled="savingId !== null"
                @click="createChange"
              >
                Gem
              </button>
              <button
                class="action-button action-button--secondary"
                type="button"
                :disabled="savingId !== null"
                @click="showCreateForm = false"
              >
                Annullér
              </button>
            </td>
          </tr>

          <template v-for="change in changes" :key="change.id">
            <tr :class="{ 'review-table__edit-row': editingId === change.id }">
              <td v-if="editingId === change.id">
                <select
                  v-model="editForm.category"
                  aria-label="Kategori"
                  @change="onCategoryChange(editForm)"
                >
                  <option v-for="category in categories" :key="category">
                    {{ category }}
                  </option>
                </select>
              </td>
              <td v-else>{{ categoryFor(change) }}</td>

              <td v-if="editingId === change.id">
                <select v-model="editForm.change_type" aria-label="Type">
                  <option
                    v-for="type in typesFor(editForm.category)"
                    :key="type.value"
                    :value="type.value"
                  >
                    {{ type.label }}
                  </option>
                </select>
              </td>
              <td v-else>{{ typeLabel(change.change_type) }}</td>

              <td
                v-if="editingId === change.id"
                class="review-table__description"
              >
                <input
                  v-model="editForm.description"
                  aria-label="Beskrivelse"
                >
                <textarea
                  v-model="editForm.notes"
                  aria-label="Noter"
                  placeholder="Noter"
                  rows="2"
                />
              </td>
              <td v-else class="review-table__description">
                {{ change.description }}
              </td>

              <td v-if="editingId === change.id">
                <input
                  v-model="editForm.voucher_number"
                  aria-label="Bilagsnummer"
                >
              </td>
              <td v-else>{{ change.voucher_number || '—' }}</td>

              <td
                v-if="editingId === change.id"
                class="review-table__date"
              >
                <input
                  v-model="editForm.change_date"
                  aria-label="Dato"
                  type="date"
                >
              </td>
              <td v-else class="review-table__date">
                {{ change.change_date || '—' }}
              </td>

              <td v-if="editingId === change.id">
                <input
                  v-model="editForm.amount"
                  aria-label="Beløb"
                  type="number"
                  min="0"
                  step="0.01"
                >
              </td>
              <td v-else>{{ formatAmount(change.amount) }}</td>

              <td>
                <span
                  class="status-badge"
                  :class="`status-badge--${change.approval_status}`"
                >
                  {{ editingId === change.id ? 'Afventer efter rettelse' : statusLabel(change.approval_status) }}
                </span>
              </td>

              <td class="review-table__actions">
                <template v-if="editingId === change.id">
                  <div class="review-table__action-group button-group">
                    <button
                      class="action-button action-button--primary"
                      type="button"
                      :disabled="savingId !== null"
                      @click="saveEdit(change)"
                    >
                      Gem
                    </button>
                    <button
                      class="action-button action-button--secondary"
                      type="button"
                      :disabled="savingId !== null"
                      @click="editingId = null"
                    >
                      Annullér
                    </button>
                  </div>
                </template>
                <template v-else>
                  <div class="review-table__action-group button-group">
                    <button
                      class="action-button action-button--secondary"
                      type="button"
                      :disabled="savingId !== null"
                      @click="startEditing(change)"
                    >
                      Ret
                    </button>
                    <button
                      class="action-button action-button--approve"
                      type="button"
                      :disabled="savingId !== null"
                      @click="reviewChange(change, 'approved')"
                    >
                      Godkend
                    </button>
                    <button
                      class="action-button action-button--reject"
                      type="button"
                      :disabled="savingId !== null"
                      @click="reviewChange(change, 'rejected')"
                    >
                      Afvis
                    </button>
                    <button
                      class="action-button action-button--clarify"
                      type="button"
                      :disabled="savingId !== null"
                      @click="reviewChange(change, 'needs_clarification')"
                    >
                      Kræver afklaring
                    </button>
                    <button
                      class="action-button action-button--secondary"
                      type="button"
                      :disabled="savingId !== null"
                      @click="toggleHistory(change)"
                    >
                      {{ historyId === change.id ? 'Luk historik' : 'Vis historik' }}
                    </button>
                    <button
                      class="action-button action-button--secondary"
                      type="button"
                      :disabled="savingId !== null"
                      @click="toggleComment(change)"
                    >
                      {{ commentId === change.id ? 'Luk kommentar' : comments[change.id]?.trim() ? 'Rediger kommentar' : 'Tilføj kommentar' }}
                    </button>
                  </div>
                </template>
              </td>
            </tr>

            <tr
              v-if="commentId === change.id"
              class="review-comment-row"
            >
              <td colspan="8">
                <label>
                  Kommentar (valgfri) — fx hvis der mangler en leasingkontrakt
                  <textarea
                    v-model="comments[change.id]"
                    rows="2"
                    aria-label="Valgfri kommentar til review"
                    placeholder="Skriv en kommentar til historikken"
                  />
                </label>
              </td>
            </tr>

            <tr v-if="historyId === change.id" class="review-history-row">
              <td colspan="8">
                <h3>Historik for {{ change.description }}</h3>
                <p v-if="history.length === 0">Der er ingen historik endnu.</p>
                <div
                  v-for="(entry, index) in history"
                  :key="`${entry.created_at}-${index}`"
                  class="review-history-entry"
                >
                  <strong>{{ formatTime(entry.created_at) }}</strong>
                  <span>
                    {{ statusLabel(entry.previous_status) }}
                    →
                    {{ statusLabel(entry.new_status) }}
                  </span>
                  <span v-if="entry.comment">{{ entry.comment }}</span>
                  <details v-if="entry.previous_values || entry.new_values">
                    <summary>Vis ændrede værdier</summary>
                    <div class="review-history-values">
                      <div>
                        <strong>Før</strong>
                        <pre>{{ formatSnapshot(entry.previous_values) }}</pre>
                      </div>
                      <div>
                        <strong>Efter</strong>
                        <pre>{{ formatSnapshot(entry.new_values) }}</pre>
                      </div>
                    </div>
                  </details>
                </div>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
  </section>
</template>
