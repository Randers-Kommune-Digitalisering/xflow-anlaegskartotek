<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const annualRounds = ref([])
const dateForms = ref({})
const loading = ref(true)
const errorMessage = ref('')
const message = ref('')
const savingRoundId = ref(null)
const newFiscalYear = ref('')
const creatingRound = ref(false)
const statusChangingRoundId = ref(null)
const statusLabels = {
  draft: 'Kladde',
  active: 'Aktiv',
  paused: 'På pause',
  completed: 'Afsluttet'
}
const statusActions = {
  activate: {
    from: 'draft',
    endpoint: 'activate',
    confirmation: (name) =>
      `Aktivér ${name}? Regnskabsåret kan herefter modtage XFlow-indberetninger.`,
    success: (name) => `${name} er nu aktivt.`,
  },
  pause: {
    from: 'active',
    endpoint: 'pause',
    confirmation: (name) => `Sæt ${name} på pause?`,
    success: (name) => `${name} er sat på pause.`,
  },
  resume: {
    from: 'paused',
    endpoint: 'resume',
    confirmation: (name) => `Genoptag ${name}?`,
    success: (name) => `${name} er genoptaget.`,
  },
  complete: {
    from: ['active', 'paused'],
    endpoint: 'complete',
    confirmation: (name) =>
      `Afslut ${name}? Det kan ikke fortrydes.`,
    success: (name) => `${name} er afsluttet.`,
  }
}
const importStatusLabels = {
  pending: 'Afventer behandling',
  completed: 'Færdig',
  failed: 'Fejlet',
}

async function createAnnualRound() {
  const fiscalYear = Number(newFiscalYear.value)

  if (!Number.isInteger(fiscalYear) || creatingRound.value) {
    return
  }

  creatingRound.value = true
  errorMessage.value = ''
  message.value = ''

  try {
    const response = await fetch('/api/annual-rounds', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ fiscal_year: fiscalYear }),
    })
    const result = await response.json()

    if (!response.ok) {
      throw new Error(result.error ?? `HTTP ${response.status}`)
    }

    newFiscalYear.value = ''
    await loadAnnualRounds()
    message.value = `Regnskabsår ${fiscalYear} er oprettet.`
  } catch (error) {
    errorMessage.value = error instanceof Error
      ? error.message
      : 'Kunne ikke oprette regnskabsåret.'
  } finally {
    creatingRound.value = false
  }
}

function activeImportLabel(round) {
  const activeImport = round.active_import
  if (!activeImport) {
    return 'Mangler aktiv import'
  }

  const status = importStatusLabels[activeImport.status]
    ?? activeImport.status
  return activeImport.status === 'completed'
    ? `Aktiv: ${activeImport.filename}`
    : `${status}: ${activeImport.filename}`
}

async function loadAnnualRounds() {
  errorMessage.value = ''
  message.value = ''
  try {
    const response = await fetch('/api/annual-rounds')

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }

    const result = await response.json()
    annualRounds.value = result.annual_rounds
    dateForms.value = Object.fromEntries(
      annualRounds.value.map((round) => [
        round.id,
        {
          start_date: round.start_date ?? '',
          deadline: round.deadline ?? '',
        },
      ]),
    )
  } catch (error) {
    console.error('Kunne ikke hente regnskabsår:', error)
    errorMessage.value = 'Kunne ikke hente regnskabsår. Kontrollér at backend kører.'
  } finally {
    loading.value = false
  }
}

function apiErrorMessage(error) {
  const messages = {
    'Both start_date and deadline are required':
      'Startdato og frist skal begge være med i gemningen.',
    'The deadline cannot be before the start date':
      'Fristen kan ikke ligge før startdatoen.',
    'Set both the start date and deadline first':
      'Angiv både startdato og frist, før regnskabsåret aktiveres.',
    'Activate a completed asset import first':
      'Vælg først en færdigbehandlet import under Imports.',
    'Only draft annual rounds can be activated':
      'Kun regnskabsår i kladdestatus kan aktiveres.',
    'Completed annual rounds cannot be changed':
      'Afsluttede regnskabsår kan ikke ændres.',
    'Annual round has no departments':
      'Regnskabsåret har ingen afdelinger.',
    'All departments must be completed before the annual round can be completed':
      'Alle afdelinger skal være færdige, før regnskabsåret kan afsluttes.',
    'Unmatched XFlow reports must be handled before the annual round can be completed':
      'Indsendelser uden match skal håndteres, før regnskabsåret kan afsluttes.',
    'Only active or paused annual rounds can be completed':
      'Kun aktive regnskabsår eller regnskabsår på pause kan afsluttes.',
  }
  return error instanceof Error
    ? messages[error.message] ?? error.message
    : 'Handlingen kunne ikke gennemføres.'
}

