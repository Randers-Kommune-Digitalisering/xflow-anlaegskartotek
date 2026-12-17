import { createRouter, createWebHistory } from 'vue-router'

import AnnualRoundLayout from '../pages/AnnualRoundLayout.vue'
import AnnualRoundsPage from '../pages/AnnualRoundsPage.vue'
import DepartmentsPage from '../pages/DepartmentsPage.vue'
import DepartmentReviewPage from '../pages/DepartmentReviewPage.vue'
import ImportsPage from '../pages/ImportsPage.vue'
import ReportedChangesPage from '../pages/ReportedChangesPage.vue'
import InvitationPage from '../pages/InvitationPage.vue'
import UnmatchedSubmissionsPage from '../pages/UnmatchedSubmissionsPage.vue'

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
          path: 'departments/:roundDepartmentId/review',
          component: DepartmentReviewPage,
          name: 'department-review',
        },
        {
          path: 'imports',
          component: ImportsPage,
          name: 'annual-round-imports',
        },
        {
          path: 'unmatched-submissions',
          component: UnmatchedSubmissionsPage,
          name: 'annual-round-unmatched-submissions',
        },
        {
          path: 'reported-changes',
          component: ReportedChangesPage,
          name: 'annual-round-reported-changes',
        },
        {
          path: 'invitations',
          component: InvitationPage,
          name: 'annual-round-invitations',
        },
        {
          path: 'export',
          redirect: (to) => ({
            name: 'annual-round-reported-changes',
            params: { roundId: to.params.roundId },
          }),
        },
      ],
    },
  ],
})

export default router