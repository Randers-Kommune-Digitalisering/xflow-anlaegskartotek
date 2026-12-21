<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const overview = ref(null)
const emailPreview = ref(null)
const selectedDepartmentId = ref('')
const loading = ref(false)
const sending = ref(false)
const errorMessage = ref('')
const sendMessage = ref('')
const sendResults = ref([])

const departments = computed(() => overview.value?.departments ?? [])
const departmentsMissingInvites = computed(
  () => departments.value.filter((department) => department.status === 'ready'),
)
const departmentsAlreadySent = computed(
  () => departments.value.filter((department) => department.status === 'already_sent'),
)
const departmentsWithoutContacts = computed(
  () => departments.value.filter((department) => department.status === 'no_contacts'),
)
const previewDepartments = computed(
  () => departments.value.filter((department) => department.status !== 'no_contacts'),
)
const canSend = computed(
  () => overview.value?.ready
    && overview.value.recipient_count > 0
    && !loading.value
    && !sending.value,
)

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

function blockerLabel(blocker) {
  return {
    'Annual round is not active':
      'Regnskabsåret er afsluttet eller en kladde. Aktivér det fra forsiden "Regnskabsår" først.',
    'Annual round start date not set':
      'Der mangler en startdato for regnskabsåret.',
    'Annual round deadline not set': 'Der mangler en frist for regnskabsåret.',
    'Annual round has no active asset import':
      'Der er ikke valgt en aktiv import af anlægskartoteket.',
    'Annual round has no completed active import':
      'Den aktive import af anlægskartoteket er ikke færdigbehandlet.',
  }[blocker] ?? blocker
}

function departmentStatusLabel(status) {
  if (status === 'ready' && !overview.value?.ready) {
    return 'Afventer klargørelse'
  }

  return {
    ready: 'Klar til udsendelse',
    already_sent: 'Allerede sendt',
    no_contacts: 'Mangler kontaktperson',
  }[status] ?? status
}

function sendStatusLabel(status) {
  return {
    sent: 'Sendt',
    failed: 'Fejlet',
    'partial failure': 'Delvist sendt',
    already_sent: 'Allerede sendt',
  }[status] ?? status
}

function sendErrorLabel(error) {
  return error === 'No active contacts for department'
    ? 'Ingen aktive kontaktpersoner.'
    : error
}

async function loadOverview() {
  const requestedRoundId = String(route.params.roundId)
  overview.value = null
  emailPreview.value = null
  selectedDepartmentId.value = ''
  errorMessage.value = ''
  loading.value = true

  try {
    const result = await apiRequest(
      `${roundUrl()}/xflow-invitations/preview`,
    )
    if (requestedRoundId !== String(route.params.roundId)) {
      return
    }

    overview.value = result
    emailPreview.value = result.preview
    selectedDepartmentId.value = result.preview?.round_department_id
      ?? result.departments.find(
        (department) => department.status !== 'no_contacts',
      )?.round_department_id
      ?? ''
  } catch (error) {
    if (requestedRoundId === String(route.params.roundId)) {
      errorMessage.value = error instanceof Error
        ? error.message
        : 'Kunne ikke hente oplysninger om mailudsendelsen.'
    }
  } finally {
    if (requestedRoundId === String(route.params.roundId)) {
      loading.value = false
    }
  }
}

async function loadEmailPreview() {
  const requestedRoundId = String(route.params.roundId)
  const roundDepartmentId = selectedDepartmentId.value
  const isCurrentSelection = () =>
    requestedRoundId === String(route.params.roundId)
    && String(roundDepartmentId) === String(selectedDepartmentId.value)

  emailPreview.value = null
  if (!roundDepartmentId) {
    return
  }

  errorMessage.value = ''
  try {
    const result = await apiRequest(
      `${roundUrl()}/xflow-invitations/preview` +
      `?round_department_id=${encodeURIComponent(roundDepartmentId)}`,
    )
    if (isCurrentSelection()) {
      emailPreview.value = result.preview
    }
  } catch (error) {
    if (isCurrentSelection()) {
      errorMessage.value = error instanceof Error
        ? error.message
        : 'Kunne ikke hente forhåndsvisningen af mailen.'
    }
  }
}

