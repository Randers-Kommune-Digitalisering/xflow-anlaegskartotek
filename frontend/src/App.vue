<template>
  <div class="app-shell">
    <header>
      <h1>Anlægskartotek</h1>

      <nav class="app-navigation" aria-label="Hovedmenu">
        <RouterLink class="app-navigation__link" to="/">Årsrunder</RouterLink>
      </nav>
    </header>

    <RouterView />
  </div>
</template>