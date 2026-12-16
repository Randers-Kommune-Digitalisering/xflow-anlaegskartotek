<script setup>
import { onMounted, ref } from 'vue'

const annualRounds = ref([])
const loading = ref(true)
const errorMessage = ref('')
const statusLabels = {
  draft: 'Kladde',
  active: 'Aktiv',
  completed: 'Afsluttet'
}
const selectedRound = ref(null)
const imports = ref([])
const activeImportId = ref(null)
const importsLoading = ref(false)
const importsError = ref('')

const importStatusLabels = {
  pending: 'Afventer',
  completed: 'Færdig',
  failed: 'Fejlet'
}

async function loadImports(round) {
  selectedRound.value = round
  imports.value = []
  activeImportId.value = null
  importsLoading.value = true
  importsError.value = ''

  try {
    const response = await fetch(
      `/api/annual-rounds/${round.id}/imports`,
    )

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }

    const result = await response.json()
    imports.value = result.imports
    activeImportId.value = result.active_import_id
  } catch (error) {
    console.error('Kunne ikke hente imports: ', error)
    importsError.value = 'Kunne ikke hente imports for dette regnskabsår.'
  } finally {
    importsLoading.value = false
  }
}

async function loadAnnualRounds() {
  try {
    const response = await fetch('/api/annual-rounds')

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }

    const result = await response.json()
    annualRounds.value = result.annual_rounds
  } catch (error) {
    console.error('Kunne ikke hente regnskabsår:', error)
    errorMessage.value = 'Kunne ikke hente regnskabsår. Kontrollér at backend kører.'
  } finally {
    loading.value = false
  }
}

onMounted(loadAnnualRounds)
</script>

<template>
  <main>
    <h1>Regnskabsår</h1>

    <p v-if="loading">Henter regnskabsår …</p>
    <p v-else-if="errorMessage">{{ errorMessage }}</p>
    <p v-else-if="annualRounds.length === 0">Der er ingen regnskabsår endnu.</p>

    <table v-else>
      <thead>
        <tr>
          <th>År</th>
          <th>Regnskabsår</th>
          <th>Startdato</th>
          <th>Frist</th>
          <th>Status</th>
          <th>Handling</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="round in annualRounds" :key="round.id">
          <td>{{ round.fiscal_year }}</td>
          <td>{{ round.name }}</td>
          <td>{{ round.start_date || '—' }}</td>
          <td>{{ round.deadline || '—' }}</td>
          <td>{{ statusLabels[round.status] ?? round.status }}</td>
          <td>
            <button
              :disabled="importsLoading"
              @click="loadImports(round)"
            >
              Vis imports
            </button>
          </td>
        </tr>
      </tbody>
    </table>
    <section v-if="selectedRound">
      <h2>Imports - {{ selectedRound.name }}</h2>

      <p v-if="importsLoading">Henter imports...</p>
      <p v-else-if="importsError">{{ importsError }}</p>
      <p v-else-if="imports.length === 0">Der er ingen imports for dette regnskabsår.</p>

      <table v-else>
        <thead>
          <tr>
            <th>Fil</th>
            <th>Status</th>
            <th>Importerede rækker</th>
            <th>Umatchede rækker</th>
            <th>Aktiv import</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="assetImport in imports" :key="assetImport.id">
            <td>{{ assetImport.filename }}</td>
            <td>
              {{ importStatusLabels[assetImport.status] ?? assetImport.status }}
            </td>
            <td>{{ assetImport.imported_rows }} / {{ assetImport.total_rows }}</td>
            <td>{{ assetImport.unmatched_rows }}</td>
            <td>{{ assetImport.id === activeImportId ? 'Ja' : '-' }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </main>
</template>