async function sendInvitations() {
  if (!canSend.value) {
    return
  }

  const confirmed = window.confirm(
    `Send invitationer til ${overview.value.department_count} afdelinger ` +
    `(${overview.value.recipient_count} modtagere)?`,
  )
  if (!confirmed) {
    return
  }

  sending.value = true
  errorMessage.value = ''
  sendMessage.value = ''

  try {
    const result = await apiRequest(
      `${roundUrl()}/xflow-invitations`,
      { method: 'POST' },
    )
    const departmentNames = new Map(
      departments.value.map((department) => [
        department.round_department_id,
        department.name,
      ]),
    )
    sendResults.value = result.departments.map((department) => ({
      ...department,
      name: departmentNames.get(department.round_department_id)
        ?? `Afdeling ${department.round_department_id}`,
    }))
    sendMessage.value =
      `Udsendelsen er færdig: ${result.sent} mails sendt, ` +
      `${result.failed} fejlede.`
    await loadOverview()
  } catch (error) {
    errorMessage.value = error instanceof Error
      ? error.message
      : 'Kunne ikke sende invitationerne.'
  } finally {
    sending.value = false
  }
}

watch(
  () => route.params.roundId,
  () => {
    sendResults.value = []
    sendMessage.value = ''
    loadOverview()
  },
  { immediate: true },
)
</script>

<template>
  <section class="invitation-page">
    <header class="invitation-page__heading">
      <div v-if="overview.blockers.length" class="invitation-blockers" role="alert">
        <strong>Udsendelsen er ikke klar:</strong>
        <ul>
          <li v-for="blocker in overview.blockers" :key="blocker">
            {{ blockerLabel(blocker) }}
          </li>
        </ul>
      </div>
      <div>
        <h2>Automatisk mailudsendelse</h2>
        <p>
          Invitationer sendes til aktive kontaktpersoner i afdelinger,
          der er valgt til mailudsendelse med formular. Allerede afsendte invitationer springes over.
        </p>
      </div>

      <button
        class="action-button action-button--primary"
        type="button"
        :disabled="!canSend || loading"
        @click="sendInvitations"
      >
        {{ sending ? 'Sender …' : 'Send invitationer' }}
      </button>
    </header>

    <p v-if="loading">Henter modtagere …</p>
    <p v-if="errorMessage" role="alert">{{ errorMessage }}</p>
    <p v-if="sendMessage" role="status">{{ sendMessage }}</p>

    <template v-if="overview">
      <div class="invitation-summary">
        <div class="card card--muted">
          <strong>Afdelinger med modtagere, der mangler invitation</strong>
          <span>{{ overview.department_count }}</span>
        </div>
        <div class="card card--muted">
          <strong>Modtagere uden tidligere sendt invitation</strong>
          <span>{{ overview.recipient_count }}</span>
        </div>
      </div>

      <section class="invitation-preview">
        <h3>Forhåndsvisning af mail</h3>
        <label v-if="previewDepartments.length" class="invitation-preview__select">
          Vis mail til
          <select
            v-model="selectedDepartmentId"
            :disabled="!overview.ready"
            @change="loadEmailPreview"
          >
            <option
              v-for="department in previewDepartments"
              :key="department.round_department_id"
              :value="department.round_department_id"
            >
              {{ department.name }}
            </option>
          </select>
        </label>
        <template v-if="emailPreview">
          <p>
            <strong>Til:</strong>
            {{ emailPreview.recipient_name }} &lt;{{ emailPreview.recipient_email }}&gt;
          </p>
          <p><strong>Emne:</strong> {{ emailPreview.subject }}</p>
          <iframe
            class="invitation-preview__frame"
            :srcdoc="emailPreview.html"
            sandbox=""
            title="Forhåndsvisning af invitationsmail"
          />
        </template>


        <p v-else-if="overview.blockers.length">
          Forhåndsvisning bliver tilgængelig, når kravene til udsendelse er opfyldt.
        </p>
        <p v-else>
          Der er ingen aktive kontaktpersoner at vise en mail for.
        </p>
      </section>
    </template>

    <h3 v-if="departmentsMissingInvites.length">
        Afdelinger med kontaktpersoner, der mangler invitation
    </h3>
      <p v-if="departments.length === 0">
        Ingen afdelinger er valgt til automatisk udsendelse.
      </p>
      <p v-else-if="departmentsMissingInvites.length === 0">
        Ingen kontaktpersoner mangler invitation.
      </p>
      <div v-else class="invitation-department-list">
        <article
          v-for="department in departmentsMissingInvites"
          :key="department.round_department_id"
          class="invitation-department card"
        >
          <div class="invitation-department__heading">
            <strong>{{ department.name }}</strong>
            <span
              class="status-badge"
              :class="overview.ready
              ? 'status-badge--approved'
              : 'status-badge--pending'"
            >
              {{ departmentStatusLabel(department.status) }}
            </span>
          </div>
          <ul>
            <li
              v-for="recipient in department.recipients"
              :key="recipient.email"
            >
              {{ recipient.name }} - {{ recipient.email }}
            </li>
          </ul>
          <p v-if="department.already_sent > 0">
            Invitation allerede sendt til {{ department.already_sent }}
            {{ department.already_sent === 1 ? 'kontaktperson' : 'kontaktpersoner' }}
          </p>
        </article>
      </div>
      
      <h3 v-if="departmentsAlreadySent.length">
        Afdelinger, hvor alle aktive kontaktpersoner har fået invitation
      </h3>
      <div
        v-if="departmentsAlreadySent.length"
        class="invitation-department-list"
      >
        <article
          v-for="department in departmentsAlreadySent"
          :key="department.round_department_id"
          class="invitation-department card"
        >
          <div class="invitation-department__heading">
            <strong>{{ department.name }}</strong>
            <span class="status-badge status-badge--approved">
              Allerede sendt
            </span>
          </div>
          <ul>
            <li
              v-for="contact in department.sent_contacts"
              :key="contact.email"
            >
              {{ contact.name }} — {{ contact.email }}
            </li>
          </ul>
        </article>
      </div>

      <h3 v-if="departmentsWithoutContacts.length">
        Afdelinger uden aktive kontaktpersoner
      </h3>
      <div
        v-if="departmentsWithoutContacts.length"
        class="invitation-department-list"
      >
        <article
          v-for="department in departmentsWithoutContacts"
          :key="department.round_department_id"
          class="invitation-department card"
        >
          <strong>{{ department.name }}</strong>
          <p>Ingen aktive kontaktpersoner registreret</p>
        </article>
      </div>
    </section>

    <section v-if="sendResults.length" class="invitation-results">
      <h3>Resultat af seneste udsendelse</h3>
      <ul>
        <li
          v-for="result in sendResults"
          :key="result.round_department_id"
        >
          {{ result.name }}:
          {{ sendStatusLabel(result.status) }}
          <span v-if="result.sent">({{ result.sent }} sendt)</span>
          <span v-if="result.failed">({{ result.failed }} fejlet)</span>
          <span v-if="result.error">— {{ sendErrorLabel(result.error) }}</span>
        </li>
      </ul>
    </section>
