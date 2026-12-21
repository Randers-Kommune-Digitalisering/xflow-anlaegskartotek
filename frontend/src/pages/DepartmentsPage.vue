<script setup>
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const roundDepartments = ref([])
const departmentOverview = ref(null)
const departmentsLoading = ref(false)
const departmentsError = ref('')
const savingDepartmentId = ref(null)
const departmentMessage = ref('')
const departmentError = ref('')

const departmentStatusLabels = {
  pending: 'Afventer',
  sent: 'Invitation sendt',
  answered: 'Modtaget',
  under_review: 'Afventer godkendelse',
  completed: 'Færdiggjort',
}

async function loadRoundDepartments() {
  const roundId = route.params.roundId
  departmentOverview.value = null
  departmentsLoading.value = true
  departmentsError.value = ''

  try {
    const response = await fetch(
      `/api/annual-rounds/${roundId}/departments`,
    )

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }

    const result = await response.json()
    if (String(roundId) === String(route.params.roundId)) {
      roundDepartments.value = result.departments
      departmentOverview.value = result.overview
    }
  } catch (error) {
    console.error('Kunne ikke hente afdelinger: ', error)
    departmentsError.value = 'Kunne ikke hente afdelinger for regnskabsåret.'
  } finally {
    departmentsLoading.value = false
  }
}

async function saveHandlingMethod(roundDepartment, methodValue) {
  const roundId = route.params.roundId
  const previousMethod = roundDepartment.handling_method

  if (
    !roundId ||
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
      `/api/annual-rounds/${roundId}/departments/` +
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

watch(() => route.params.roundId, loadRoundDepartments, { immediate: true })
</script>

<template>
  <section>
    <h2>Afdelinger</h2>
    <dl v-if="departmentOverview" class="department-overview">
      <div class="department-overview__card card department-overview__card--total">
        <dt>Afdelinger i alt</dt>
        <dd>{{ departmentOverview.total }}</dd>
      </div>
      <div class="department-overview__card card department-overview__card--completed">
        <dt>Færdiggjorte</dt>
        <dd>{{ departmentOverview.completed }}</dd>
      </div>
      <div class="department-overview__card card department-overview__card--awaiting">
        <dt>Afventer godkendelse</dt>
        <dd>{{ departmentOverview.awaiting_approval }}</dd>
      </div>
      <div class="department-overview__card card department-overview__card--missing">
        <dt>Mangler at indberette</dt>
        <dd>{{ departmentOverview.missing_submission }}</dd>
      </div>
    </dl>

    <p v-if="departmentsLoading">Henter afdelinger...</p>
    <p v-else-if="departmentsError">{{ departmentsError }}</p>
    <p v-else-if="roundDepartments.length === 0">
      Der er ingen afdelinger for dette regnskabsår.</p>

    <table v-else>
      <thead>
        <tr>
          <th>Afdeling</th>
          <th>Status</th>
          <th>Kontaktpersoner</th>
          <th>Håndteringsmetode</th>
          <th>Ændringer</th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="roundDepartment in roundDepartments"
          :key="roundDepartment.round_department_id"
        >
          <td>{{ roundDepartment.name }}</td>
          <td>
            <span
              class="status-badge"
              :class="`department-status--${roundDepartment.status}`"
            >
              {{ departmentStatusLabels[roundDepartment.status] ?? roundDepartment.status }}
            </span>
          </td>
          <td>
            <div
              v-if="roundDepartment.contacts.length"
              class="department-contact-list"
            >
              <div
                v-for="contact in roundDepartment.contacts"
                :key="contact.email"
                class="department-contact card card--muted"
              >
                <strong>{{ contact.name }}</strong>
                <a :href="`mailto:${contact.email}`">
                  {{ contact.email }}
                </a>
              </div>
            </div>
            <span v-else class="department-contact-empty">
              Ingen aktive kontaktpersoner
            </span>
          </td>
          <td>
            <select
              :value="roundDepartment.handling_method"
              :disabled="savingDepartmentId !== null"
              @change="saveHandlingMethod(roundDepartment, $event.target.value)"
            >
              <option value="manual">Afventer valg</option>
              <option value="xflow">Mail</option>
              <option value="meeting">Møde/Manuel</option>
            </select>
          </td>
          <td>
            <router-link
              class="department-review-link"
              :to="{
                name: 'department-review',
                params: {
                  roundId: route.params.roundId,
                  roundDepartmentId: roundDepartment.round_department_id,
                },
              }"
              :aria-label="`Gennemgå Ændringer for ${roundDepartment.name}`"
            >
              Gennemgå Ændringer
              <span aria-hidden="true">→</span>
            </router-link>
          </td>
        </tr>
      </tbody>
    </table>

    <p v-if="departmentMessage" role="status">{{ departmentMessage }}</p>
    <p v-if="departmentError" role="alert">{{ departmentError }}</p>
  </section>
</template>

<style scoped>
.department-overview {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--space-3);
  margin: 0 0 var(--space-6);
}