async function saveDates(round) {
  if (
    savingRoundId.value !== null
    || statusChangingRoundId.value !== null
    || round.status === 'completed'
  ) {
    return
  }

  savingRoundId.value = round.id
  errorMessage.value = ''
  message.value = ''

  try {
    const response = await fetch(`/api/annual-rounds/${round.id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(dateForms.value[round.id]),
    })
    const result = await response.json()

    if (!response.ok) {
      throw new Error(result.error ?? `HTTP ${response.status}`)
    }

    round.start_date = result.start_date
    round.deadline = result.deadline
    dateForms.value[round.id] = {
      start_date: result.start_date ?? '',
      deadline: result.deadline ?? '',
    }
    message.value = `Datoerne for ${round.name} er gemt.`
  } catch (error) {
    errorMessage.value = apiErrorMessage(error)
  } finally {
    savingRoundId.value = null
  }
}

async function changeRoundStatus(round, action) {
  const operation = statusActions[action]
  if (!operation) {
    return
  }

  const allowedStatuses = Array.isArray(operation.from)
    ? operation.from
    : [operation.from]
  
  if (
    !allowedStatuses.includes(round.status)
    || savingRoundId.value !== null
    || statusChangingRoundId.value !== null
  ) {
    return
  }

  if (action === 'activate') {
    const dates = dateForms.value[round.id]

    if (!dates.start_date || !dates.deadline) {
      errorMessage.value = 'Angiv og gem både startdato og frist først.'
      return
    }

    if (
      dates.start_date !== (round.start_date ?? '')
      || dates.deadline !== (round.deadline ?? '')
    ) {
      errorMessage.value = "Gem datoerne, før regnskabsåret aktiveres."
      return
    }

    if (round.active_import?.status !== 'completed') {
      errorMessage.value = 
      'Vælg først en færdigbehandlet import under Imports.'
      return
    }
  }

  if (!window.confirm(operation.confirmation(round.name))) {
    return
  }

  statusChangingRoundId.value = round.id
  errorMessage.value = ''
  message.value = ''

  try {
    const response = await fetch(
      `/api/annual-rounds/${round.id}/${operation.endpoint}`,
      { method: 'POST' },
    )
    const result = await response.json()

    if (!response.ok) {
      throw new Error(result.error ?? `HTTP ${response.status}`)
    }

    round.status = result.status
    message.value = operation.success(round.name)
  } catch (error) {
    errorMessage.value = apiErrorMessage(error)
  } finally {
    statusChangingRoundId.value = null
  }
}

function openRound(round) {
  router.push({
    name: 'annual-round-departments',
    params: { roundId: round.id },
  })
}

function openImports(round) {
  router.push({
    name: 'annual-round-imports',
    params: { roundId: round.id },
  })
}

onMounted(loadAnnualRounds)
</script>

<template>
  <main>
    <h1>Opret regnskabsår</h1>
    <form class="annual-round-form" @submit.prevent="createAnnualRound">
      <input
        id="new-fiscal-year"
        placeholder="Regnskabsår, fx 2026"
        v-model="newFiscalYear"
        type="number"
        min="2025"
        step="1"
        required
      >
      <button type="submit" :disabled="creatingRound">
        {{ creatingRound ? 'Opretter...' : 'Opret' }}
      </button>
    </form>

    <h1>Arbejdsgang</h1>
    <ol>
      <li>Angiv startdato og frist, og vælg <strong>Gem datoer</strong>.</li>
      <li>
        Vælg <strong>Åbn regnskabsår</strong>. Under Imports uploader du
        anlægsregisteret og aktiverer den færdige import, der skal bruges.
      </li>
      <li>
        Gå tilbage til Regnskabsår, og vælg
        <strong>Aktivér regnskabsår</strong>. Herefter kan året modtage
        XFlow-indberetninger.
      </li>
    </ol>

    <h1>Eksisterende regnskabsår</h1>
    <p v-if="loading">Henter regnskabsår …</p>
    <p v-else-if="errorMessage" role="alert">{{ errorMessage }}</p>
    <p v-else-if="annualRounds.length === 0">
      Der er ingen regnskabsår endnu.
    </p>

    <template v-if="!loading && annualRounds.length > 0">
      <p v-if="message" role="status">{{ message }}</p>
      <table>
      <thead>
        <tr>
          <th>Regnskabsår</th>
          <th>Startdato</th>
          <th>Frist</th>
          <th>Import</th>
          <th>Status</th>
          <th>Handling</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="round in annualRounds" :key="round.id">
          <td class="annual-round-status">
            {{ round.name }}</td>
          <td>
            <input
              v-model="dateForms[round.id].start_date"
              class="annual-round-date"
              type="date"
              aria-label="Startdato"
              :disabled="round.status === 'completed'
                || savingRoundId !== null
                || statusChangingRoundId !== null"
            >
          </td>
          <td>
            <input
              v-model="dateForms[round.id].deadline"
              class="annual-round-date"
              type="date"
              aria-label="Frist"
              :disabled="round.status === 'completed'
                || savingRoundId !== null
                || statusChangingRoundId !== null"
            >
          </td>
          <td class="annual-round-import">
            <button
              type="button"
              class="action-button action-button--secondary"
              @click="openImports(round)"
            >
              Administrér import
            </button>
          </td>
          <td class="annual-round-status">
            {{ statusLabels[round.status] ?? round.status }}
          </td>
          <td class="annual-round-actions">
            <button
              type="button"
              :disabled="round.status === 'completed'
                || savingRoundId !== null
                || statusChangingRoundId !== null"
              @click="saveDates(round)"
            >
              {{ savingRoundId === round.id ? 'Gemmer …' : 'Gem datoer' }}
            </button>
            <button
              v-if="round.status === 'active'"
              type="button"
              class="action-button action-button--secondary"
              :disabled="statusChangingRoundId !== null || statusChangingRoundId !== null"
              @click="changeRoundStatus(round, 'pause')"
            >
              {{ statusChangingRoundId === round.id ? 'Sætter på pause...' : 'Sæt på pause' }}
            </button>
            <button
              v-if="round.status === 'paused'"
              type="button"
              class="action-button action-button--secondary"
              :disabled="statusChangingRoundId !== null || statusChangingRoundId !== null"
              @click="changeRoundStatus(round, 'resume')"
            >
              {{ statusChangingRoundId === round.id ? 'Genoptager...' : 'Genoptag' }}
            </button>
            <button
              v-if="['active', 'paused'].includes(round.status)"
              type="button"
              class="action-button action-button--secondary"
              :disabled="savingRoundId !== null || statusChangingRoundId !== null"
              @click="changeRoundStatus(round, 'complete')"
            >
              {{
                statusChangingRoundId === round.id
                  ? 'Afslutter …'
                  : 'Afslut regnskabsår'
              }}
            </button>
            <button
              v-if="round.status === 'draft'"
              type="button"
              class="action-button action-button--secondary"
              :disabled="!dateForms[round.id].start_date
                || !dateForms[round.id].deadline
                || round.active_import?.status !== 'completed'
                || dateForms[round.id].start_date !== (round.start_date ?? '')
                || dateForms[round.id].deadline !== (round.deadline ?? '')
                || savingRoundId !== null
                || statusChangingRoundId !== null"
              @click="changeRoundStatus(round, 'activate')"
            >
              {{
                statusChangingRoundId === round.id
                  ? 'Aktiverer …'
                  : 'Aktivér regnskabsår'
              }}
            </button>
            <button type="button" @click="openRound(round)">
              Åbn regnskabsår
            </button>
          </td>
        </tr>
      </tbody>
      </table>
    </template>


  </main>
</template>

<style scoped>
.annual-round-form {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}

.annual-round-form label {
  display: grid;
  gap: var(--space-1);
  color: var(--color-heading);
  font-size: var(--font-size-base);
  font-weight: 600;
}

.annual-round-date {
  min-width: 150px;
  padding: var(--space-1-75) var(--space-2);
  border-radius: var(--radius-sm);
  color: var(--color-text);
}

.annual-round-name,
.annual-round-status {
  white-space: nowrap;
}

.annual-round-import {
  width: 1%;
  white-space: nowrap;
}

.annual-round-import p {
  margin: 0 0 var(--space-2);
}

.annual-round-actions {
  min-width: 320px;
  white-space: nowrap;
}

.annual-round-actions button + button {
  margin-left: var(--space-1-5);
}
</style>