</template>

<style scoped>
.invitation-page__heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: var(--space-4);
  margin-bottom: var(--space-5);
}

.invitation-page__heading h2,
.invitation-page__heading p {
  margin-bottom: 0;
}

.invitation-page__heading p {
  margin-top: var(--space-1-5);
  color: var(--color-muted);
}

.invitation-summary {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
  margin-bottom: var(--space-6);
}

.invitation-summary > div {
  display: grid;
  gap: var(--space-1);
  padding: var(--space-3-5) var(--space-4);
}

.invitation-summary strong {
  color: var(--randers-color-primary);
  font-size: 18px;
  font-weight: 650;
}

.invitation-summary span,
.invitation-department p {
  color: var(--color-muted);
}

.invitation-blockers {
  padding: var(--space-3-5) var(--space-4);
  border: 1px solid var(--color-error-border);
  border-radius: var(--radius-lg);
  background: var(--color-error-surface);
  color: #7d2424;
  flex: 0 0 100%;
}

.invitation-blockers ul,
.invitation-results ul {
  margin: var(--space-2) 0 0;
  padding-left: 22px;
}

.invitation-department-list {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  grid-auto-rows: 1fr;
  gap: var(--space-2-5);
  margin: var(--space-3) 0 var(--space-6);
}

.invitation-department {
  padding: var(--space-3-5) var(--space-4);
  background: var(--color-info-surface);
  
}

.invitation-department__heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.invitation-department ul {
  margin: var(--space-2-5) 0 0;
  padding-left: var(--space-5);
  overflow-wrap: anywhere;
}

.invitation-department p {
  margin: var(--space-2-5) 0 0;
}

.invitation-department .status-badge--approved {
  border: 1px solid var(--color-success-border);
}

.invitation-preview,
.invitation-results {
  margin-top: var(--space-6);
}

.invitation-preview__select {
  display: grid;
  gap: var(--space-1-5);
  max-width: 420px;
  margin: var(--space-3) 0;
  color: var(--color-heading);
  font-size: var(--font-size-base);
  font-weight: 600;
}

.invitation-preview__frame {
  display: block;
  width: 100%;
  min-height: 720px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
}

.invitation-department .status-badge--pending {
  background: var(--color-warning-surface);
  color: var(--color-warning);
  border: 1px solid var(--color-warning-border);
}
</style>