.department-overview__card {
  padding: var(--space-4);
}

.department-overview__card--total {
  border-color: var(--color-border-strong);
  background: var(--color-surface-page);
}

.department-overview__card--total dd {
  color: var(--color-heading);
}

.department-overview__card--completed {
  border-color: var(--color-success-border);
  background: var(--color-success-surface);
}

.department-overview__card--completed dd {
  color: var(--color-success);
}

.department-overview__card--awaiting {
  border-color: var(--color-warning-border);
  background: var(--color-warning-surface);
}

.department-overview__card--awaiting dd {
  color: var(--color-warning);
}

.department-overview__card--missing {
  border-color: var(--color-error-border);
  background: var(--color-error-surface);
}

.department-overview__card--missing dd {
  color: var(--color-error);
}

.department-overview__card dt {
  color: var(--color-muted);
  font-size: var(--font-size-base);
  font-weight: 600;
}

.department-overview__card dd {
  margin: var(--space-2) 0 0;
  font-size: var(--font-size-3xl);
  font-weight: 700;
}

.department-contact-list {
  display: flex;
  flex-wrap: wrap;
  column-gap: var(--space-4);
  row-gap: var(--space-1);
}

.department-contact {
  display: grid;
  gap: 2px;
  max-width: 100%;
  padding: var(--space-2) var(--space-3);
}

.department-contact strong {
  color: var(--color-heading);
  font-size: var(--font-size-base);
}

.department-contact a {
  font-size: var(--font-size-sm);
  overflow-wrap: anywhere;
}

.department-contact-empty {
  color: var(--color-muted-light);
  font-size: var(--font-size-sm);
}

.department-status--sent {
  background: var(--color-info-surface);
  color: var(--color-info);
}

.department-status--answered {
  background: var(--color-surface-subtle);
  color: var(--color-heading);
}

.department-status--under_review {
  background: var(--color-warning-surface);
  color: var(--color-warning);
}

.department-status--completed {
  background: var(--color-success-surface);
  color: var(--color-success);
}

.department-review-link {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2-25);
  padding: var(--space-2-25) var(--space-3-25);
  border: 1px solid var(--color-border-control);
  border-radius: var(--radius-control);
  background: var(--color-surface);
  color: var(--randers-color-primary);
  font-size: var(--font-size-base);
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
  transition:
    background-color 120ms ease,
    border-color 120ms ease,
    color 120ms ease;
}

.department-review-link span {
  font-size: var(--font-size-lg);
  line-height: 1;
  transition: transform 120ms ease;
}

.department-review-link:hover {
  border-color: var(--randers-color-primary);
  background: var(--color-surface-subtle);
  color: var(--randers-color-light);
}

.department-review-link:hover span {
  transform: translateX(2px);
}

.department-review-link:focus-visible {
  outline: 2px solid var(--randers-color-primary);
  outline-offset: 3px;
}

@media (max-width: 800px) {
  .department-overview {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 450px) {
  .department-overview {
    grid-template-columns: 1fr;
  }
}
</style>