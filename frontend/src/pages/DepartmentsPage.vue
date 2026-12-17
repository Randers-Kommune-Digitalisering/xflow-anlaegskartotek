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
  under_review: 'Under gennemgang',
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
      <div class="department-overview__card department-overview__card--total">
        <dt>Afdelinger i alt</dt>
        <dd>{{ departmentOverview.total }}</dd>
      </div>
      <div class="department-overview__card department-overview__card--completed">
        <dt>Færdiggjorte</dt>
        <dd>{{ departmentOverview.completed }}</dd>
      </div>
      <div class="department-overview__card department-overview__card--awaiting">
        <dt>Afventer godkendelse</dt>
        <dd>{{ departmentOverview.awaiting_approval }}</dd>
      </div>
      <div class="department-overview__card department-overview__card--missing">
        <dt>Mangler at indsende</dt>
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
          <th>Indberetninger</th>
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
                class="department-contact"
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
              :aria-label="`Gennemgå indberetninger for ${roundDepartment.name}`"
            >
              Gennemgå indberetninger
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