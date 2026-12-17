<script setup>
import { ref } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const downloading = ref(false)
const errorMessage = ref('')

async function downloadApprovedChanges() {
  if (downloading.value) {
    return
  }

  downloading.value = true
  errorMessage.value = ''

  try {
    const response = await fetch(
      `/api/annual-rounds/${encodeURIComponent(route.params.roundId)}/approved-changes.xlsx`,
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
    errorMessage.value = error instanceof Error
      ? error.message
      : 'Kunne ikke hente Excel-eksporten.'
  } finally {
    downloading.value = false
  }
}
</script>

<template>
  <section>
    <h2>Excel-eksport</h2>
    <p>
      Hent en Excel-rapport med godkendte ændringer for alle afdelinger i
      regnskabsåret. Rapporten indeholder kontaktpersonens navn og telefonnummer,
      hvis oplysningerne er tilgængelige.
    </p>
    <button
      type="button"
      :disabled="downloading"
      @click="downloadApprovedChanges"
    >
      {{ downloading ? 'Henter Excel-fil …' : 'Download godkendte ændringer' }}
    </button>
    <p v-if="errorMessage" role="alert">{{ errorMessage }}</p>
  </section>
</template>