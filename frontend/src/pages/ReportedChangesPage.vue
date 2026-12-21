<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const changes = ref([])
const unmatchedSubmissionCount = ref(null)
const unmatchedSubmissionError = ref('')
const loading = ref(false)
const downloading = ref(false)
const savingId = ref(null)
const editingId = ref(null)
const editForm = ref({})
const message = ref('')
const errorMessage = ref('')
const downloadError = ref('')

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
const approvedChanges = computed(
  () => changes.value.filter((change) => change.approval_status === 'approved'),
)
const amountFormatter = new Intl.NumberFormat('da-DK', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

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

async function loadChanges() {
  const requestedRoundId = String(route.params.roundId)
  loading.value = true
  errorMessage.value = ''

  try {
    const result = await apiRequest(`${roundUrl()}/reported-changes`)
    if (requestedRoundId === String(route.params.roundId)) {
      changes.value = result.changes
    }
  } catch (error) {
    if (requestedRoundId === String(route.params.roundId)) {
      errorMessage.value = error instanceof Error
        ? error.message
        : 'Kunne ikke hente ændringerne.'
    }
  } finally {
    if (requestedRoundId === String(route.params.roundId)) {
      loading.value = false
    }
  }
}

async function loadUnmatchedSubmissionCount() {
  const requestedRoundId = String(route.params.roundId)
  unmatchedSubmissionCount.value = null
  unmatchedSubmissionError.value = ''

  try {
    const result = await apiRequest(
      `${roundUrl()}/unmatched-submissions/count`,
    )
    if (requestedRoundId === String(route.params.roundId)) {
      unmatchedSubmissionCount.value = result.count
    }
  } catch (error) {
    if (requestedRoundId === String(route.params.roundId)) {
      unmatchedSubmissionError.value = error instanceof Error
        ? error.message
        : 'Kunne ikke kontrollere indsendelser uden match.'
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
    message.value = 'Rækken er rettet og afventer nu godkendelse igen.'
    await loadChanges()
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : 'Kunne ikke gemme rettelsen.'
  } finally {
    savingId.value = null
  }
}

function formatAmount(value) {
  if (value === null || value === undefined || value === '') {
    return '—'
  }

  const amount = Number(value)
  return Number.isFinite(amount) ? amountFormatter.format(amount) : String(value)
}

async function downloadApprovedChanges() {
  if (downloading.value) {
    return
  }

  downloading.value = true
  downloadError.value = ''

  try {
    const response = await fetch(
      `${roundUrl()}/approved-changes.xlsx`,
    )

    if (!response.ok) {
      let error = `Kunne ikke hente Excel-eksporten (HTTP ${response.status}).`
      if (response.headers.get('content-type')?.includes('application/json')) {
        const result = await response.json()
        if (typeof result.error === 'string') {
          error = result.error
        }
      }
      throw new Error(error)
    }

    const blob = await response.blob()
    const objectUrl = URL.createObjectURL(blob)
    const link = document.createElement('a')
    const filename = response.headers
      .get('Content-Disposition')
      ?.match(/filename="([^"]+)"/i)?.[1]

    link.href = objectUrl
    link.download = filename
      ?? `godkendte-aendringer-${route.params.roundId}.xlsx`
    document.body.append(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0)
  } catch (error) {
    downloadError.value = error instanceof Error
      ? error.message
      : 'Kunne ikke hente Excel-eksporten.'
  } finally {
    downloading.value = false
  }
}

watch(
  () => route.params.roundId,
  () => {
    loadChanges()
    loadUnmatchedSubmissionCount()
  },
  { immediate: true },
)
</script>

<template>
  <section class="reported-changes-page">
    <h2>Ændringer</h2>
    <p v-if="unmatchedSubmissionError" role="alert">
      Kunne ikke kontrollere, om der er indsendelser uden match.
    </p>
    <aside
      v-else-if="unmatchedSubmissionCount > 0"
      class="unmatched-submissions-warning"
      role="status"
    >
      <span>
        Der er {{ unmatchedSubmissionCount }}
        {{ unmatchedSubmissionCount === 1 ? 'indsendelse' : 'indsendelser' }}
        uden match. De vises ikke i ændringsoversigten, før de er tilknyttet
        en afdeling.
      </span>
      <RouterLink
        :to="{
          name: 'annual-round-unmatched-submissions',
          params: { roundId: route.params.roundId },
        }"
      >
        Gå til Indsendelser uden match
      </RouterLink>
    </aside>
    <div class="reported-changes-export card card--muted">
      <div>
        <h3>Excel-rapport</h3>
        <p>
          Hent godkendte ændringer for alle afdelinger i regnskabsåret.
          Rapporten indeholder kontaktpersonens navn og telefonnummer,
          hvis oplysningerne er tilgængelige.
        </p>
      </div>
      <button
        type="button"
        :disabled="downloading"
        @click="downloadApprovedChanges"
      >
        {{ downloading ? 'Henter Excel-fil …' : 'Download Excel-rapport' }}
      </button>
    </div>
    <p v-if="downloadError" role="alert">{{ downloadError }}</p>
    <p v-if="message" role="status">{{ message }}</p>
    <p v-if="errorMessage" role="alert">{{ errorMessage }}</p>
    <p v-if="loading">Henter godkendte ændringer …</p>
    <p v-else-if="!errorMessage && approvedChanges.length === 0">
      Der er ingen godkendte ændringer i regnskabsåret.
    </p>

    <div v-if="approvedChanges.length" class="review-table-scroll">
      <table class="review-table">
        <thead>
          <tr>
            <th>Afdeling</th>
            <th>Kontaktperson</th>
            <th>Telefon</th>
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
          <tr
            v-for="change in approvedChanges"
            :key="change.id"
            :class="{ 'review-table__edit-row': editingId === change.id }"
          >
            <td>{{ change.department }}</td>
            <td>{{ change.contact_name || '—' }}</td>
            <td>{{ change.contact_phone || '—' }}</td>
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
                :class="editingId === change.id
                  ? 'status-badge--pending'
                  : 'status-badge--approved'"
              >
                {{ editingId === change.id ? 'Afventer efter rettelse' : 'Godkendt' }}
              </span>
            </td>

            <td class="review-table__actions">
              <div class="review-table__action-group button-group">
                <template v-if="editingId === change.id">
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
                </template>


                <button
                  v-else
                  class="action-button action-button--secondary"
                  type="button"
                  :disabled="savingId !== null || editingId !== null"
                  @click="startEditing(change)"
                >
                  Ret
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.unmatched-submissions-warning {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: var(--space-2-5) var(--space-4);
  margin: 0 0 var(--space-5);
  padding: var(--space-3-5) var(--space-4);
  border: 1px solid var(--color-warning-border);
  border-radius: var(--radius-lg);
  background: var(--color-warning-surface);
  color: var(--color-warning-dark);
}

.unmatched-submissions-warning a {
  color: var(--color-warning-dark);
  font-weight: 600;
}

.reported-changes-export {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: var(--space-4);
  padding: var(--space-4-5);
  margin-bottom: var(--space-3);
}

.reported-changes-export h3 {
  margin: 0;
  color: var(--color-heading);
  font-size: var(--font-size-md);
}

.reported-changes-export p {
  margin: var(--space-1-5) 0 0;
  color: var(--color-muted);
}

.review-table td.review-table__actions {
  width: 1%;
  min-width: 0;
  vertical-align: nowrap;
}
</style>
