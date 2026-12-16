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

const selectedFile = ref(null)
const fileInput = ref(null)
const uploading = ref(false)
const uploadMessage = ref('')
const uploadError = ref('')

const activatingImportId = ref(null)
const activationMessage = ref('')
const activationError = ref('')

const roundDepartments = ref([])
const departmentsLoading = ref(false)
const departmentsError = ref('')
const savingDepartmentId = ref(null)
const departmentMessage = ref('')
const departmentError = ref('')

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

async function loadRoundDepartments(round) {
  departmentsLoading.value = true
  departmentsError.value = ''

  try {
    const response = await fetch(
      `/api/annual-rounds/${round.id}/departments`,
    )

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }

    const result = await response.json()
    roundDepartments.value = result.departments
  } catch (error) {
    console.error('Kunne ikke hente afdelinger: ', error)
    departmentsError.value = 'Kunne ikke hente afdelinger for regnskabsåret.'
  } finally {
    departmentsLoading.value = false
  }
}

async function loadRoundDetails(round) {
  departmentMessage.value = ''
  departmentError.value = ''

  await Promise.all([
    loadImports(round),
    loadRoundDepartments(round),
  ])
}

async function saveHandlingMethod(roundDepartment, methodValue) {
  const round = selectedRound.value
  const previousMethod = roundDepartment.handling_method

  if (
    !round ||
    savingDepartmentId.value !== null ||
    methodValue === previousMethod
  ) {
    return
  }

  savingDepartmentId.value = roundDepartment.round_department_id
  departmentMessage.value = ''
  departmentError.value = ''
  roundDepartment.handling_method = methodValue

  try {
    const response = await fetch(
      `/api/annual-rounds/${round.id}/departments/` +
      `${roundDepartment.round_department_id}/handling-method`,
      {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ handling_method: methodValue}),
      },
    )

    const result = await response.json()

    if (!response.ok) {
      throw new Error(result.error ?? `HTTP ${response.status}`)
    }

    roundDepartment.handling_method = result.handling_method
    departmentMessage.value = `Valget for ${roundDepartment.name} er gemt.`
  } catch (error) {
    console.error('Kunne ikke gemme afdelingens håndteringsmetode: ', error)
    roundDepartment.handling_method = previousMethod
    departmentError.value =
      error instanceof Error ? error.message : 'Kunne ikke gemme valget.'
  } finally {
    savingDepartmentId.value = null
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

function handleFileChange(event) {
  selectedFile.value = event.target.files?.[0] ?? null
  uploadMessage.value = ''
  uploadError.value = ''
}

async function uploadSelectedFile() {
  const round = selectedRound.value
  const file = selectedFile.value

  if (!round || !file) return

  if (!file.name.toLowerCase().endsWith('.xlsx')) {
    uploadError.value = "Vælg en .xlsx-fil"
    return
  }

  const formData = new FormData()
  formData.append('file', file)

  uploading.value = true
  uploadMessage.value = ''
  uploadError.value = ''

  try {
    const response = await fetch(
      `/api/annual-rounds/${round.id}/imports`,
      {
        method: 'POST',
        body: formData,
      },
    )

    const result = await response.json()

    if (!response.ok) {
      throw new Error(result.error ?? `HTTP ${response.status}`)
    }

    const status = importStatusLabels[result.status] ?? result.status
    uploadMessage.value =
      `Filen er behandled: ${status}. ` +
      `${result.imported_rows} af ${result.total_rows} rækker importeret, ` +
      `${result.unmatched_rows} umatchede, ${result.error_count} fejl.`

    selectedFile.value = null
    if (fileInput.value) fileInput.value.value = ''

    await loadImports(round)
  } catch (error) {
    console.error('Upload af anlægsregister mislykkedes: ', error)
    uploadError.value = 
      error instanceof Error
        ? error.message
        : `Upload af anlægsregister mislykkedes.`
  } finally {
    uploading.value = false
  }
}

async function activateImport(assetImport) {
  const round = selectedRound.value

  if (
    !round ||
    assetImport.status !== 'completed' ||
    assetImport.id === activeImportId.value
  ) {
    return
  }

  activatingImportId.value = assetImport.id
  activationMessage.value = ''
  activationError.value = ''

  try {
    const response = await fetch(
      `/api/annual-rounds/${round.id}/imports/${assetImport.id}/activate`,
      { method: 'POST' },
    )

    const result = await response.json()

    if (!response.ok) {
      throw new Error(result.error ?? `HTTP ${response.status}`)
    }

    activeImportId.value = result.active_import_id
    activationMessage.value = 'Importen er nu aktiv.'
    await loadImports(round)
  } catch (error) {
    console.error('Kunne ikke aktivere import: ', error)
    activationError.value =
      error instanceof Error ? error.message : 'Kunne ikke aktivere importen.'
  } finally {
    activatingImportId.value = null
  }
}

async function saveChange(change, changeId = null) {
  const round = selectedRound.value
  if (!round) return

  const isEditing = changeId !== null
  const url = isEditing
    ? `/api/annual-rounds/${round.id}/reported-changes/${changeId}`
    : `/api/annual-rounds/${round.id}/reported-changes`

  const response = await fetch(url, {
    method: isEditing ? 'PATCH' : 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(change),
  })

  const result = await response.json()
  if (!response.ok) {
    throw new Error(result.error ?? `HTTP ${response.status}`)
  }

  // Fetch rows again, so new pending-status is shown
  await loadRoundChanges(round)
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
              :disabled="importsLoading || uploading"
              @click="loadRoundDetails(round)"
            >
              Vis detaljer
            </button>
          </td>
        </tr>
      </tbody>
    </table>
    <section v-if="selectedRound">
      <h2>Afdelinger - {{ selectedRound.name }}</h2>

      <p v-if="departmentsLoading">Henter afdelinger...</p>
      <p v-else-if="departmentsError">{{ departmentsError }}</p>
      <p v-else-if="roundDepartments.length === 0">
        Der er ingen afdelinger for dette regnskabsår.</p>
      
      <table v-else>
        <thead>
          <tr>
            <th>Afdeling</th>
            <th>Håndteringsmetode</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="roundDepartment in roundDepartments"
            :key="roundDepartment.round_department_id"
          >
            <td>{{ roundDepartment.name }}</td>
            <td>
              <select
                :value="roundDepartment.handling_method"
                :disabled="savingDepartmentId !== null"
                @change="
                  saveHandlingMethod(roundDepartment, $event.target.value)"
              >
                <option value="manual">Afventer valg</option>
                <option value="xflow">Mail</option>
                <option value="meeting">Møde</option>
              </select>
            </td>
          </tr>
        </tbody>
      </table>

      <p v-if="departmentMessage" role="status">{{ departmentMessage }}</p>
      <p v-if="departmentError" role="alert">{{ departmentError }}</p>

      <h2>Imports - {{ selectedRound.name }}</h2>

      <form class="upload-form" @submit.prevent="uploadSelectedFile">
        <label for="asset-register">Anlægsregister (.xlsx)</label>
        <input
          id="asset_register"
          ref="fileInput"
          type="file"
          accept=".xlsx"
          @change="handleFileChange"
        >
        <button
          type="submit"
          :disabled="!selectedFile || uploading || importsLoading"
        >
          {{ uploading ? 'Uploader og importerer ...' : 'Upload og importer' }}
        </button>
      </form>
      <p v-if="activationMessage" role="status">{{ activationMessage }}</p>
      <p v-if="activationError" role="alert">{{activationError}}</p>
      <p v-if="uploadMessage" role="status">{{ uploadMessage }}</p>
      <p v-if="uploadError" role="alert">{{ uploadError }}</p>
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
            <th>Handling</th>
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
            <td>{{ assetImport.id === activeImportId ? 'Ja' : '—' }}</td>
            <td>
              <button
                :disabled="
                  assetImport.status !== 'completed' ||
                  assetImport.id === activeImportId ||
                  activatingImportId !== null
                "
                @click="activateImport(assetImport)"
              >
                {{
                  assetImport.id === activeImportId
                    ? 'Aktiv'
                    : activatingImportId === assetImport.id
                      ? 'Aktiverer …'
                      : 'Aktivér'
                }}
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </section>
  </main>
</template>