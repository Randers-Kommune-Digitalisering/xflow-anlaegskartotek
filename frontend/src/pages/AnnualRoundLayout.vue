<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const round = ref(null)
const roundLoading = ref(false)
const roundError = ref('')

const roundId = computed(() => route.params.roundId)
const roundName = computed(
  () => round.value?.name ?? `Regnskabsår ${roundId.value}`,
)

async function loadRound() {
  const requestedRoundId = roundId.value
  round.value = null
  roundLoading.value = true
  roundError.value = ''

  try {
    const response = await fetch('/api/annual-rounds')

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }

    const result = await response.json()
    if (requestedRoundId === roundId.value) {
      round.value = result.annual_rounds.find(
        (annualRound) => String(annualRound.id) === String(requestedRoundId),
      ) ?? null
    }
  } catch (error) {
    console.error('Kunne ikke hente regnskabsår:', error)
    if (requestedRoundId === roundId.value) {
      roundError.value = 'Kunne ikke hente regnskabsåret.'
    }
  } finally {
    if (requestedRoundId === roundId.value) {
      roundLoading.value = false
    }
  }
}

watch(roundId, loadRound, { immediate: true })
</script>

<template>
  <main>
    <h1>{{ roundName }}</h1>
    <p v-if="roundLoading">Henter regnskabsår …</p>
    <p v-else-if="roundError" role="alert">{{ roundError }}</p>
    <p v-else-if="!round" role="alert">Regnskabsåret blev ikke fundet.</p>

    <nav
      v-if="round"
      class="round-navigation"
      aria-label="Navigation for regnskabsår"
    >
      <RouterLink
        class="round-navigation__link"
        :to="{ name: 'annual-round-departments', params: { roundId } }"
      >
        Afdelinger
      </RouterLink>
      <RouterLink
        class="round-navigation__link"
        :to="{
          name: 'annual-round-unmatched-submissions',
          params: { roundId },
        }"
      >
        Indsendelser uden match
      </RouterLink>
      <RouterLink
        class="round-navigation__link"
        :to="{ name: 'annual-round-imports', params: { roundId } }"
      >
        Imports
      </RouterLink>
      <RouterLink
        class="round-navigation__link"
        :to="{ name: 'annual-round-reported-changes', params: { roundId } }"
      >
        Ændringer
      </RouterLink>
      <RouterLink
        class="round-navigation__link"
        :to="{ name: 'annual-round-invitations', params: { roundId } }"
      >
        Mailudsendelse
      </RouterLink>
    </nav>

    <RouterView v-if="round" />
  </main>
</template>

<style scoped>
.round-navigation {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin: 0 0 var(--space-6);
  border-bottom: 1px solid var(--color-border-strong);
}

.round-navigation__link {
  display: inline-flex;
  align-items: center;
  padding: 11px var(--space-4);
  border-bottom: 3px solid transparent;
  border-radius: var(--radius-lg) var(--radius-lg) 0 0;
  color: var(--color-muted);
  font-weight: 600;
  text-decoration: none;
  transition:
    background-color 120ms ease,
    border-color 120ms ease,
    color 120ms ease;
}

.round-navigation__link:hover {
  background: var(--color-surface-subtle);
  color: var(--randers-color-light);
}

.round-navigation__link.router-link-active {
  border-bottom-color: var(--randers-color-primary);
  background: var(--color-surface-subtle);
  color: var(--randers-color-primary);
}

.round-navigation__link:focus-visible {
  outline: 2px solid var(--randers-color-primary);
  outline-offset: 2px;
}
</style>
