<script setup>
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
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

async function loadImports() {
  const roundId = route.params.roundId
  imports.value = []
  activeImportId.value = null
  importsLoading.value = true
  importsError.value = ''

  try {
    const response = await fetch(
      `/api/annual-rounds/${roundId}/imports`,
    )

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }

    const result = await response.json()
    if (String(roundId) === String(route.params.roundId)) {
      imports.value = result.imports
      activeImportId.value = result.active_import_id
    }
  } catch (error) {
    console.error('Kunne ikke hente imports: ', error)
    importsError.value = 'Kunne ikke hente imports for dette regnskabsår.'
  } finally {
    importsLoading.value = false
  }
}

function handleFileChange(event) {
  selectedFile.value = event.target.files?.[0] ?? null
  uploadMessage.value = ''
  uploadError.value = ''
}

async function uploadSelectedFile() {
  const roundId = route.params.roundId
  const file = selectedFile.value

  if (!roundId || !file) return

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
      `/api/annual-rounds/${roundId}/imports`,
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
      `Filen er behandlet: ${status}. ` +
      `${result.imported_rows} af ${result.total_rows} rækker importeret, ` +
      `${result.unmatched_rows} umatchede, ${result.error_count} fejl.`

    selectedFile.value = null
    if (fileInput.value) fileInput.value.value = ''

    await loadImports()
  } catch (error) {
    console.error('Upload af anlægsregister mislykkedes: ', error)
    uploadError.value =
      error instanceof Error
        ? error.message
        : 'Upload af anlægsregister mislykkedes.'
  } finally {
    uploading.value = false
  }
}

async function activateImport(assetImport) {
  const roundId = route.params.roundId

  if (
    !roundId ||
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
      `/api/annual-rounds/${roundId}/imports/${assetImport.id}/activate`,
      { method: 'POST' },
    )

    const result = await response.json()

    if (!response.ok) {
      throw new Error(result.error ?? `HTTP ${response.status}`)
    }

    activeImportId.value = result.active_import_id
    activationMessage.value = 'Importen er nu aktiv.'
    await loadImports()
  } catch (error) {
    console.error('Kunne ikke aktivere import: ', error)
    activationError.value =
      error instanceof Error ? error.message : 'Kunne ikke aktivere importen.'
  } finally {
    activatingImportId.value = null
  }
}

watch(() => route.params.roundId, loadImports, { immediate: true })
</script>

<template>
  <section>
    <h2>Imports</h2>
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
    <p v-if="activationError" role="alert">{{ activationError }}</p>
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
</template>