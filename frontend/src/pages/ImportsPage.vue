<script setup>
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const imports = ref([])
const activeImportId = ref(null)
const roundStatus = ref(null)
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
  roundStatus.value = null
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
      roundStatus.value = result.round_status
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

  if (!roundId || !file || !roundStatus.value || roundStatus.value === 'completed') return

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
    !roundStatus.value ||
    roundStatus.value === 'completed' ||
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
    <details class="import-requirements card card--muted">
      <summary>Krav til Excel-filen</summary>
      <div class="import-requirements__content">
        <p>
          Upload en .xlsx-fil, der indeholder et ark, der hedder <strong>Til script</strong>.
          Kolonneoverskrifterne skal stå i første række og skrives præcist som
          nedenfor. Alle kolonner skal findes, men nogle felter må gerne være
          tomme.
        </p>

        <div class="import-requirements__table-wrapper">
          <table>
            <thead>
              <tr>
                <th>Kolonne</th>
                <th>Indhold</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Anlægsnr.</td>
                <td>Anlægsnummer. Rækker uden anlægsnummer springes over.</td>
              </tr>
              <tr>
                <td>Inst.type</td>
                <td>Institutionstype.</td>
              </tr>
              <tr>
                <td>Kategori</td>
                <td>Anlæggets kategori.</td>
              </tr>
              <tr>
                <td>Profitcenter</td>
                <td>Afdelingens/profitcenterets navn. Brug samme navn på afdelingens rækker.</td>
              </tr>
              <tr>
                <td>Betegnelse</td>
                <td>Anlæggets betegnelse.</td>
              </tr>
              <tr>
                <td>Supplerende oplysninger</td>
                <td>Eventuelle ekstra oplysninger om anlægget.</td>
              </tr>
              <tr>
                <td>Bogført værdi</td>
                <td>Beløb; dansk decimalkomma accepteres.</td>
              </tr>
              <tr>
                <td>Ansvarlig mail</td>
                <td>
                  En eller flere mailadresser adskilt med semikolon,
                  fx <code>anna@kommune.dk;bo@kommune.dk</code>.
                </td>
              </tr>
              <tr>
                <td>Ansvarlig navn</td>
                <td>
                  Navne i samme rækkefølge som mailadresserne og adskilt med
                  <code>og</code>, fx <code>Anna Jensen og Bo Hansen</code>.
                  Et enkelt navn kan bruges til alle mailadresser.
                </td>
              </tr>
              <tr>
                <td>Ansk.dato</td>
                <td>Anskaffelsesdato eller årstal, fx 15.03.2025 eller 2025.</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p>
          Sørg for, at navne og mailadresser står i samme rækkefølge. Gentagne
          anlægsnumre i filen registreres som fejl.
        </p>
      </div>
    </details>
    <aside
      v-if="roundStatus === 'completed'"
      class="completed-round-notice"
      role="status"
    >
      Afsluttede regnskabsår kan ikke ændres.
    </aside>
    <form class="upload-form" @submit.prevent="uploadSelectedFile">
      <label class="file-picker">
        <input
          id="asset_register"
          ref="fileInput"
          type="file"
          accept=".xlsx"
          :disabled="!roundStatus || roundStatus === 'completed' || uploading"
          @change="handleFileChange"
        >
        <span>Importér fil</span>
      </label>
      <span class="selected-file-name">
        {{ selectedFile?.name ?? 'Ingen fil valgt' }}
      </span>
      <button
        type="submit"
        :disabled="!selectedFile || uploading || importsLoading || !roundStatus || roundStatus === 'completed'"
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

    <template v-else>
      <h3 class="import-history-heading">Importhistorik og aktivering</h3>
      <table>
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
                  roundStatus === 'completed' ||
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
    </template>


  </section>
</template>

<style scoped>
.import-requirements {
  margin: 0 0 var(--space-6);
}

.import-requirements summary {
  padding: var(--space-3) var(--space-4);
  color: var(--randers-color-primary);
  font-weight: 600;
  cursor: pointer;
}

.import-requirements__content {
  padding: 0 var(--space-4) var(--space-4);
}

.import-requirements__content p {
  line-height: 1.5;
}

.import-requirements__table-wrapper {
  overflow-x: auto;
}

.import-requirements__table-wrapper table {
  min-width: 560px;
}

.import-requirements__table-wrapper th,
.import-requirements__table-wrapper td {
  padding: var(--space-2-25) var(--space-3);
}

.import-requirements code {
  padding: 2px var(--space-1);
  border-radius: var(--radius-sm);
  background: var(--color-surface-control);
  color: var(--color-text);
}

.upload-form {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}

.file-picker {
  position: relative;
  display: inline-flex;
  overflow: hidden;
  border-radius: var(--radius-md);
  background: var(--color-surface-control);
  color: var(--randers-color-primary);
  font-size: var(--font-size-base);
  font-weight: 600;
  cursor: pointer;
}

.file-picker:hover {
  background: #dce6ee;
}

.file-picker:focus-within {
  outline: 2px solid var(--randers-color-primary);
  outline-offset: 2px;
}

.file-picker span {
  padding: var(--space-2-25) var(--space-3-25);
}

.file-picker input {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
}

.selected-file-name {
  overflow: hidden;
  color: var(--color-muted);
  font-size: var(--font-size-base);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.import-history-heading {
  margin: var(--space-6) 0 var(--space-3);
  color: var(--color-heading);
  font-size: var(--font-size-xl);
  font-weight: 600;
}

.completed-round-notice {
  margin-bottom: var(--space-4);
  padding: var(--space-3-5) var(--space-4);
  border: 1px solid var(--color-warning-border);
  border-radius: var(--radius-lg);
  background: var(--color-warning-surface);
  color: var(--color-warning-dark);
}
</style>
