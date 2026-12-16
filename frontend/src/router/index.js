import { createRouter, createWebHistory } from 'vue-router'

import AnnualRoundLayout from '../pages/AnnualRoundLayout.vue'
import AnnualRoundsPage from '../pages/AnnualRoundsPage.vue'
import DepartmentsPage from '../pages/DepartmentsPage.vue'
import ImportsPage from '../pages/ImportsPage.vue'
import ReportedChangesPage from '../pages/ReportedChangesPage.vue'
import ExcelExportPage from '../pages/ExcelExportPage.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: AnnualRoundsPage, name: 'annual-rounds' },
    {
      path: '/annual-rounds/:roundId',
      component: AnnualRoundLayout,
      children: [
        {
          path: '',
          redirect: (to) => ({
            name: 'annual-round-departments',
            params: { roundId: to.params.roundId },
          }),
        },
        {
          path: 'departments',
          component: DepartmentsPage,
          name: 'annual-round-departments',
        },
        {
          path: 'imports',
          component: ImportsPage,
          name: 'annual-round-imports',
        },
        {
          path: 'reported-changes',
          component: ReportedChangesPage,
          name: 'annual-round-reported-changes',
        },
        {
          path: 'export',
          component: ExcelExportPage,
          name: 'annual-round-export',
        },
      ],
    },
  ],
})

export default router