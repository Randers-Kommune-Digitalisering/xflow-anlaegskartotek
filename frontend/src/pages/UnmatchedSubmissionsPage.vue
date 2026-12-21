<script setup>
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const reports = ref([])
const selectedDepartments = ref({})
const loading = ref(false)
const confirmingReportId = ref(null)
const errorMessage = ref('')
const successMessage = ref('')

function roundUrl() {
  return `/api/annual-rounds/${encodeURIComponent(route.params.roundId)}`
}

async function apiRequest(url, options = {}) {
  const response = await fetch(url, options)
  const result = await response.json()

  if (!response.ok) {
    throw new Error(result.error ?? `HTTP ${response.status}`)
  }

  return result
}

async function loadReports() {
  const requestedRoundId = String(route.params.roundId)
  reports.value = []
  selectedDepartments.value = {}
  errorMessage.value = ''
  loading.value = true

  try {
    const result = await apiRequest(`${roundUrl()}/unmatched-submissions`)
    if (requestedRoundId !== String(route.params.roundId)) {
      return
    }

    reports.value = result.reports
    selectedDepartments.value = Object.fromEntries(
      result.reports.map((report) => [
        report.id,
        report.departments.find((department) => department.suggested)
          ?.round_department_id ?? '',
      ]),
    )
  } catch (error) {
    if (requestedRoundId === String(route.params.roundId)) {
      errorMessage.value = error instanceof Error
        ? error.message
        : 'Kunne ikke hente indsendelser uden match.'
    }
  } finally {
    if (requestedRoundId === String(route.params.roundId)) {
      loading.value = false
    }
  }
}

function formatReceivedAt(value) {
  const receivedAt = new Date(value)
  return Number.isNaN(receivedAt.getTime())
    ? value
    : receivedAt.toLocaleString('da-DK')
}

async function confirmReport(report) {
  const roundDepartmentId = selectedDepartments.value[report.id]
  if (!roundDepartmentId || confirmingReportId.value !== null) {
    return
  }

  confirmingReportId.value = report.id
  errorMessage.value = ''
  successMessage.value = ''

  try {
    await apiRequest(
      `/api/xflow-reports/${report.id}/confirm`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          round_department_id: Number(roundDepartmentId),
        }),
      },
    )
    successMessage.value =
      `Indsendelsen fra "${report.institution_name}" er tilknyttet afdelingen.`
    await loadReports()
  } catch (error) {
    errorMessage.value = error instanceof Error
      ? error.message
      : 'Kunne ikke tilknytte indsendelsen til afdelingen.'
  } finally {
    confirmingReportId.value = null
  }
}

watch(
  () => route.params.roundId,
  () => {
    successMessage.value = ''
    loadReports()
  },
  { immediate: true },
)
</script>

<template>
  <section class="unmatched-submissions-page">
    <h2>Indsendelser uden match</h2>
    <p 
      v-if="!loading && !errorMessage && reports.length === 0"
      class="unmatched-empty-state"
      role="status"
    >
      Der er ingen indsendelser uden match for dette regnskabsår.
    </p>
    <p>
      Vælg den afdeling, som hver indsendelse hører til. Når du tilknytter en
      indsendelse til en afdeling, bliver den sendt videre til afdelingens gennemgang.
    </p>

    <p v-if="loading">Henter indsendelser …</p>
    <p v-if="errorMessage" role="alert">{{ errorMessage }}</p>
    <p v-if="successMessage" role="status">{{ successMessage }}</p>

    <div v-else-if="reports.length" class="unmatched-submission-list">
      <article
        v-for="report in reports"
        :key="report.id"
        class="unmatched-submission card card--muted"lige
      >
        <h3>{{ report.institution_name }}</h3>
        <p>Modtaget {{ formatReceivedAt(report.received_at) }}</p>
        <p
          v-if="report.departments.find((department) => department.suggested)"
          class="unmatched-submission__suggestion"
        >
          Navnet matcher præcist med et afdelingsnavn. Kontrollér forslaget,
          før du tilknytter indsendelsen.
        </p>

        <div class="unmatched-submission__actions button-group">
          <label :for="`department-${report.id}`">
            Vælg afdeling
            <select
              :id="`department-${report.id}`"
              v-model="selectedDepartments[report.id]"
              :disabled="report.departments.length === 0
                || confirmingReportId !== null"
            >
              <option value="">Vælg afdeling …</option>
              <option
                v-for="department in report.departments"
                :key="department.round_department_id"
                :value="department.round_department_id"
              >
                {{ department.name }}
                {{ department.suggested ? '(navnet matcher)' : '' }}
              </option>
            </select>
          </label>
          <button
            type="button"
            :disabled="!selectedDepartments[report.id]
              || confirmingReportId !== null"
            @click="confirmReport(report)"
          >
            {{
              confirmingReportId === report.id
                ? 'Tilknytter …'
                : 'Tilknyt afdeling'
            }}
          </button>
        </div>
        <p v-if="report.departments.length === 0">
          Der er ingen afdelinger at vælge i dette regnskabsår.
        </p>
      </article>
    </div>
  </section>
</template>

<style scoped>
.unmatched-submission-list {
  display: grid;
  gap: var(--space-3);
  margin: var(--space-4) 0 var(--space-6);
}

.unmatched-submission {
  padding: var(--space-4);
}

.unmatched-submission h3 {
  margin: 0 0 var(--space-1-5);
  color: var(--color-heading);
  font-size: var(--font-size-lg);
}

.unmatched-submission p {
  margin: var(--space-1) 0;
  color: var(--color-muted);
}

.unmatched-submission__actions {
  align-items: flex-end;
  gap: var(--space-2-5);
  margin-top: var(--space-3-5);
}

.unmatched-submission__actions label {
  display: grid;
  gap: var(--space-1-25);
  min-width: min(100%, 320px);
  color: var(--color-heading);
  font-size: var(--font-size-base);
  font-weight: 600;
}

.unmatched-submission__actions select {
  width: 100%;
}

.unmatched-submission__suggestion {
  color: var(--color-success);
  font-size: var(--font-size-sm);
  font-weight: 600;
}

.unmatched-empty-state {
  margin: var(--space-4) 0;
  padding: var(--space-3-5) var(--space-4);
  border: 1px solid var(--color-success-border);
  border-radius: var(--radius-lg);
  background: var(--color-success-surface);
  color: var(--color-success);
}
</style>
