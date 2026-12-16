<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const annualRounds = ref([])
const loading = ref(true)
const errorMessage = ref('')
const statusLabels = {
  draft: 'Kladde',
  active: 'Aktiv',
  completed: 'Afsluttet'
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

function openRound(round) {
  router.push({
    name: 'annual-round-departments',
    params: { roundId: round.id },
  })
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
            <button @click="openRound(round)">Vis detaljer</button>
          </td>
        </tr>
      </tbody>
    </table>
  </main>
</template>
